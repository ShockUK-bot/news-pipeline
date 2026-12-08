"""v0.32.0 (2026-12-03): scanner lane to shadow; gap up shadow journal (A11)."""
import inspect
from datetime import date
from pathlib import Path

import yaml

import c3_gate.service as gate_service
from a11_metrics import gapshadow as gs
from c3_gate.rules import GateVerdict, scanner_fade_filter, scanner_lane_shadow

ROOT = Path(__file__).resolve().parents[2]
PASS = GateVerdict("PASS", "scanner", None, {"last": 10.0})
D = date(2026, 12, 3)


def test_live_config_shadows_the_whole_scanner_lane():
    # v0.32.1 had lane_shadow false (with the move trades live). v0.32.3 (2026-12-08, Ian: stop all paper orders):
    # lane_shadow true again, so no scanner thesis places an order; fade_shadow unchanged
    g = yaml.safe_load((ROOT / "config" / "gate.yaml").read_text())["gate"]["scanner"]
    assert g["lane_shadow"] is True and g["fade_shadow"] is True


def test_lane_shadow_vetoes_every_pass_and_nothing_else():
    v = scanner_lane_shadow(PASS, {"lane_shadow": True})
    assert v.verdict == "VETO" and v.veto_reason == "SCANNER_LANE_SHADOW" and v.numbers["shadow"] is True
    assert PASS.numbers == {"last": 10.0}
    assert scanner_lane_shadow(PASS, {}) is PASS and scanner_lane_shadow(PASS, {"lane_shadow": False}) is PASS
    veto = GateVerdict("VETO", "scanner", "SCANNER_STRUCTURE", {})
    assert scanner_lane_shadow(veto, {"lane_shadow": True}) is veto


def test_fades_keep_their_own_label_under_lane_shadow():
    cfg = {"lane_shadow": True, "fade_shadow": True}
    v = scanner_lane_shadow(scanner_fade_filter(PASS, {"direction": "down"}, 0.2, cfg), cfg)
    assert v.veto_reason == "SCANNER_FADE_SHADOW"
    v = scanner_lane_shadow(scanner_fade_filter(PASS, {"direction": "up"}, 0.2, cfg), cfg)
    assert v.veto_reason == "SCANNER_LANE_SHADOW"


def test_gate_applies_lane_shadow_after_the_fade_filter_and_before_the_veto_branch():
    src = inspect.getsource(gate_service.C3Service._handle_scanner)
    assert src.index("scanner_fade_filter(") < src.index("scanner_lane_shadow(") < src.index('if verdict.verdict == "VETO":')


def _snap(o, c, pc, t="2026-12-03T05:00:00Z", h=None, l=None, v=5e6):
    return {"dailyBar": {"t": t, "o": o, "h": h or max(o, c), "l": l or min(o, c), "c": c, "v": v},
            "prevDailyBar": {"c": pc}}


def test_gap_candidate_screen():
    c = gs.gap_candidate(_snap(11.0, 10.5, 10.0, h=11.5, l=10.5), D)
    assert c["gap_pct"] == 0.1 and c["day_ret_pct"] == 0.05 and c["clv"] == 0.0 and c["volume"] == 5e6
    assert gs.gap_candidate(_snap(10.7, 11.5, 10.0), D) is None            # gap 7 percent
    assert gs.gap_candidate(_snap(4.4, 4.5, 4.0), D) is None               # under the price floor
    assert gs.gap_candidate(_snap(11.0, 10.5, 10.0, t="2026-12-02T05:00:00Z"), D) is None   # stale daily bar
    assert gs.gap_candidate({}, D) is None and gs.gap_candidate({"dailyBar": {}}, D) is None


def test_liquidity_uses_the_twenty_sessions_before_the_event():
    prior = [{"c": 10.0, "v": 3e6}] * 20
    assert gs.liquidity(prior, 9e6) == {"rel_volume": 3.0, "adv20_dollars": 30_000_000}
    assert gs.liquidity(prior, 8.9e6) is None                              # under 3x
    assert gs.liquidity([{"c": 10.0, "v": 2e6}] * 20, 9e6) is None         # ADV 20M
    assert gs.liquidity(prior[:19], 9e6) is None                           # short history


def test_outcome_of_the_shadow_short():
    later = [{"c": 100 - i, "h": 104 if i == 2 else 100} for i in range(1, 11)]   # falls 1 a day, one spike
    spy = [{"c": 501.0}] * 10
    o = gs.outcome(100.0, later, 500.0, spy)
    assert o["short_r1"] == 0.01 and o["short_r3"] == 0.03 and o["short_r5"] == 0.05 and o["short_r10"] == 0.10
    assert o["mae10"] == 0.04 and o["short_x10"] == 0.102
    assert gs.outcome(100.0, later[:9], 500.0, spy) is None                # hold not complete
    assert gs.outcome(100.0, later, None, [])["short_x10"] is None


def test_universe_drops_funds_and_odd_symbols():
    a = [{"symbol": "ABC", "exchange": "NASDAQ", "tradable": True, "name": "ABC Corp Common Stock"},
         {"symbol": "XYZ", "exchange": "ARCA", "tradable": True, "name": "XYZ Corp"},
         {"symbol": "TQQQ", "exchange": "NASDAQ", "tradable": True, "name": "ProShares UltraPro QQQ"},
         {"symbol": "AB.WS", "exchange": "NYSE", "tradable": True, "name": "AB Warrants"},
         {"symbol": "DEF", "exchange": "NYSE", "tradable": False, "name": "DEF Inc"}]
    assert list(gs.universe(a)) == ["ABC"]


def test_a11_runs_the_gap_shadow_pass_and_it_cannot_raise():
    import a11_metrics.service as a11
    assert "gap_shadow_pass(conn, md, now, args.dry_run)" in inspect.getsource(a11.run)
    src = inspect.getsource(gs.gap_shadow_pass)
    assert "except Exception" in src and "conn.transaction()" in src
