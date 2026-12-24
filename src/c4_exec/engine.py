"""C4 exit engine loop (Phase 4 chunk 2).

PositionEngine owns the live per-position state that must survive across
bars: compiled MIP monitors (persistence streaks are stateful) and halt
freeze status. One engine instance runs inside the C4 service; tests drive
step()/overnight_pass() directly with synthetic bars and a pinned clock.

Responsibilities per bar: mark-to-market cache -> halt heuristic ->
MIP on_bar (exit fires feed the evaluator; tighten_stop/alert_guard fires
become ratchets/guard events) -> evaluate_on_bar -> apply actions through
mechanics (never unprotected beyond the configured window).
"""
from __future__ import annotations

import json
from datetime import datetime, time, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from common.clock import utcnow
from common.db import get_pool, jb
from common.direction import (is_tighter, marketable_exit, r_progress,
                              trail_from)
from common.invalidation_dsl import ArmContext, Bar, compile_predicate
from common.log import get_logger, kv

from .exits import ExitAction, evaluate_on_bar, policy_state
from .mechanics import execute_exit
from .overnight import overnight_decision, realized_move_fraction
from .state import open_positions, position_event

log = get_logger("c4.engine")
ET = ZoneInfo("America/New_York")

_session_cache: dict = {}


def sessions_between(opened_ts: datetime, now: datetime) -> int:
    """Completed sessions since entry (0 on the entry session)."""
    import pandas_market_calendars as mcal
    key = (opened_ts.date().isoformat(), now.date().isoformat())
    if key not in _session_cache:
        nyse = mcal.get_calendar("NYSE")
        sched = nyse.schedule(start_date=key[0], end_date=key[1])
        _session_cache[key] = max(len(sched) - 1, 0)
    return _session_cache[key]


def effective_policy(policy: dict, profiles: dict, r_unit: float) -> dict:
    """Pure. The exit policy as the engine should evaluate it today:
    - profit_lock from the live profile when the journaled policy predates it;
    - for a position promoted before v0.26.2 (daily-ATR trail journaled), the
      entry profile's trail and breakeven with the entry ATR recovered from
      r_unit / initial k, so the runner trails as it did before promotion."""
    out = dict(policy)
    prof = profiles.get(policy.get("profile") or "") or {}
    if "profit_lock" not in out and prof.get("profit_lock"):
        out["profit_lock"] = prof["profit_lock"]
    src = policy.get("promoted_from")
    if src and (profiles.get("short_term_v1") or {}).get("promotion_keeps_trail", True) \
            and str(policy.get("atr_method")) == "atr" and profiles.get(src):
        entry = profiles[src]
        k0 = float((policy.get("initial_stop") or {}).get("k") or (entry.get("initial_stop") or {}).get("k") or 2.0)
        if r_unit > 0 and k0 > 0:
            out["trail"] = dict(entry["trail"])
            out["breakeven_at_R"] = entry.get("breakeven_at_R", out.get("breakeven_at_R"))
            out["atr_value"] = round(r_unit / k0, 4)
            out["atr_method"] = "atr_5m_recovered"
    return out


