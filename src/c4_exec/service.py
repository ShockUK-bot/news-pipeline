"""C4 Execution service — Phase 4 chunk 1: reconciliation gate + entry flow.
(Exit engine, overnight rule, and dead-man monitors land in chunk 2; the
module boundaries here are built for them.)

Entry flow per intent on exec.intent:
  1. idempotency: intent already SUBMITTED/FILLED or an ENTRY order exists
     for it -> no-op ack (crash-replay safe at BOTH layers: intent_id here,
     client_order_id at the broker).
  2. pre-flight (deployed notional + new <= effective capital; settled cash;
     kill/breaker/BLOCK_ENTRIES; halt) — a second, independent enforcement
     of what A3 already checked, because A3's read and C4's submit are
     different moments.
  3. submit limit DAY, client_order_id = intent_id.
  4. poll to terminal (entry orders are DAY-limited; polling cadence 1s in
     tests via injectable sleep, 2s live).
  5. on fill: ONE TRANSACTION — position row + STOPS_PLACED event + EXEC
     decision; then place the broker-resident catastrophe stop (stop-market
     GTC at the policy's materialized price, never moved) and link it.
Partial fills at day end: position sized to filled qty, remainder expires.
"""
from __future__ import annotations

import asyncio
import json
import os
import signal as _signal
from typing import Optional

from common.broker import BrokerReject, get_broker
from common.clock import utcnow
from common.config import config_path, load_yaml
from common.direction import BROKER_SIDE, entry_stop
from common.db import get_pool, close_pool
from common.journal import (active_config_version, register_config_version,
                            write_decision)
from common.log import get_logger, kv
from common.queue import ack, claim, enqueue, fail, wait_for_message
from c1_ingestion.heartbeat import set_health

from .flags import ensure_defaults, entries_blocked, get_flag
from .reconcile import reconcile
from .state import (create_order, create_position, open_positions,
                    position_event, record_fill, transition_order)

log = get_logger("c4.service")

IN_QUEUE = "exec.intent"
CONSUMER = f"c4-{os.getpid()}"


