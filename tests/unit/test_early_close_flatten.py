"""Early-close aware force-flat and pre-close passes.

2026-07-23 and 2026-12-28 are normal 16:00 ET closes; 2026-12-24 closes at
13:00 ET. Clocks are pinned in ET and converted to UTC."""
import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from zoneinfo import ZoneInfo

from c4_exec import engine as engine_mod
from c4_exec import service as service_mod
from c4_exec.engine import PositionEngine

UTC = timezone.utc


def et(day: str, hhmm: str, sec: int = 0) -> datetime:
    d = datetime.fromisoformat(day)
    h, m = map(int, hhmm.split(":"))
    return datetime(d.year, d.month, d.day, h, m, sec,
                    tzinfo=ZoneInfo("America/New_York")).astimezone(UTC)


def scalp_pos(flat_at="15:50"):
    return {"position_id": 1, "ticker": "MU", "horizon": "SHORT",
            "qty_open": 100, "avg_entry": 119.0, "r_unit": 1.0,
            "last_price": 119.4, "side": "LONG",
            "opened_ts": datetime(2026, 12, 24, 16, 0, tzinfo=UTC),
            "exit_policy": {"overnight_hold": "force_flat",
                            "force_flat_time_et": flat_at}}


@pytest.fixture
def rig(monkeypatch):
    exits, positions = [], []

    async def fake_open_positions():
        return positions

    async def fake_execute_exit(broker, pos, qty, layer, *a, **k):
        exits.append((pos["ticker"], layer))
        return "FILLED"

    async def fake_position_event(*a, **k):
        pass

    monkeypatch.setattr(engine_mod, "open_positions", fake_open_positions)
    monkeypatch.setattr(engine_mod, "execute_exit", fake_execute_exit)
    monkeypatch.setattr(engine_mod, "position_event", fake_position_event)
    return exits, positions


def engine_at(now):
    return PositionEngine(broker=None, now_fn=lambda: now)


# ---- force_flat_pass, normal 16:00 ET close ---------------------------------

@pytest.mark.parametrize("day", ["2026-07-23", "2026-12-28"])
@pytest.mark.parametrize("hhmm,flat", [("12:50", False), ("15:44", False),
                                       ("15:49", False), ("15:50", True),
                                       ("15:51", True)])
async def test_normal_day_force_flat_at_1550(rig, day, hhmm, flat):
    exits, positions = rig
    positions.append(scalp_pos())
    out = await engine_at(et(day, hhmm)).force_flat_pass()
    assert bool(out) is flat
    assert bool(exits) is flat


async def test_normal_day_not_flat_30s_before_1550(rig):
    exits, positions = rig
    positions.append(scalp_pos())
    assert await engine_at(et("2026-12-28", "15:49", 30)).force_flat_pass() == []


async def test_normal_day_custom_1545_still_1545(rig):
    exits, positions = rig
    positions.append(scalp_pos("15:45"))
    assert await engine_at(et("2026-12-28", "15:44")).force_flat_pass() == []
    assert await engine_at(et("2026-12-28", "15:45")).force_flat_pass() == ["MU:FILLED"]


# ---- force_flat_pass, early 13:00 ET close (2026-12-24) ----------------------

@pytest.mark.parametrize("hhmm,flat", [("12:30", False), ("12:45", False),
                                       ("12:49", False), ("12:50", True),
                                       ("12:55", True), ("12:59", True)])
async def test_early_close_force_flat_at_1250(rig, hhmm, flat):
    exits, positions = rig
    positions.append(scalp_pos())
    out = await engine_at(et("2026-12-24", hhmm)).force_flat_pass()
    assert bool(out) is flat


async def test_early_close_not_flat_30s_before_1250(rig):
    exits, positions = rig
    positions.append(scalp_pos())
    assert await engine_at(et("2026-12-24", "12:49", 30)).force_flat_pass() == []


async def test_early_close_custom_1545_flattens_at_1245(rig):
    exits, positions = rig
    positions.append(scalp_pos("15:45"))
    assert await engine_at(et("2026-12-24", "12:44")).force_flat_pass() == []
    assert await engine_at(et("2026-12-24", "12:45")).force_flat_pass() == ["MU:FILLED"]