def promoted_policy(policy: dict, target: dict, decision_id: int,
                    now_iso: str) -> dict:
    """v0.12.2 — pure transform: graduate a scalp_v1 exit policy to
    short_term_v1 semantics after the causal news CONFIRMED a scanner entry
    (A12 verdict `news_confirms_move`; the system was in first).

    What changes: overnight_hold force_flat -> the target's D1 rule (the
    15:45 decision applies instead of the hard 15:50 flat), minutes time
    stop -> 2-session window, trail/breakeven -> target geometry on the
    DAILY ATR basis. What NEVER changes: current_stop / stop_basis / hwm
    (tighten-only survives promotion), the broker-resident catastrophe stop
    (never widened, baseline rule 16), realization state (a done scale-out
    stays done), earnings blackout. One-way, once — promoted_ts is the
    idempotency marker."""
    new = dict(policy)
    new["promoted_from"] = policy.get("profile", "scalp_v1")
    new["profile"] = "short_term_v1"
    new["promoted_ts"] = now_iso
    new["promotion_decision_id"] = decision_id
    new["overnight_hold"] = target.get("overnight_hold", "eod_rule_v1")
    new.pop("force_flat_time_et", None)
    # 2 sessions = the discretion-band default A3 gives comparable news
    # trades; the promoted thesis is "the story printed and we were early".
    ts_target = target.get("time_stop") or {}
    new["time_stop"] = {"window": "2_sessions",
                        "min_progress_R": float(
                            ts_target.get("min_progress_R", 0.5))}
    # v0.26.2: the trail geometry that EARNED the profit stays. Promotion
    # used to swap the 1.5 x 5-minute ATR trail for the swing profile's
    # 2.5 x DAILY ATR (HOOD 2026-09-18: 2.40 -> 17.30 dollars behind the
    # high, below the stop already reached, so the stop never moved again
    # and 1,318 of runner profit became 561). Only the overnight rule and
    # the time stop graduate; trail, breakeven and the ATR basis are kept.
    if target.get("promotion_keeps_trail", True):
        new["trail"] = dict(policy.get("trail") or target["trail"])
        new["breakeven_at_R"] = policy.get("breakeven_at_R", target["breakeven_at_R"])
    else:
        new["trail"] = dict(target["trail"])
        new["breakeven_at_R"] = target["breakeven_at_R"]
        if new.get("atr_14"):
            new["atr_value"] = new["atr_14"]   # ratchet math on the daily ATR
            new["atr_method"] = "atr"
    return new