class C4Service:
    def __init__(self, cfg: dict, broker=None, now_fn=None,
                 poll_sleep: float = 2.0, fill_timeout_secs: float = 300.0):
        self.cfg = cfg["c4"]
        self.broker = broker or get_broker()
        self.now_fn = now_fn or utcnow
        self.poll_sleep = poll_sleep
        self.fill_timeout_secs = fill_timeout_secs

    # ---------------------------------------------------------------- entries
    async def _already_processed(self, intent_id: str) -> bool:
        pool = await get_pool()
        async with pool.connection() as conn:
            cur = await conn.execute(
                """SELECT status FROM journal.intents WHERE intent_id=%s""",
                (intent_id,))
            row = await cur.fetchone()
            if row is None:
                raise ValueError(f"intent not in journal: {intent_id}")
            if row[0] in ("SUBMITTED", "FILLED", "PARTIAL", "CANCELLED",
                          "EXPIRED", "REJECTED"):
                return True
            cur = await conn.execute(
                """SELECT count(*) FROM journal.orders
                   WHERE intent_id=%s AND order_role='ENTRY'""", (intent_id,))
            return (await cur.fetchone())[0] > 0

    async def _preflight(self, body: dict) -> Optional[str]:
        if await entries_blocked():
            return "ENTRIES_BLOCKED"
        equity = float(await get_flag("broker_equity", "0") or 0)
        capital = float(await get_flag("trading_capital", "0") or 0)
        effective = min(equity, capital)
        settled = float(await get_flag("settled_cash", "0") or 0)
        notional = body["qty"] * body["limit_price"]
        deployed = sum(p["qty_open"] * float(p["avg_entry"])
                       for p in await open_positions())
        # GROSS exposure: shorts count fully against effective capital
        if deployed + notional > effective:
            return "CAPITAL_PREFLIGHT"
        if body.get("side") in ("SELL_SHORT",):
            # v0.13.3: the broker's account-level permission, refreshed by
            # reconciliation — a short against a no-shorting account must be
            # an honest veto here, never a 403 retry loop at submit.
            if (await get_flag("shorting_enabled", "0") or "0") != "1":
                return "ACCOUNT_NO_SHORTING"
            # v0.13: a short spends margin buying power, not settled cash
            bp = float(await get_flag("regt_buying_power", "0") or 0)
            if notional > bp:
                return "BUYING_POWER"
        elif notional > settled:
            return "SETTLED_CASH"
        return None

    async def _set_intent_status(self, intent_id: str, status: str,
                                 conn=None) -> None:
        async def _run(c):
            await c.execute(
                "UPDATE journal.intents SET status=%s WHERE intent_id=%s",
                (status, intent_id))
        if conn is not None:
            await _run(conn)
        else:
            pool = await get_pool()
            async with pool.connection() as c:
                await _run(c)

    async def handle_intent(self, msg) -> None:
        body = msg.payload.get("body") or {}
        trace = msg.payload.get("envelope", {}).get("trace", {})
        intent_id = body.get("intent_id")
        if not intent_id or not body.get("ticker") or not body.get("qty"):
            raise ValueError(f"malformed intent message ({msg.dedup_key})")

        if await self._already_processed(intent_id):
            log.info("intent no-op (idempotent)", extra=kv(intent_id=intent_id))
            return

        veto = await self._preflight(body)
        if veto:
            await self._set_intent_status(intent_id, "REJECTED")
            await write_decision(
                signal_id=trace.get("signal_id") or intent_id,
                item_id=trace.get("item_id"), ticker=body["ticker"],
                stage="ORDER", agent="C4", action="VETO", veto_reason=veto,
                payload={"intent_id": intent_id, "qty": body["qty"],
                         "limit_price": body["limit_price"]},
                reason=f"pre-flight {veto}")
            log.warning("pre-flight veto", extra=kv(intent_id=intent_id,
                                                    reason=veto))
            return

        # v0.13: BUY opens a long; SELL_SHORT maps to the broker's "sell"
        # from flat, which opens the short (BROKER_SIDE in common.direction).
        intent_side = body.get("side") or "BUY"
        try:
            border = await self.broker.submit_limit(
                body["ticker"], BROKER_SIDE.get(intent_side, "BUY"),
                int(body["qty"]),
                float(body["limit_price"]), client_order_id=intent_id,
                tif="day")
        except BrokerReject as e:
            await self._set_intent_status(intent_id, "REJECTED")
            await write_decision(
                signal_id=trace.get("signal_id") or intent_id,
                item_id=trace.get("item_id"), ticker=body["ticker"],
                stage="ORDER", agent="C4", action="VETO",
                veto_reason="BROKER_REJECT",
                payload={"intent_id": intent_id, "error": str(e)[:300]},
                reason="broker rejected entry")
            return

        order_id = await create_order(intent_id, "ENTRY", border)
        await self._set_intent_status(intent_id, "SUBMITTED")
        log.info("entry submitted", extra=kv(intent_id=intent_id,
                                             broker_order_id=border.broker_order_id))

        border = await self._await_terminal(border.broker_order_id)
        await transition_order(order_id, border)

        if border.filled_qty <= 0:
            await self._set_intent_status(
                intent_id, "EXPIRED" if border.status == "expired" else "CANCELLED")
            log.info("entry unfilled", extra=kv(intent_id=intent_id,
                                                status=border.status))
            return

        fill_price = float(border.filled_avg_price)
        await record_fill(order_id, self.now_fn(), border.filled_qty,
                          fill_price, f"{border.broker_order_id}-fill")
        await self._set_intent_status(
            intent_id, "FILLED" if border.filled_qty >= border.qty else "PARTIAL")
        await self._open_position(body, trace, intent_id, order_id,
                                  border.filled_qty, fill_price)

    async def _await_terminal(self, broker_order_id: str):
        waited = 0.0
        while True:
            o = await self.broker.get_order(broker_order_id)
            if o.terminal:
                return o
            if waited >= self.fill_timeout_secs:
                await self.broker.cancel(broker_order_id)
                return await self.broker.get_order(broker_order_id)
            await asyncio.sleep(self.poll_sleep)
            waited += self.poll_sleep

    async def _open_position(self, body: dict, trace: dict, intent_id: str,
                             entry_order_id: int, qty: int,
                             fill_price: float) -> None:
        policy = dict(body["exit_policy"])
        # v0.13: LONG or SHORT rides in exit_policy from A3
        side = policy.get("side") or "LONG"
        # v0.12.1: atr_value is the stop-basis ATR (5-min for scalp_v1,
        # daily for news profiles); pre-v0.12.1 policies only carry atr_14.
        atr = float(policy.get("atr_value") or policy["atr_14"])
        # re-materialize stops off the ACTUAL fill (A3 anticipated the limit);
        # below the fill for longs, ABOVE it for shorts (entry_stop).
        k = float(policy["initial_stop"]["k"])
        cat_k = float(policy["catastrophe_stop_broker"]["k"])
        policy["initial_stop"]["price"] = entry_stop(side, fill_price, k * atr)
        policy["catastrophe_stop_broker"]["price"] = entry_stop(
            side, fill_price, cat_k * atr)

        pool = await get_pool()
        async with pool.connection() as conn:
            async with conn.transaction():
                position_id = await create_position(
                    ticker=body["ticker"], horizon=body["horizon"],
                    profile=policy["profile"], entry_intent_id=intent_id,
                    thesis_decision_id=body["thesis_decision_id"],
                    item_id=trace.get("item_id"), qty=qty,
                    avg_entry=fill_price,
                    initial_stop=policy["initial_stop"]["price"],
                    exit_policy=policy,
                    config_version=active_config_version(),
                    opened_ts=self.now_fn(),
                    origin=body.get("origin") or "news", side=side, conn=conn)
                await conn.execute(
                    """UPDATE journal.orders SET position_id=%s
                       WHERE order_id=%s""", (position_id, entry_order_id))
                await write_decision(
                    signal_id=trace.get("signal_id") or intent_id,
                    item_id=trace.get("item_id"), ticker=body["ticker"],
                    stage="ORDER", agent="C4", action="FILLED",
                    payload={"intent_id": intent_id, "position_id": position_id,
                             "qty": qty, "fill_price": fill_price,
                             "exit_policy": policy},
                    reason=f"entry filled {qty} @ {fill_price}", conn=conn)

        # catastrophe stop OUTSIDE the tx: a fill without its stop must be
        # retried, not rolled back (the position exists at the broker either way)
        cat_price = policy["catastrophe_stop_broker"]["price"]
        try:
            # v0.13: a short's catastrophe is a BUY stop above the market
            stop_order = await self.broker.submit_stop(
                body["ticker"], "BUY" if side == "SHORT" else "SELL",
                qty, cat_price,
                client_order_id=f"cat-{intent_id}")
            stop_row_id = await create_order(None, "CATASTROPHE_STOP",
                                             stop_order,
                                             position_id=position_id)
            async with pool.connection() as conn:
                await conn.execute(
                    """UPDATE journal.positions
                       SET catastrophe_stop_order_id=%s WHERE position_id=%s""",
                    (stop_row_id, position_id))
            await position_event(position_id, "STOPS_PLACED", "C4",
                                 new_value={"initial_stop": policy["initial_stop"],
                                            "catastrophe": {
                                                "price": cat_price,
                                                "broker_order_id":
                                                    stop_order.broker_order_id}},
                                 detail="two-tier stops armed")
        except Exception as e:
            # position exists but is protected only by synthetic layers: alarm
            await set_health("exec", "DEGRADED",
                             f"CATASTROPHE STOP FAILED {body['ticker']}: {repr(e)[:150]}")
            await position_event(position_id, "STOPS_PLACED", "C4",
                                 new_value={"initial_stop": policy["initial_stop"],
                                            "catastrophe": None},
                                 detail=f"CATASTROPHE FAILED: {repr(e)[:150]}")
            log.error("catastrophe stop placement failed",
                      extra=kv(position_id=position_id, error=repr(e)[:200]))
            return
        log.info("position opened", extra=kv(position_id=position_id,
                                             ticker=body["ticker"], qty=qty,
                                             fill=fill_price, cat=cat_price))


