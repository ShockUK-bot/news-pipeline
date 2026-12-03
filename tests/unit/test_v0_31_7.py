"""v0.31.7 (2026-12-03): the scanner early window flag reaches every candidate.

Before this only the down mover borrow re-check passed `early`, so up movers
were emitted live from 09:45 ET although session_start_et was 10:00 (v0.31.6).
"""
import ast
import inspect
import textwrap
from pathlib import Path

import yaml

from c10_scanner.rules import CandidateMetrics, emission_disposition, in_early_window
from c10_scanner.service import C10Service

ROOT = Path(__file__).resolve().parents[2]
SC = yaml.safe_load((ROOT / "config" / "scanner.yaml").read_text())["scanner"]
KW = dict(emitted_this_scan=0, emitted_today=0, emitted_last_hour=0, open_scanner=0)


def _scan_tree():
    return ast.parse(textwrap.dedent(inspect.getsource(C10Service.scan_once)))


def test_every_disposition_call_in_scan_once_carries_the_early_flag():
    calls = [n for n in ast.walk(_scan_tree())
             if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "emission_disposition"]
    assert len(calls) >= 2
    for c in calls:
        assert "early" in {k.arg for k in c.keywords}, ast.unparse(c)


def test_scan_once_has_the_final_early_guard_before_the_emit():
    src = inspect.getsource(C10Service.scan_once)
    guard = src.index('disp = ("CAPPED", "EARLY_WINDOW")')
    assert "if disp is None and early:" in src[:guard]
    assert guard < src.index("await self._emit(")


def _m(move):
    fields = getattr(CandidateMetrics, "__dataclass_fields__", {})
    base = {k: None for k in fields}
    base.update(ticker="TEST", move_pct=move)
    return CandidateMetrics(**{k: v for k, v in base.items() if k in fields})


def test_up_and_down_movers_are_capped_in_the_early_window_with_the_live_config():
    assert in_early_window("09:45", SC) and not in_early_window("10:00", SC)
    for move in (0.20, -0.06):
        m = _m(move)
        assert emission_disposition(0.9, m, SC, early=True, etb_ok=True, **KW) == ("CAPPED", "EARLY_WINDOW")
        assert emission_disposition(0.9, m, SC, early=False, etb_ok=True, **KW) is None


# -- scanner fades to shadow (gate) -------------------------------------------
from c3_gate.rules import GateVerdict, scanner_fade_filter   # noqa: E402
import c3_gate.service as gate_service                       # noqa: E402

GPASS = GateVerdict("PASS", "scanner", None, {"last": 31.0})
ON = {"fade_shadow": True}


def test_fade_shadow_is_on_in_the_live_config():
    g = yaml.safe_load((ROOT / "config" / "gate.yaml").read_text())["gate"]
    assert g["scanner"]["fade_shadow"] is True


def test_fades_that_would_trade_go_to_shadow():
    for direction, move in (("down", 0.074), ("up", -0.054)):       # IONQ 12-03, DELL 11-25
        v = scanner_fade_filter(GPASS, {"direction": direction}, move, ON)
        assert v.verdict == "VETO" and v.veto_reason == "SCANNER_FADE_SHADOW" and v.rule == "scanner"
        assert v.numbers["shadow"] is True and v.numbers["scanner_move_pct"] == move
    assert GPASS.numbers == {"last": 31.0}                           # input untouched


def test_with_the_move_unknown_move_vetoes_and_switch_off_are_untouched():
    assert scanner_fade_filter(GPASS, {"direction": "up"}, 0.08, ON) is GPASS
    assert scanner_fade_filter(GPASS, {"direction": "down"}, -0.07, ON) is GPASS
    assert scanner_fade_filter(GPASS, {"direction": "down"}, None, ON) is GPASS
    veto = GateVerdict("VETO", "scanner", "SCANNER_STRUCTURE", {})
    assert scanner_fade_filter(veto, {"direction": "down"}, 0.2, ON) is veto
    assert scanner_fade_filter(GPASS, {"direction": "down"}, 0.2, {}) is GPASS
    assert scanner_fade_filter(GPASS, {"direction": "down"}, 0.2, {"fade_shadow": False}) is GPASS


def test_gate_scanner_branch_applies_the_fade_filter_before_the_veto_check():
    src = inspect.getsource(gate_service.C3Service._handle_scanner) if hasattr(gate_service, "C3Service") \
        else inspect.getsource(gate_service)
    assert src.index("scanner_fade_filter(") < src.index('if verdict.verdict == "VETO":')