class PositionEngine:
    def __init__(self, broker, now_fn=None, unprotected_max_secs: float = 45.0,
                 poll_sleep: float = 1.0, halt_stale_min: float = 10.0,
                 session_age_fn=None):
        self.broker = broker
        self.now_fn = now_fn or utcnow
        self.unprotected_max_secs = unprotected_max_secs
        self.poll_sleep = poll_sleep
        self.halt_stale_min = halt_stale_min
        self.session_age_fn = session_age_fn or sessions_between
        self.monitors: dict[int, list] = {}       # position_id -> predicates
        self.frozen: set[int] = set()
        self.last_bar_ts: dict[int, datetime] = {}

    # ------------------------------------------------------------------ arming
    async def arm(self, pos: dict) -> None:
        """Compile machine invalidations once per position; journal the
        compiled literal forms (INVALIDATION_ARMED)."""
        pid = pos["position_id"]
        if pid in self.monitors:
            return
        policy = pos["exit_policy"]
        specs = policy.get("machine_invalidations") or []
        compiled = []
        armed_forms = []
        ctx = ArmContext(entry_price=float(pos["avg_entry"]),
                         initial_stop=float(pos["initial_stop"]),
                         r_unit=float(pos["r_unit"]),
                         prenews_price=policy.get("prenews_price")
                         and float(policy["prenews_price"]),
                         atr_14=policy.get("atr_14") and float(policy["atr_14"]),
                         mark=pos.get("last_price") and float(pos["last_price"]))
        for spec in specs:
            if isinstance(spec, str):
                spec = {"std": spec}
            try:
                p = compile_predicate(spec, ctx)
                compiled.append(p)
                armed_forms.append(p.compiled_form)
            except Exception as e:
                await position_event(pid, "INVALIDATION_ARMED", "C4",
                                     new_value={"spec": spec},
                                     detail=f"ARM FAILED: {repr(e)[:150]}")
                log.warning("predicate arm failed",
                            extra=kv(position_id=pid, error=repr(e)[:150]))
        self.monitors[pid] = compiled
        if armed_forms:
            await position_event(pid, "INVALIDATION_ARMED", "C4",
                                 new_value={"predicates": armed_forms},
                                 detail=f"{len(armed_forms)} armed")

    # -------------------------------------------------------------------- bars
    async def step(self, pos: dict, bar: dict) -> list[str]:
        """Process one minute bar for one open position. Returns applied
        action descriptions (test/observability)."""
        pid = pos["position_id"]
        now = self.now_fn()
        await self.arm(pos)
        self.last_bar_ts[pid] = now
        if pid in self.frozen:
            self.frozen.discard(pid)
            await position_event(pid, "HALT_RESUMED", "C4",
                                 detail="bar flow resumed")

        await self._mark(pid, bar["close"])
        pos = {**pos, "last_price": bar["close"]}
        # v0.26.0 / v0.26.2: live-profile adjustments applied in memory (no
        # journal edit): profit_lock for positions opened before the profile
        # carried it, and the entry trail restored on positions promoted
        # before v0.26.2 swapped it for the daily-ATR trail.
        pos = {**pos, "exit_policy": effective_policy(
            pos.get("exit_policy") or {}, getattr(self, "profiles", None) or {},
            float(pos.get("r_unit") or 0))}

        # MIP monitors
        # v0.12.5: marketdata adapters (Alpaca and Fake alike) return
        # bar["ts"] as a datetime; int() on it raised TypeError, killing
        # every exit evaluation on live bars right after the mark was
        # written. Accept datetime, epoch number, or missing.
        raw_ts = bar.get("ts")
        if isinstance(raw_ts, datetime):
            bar_epoch = int(raw_ts.timestamp())
        else:
            bar_epoch = int(raw_ts if raw_ts is not None else now.timestamp())
        mip_bar = Bar(ts=bar_epoch,
                      tf=bar.get("tf", "1m"),
                      open=bar["open"], high=bar["high"], low=bar["low"],
                      close=bar["close"], vwap=bar.get("vwap", bar["close"]),
                      volume_ratio=bar.get("volume_ratio", 1.0))
        exit_fires, extra_actions = [], []
        for p in self.monitors.get(pid, []):
            fire = p.on_bar(mip_bar)
            if fire is None:
                continue
            await position_event(pid, "INVALIDATION_FIRED", "C4",
                                 new_value={"predicate": fire.predicate_id,
                                            "action": fire.action},
                                 detail=fire.detail[:200])
            if fire.action.get("type") == "exit":
                exit_fires.append(fire)
            elif fire.action.get("type") == "tighten_stop":
                extra_actions.append(self._tighten_from_fire(pos, fire))
            else:                                     # alert_guard
                extra_actions.append(ExitAction(
                    "EVENT", "", 0, event_type="GUARD_ACTION",
                    reason=f"alert_guard: {fire.predicate_id}"))

        session_age = self.session_age_fn(pos["opened_ts"], now)
        minutes_open = (now - pos["opened_ts"]).total_seconds() / 60.0 \
            if pos.get("opened_ts") else None
        actions = evaluate_on_bar(pos, bar, session_age, exit_fires,
                                  minutes_open=minutes_open)
        actions.extend(a for a in extra_actions if a is not None)
        return await self._apply(pos, actions, bar)

    def _tighten_from_fire(self, pos: dict, fire) -> Optional[ExitAction]:
        to = fire.action.get("to", {})
        policy = pos["exit_policy"]
        state = policy_state(policy, float(pos["avg_entry"]))
        side = pos.get("side") or policy.get("side") or "LONG"    # v0.13
        if to == {"ref": "breakeven"}:
            new_stop = round(float(pos["avg_entry"]), 2)
            basis = "breakeven"
        else:
            atr = float(policy["atr_14"])
            new_stop = trail_from(side, state["hwm"], float(to["atr_k"]) * atr)
            basis = "trail"
        if not is_tighter(side, new_stop, state["current_stop"]):
            return None                               # tighten-only (side-aware)
        return ExitAction("SET_STOP", "", 0, new_stop=new_stop,
                          new_basis=basis,
                          reason=f"MIP tighten_stop {fire.predicate_id}")

    async def check_halt(self, pos: dict) -> bool:
        """True if the position is (now) frozen: no bar within the stale
        window during RTH. LULD heuristic-only until SIP (D7).
        v0.12.5: staleness is measured against session time only — the clock
        starts no earlier than today's 09:30 ET open, so a position held
        overnight (or over a weekend) is not mistaken for a halted stock at
        the next open."""
        pid = pos["position_id"]
        last = self.last_bar_ts.get(pid)
        if last is None:
            return False
        now = self.now_fn()
        open_utc = (now.astimezone(ET)
                    .replace(hour=9, minute=30, second=0, microsecond=0)
                    .astimezone(timezone.utc))
        stale_min = (now - max(last, open_utc)).total_seconds() / 60.0
        if stale_min > self.halt_stale_min and pid not in self.frozen:
            self.frozen.add(pid)
            await position_event(pid, "HALT_FROZEN", "C4",
                                 detail=f"no bar for {stale_min:.1f}min — "
                                        f"halt heuristic; evaluations frozen")
            log.warning("halt heuristic froze position",
                        extra=kv(position_id=pid, ticker=pos["ticker"]))
        return pid in self.frozen

    # ------------------------------------------------------------------- apply
    async def _exit_price(self, ticker: str, side: str, bar: dict) -> float:
        """Marketable exit limit: 20 bps through the live bid (long) or ask
        (short); the bar's bid/ask or last close with a 10 bps concession is
        the fallback when no quote is reachable."""
        quote_fn = getattr(self, "quote_fn", None)
        if quote_fn is not None:
            try:
                q = await quote_fn(ticker)
                ref = float(q.ask if side == "SHORT" else q.bid)
                if ref > 0:
                    return marketable_exit(side, ref, 0.002)
            except Exception as e:                                # noqa: BLE001
                log.warning("quote unavailable for exit pricing; using bar",
                            extra=kv(ticker=ticker, error=repr(e)[:120]))
        if side == "SHORT":
            return bar.get("ask") or marketable_exit(side, bar["close"], 0.001)
        return bar.get("bid") or marketable_exit(side, bar["close"], 0.001)

    async def _apply(self, pos: dict, actions: list[ExitAction],
                     bar: dict) -> list[str]:
        applied = []
        side = pos.get("side") or pos["exit_policy"].get("side") or "LONG"
        for a in actions:
            if a.kind in ("EXIT", "SCALE_OUT"):
                # v0.13: sell a long at/under the bid; cover a short at/OVER
                # the ask — both are marketable toward the fill.
                # v0.26.1: price from the LIVE quote when one is reachable.
                # Minute bars carry no bid/ask, so exits were priced off the
                # last trade; on a thin name (FRMI 2026-09-23, bid 4.88 / ask
                # 4.89, last 4.914) the sell limit sat above the bid, went
                # unfilled for 45 s, was cancelled, the catastrophe stop
                # re-placed, and the cycle repeated every two minutes.
                px = await self._exit_price(pos["ticker"], side, bar)
                outcome = await execute_exit(
                    self.broker, pos, a.qty, a.layer, a.reason, px,
                    self.now_fn, self.unprotected_max_secs, self.poll_sleep,
                    trigger_price=a.trigger_price)
                applied.append(f"{a.kind}:{a.layer}:{outcome}")
                if a.kind == "EXIT" or outcome == "CATASTROPHE_FILLED":
                    self.monitors.pop(pos["position_id"], None)
                    break                             # position closed
                if a.kind == "SCALE_OUT" and outcome == "FILLED":
                    # v0.12.6: persist the once-only flag. The evaluator
                    # gates L4 on scale_out_done but nothing ever set it,
                    # so the realization layer re-fired on every bar at
                    # target, halving the position each minute
                    # (JNJ 2026-07-24: 19 shares -> 9/5/2/1/1 sold over
                    # five consecutive bars). REINSTATED (unfilled) does
                    # NOT set the flag — the scale-out retries next bar.
                    await self._update_policy(pos, {"scale_out_done": True})
            elif a.kind == "SET_STOP":
                await self._ratchet(pos, a)
                applied.append(f"SET_STOP:{a.new_basis}:{a.new_stop}")
            elif a.kind == "EVENT":
                if a.event_type == "POSITION_REVIEW":
                    await position_event(pos["position_id"], "SCALE_OUT", "C4",
                                         detail=f"REVIEW_FLAG: {a.reason}",
                                         new_value={"review": True})
                    applied.append("EVENT:REVIEW")
                elif a.event_type == "GUARD_ACTION":
                    await position_event(pos["position_id"], "GUARD_ACTION",
                                         "C4", detail=a.reason)
                    applied.append("EVENT:GUARD")
                if a.new_hwm is not None:
                    await self._update_policy(pos, {"hwm": a.new_hwm})
        return applied

    async def _ratchet(self, pos: dict, a: ExitAction) -> None:
        policy = pos["exit_policy"]
        state = policy_state(policy, float(pos["avg_entry"]))
        event_type = {"breakeven": "BREAKEVEN_MOVED",
                      "trail": "TRAIL_UPDATED"}.get(a.new_basis,
                                                    "STOP_TIGHTENED")
        updates = {"current_stop": a.new_stop, "stop_basis": a.new_basis}
        if a.new_hwm is not None:
            updates["hwm"] = a.new_hwm
        await self._update_policy(pos, updates)
        r_prog = r_progress(pos.get("side") or "LONG",
                            float(pos["avg_entry"]), float(pos["r_unit"]),
                            float(pos.get("last_price") or pos["avg_entry"]))
        await position_event(pos["position_id"], event_type, "C4",
                             old_value={"stop": state["current_stop"],
                                        "basis": state["stop_basis"]},
                             new_value={"stop": a.new_stop,
                                        "basis": a.new_basis},
                             r_progress=round(r_prog, 3), detail=a.reason)

    async def _update_policy(self, pos: dict, updates: dict) -> None:
        pos["exit_policy"].update(updates)
        pool = await get_pool()
        async with pool.connection() as conn:
            await conn.execute(
                """UPDATE journal.positions SET exit_policy=%s
                   WHERE position_id=%s""",
                (jb(pos["exit_policy"]), pos["position_id"]))

    async def _mark(self, position_id: int, price: float) -> None:
        pool = await get_pool()
        async with pool.connection() as conn:
            await conn.execute(
                """UPDATE journal.positions SET last_price=%s, last_price_ts=%s
                   WHERE position_id=%s""",
                (price, self.now_fn(), position_id))

    async def session_close_pass(self, daily_bar_fn) -> list[str]:
        """After the close: feed each open position its completed session bar
        so session-tf MIP predicates (e.g. close_below_prenews) can evaluate.
        daily_bar_fn(ticker) -> {open,high,low,close} of the finished session.

        v0.21.1: the bar's high and low are collapsed to the close. The price
        layers (STOP / TRAIL / BREAKEVEN / TARGET) already saw every minute of
        the session; re-testing them against the day's range after the close
        fires stops that were tightened AFTER the low printed (RIOT
        2026-09-17: C11 tightened to 21.77 at 21:15, day low 20.65, an
        evening C4 restart re-ran this pass and tried to sell after hours).
        A close through the stop still fires, which is what a stop would do
        at the next open anyway. Per-position errors are logged, not raised,
        so one broker reject cannot make the loop retry the pass all night."""
        out = []
        for pos in await open_positions():
            try:
                b = await daily_bar_fn(pos["ticker"])
                if not b:
                    continue
                bar = {**b, "high": b["close"], "low": b["close"], "tf": "session"}
                out.extend(await self.step(pos, bar))
            except Exception as e:                                  # noqa: BLE001
                log.error("session close pass failed for position",
                          extra=kv(position_id=pos["position_id"], ticker=pos["ticker"],
                                   error=repr(e)[:200]))
        return out

    async def preclose_invalidation_pass(self, session_bar_fn,
                                         pass_label: str = "15:55") -> list[str]:
        """v0.14.6 — provisional session-close check BEFORE the close.

        The session-tf predicates (close_below_prenews and friends) only
        evaluated in session_close_pass after 16:01 ET, when the exit order
        could not fill; the position was then carried to the next day's
        14:45 CT overnight exit (BEN, BMY, PLTR, SLG 2026-09-08/09). This
        pass builds a provisional session bar from the session so far
        (session_bar_fn(ticker) -> {open, high, low, close} with close = last
        price) and asks each session-tf exit predicate via peek() whether the
        finished bar WOULD fire. If so, the INVALIDATION exit is executed
        while the market is open. peek() leaves the monitor untouched, so
        the 16:01 pass still runs on the real close as confirmation: a no-op
        on a position that is already closed, and a normal fire (today's
        behaviour) if the pre-close exit did not fill.

        Deliberately NOT engine.step(): a session bar's low fed to the
        synthetic-stop layer would trip a trail/breakeven stop set after
        that low printed. Only the MIP monitors see the provisional bar.
        Returns ["TICKER:outcome", ...] for tests and logs."""
        results: list[str] = []
        for pos in await open_positions():
            pid = pos["position_id"]
            await self.arm(pos)
            candidates = [p for p in self.monitors.get(pid, [])
                          if p.action.get("type") == "exit"
                          and any(c.tf == "session" for c in p.conds)]
            if not candidates:
                continue
            b = await session_bar_fn(pos["ticker"])
            if not b:
                continue
            now = self.now_fn()
            mip_bar = Bar(ts=int(now.timestamp()), tf="session",
                          open=b["open"], high=b["high"], low=b["low"],
                          close=b["close"], vwap=b.get("vwap", b["close"]),
                          volume_ratio=b.get("volume_ratio", 1.0))
            hit = next((p for p in candidates if p.peek(mip_bar)), None)
            if hit is None:
                continue
            side = pos.get("side") or pos["exit_policy"].get("side") or "LONG"
            await position_event(
                pid, "INVALIDATION_FIRED", "C4",
                new_value={"predicate": hit.predicate_id, "action": hit.action,
                           "provisional": True, "pass": pass_label,
                           "close": b["close"]},
                detail=f"{hit.predicate_id}: provisional pre-close "
                       f"({pass_label} ET) close {b['close']}"[:200])
            px = marketable_exit(side, float(b["close"]), 0.001)
            outcome = await execute_exit(
                self.broker, pos, int(pos["qty_open"]), "INVALIDATION",
                f"{hit.predicate_id}: provisional pre-close {pass_label} ET",
                px, self.now_fn, self.unprotected_max_secs, self.poll_sleep,
                trigger_price=float(b["close"]))
            if outcome in ("FILLED", "CATASTROPHE_FILLED"):
                self.monitors.pop(pid, None)
            results.append(f"{pos['ticker']}:{outcome}")
            log.info("pre-close invalidation", extra=kv(
                ticker=pos["ticker"], predicate=hit.predicate_id,
                outcome=outcome))
        return results

    # ---------------------------------------------------------------- promotion
    async def promotion_pass(self, short_profile: dict) -> list[str]:
        """v0.12.2 — promote scanner positions whose causal news printed and
        was CONFIRMED by A12 (verdict-only agent; this code path is the
        disposer). Finds OPEN origin='scanner' positions with no promoted_ts
        and a GUARD decision whose verdict says news_confirms_move=true +
        thesis_intact=true; rewrites the exit policy via promoted_policy().
        Idempotent (promoted_ts) and journaled (PROMOTED position_event with
        the confirming decision's id as lineage)."""
        pool = await get_pool()
        async with pool.connection() as conn:
            cur = await conn.execute("""
                SELECT p.position_id, p.ticker, p.exit_policy, d.decision_id
                FROM journal.positions p
                JOIN LATERAL (
                    SELECT dd.decision_id FROM journal.decisions dd
                    WHERE dd.stage = 'GUARD'
                      AND (dd.payload->>'position_id')::bigint = p.position_id
                      AND (dd.payload->'verdict'->>'news_confirms_move')::boolean
                      AND (dd.payload->'verdict'->>'thesis_intact')::boolean
                    ORDER BY dd.decision_id DESC LIMIT 1
                ) d ON TRUE
                WHERE p.status = 'OPEN' AND p.origin = 'scanner'
                  AND (p.exit_policy->>'promoted_ts') IS NULL""")
            rows = await cur.fetchall()
        promoted = []
        for position_id, ticker, policy, decision_id in rows:
            new_policy = promoted_policy(policy, short_profile, decision_id,
                                         self.now_fn().isoformat())
            async with pool.connection() as conn:
                async with conn.transaction():
                    await conn.execute(
                        """UPDATE journal.positions
                           SET exit_policy=%s, profile='short_term_v1'
                           WHERE position_id=%s
                             AND (exit_policy->>'promoted_ts') IS NULL""",
                        (jb(new_policy), position_id))
                    await position_event(
                        position_id, "PROMOTED", "C4",
                        old_value={"profile": policy.get("profile"),
                                   "overnight_hold": policy.get("overnight_hold"),
                                   "time_stop": policy.get("time_stop")},
                        new_value={"profile": "short_term_v1",
                                   "overnight_hold": new_policy["overnight_hold"],
                                   "time_stop": new_policy["time_stop"]},
                        detail="scanner entry confirmed by news (A12 "
                               "news_confirms_move) — scalp exits graduated "
                               "to short_term_v1; stop untouched",
                        decision_id=decision_id, conn=conn)
            promoted.append(ticker)
            log.info("position PROMOTED", extra=kv(
                position_id=position_id, ticker=ticker,
                decision_id=decision_id))
        return promoted

    @staticmethod
    def _due_before_close(now_et: datetime, hhmm: str, configured_et: str) -> bool:
        """Early-close aware 'has the configured ET time arrived'.

        True once the ET clock reaches configured_et (unchanged normal-day
        behavior), OR once the time left before the ACTUAL NYSE close is no
        more than the lead the configured time has before a normal 16:00 ET
        close. So 15:50 means 10 minutes before the close: 15:50 ET on a
        normal day, 12:50 ET on a 13:00 ET early close (2026-12-24). A
        configured time at or after 16:00 never fires on the close rule."""
        if hhmm >= configured_et:
            return True
        try:
            ch, cm = map(int, str(configured_et).split(":")[:2])
        except ValueError:
            return False
        lead_secs = (16 * 60 - (ch * 60 + cm)) * 60
        if lead_secs <= 0:
            return False
        from a3_risk.service import session_close_at
        close = session_close_at(now_et)
        if close is None:
            return False
        return (close - now_et).total_seconds() <= lead_secs

    # --------------------------------------------------------------- force-flat
    async def force_flat_pass(self) -> list[str]:
        """v0.12.1 — the scalp lane's hard no-overnight rule. Any open
        position whose policy says `overnight_hold: force_flat` is market-
        exited once ET reaches its `force_flat_time_et` (default 15:50).
        Pure code: runs even if every model is down; no discretion, no
        A6-lite pass, journaled FORCE_FLAT. Aggressive limit (bid minus a
        step) — the point is to be flat, not to price-improve."""
        now_et = self.now_fn().astimezone(ET)
        hhmm = now_et.strftime("%H:%M")
        flattened = []
        for pos in await open_positions():
            policy = pos["exit_policy"]
            if policy.get("overnight_hold") != "force_flat":
                continue
            if not self._due_before_close(
                    now_et, hhmm,
                    str(policy.get("force_flat_time_et", "15:50"))):
                continue
            mark = float(pos.get("last_price") or pos["avg_entry"])
            # v0.13: flat means SELL under the mark for a long, BUY over it
            # for a short — same 30bps concession either way.
            px = marketable_exit(pos.get("side") or "LONG", mark, 0.003)
            await position_event(
                pos["position_id"], "FORCE_FLAT", "C4",
                new_value={"time_et": hhmm, "mark": mark},
                detail=f"force-flat @ {hhmm} ET (no-overnight scalp rule)")
            outcome = await execute_exit(
                self.broker, pos, int(pos["qty_open"]), "FORCE_FLAT",
                f"force_flat {hhmm} ET", px, self.now_fn,
                self.unprotected_max_secs, self.poll_sleep,
                trigger_price=mark)
            self.monitors.pop(pos["position_id"], None)
            flattened.append(f"{pos['ticker']}:{outcome}")
            log.info("force flat", extra=kv(ticker=pos["ticker"],
                                            outcome=outcome))
        return flattened

    # ---------------------------------------------------------------- guard exit
    async def guard_exit_pass(self) -> list[str]:
        """v0.21.0 — A12's gated auto execution. A12 arms
        `exit_policy.guard_exit` (high urgency EXIT on a watch-list hit or a
        correction); this pass market-exits it on the next engine pass in
        session, layer GUARD. Pure code, idempotent."""
        hhmm = self.now_fn().astimezone(ET).strftime("%H:%M")
        done = []
        for pos in await open_positions():
            arm = pos["exit_policy"].get("guard_exit")
            if not arm:
                continue
            mark = float(pos.get("last_price") or pos["avg_entry"])
            px = marketable_exit(pos.get("side") or "LONG", mark, 0.003)
            reason = str(arm.get("reason") or "guard exit")
            outcome = await execute_exit(
                self.broker, pos, int(pos["qty_open"]), "GUARD",
                f"guard auto-exit ({reason[:80]}) @ {hhmm} ET", px, self.now_fn,
                self.unprotected_max_secs, self.poll_sleep,
                trigger_price=mark)
            self.monitors.pop(pos["position_id"], None)
            done.append(f"{pos['ticker']}:{outcome}")
            log.info("guard auto-exit", extra=kv(ticker=pos["ticker"],
                                                 reason=reason[:80], outcome=outcome))
        return done

    # ---------------------------------------------------------------- open exit
    async def open_exit_pass(self, not_before_et: str = "09:35") -> list[str]:
        """v0.16.1 — sell at the next open instead of hoping for a dip. C11
        arms `exit_policy.exit_at_open = {reason, armed_ts, label}` on a
        dead or review-exit thesis position; this pass market-exits every
        such position on the first engine pass at or after `not_before_et`
        (5 min after the open, past the opening cross). Journaled as an EXIT
        with layer REVIEW. Pure code, no discretion. Before this, the arm
        was a tighten-only stop just under the last mark, and a gap UP kept
        the position alive (RIOT: three sessions past its exit verdict)."""
        now_et = self.now_fn().astimezone(ET)
        hhmm = now_et.strftime("%H:%M")
        if hhmm < not_before_et:
            return []
        done = []
        for pos in await open_positions():
            policy = pos["exit_policy"]
            arm = policy.get("exit_at_open")
            if not arm:
                continue
            mark = float(pos.get("last_price") or pos["avg_entry"])
            px = marketable_exit(pos.get("side") or "LONG", mark, 0.003)
            reason = str(arm.get("reason") or "exit at open")
            outcome = await execute_exit(
                self.broker, pos, int(pos["qty_open"]), "REVIEW",
                f"exit at open ({reason}) @ {hhmm} ET", px, self.now_fn,
                self.unprotected_max_secs, self.poll_sleep,
                trigger_price=mark)
            self.monitors.pop(pos["position_id"], None)
            done.append(f"{pos['ticker']}:{outcome}")
            log.info("exit at open", extra=kv(ticker=pos["ticker"],
                                              reason=reason, outcome=outcome))
        return done

    # ---------------------------------------------------------------- overnight
    async def overnight_pass(self, cfg: dict, earnings_fn=None,
                             pass_label: str = "15:45") -> list[tuple]:
        """D1: one decision per open SHORT position; EXIT -> limit at bid.
        Run at 15:45 ET and again at 15:55 (reprice pass) — the second pass
        re-attempts only positions still open. Returns [(ticker, decision,
        rule)] for tests."""
        results = []
        for pos in await open_positions():
            if pos["horizon"] != "SHORT":
                continue
            policy = pos["exit_policy"]
            if policy.get("overnight_hold") == "force_flat":
                continue        # v0.12.1: force_flat_pass owns these (belt+braces)
            avg_entry = float(pos["avg_entry"])
            side = pos.get("side") or policy.get("side") or "LONG"   # v0.13
            mark = float(pos.get("last_price") or avg_entry)
            unrealized_r = r_progress(side, avg_entry,
                                      float(pos["r_unit"]), mark)
            age = self.session_age_fn(pos["opened_ts"], self.now_fn())
            frac = realized_move_fraction(mark, avg_entry,
                                          float(policy.get("magnitude_est") or 0),
                                          side)
            earn = await earnings_fn(pos["ticker"]) if earnings_fn else None
            decision, rule = overnight_decision(unrealized_r, age, frac,
                                                earn, cfg)
            await position_event(
                pos["position_id"], "OVERNIGHT_HOLD_DECISION", "C4",
                new_value={"decision": decision, "rule": rule,
                           "unrealized_R": round(unrealized_r, 3),
                           "session_age": age,
                           "realized_fraction": round(frac, 3),
                           "pass": pass_label},
                r_progress=round(unrealized_r, 3),
                detail=f"{decision} ({rule}) @ {pass_label}")
            if decision == "EXIT":
                px = marketable_exit(side, mark, 0.001)     # v0.13 side-aware
                outcome = await execute_exit(
                    self.broker, pos, int(pos["qty_open"]), "OVERNIGHT",
                    f"D1 {rule}", px, self.now_fn,
                    self.unprotected_max_secs, self.poll_sleep,
                    trigger_price=mark)
                if outcome == "REINSTATED" and pass_label == "15:55":
                    await position_event(
                        pos["position_id"], "OVERNIGHT_HOLD_DECISION", "C4",
                        new_value={"decision": "FORCED_HOLD"},
                        detail="OVERNIGHT_FORCED_HOLD: unfilled after reprice; "
                               "holding with catastrophe intact")
            results.append((pos["ticker"], decision, rule))
        return results