PRECLOSE_INVALIDATION_ET = "15:55"
OPEN_EXIT_ET = "09:35"               # v0.16.1 code default (08:35 CT)
SESSION_CLOSE_PASS_UNTIL_ET = "17:30"   # v0.21.1: the 16:01 pass is not re-run after this   # v0.14.6 code default (14:55 CT)


async def consume_loop(svc: C4Service, stop: asyncio.Event) -> None:
    await set_health("exec", "OK", f"consuming {IN_QUEUE}")
    while not stop.is_set():
        msg = await claim(IN_QUEUE, CONSUMER)
        if msg is None:
            try:
                await asyncio.wait_for(wait_for_message(IN_QUEUE, timeout_secs=5.0), 6.0)
            except asyncio.TimeoutError:
                pass
            continue
        try:
            await svc.handle_intent(msg)
            await ack(msg.msg_id)
        except Exception as e:
            log.error("intent failed", extra=kv(msg_id=msg.msg_id,
                                                error=repr(e)[:300]))
            await fail(msg.msg_id, repr(e))


async def engine_loop(svc: C4Service, engine, marketdata, stop: asyncio.Event,
                      deadman_cfg: dict, exit_cfg: dict,
                      interval_secs: float = 60.0) -> None:
    """Per-minute during RTH: bars -> halt check -> engine.step per open
    position; overnight passes at 15:45/15:55 ET; dead-man + breaker every
    pass. Exit engine suspends (catastrophe stops sole protection) when the
    dead-man says marketdata is too stale to trust synthetic layers."""
    from datetime import timedelta
    from zoneinfo import ZoneInfo
    from a3_risk.service import minutes_to_close
    from .breaker import check_breaker, maybe_auto_reset
    from .deadman import check as deadman_check
    from .flags import get_flag
    from .state import open_positions

    from datetime import timezone
    ET = ZoneInfo("America/New_York")
    overnight_done: dict[str, str] = {}          # date -> last pass label
    preclose_done: set[str] = set()              # v0.14.6: dates already checked

    while not stop.is_set():
        now = svc.now_fn()
        in_session = minutes_to_close(now) is not None
        try:
            await deadman_check(deadman_cfg["components"] and deadman_cfg,
                                now, in_session)
            await maybe_auto_reset(svc.cfg.get("breaker_auto_reset"), now)   # v0.25.1
            await check_breaker(float(svc.cfg["drawdown_breaker_pct"]))
            await set_health("exec", "OK", "engine loop")

            if in_session and (await get_flag("exit_engine_suspended")) != "1":
                # v0.12.2: promotion runs FIRST each pass — a scanner entry
                # whose causal news just got A12-confirmed graduates to
                # normal exits before the force-flat check could flatten it.
                if svc.cfg.get("promotion_enabled", True):
                    await engine.promotion_pass(
                        exit_cfg["profiles"]["short_term_v1"])
                # v0.16.1: positions C11 armed for "exit at open" (dead or
                # review-exit theses) are market-exited from 09:35 ET; the
                # pass is idempotent (the exit closes the position).
                await engine.open_exit_pass(OPEN_EXIT_ET)
                # v0.21.0: A12 gated auto-exits, every pass in session
                await engine.guard_exit_pass()
                for pos in await open_positions():
                    # v0.12.5: check_halt flags/journals the freeze but must
                    # NOT block the bar fetch — a frozen position has to see
                    # the next bar to resume (step() clears the freeze and
                    # journals HALT_RESUMED). During a real halt the feed
                    # returns no bars, so the position stays safely frozen.
                    # v0.26.4: one position's failure is logged and the pass
                    # continues; before this an exception on one name skipped
                    # every other position's stop check for the whole pass.
                    try:
                        await engine.check_halt(pos)
                        end = now
                        start = end - timedelta(minutes=3)
                        bars = await marketdata.minute_bars(pos["ticker"], start, end)
                        if not bars:
                            continue                  # halt heuristic accumulates
                        b = bars[-1]
                        await engine.step(pos, b)
                    except Exception as e:                        # noqa: BLE001
                        log.error("engine step failed for position; continuing",
                                  extra=kv(position_id=pos.get("position_id"),
                                           ticker=pos.get("ticker"), error=repr(e)[:300]))

                et = now.astimezone(ET)
                today = et.date().isoformat()
                hhmm = et.strftime("%H:%M")
                # v0.12.1: hard no-overnight rule for the scalp lane — runs
                # every engine pass from 15:45 so a position opened late or a
                # missed pass still gets flattened before the close.
                # Early-close days: also start the pass 15 minutes before the
                # actual close (12:45 ET on a 13:00 close); force_flat_pass
                # itself decides per policy when the flat time has arrived.
                if engine._due_before_close(et, hhmm, "15:45"):
                    await engine.force_flat_pass()
                # v0.14.6: provisional session-close invalidation check at
                # 15:55 ET (code default, no config knob this release), run
                # BEFORE the 15:55 overnight pass so that pass sees the
                # position gone. Session bar = today's minute bars so far,
                # close = last price. The 16:01 pass below stays as the
                # confirmation on the finished bar.
                if engine._due_before_close(et, hhmm, PRECLOSE_INVALIDATION_ET) \
                        and today not in preclose_done:
                    preclose_done.add(today)

                    async def _session_so_far(ticker, _now=now, _et=et):
                        open_utc = (_et.replace(hour=9, minute=30, second=0,
                                                microsecond=0)
                                    .astimezone(timezone.utc))
                        bars = await marketdata.minute_bars(ticker, open_utc,
                                                            _now)
                        if not bars:
                            return None
                        return {"open": bars[0]["open"],
                                "high": max(x["high"] for x in bars),
                                "low": min(x["low"] for x in bars),
                                "close": bars[-1]["close"]}
                    await engine.preclose_invalidation_pass(
                        _session_so_far, pass_label=PRECLOSE_INVALIDATION_ET)
                oc = exit_cfg["overnight_rule"]
                if engine._due_before_close(et, hhmm, "15:55") \
                        and overnight_done.get(today) == "15:45":
                    await engine.overnight_pass(oc, pass_label="15:55")
                    overnight_done[today] = "15:55"
                elif engine._due_before_close(
                        et, hhmm, str(oc.get("check_time_et", "15:45"))) \
                        and today not in overnight_done:
                    await engine.overnight_pass(oc, pass_label="15:45")
                    overnight_done[today] = "15:45"
            else:
                # after the close, once: session-tf MIP predicates evaluate
                # on the finished session bar
                et = now.astimezone(ET)
                today = et.date().isoformat()
                # v0.21.1: the pass runs once in its own window; a process
                # started later in the evening (a deploy restart) does not
                # re-run it, the 16:01 process already did.
                hhmm_after = et.strftime("%H:%M")
                if hhmm_after >= SESSION_CLOSE_PASS_UNTIL_ET \
                        and overnight_done.get(today) != "session_close":
                    overnight_done[today] = "session_close"
                if hhmm_after >= "16:01" \
                        and overnight_done.get(today) != "session_close":
                    async def _daily(ticker):
                        bars = await marketdata.daily_bars(ticker, 1)
                        return bars[-1] if bars else None
                    await engine.session_close_pass(_daily)
                    overnight_done[today] = "session_close"
        except Exception as e:
            log.error("engine loop error", extra=kv(error=repr(e)[:300]))
        try:
            await asyncio.wait_for(stop.wait(), timeout=interval_secs)
        except asyncio.TimeoutError:
            pass


