"""Early-close and holiday awareness for c10-scanner and a3-risk.

2026-12-28 is a normal 16:00 ET close; 2026-12-24 closes at 13:00 ET;
2026-12-25 (Christmas) and 2026-12-26 (Saturday) are closed."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from a3_risk.service import minutes_to_close
from a3_risk.sizing import SizingInputs, size_entry
from c10_scanner.rules import (effective_session_end_et, in_catalyst_window,
                               in_scan_window)
from common.config import config_path, load_yaml

ET = ZoneInfo("America/New_York")
SCFG = load_yaml(config_path("scanner.yaml"))["scanner"]

CAPITAL = {"risk_per_trade_pct": 0.005, "max_position_notional_pct": 0.15,
           "max_portfolio_heat_pct": 0.03,
           "heat_split": {"SHORT": 0.02, "LONG": 0.01},
           "max_sector_heat_pct": 0.015, "min_viable_risk_fraction": 0.5}
LIMITS = {"max_trades_per_day_default": 5, "adv_participation_max": 0.01,
          "spread_max_bps": 40, "entry_blackout_final_min": 15}
PROFILE = {"initial_stop": {"method": "atr", "k": 2.0},
           "catastrophe": {"method": "atr", "k": 3.5},
           "breakeven_at_R": 1.0,
           "trail": {"activate_at_R": 1.5, "method": "atr", "k": 2.5},
           "time_stop": {"window": "thesis", "min_progress_R": 0.5},
           "realization": {"target_fraction": 0.7, "action": "scale_out_50"},
           "earnings_blackout_exit": True, "overnight_hold": "eod_rule_v1"}


def et(day: str, hhmm: str) -> datetime:
    return datetime.fromisoformat(f"{day}T{hhmm}").replace(tzinfo=ET)


def scans(day: str, hhmm: str) -> bool:
    now = et(day, hhmm)
    return in_scan_window(now.strftime("%H:%M"), SCFG, now)


# ---- c10-scanner ------------------------------------------------------------

def test_config_window_end_is_1515():
    assert SCFG["session_end_et"] == "15:15"


@pytest.mark.parametrize("hhmm,expected", [
    ("10:30", True), ("15:14", True), ("15:15", False), ("15:45", False)])
def test_scanner_normal_day(hhmm, expected):
    assert scans("2026-12-28", hhmm) is expected
    assert effective_session_end_et(SCFG, et("2026-12-28", hhmm)) == "15:15"


@pytest.mark.parametrize("hhmm,expected", [
    ("10:30", True), ("12:14", True), ("12:15", False), ("12:30", False),
    ("13:30", False), ("15:00", False)])
def test_scanner_early_close_dec_24(hhmm, expected):
    assert scans("2026-12-24", hhmm) is expected


def test_scanner_early_close_end():
    assert effective_session_end_et(SCFG, et("2026-12-24", "11:00")) == "12:15"


@pytest.mark.parametrize("day", ["2026-12-25", "2026-12-26", "2027-01-01"])
@pytest.mark.parametrize("hhmm", ["09:40", "10:00", "12:00", "14:00"])
def test_scanner_closed_days_never_scan(day, hhmm):
    assert scans(day, hhmm) is False


def test_scanner_utc_now_is_converted_to_et():
    now = et("2026-12-24", "12:30").astimezone(timezone.utc)
    assert not in_scan_window("12:30", SCFG, now)
    now = et("2026-12-25", "10:00").astimezone(timezone.utc)
    assert not in_scan_window("10:00", SCFG, now)


def test_scanner_legacy_call_without_now_unchanged():
    assert in_scan_window("15:14", SCFG) and not in_scan_window("15:15", SCFG)
    assert in_scan_window("12:30", SCFG)
    assert effective_session_end_et(SCFG) == "15:15"


def test_catalyst_window_holiday_guard():
    cfg = {"catalyst_shadow": {"enabled": True}}
    assert in_catalyst_window("09:50", cfg, et("2026-12-24", "09:50"))
    assert in_catalyst_window("09:50", cfg, et("2026-12-28", "09:50"))
    assert not in_catalyst_window("09:50", cfg, et("2026-12-25", "09:50"))
    assert in_catalyst_window("09:50", cfg)


# ---- a3-risk ----------------------------------------------------------------

def inputs(now=None, **over):
    base = dict(effective_capital=50_000.0, settled_cash=50_000.0,
                ref_price=100.0, bid=99.98, ask=100.02, spread_bps=4.0,
                atr_14=1.5, adv_20d=5_000_000.0,
                open_heat={"SHORT": 0.0, "LONG": 0.0},
                deployed_notional=0.0, trades_today=0,
                earnings_next_sessions=5)
    if now is not None:
        # same wiring as A3Service: live entries outside the session
        mtc = minutes_to_close(now)
        base.update(minutes_to_close=mtc, market_closed=mtc is None)
    base.update(over)
    return SizingInputs(**base)


def run(inp):
    return size_entry(inp, CAPITAL, LIMITS, PROFILE, "SHORT", 2.0)


@pytest.mark.parametrize("day,hhmm", [
    ("2026-12-24", "13:00"), ("2026-12-24", "13:30"), ("2026-12-24", "15:30"),
    ("2026-12-24", "08:00"), ("2026-12-25", "10:00"), ("2026-12-26", "11:00")])
def test_risk_vetoes_when_market_closed(day, hhmm):
    r = run(inputs(et(day, hhmm)))
    assert (r.verdict, r.veto_reason) == ("VETO", "ENTRY_BLACKOUT")
    assert r.numbers["market_closed"] is True


@pytest.mark.parametrize("day,hhmm", [
    ("2026-12-24", "10:30"), ("2026-12-24", "12:14"),
    ("2026-12-28", "10:30"), ("2026-12-28", "15:30")])
def test_risk_allows_open_session(day, hhmm):
    r = run(inputs(et(day, hhmm)))
    assert r.verdict == "SIZE", r.veto_reason


def test_risk_final_minutes_blackout_still_applies_on_early_close():
    r = run(inputs(et("2026-12-24", "12:50")))
    assert (r.verdict, r.veto_reason) == ("VETO", "ENTRY_BLACKOUT")


def test_risk_pure_unit_default_minutes_none_unaffected():
    inp = inputs(minutes_to_close=None)
    assert inp.market_closed is False
    assert run(inp).verdict == "SIZE"


def test_risk_service_sets_market_closed():
    import inspect
    from a3_risk import service
    src = inspect.getsource(service)
    assert "market_closed=minutes_to_close(self.now_fn()) is None" in src
