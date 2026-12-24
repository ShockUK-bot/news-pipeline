"""Unit tests for audit hardening fixes (2026-12-23):
1. Scanner half-risk prep (0.25% per trade) with v27 exit profile and 10:00 ET start.
2. Thesis lane per-ticker STOP/CATASTROPHE cooldown.
3. News OVERNIGHT exit rule fix (do not hold underwater Day-0 positions overnight).
4. Broken RSS feeds cleanup (disable 403ing eia-today, harden nasdaq-halts polling/WAF).
"""
from datetime import datetime, timedelta, timezone
import inspect
from pathlib import Path

import pytest
import yaml

from a3_risk.sizing import scanner_capital_cfg
from c1_ingestion.heartbeat import GapMonitor
from c1_ingestion.sources.rss import (
    RssSource,
    active_feeds,
    feed_due,
    is_html_response,
)
from c4_exec.overnight import overnight_decision
from c11_thesis.service import run_thesis_entries, stop_cooldown_verdict

ROOT = Path(__file__).resolve().parents[2]


def _cfg(name: str) -> dict:
    return yaml.safe_load((ROOT / "config" / name).read_text())


# ---- 1. Scanner exit profile, 10:00 ET start, half-risk, shadow preserved ----

def test_scanner_config_keeps_v27_10am_half_risk_and_shadow():
    scanner = _cfg("scanner.yaml")["scanner"]
    assert scanner["session_start_et"] == "10:00"

    scalp = _cfg("exit_profiles.yaml")["profiles"]["scalp_v1"]
    assert scalp["trail"]["k"] == 3.0
    assert scalp["time_stop"] is None
    assert scalp["realization"]["action"] == "none"
    assert scalp["breakeven_at_R"] == 0.75

    risk = _cfg("risk.yaml")
    assert risk["scanner"]["risk_multiplier"] == 0.5
    eff = scanner_capital_cfg(risk["capital"], risk["scanner"])
    assert eff["risk_per_trade_pct"] == pytest.approx(0.0025)

    gate = _cfg("gate.yaml")["gate"]
    assert gate["scanner"]["lane_shadow"] is False   # 2026-12-23: scanner with the move live on paper
    assert gate["scanner"]["fade_shadow"] is True
    assert gate["news_long_shadow"] is True
    assert _cfg("thesis_entry.yaml")["entry"]["max_new_per_day"] == 0


# ---- 2. Thesis lane per-ticker stop-out cooldown -----------------------------

def test_thesis_stop_cooldown_config_and_verdict():
    entry = _cfg("thesis_entry.yaml")["entry"]
    assert entry["stop_cooloff_days"] == 10
    assert entry["stop_cooloff_thesis_only"] is True
    assert entry["max_new_per_day"] == 0

    now = datetime(2026, 12, 23, 22, 15, tzinfo=timezone.utc)
    stops = {
        "RIOT": now - timedelta(days=3),
        "FRMI": now - timedelta(days=10, seconds=1),
    }

    ok, nums = stop_cooldown_verdict("RIOT", stops, now, 10)
    assert ok is False
    assert nums["stop_cooloff_days"] == 10
    assert nums["days_since_stop"] == pytest.approx(3.0)
    assert "cooldown" in nums["reason"]

    ok_expired, nums_expired = stop_cooldown_verdict("FRMI", stops, now, 10)
    assert ok_expired is True and nums_expired == {}

    ok_other, _ = stop_cooldown_verdict("NVDA", stops, now, 10)
    assert ok_other is True

    ok_off, _ = stop_cooldown_verdict("RIOT", stops, now, 0)
    assert ok_off is True


def test_thesis_stop_cooldown_runs_before_daily_bars():
    src = inspect.getsource(run_thesis_entries)
    assert src.index("stop_cooldown_verdict(") < src.index("md.daily_bars(")
    assert '"STOP_COOLOFF"' in src


# ---- 3. News OVERNIGHT exit rule fix -----------------------------------------

def test_overnight_rule_config_pins_young_min_unrealized_r():
    oc = _cfg("exit_profiles.yaml")["overnight_rule"]
    assert oc["young_min_unrealized_R"] == 0.0


@pytest.mark.parametrize("unreal_r,age,frac,earn,expect,rule", [
    (-0.5, 0, -0.3, None, "EXIT", "young_loser"),
    (-0.01, 0, -0.05, False, "EXIT", "young_loser"),
    (0.0, 0, 0.0, None, "HOLD", "young_position"),
    (0.15, 0, 0.25, None, "HOLD", "young_position"),
    (0.35, 0, 0.4, None, "HOLD", "unrealized_R_threshold"),
    (-0.5, 0, -0.3, True, "EXIT", "earnings_next_session"),
    (-0.2, 1, -0.1, None, "EXIT", "stale_flat"),
])
def test_overnight_decision_cuts_day0_losers(unreal_r, age, frac, earn, expect, rule):
    oc = _cfg("exit_profiles.yaml")["overnight_rule"]
    assert overnight_decision(unreal_r, age, frac, earn, oc) == (expect, rule)


def test_overnight_decision_backward_compatible_without_young_min():
    legacy = {
        "hold_min_unrealized_R": 0.3,
        "young_max_age_sessions": 1,
        "young_max_realized_fraction": 0.5,
    }
    assert overnight_decision(-0.4, 0, -0.2, None, legacy) == ("HOLD", "young_position")


# ---- 4. Broken RSS feeds cleanup ---------------------------------------------

def test_sources_yaml_disables_eia_and_paces_nasdaq_halts():
    rss_cfg = _cfg("sources.yaml")["rss"]
    feeds = {f["name"]: f for f in rss_cfg["feeds"]}
    assert feeds["eia-today"]["enabled"] is False
    assert feeds["nasdaq-halts"].get("enabled", True) is True
    assert feeds["nasdaq-halts"]["poll_interval_secs"] == 180

    enabled_names = {f["name"] for f in active_feeds(rss_cfg["feeds"])}
    assert "eia-today" not in enabled_names
    assert "nasdaq-halts" in enabled_names

    src = RssSource(rss_cfg, GapMonitor("ingestion:rss", 300, 900))
    assert "eia-today" not in {f["name"] for f in src.feeds}
    assert "eia-today" not in src._feed_ok


def test_feed_due_respects_per_feed_interval():
    t0 = datetime(2026, 12, 23, 15, 0, tzinfo=timezone.utc)
    feed = {"name": "nasdaq-halts", "poll_interval_secs": 180}
    assert feed_due(feed, None, t0, 60.0) is True
    assert feed_due(feed, t0, t0 + timedelta(seconds=60), 60.0) is False
    assert feed_due(feed, t0, t0 + timedelta(seconds=179), 60.0) is False
    assert feed_due(feed, t0, t0 + timedelta(seconds=180), 60.0) is True


def test_is_html_response_catches_waf_pages_and_allows_xml():
    assert is_html_response("<!DOCTYPE html><html><body>Access Denied</body></html>") is True
    assert is_html_response("  <html><head><title>403</title></head></html>") is True
    assert is_html_response("plain body", "text/html; charset=utf-8") is True
    assert is_html_response('<?xml version="1.0"?><rss version="2.0"></rss>', "application/xml") is False
    assert is_html_response("<rss version='2.0'><channel></channel></rss>", "text/xml") is False