async def main() -> None:
    from common.marketdata import get_marketdata
    from .engine import PositionEngine

    cfg = load_yaml(config_path("deadman.yaml"))
    exit_cfg = load_yaml(config_path("exit_profiles.yaml"))
    # v0.13: shorting block (borrow re-check + dividend blackout knobs)
    try:
        shorting_cfg = (load_yaml(config_path("shorting.yaml"))
                        or {}).get("shorting") or {}
    except FileNotFoundError:
        shorting_cfg = {}
    await register_config_version("c4 exec service startup")
    await ensure_defaults()
    svc = C4Service(cfg)
    svc.shorting = shorting_cfg
    engine = PositionEngine(
        svc.broker, now_fn=svc.now_fn,
        unprotected_max_secs=float(cfg["c4"]["exit_unprotected_max_secs"]))
    engine.profiles = exit_cfg.get("profiles") or {}      # v0.26.0 profit_lock fallback
    marketdata = get_marketdata()
    engine.quote_fn = marketdata.snapshot                # v0.26.1 live bid/ask for exits
    # reconciliation gate: NO intents accepted before this completes
    await reconcile(svc.broker, shorting_cfg=shorting_cfg)
    log.info("C4 up (reconciled)", extra=kv(consumer=CONSUMER))
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (_signal.SIGTERM, _signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)

    async def periodic_reconcile():
        interval = float(svc.cfg.get("reconcile_interval_min", 15)) * 60
        while not stop.is_set():
            try:
                await asyncio.wait_for(stop.wait(), timeout=interval)
            except asyncio.TimeoutError:
                try:
                    await reconcile(svc.broker, shorting_cfg=shorting_cfg)
                except Exception as e:
                    log.error("periodic reconcile failed",
                              extra=kv(error=repr(e)[:200]))
                    await set_health("broker_api", "DEGRADED", repr(e)[:200])

    recon_task = asyncio.create_task(periodic_reconcile())
    eng_task = asyncio.create_task(
        engine_loop(svc, engine, marketdata, stop, cfg, exit_cfg))
    await consume_loop(svc, stop)
    recon_task.cancel()
    eng_task.cancel()
    await set_health("exec", "DOWN", "clean shutdown")
    await close_pool()


if __name__ == "__main__":
    asyncio.run(main())