async def test_early_close_ignores_non_force_flat(rig):
    exits, positions = rig
    p = scalp_pos()
    p["exit_policy"]["overnight_hold"] = "eod_rule_v1"
    positions.append(p)
    assert await engine_at(et("2026-12-24", "12:55")).force_flat_pass() == []


# ---- the due helper ----------------------------------------------------------

@pytest.mark.parametrize("day,hhmm,cfg,due", [
    ("2026-12-28", "15:44", "15:45", False),
    ("2026-12-28", "15:45", "15:45", True),
    ("2026-12-28", "15:54", "15:55", False),
    ("2026-12-28", "15:55", "15:55", True),
    ("2026-12-28", "12:45", "15:45", False),
    ("2026-12-24", "12:44", "15:45", False),
    ("2026-12-24", "12:45", "15:45", True),
    ("2026-12-24", "12:54", "15:55", False),
    ("2026-12-24", "12:55", "15:55", True),
    ("2026-12-24", "12:59", "16:00", False),
])
def test_due_before_close(day, hhmm, cfg, due):
    now = et(day, hhmm)
    assert PositionEngine._due_before_close(
        now, now.astimezone(engine_mod.ET).strftime("%H:%M"), cfg) is due


# ---- engine_loop scheduling ---------------------------------------------------

class _FakeEngine:
    _due_before_close = staticmethod(PositionEngine._due_before_close)

    def __init__(self):
        self.calls = []

    async def promotion_pass(self, *a):
        pass

    async def open_exit_pass(self, *a):
        pass

    async def guard_exit_pass(self, *a):
        pass

    async def force_flat_pass(self):
        self.calls.append("force_flat")
        return []

    async def preclose_invalidation_pass(self, *a, **k):
        self.calls.append("preclose")
        return []

    async def overnight_pass(self, cfg, pass_label="15:45"):
        self.calls.append(f"overnight_{pass_label}")
        return []

    async def session_close_pass(self, *a):
        self.calls.append("session_close")
        return []


class _Svc:
    cfg = {"promotion_enabled": False, "drawdown_breaker_pct": 5}

    def __init__(self, now):
        self.now_fn = lambda: now


async def _noop(*a, **k):
    return None


async def run_loop_once(monkeypatch, now):
    import c4_exec.breaker as breaker
    import c4_exec.deadman as deadman
    import c4_exec.flags as flags
    import c4_exec.state as state

    monkeypatch.setattr(deadman, "check", _noop)
    monkeypatch.setattr(breaker, "maybe_auto_reset", _noop)
    monkeypatch.setattr(breaker, "check_breaker", _noop)

    async def flag(*a):
        return None
    monkeypatch.setattr(flags, "get_flag", flag)

    async def no_positions():
        return []
    monkeypatch.setattr(state, "open_positions", no_positions)
    monkeypatch.setattr(service_mod, "set_health", _noop, raising=False)

    eng = _FakeEngine()
    stop = asyncio.Event()
    task = asyncio.create_task(service_mod.engine_loop(
        _Svc(now), eng, None, stop, {"components": {}},
        {"profiles": {"short_term_v1": {}},
         "overnight_rule": {"check_time_et": "15:45"}},
        interval_secs=30))
    for _ in range(50):
        await asyncio.sleep(0.01)
    stop.set()
    await asyncio.wait_for(task, 5)
    return eng.calls


@pytest.mark.parametrize("day,hhmm,expect", [
    ("2026-12-28", "12:50", set()),
    ("2026-12-28", "15:44", set()),
    ("2026-12-28", "15:45", {"force_flat", "overnight_15:45"}),
    ("2026-12-28", "15:50", {"force_flat", "overnight_15:45"}),
    ("2026-12-28", "15:55", {"force_flat", "overnight_15:45", "preclose"}),   # reprice pass runs on the next loop
    ("2026-12-24", "12:44", set()),
    ("2026-12-24", "12:45", {"force_flat", "overnight_15:45"}),
    ("2026-12-24", "12:50", {"force_flat", "overnight_15:45"}),
    ("2026-12-24", "12:54", {"force_flat", "overnight_15:45"}),
    ("2026-12-24", "12:55", {"force_flat", "overnight_15:45", "preclose"}),   # reprice pass runs on the next loop
])
async def test_engine_loop_schedule(monkeypatch, day, hhmm, expect):
    calls = await run_loop_once(monkeypatch, et(day, hhmm))
    assert set(calls) == expect
