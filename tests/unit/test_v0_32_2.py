"""v0.32.2 (2026-12-04): sector refresh records a health status the table accepts."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ALLOWED = {"OK", "DEGRADED", "DOWN"}      # journal.health health_status_check


def test_sectors_refresh_only_writes_allowed_health_statuses():
    tree = ast.parse((ROOT / "src" / "common" / "sectors.py").read_text())
    seen = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "set_health":
            arg = node.args[1]
            assert isinstance(arg, ast.IfExp)
            seen |= {arg.body.value, arg.orelse.value}
    assert seen == {"OK", "DEGRADED"} and seen <= ALLOWED
