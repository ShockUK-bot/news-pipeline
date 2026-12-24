"""A3 Risk/PM service (Phase 4).

Consumes signal.risk (GatePass). Discretion first (bounded LLM adjustment of
k / realization_fraction / time_window within config bands — invalid or
failed output falls back to profile defaults, journaled; the trade never
blocks on the model). Then the deterministic sizing chain. Then ONE
TRANSACTION: RISK decision + intents row + exec.intent enqueue.

intent_id = sha256(signal_id:revision:config_version)[:24] — crash-replay of
the same gated signal can never double-submit, even across config changes
(a new config version is deliberately a new intent).
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import signal as _signal
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from common.clock import utcnow
from common.config import config_path, load_yaml
from common.contracts import envelope
from common.direction import ENTRY_INTENT, entry_stop, side_for
from common.db import get_pool, close_pool
from common.journal import (active_config_version, register_config_version,
                            write_decision)
from common.log import get_logger, kv
from common.queue import ack, claim, enqueue, fail, wait_for_message
from c1_ingestion.heartbeat import Heartbeat, set_health
from a1_triage.backends import get_backend
from router.facts import _schedule_cache

from common import sectors, trendday
from .sizing import (SizingInputs, cluster_verdict, hard_gates,
                     open_risk_dollars, size_entry, scanner_capital_cfg,
                     news_capital_cfg)

log = get_logger("a3.service")

IN_QUEUE = "signal.risk"
OUT_QUEUE = "exec.intent"
CONSUMER = f"a3-{os.getpid()}"
CONTRACT_INTENT = "exec.intent/1"


# ---------------------------------------------------------------------------
# Bounded discretion
# ---------------------------------------------------------------------------

class RiskAdjustments(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    k: float
    realization_fraction: float
    time_window_sessions: int
    reason: str = Field(min_length=1, max_length=300)


def validate_adjustments(raw: str, bands: dict) -> RiskAdjustments:
    data = json.loads(raw)
    adj = RiskAdjustments(**data)
    lo, hi = bands["k"]
    if not lo <= adj.k <= hi:
        raise ValueError(f"k {adj.k} outside band [{lo},{hi}]")
    lo, hi = bands["realization_fraction"]
    if not lo <= adj.realization_fraction <= hi:
        raise ValueError(f"realization_fraction {adj.realization_fraction} outside band")
    lo, hi = bands["time_window_sessions"]
    if not lo <= adj.time_window_sessions <= hi:
        raise ValueError(f"time_window_sessions {adj.time_window_sessions} outside band")
    return adj


def adjustments_schema() -> dict:
    return RiskAdjustments.model_json_schema()


DISCRETION_PROMPT = """\
You are the risk sizing adjuster in a news-driven US equities pipeline that
trades long AND short (v0.13). The thesis direction is in the input; "down"
means a SHORT entry. Given the thesis and gate confirmation numbers, choose
within the allowed bands:
- k: stop width multiplier on ATR(14). Wider (higher k) for volatile/gappy
  setups or lower confidence; tighter for clean high-confidence confirmations.
  On SHORT entries bias k toward the LOWER half of the band unless conviction
  is high — shorts face squeeze risk and losses are uncapped, so stops earn
  their keep by being close.
- realization_fraction: fraction of the predicted move at which to scale out.
- time_window_sessions: sessions to allow before the time stop.
Bands: k {k_band}, realization_fraction {rf_band}, time_window_sessions {tw_band}.
Defaults if unsure: k={k_default}, realization_fraction={rf_default},
time_window={tw_default}. Respond ONLY with JSON: {{"k": .., 
"realization_fraction": .., "time_window_sessions": .., "reason": ".."}}"""


# ---------------------------------------------------------------------------
# Context gathering (all reads; A3 never calls the broker)
# ---------------------------------------------------------------------------

async def read_controls() -> dict:
    pool = await get_pool()
    async with pool.connection() as conn:
        cur = await conn.execute("SELECT key, value FROM journal.control")
        rows = await cur.fetchall()
    return {k: v for k, v in rows}


async def portfolio_state() -> tuple[dict, float, float, float]:
    """(open heat per HORIZON lane from CURRENT stops, gross deployed
    notional, short-book heat, gross short notional). v0.13: shorts count
    fully into deployed notional (gross exposure) and additionally
    accumulate their own two numbers for the short-book caps."""
    pool = await get_pool()
    async with pool.connection() as conn:
        cur = await conn.execute(
            """SELECT horizon, qty_open, avg_entry,
                      (exit_policy->'initial_stop'->>'price')::numeric,
                      side
               FROM journal.positions WHERE status='OPEN'""")
        rows = await cur.fetchall()
    heat = {"SHORT": 0.0, "LONG": 0.0}
    notional = short_heat = short_notional = 0.0
    for horizon, qty_open, avg_entry, stop, side in rows:
        risk = open_risk_dollars(qty_open, float(avg_entry),
                                 float(stop or 0), side or "LONG")
        heat[horizon] += risk
        notional += qty_open * float(avg_entry)
        if (side or "LONG") == "SHORT":
            short_heat += risk
            short_notional += qty_open * float(avg_entry)
    return heat, notional, short_heat, short_notional


async def open_scanner_positions() -> int:
    pool = await get_pool()
    async with pool.connection() as conn:
        cur = await conn.execute(
            """SELECT count(*) FROM journal.positions
               WHERE origin='scanner' AND status='OPEN'""")
        return (await cur.fetchone())[0]


async def trades_today() -> int:
    pool = await get_pool()
    async with pool.connection() as conn:
        cur = await conn.execute(
            """SELECT count(*) FROM journal.intents
               WHERE side IN ('BUY','SELL_SHORT')   -- v0.13: entries, both books
                 AND ts::date = (now() AT TIME ZONE 'UTC')::date
                 AND status NOT IN ('REJECTED')""")
        return (await cur.fetchone())[0]


async def ticker_halted(ticker: str) -> bool:
    pool = await get_pool()
    async with pool.connection() as conn:
        cur = await conn.execute(
            """SELECT count(*) FROM journal.position_events pe
               JOIN journal.positions p USING (position_id)
               WHERE p.ticker=%s AND pe.event_type='HALT_FROZEN'
                 AND NOT EXISTS (SELECT 1 FROM journal.position_events r
                                 WHERE r.position_id=pe.position_id
                                   AND r.event_type='HALT_RESUMED'
                                   AND r.ts > pe.ts)""", (ticker,))
        return (await cur.fetchone())[0] > 0


def minutes_to_close(now: datetime) -> Optional[int]:
    import pandas_market_calendars as mcal
    day_key = now.strftime("%Y-%m-%d")
    if day_key not in _schedule_cache:
        nyse = mcal.get_calendar("NYSE")
        sched = nyse.schedule(start_date=day_key, end_date=day_key)
        _schedule_cache[day_key] = None if sched.empty else (
            sched.iloc[0]["market_open"].to_pydatetime(),
            sched.iloc[0]["market_close"].to_pydatetime())
    win = _schedule_cache[day_key]
    if win is None or not (win[0] <= now < win[1]):
        return None
    return int((win[1] - now).total_seconds() // 60)


def session_close_at(now: datetime) -> Optional[datetime]:
    """NYSE close timestamp for now's calendar day (early closes included),
    or None when the NYSE is closed that day. Shares the schedule cache
    with minutes_to_close."""
    minutes_to_close(now)            # populates _schedule_cache for the day
    win = _schedule_cache.get(now.strftime("%Y-%m-%d"))
    return None if win is None else win[1]


async def earnings_next_sessions(ticker: str) -> Optional[int]:
    """v0.10.0: live lookup against news.earnings_calendar (D7 P1 source
    landed). Defensive by contract — any error degrades to None, which
    journals the EARNINGS_UNKNOWN flag exactly as before the source
    existed. The sizing gate is unchanged: <= blackout sessions -> VETO
    EARNINGS_BLACKOUT for profiles with earnings_blackout_exit."""
    from c1_ingestion.earnings import earnings_next_sessions as _lookup
    return await _lookup(ticker)


async def ex_dividend_next_sessions(ticker: str) -> Optional[int]:
    """v0.13: sessions until the next ex-dividend date. NO DATA SOURCE YET —
    always None, which journals the DIVIDEND_UNKNOWN flag on short entries
    (same D7 deferred-nullable pattern earnings followed before v0.10.0).
    The EX_DIVIDEND veto in sizing.hard_gates is live code waiting on this
    one function; wiring a calendar source later changes nothing else."""
    return None


async def thesis_decision_id(signal_id: str) -> Optional[int]:
    pool = await get_pool()
    async with pool.connection() as conn:
        cur = await conn.execute(
            """SELECT decision_id FROM journal.decisions
               WHERE signal_id=%s AND stage='ANALYST' AND action='THESIS'
               ORDER BY ts DESC LIMIT 1""", (signal_id,))
        row = await cur.fetchone()
        return row[0] if row else None


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------

class A3Service:
    def __init__(self, cfg: dict, profiles: dict, backend=None, now_fn=None):
        self.capital = cfg["capital"]
        self.limits = cfg["limits"]
        self.scanner_cfg = cfg.get("scanner") or {}
        self.news_cfg = cfg.get("news") or {}          # v0.27.0
        self.tcfg = trendday.load_cfg()                 # v0.31.0
        # v0.13: shorting block (config/shorting.yaml, merged in main()).
        # mode 'shadow' -> shorts journal SHADOW_SHORT and stop before the
        # intent; 'live' -> real SELL_SHORT intents; anything else -> a
        # down-thesis reaching A3 is a bug (C3 vetoes them) and is refused.
        self.shorting = cfg.get("shorting") or {}
        self.short_mode = str(self.shorting.get("mode") or "").lower()
        self.profiles = profiles["profiles"]
        self.bands = profiles["discretion_bands"]
        self.backend = backend or get_backend(cfg["model"])
        self.now_fn = now_fn or utcnow

    def profile_for(self, horizon: str, origin: str = "news"
                    ) -> tuple[str, dict]:
        if origin == "scanner":
            return "scalp_v1", self.profiles["scalp_v1"]
        name = "short_term_v1" if horizon == "SHORT" else "long_term_v1"
        return name, self.profiles[name]

    async def discretion(self, thesis: dict, gate: dict,
                         profile: dict) -> tuple[RiskAdjustments, bool]:
        """Returns (adjustments, model_used). Any failure -> profile defaults."""
        defaults = RiskAdjustments(
            k=float(profile["initial_stop"]["k"]),
            realization_fraction=float(profile["realization"]["target_fraction"]),
            time_window_sessions=int(thesis["expected_move_window"].split("_")[0])
            if thesis["expected_move_window"].endswith("sessions") else 2,
            reason="profile defaults")
        prompt = DISCRETION_PROMPT.format(
            k_band=self.bands["k"], rf_band=self.bands["realization_fraction"],
            tw_band=self.bands["time_window_sessions"],
            k_default=defaults.k, rf_default=defaults.realization_fraction,
            tw_default=defaults.time_window_sessions)
        messages = [{"role": "system", "content": prompt},
                    {"role": "user", "content": json.dumps(
                        {"thesis": thesis, "gate_numbers": {
                            k_: gate.get(k_) for k_ in
                            ("pct_move", "vol_mult", "minutes", "rule")}})}]
        try:
            reply = await self.backend.complete(messages, adjustments_schema())
            return validate_adjustments(reply.text, self.bands), True
        except Exception as e:
            log.warning("discretion fallback to defaults",
                        extra=kv(error=repr(e)[:150]))
            # v0.12.22: journal the first line only — the multiline pydantic
            # dump journaled on 2026-08-10 (SNDK) read as if it had caused
            # the 1-share size, and A13 narrated it that way to the operator.
            defaults.reason = ("fallback to profile defaults: "
                               + str(e).splitlines()[0][:120])
            return defaults, False

    def materialize_exit_policy(self, profile_name: str, profile: dict,
                                adj: RiskAdjustments, limit_price: float,
                                atr: float, thesis: dict,
                                atr_14: float | None = None,
                                atr_method: str = "atr",
                                origin: str = "news",
                                prenews_price: float | None = None,
                                side: str = "LONG") -> dict:
        """`atr` is the STOP-BASIS ATR: daily ATR(14) for news profiles,
        5-min ATR(14) (or its flagged early-session estimate) for scalp_v1.
        `atr_14` additionally carries the daily value for MIP ArmContext
        regardless of basis. v0.12.1: minutes-based time stops + force-flat
        fields flow through for scalp_v1."""
        # v0.13: stops below entry for longs, above for shorts (one sign,
        # one place: common.direction.entry_stop)
        stop_price = entry_stop(side, limit_price, adj.k * atr)
        cat_price = entry_stop(side, limit_price,
                               profile["catastrophe"]["k"] * atr)
        ts_cfg = profile.get("time_stop")
        if ts_cfg and "window_minutes" in ts_cfg:
            time_stop = {"window_minutes": int(ts_cfg["window_minutes"]),
                         "min_progress_R": ts_cfg["min_progress_R"]}
        elif ts_cfg:
            time_stop = {"window": f"{adj.time_window_sessions}_sessions",
                         "min_progress_R": ts_cfg["min_progress_R"]}
        else:
            time_stop = None
        policy = {
            "profile": profile_name,
            "origin": origin,
            "side": side,                        # v0.13: LONG | SHORT
            "initial_stop": {"method": atr_method, "k": adj.k,
                             "price": stop_price},
            "catastrophe_stop_broker": {"k": profile["catastrophe"]["k"],
                                        "price": cat_price},
            "breakeven_at_R": profile["breakeven_at_R"],
            "trail": dict(profile["trail"]),
            "time_stop": time_stop,
            "realization": {"target_fraction": adj.realization_fraction,
                            "action": profile["realization"]["action"]},
            "machine_invalidations": thesis["invalidation"]["machine_checkable"],
            "news_invalidations": thesis["invalidation"]["news_checkable"],
            "earnings_blackout_exit": profile["earnings_blackout_exit"],
            "overnight_hold": profile["overnight_hold"],
            "magnitude_est": thesis["magnitude_est"],
            "atr_14": atr_14 if atr_14 is not None else atr,
            "atr_value": atr,            # the value stops/trails multiply
            "atr_method": atr_method,
        }
        if profile.get("force_flat_time_et"):
            policy["force_flat_time_et"] = str(profile["force_flat_time_et"])
        # v0.12.20 — the position-5 ARM FAILED bug (2026-07-24): the stdlib
        # close_below_prenews predicate resolves ctx.prenews_price from
        # exit_policy, but the live entry flow never wrote it (integration
        # tests seeded it directly, masking the gap). Now the gate's PASS
        # snapshot carries it and it lands here. Absent -> key omitted and
        # only that one arm degrades, exactly as before.
        if prenews_price is not None:
            policy["prenews_price"] = float(prenews_price)
        return policy

    async def handle(self, msg) -> None:
        body = msg.payload.get("body") or {}
        thesis = body.get("thesis") or {}
        gate = body.get("gate") or {}
        snapshot = gate.get("snapshot") or {}
        trace = msg.payload.get("envelope", {}).get("trace", {})
        signal_id = trace.get("signal_id")
        item_id = trace.get("item_id")
        revision = int(trace.get("revision") or 1)
        if not signal_id or not thesis.get("ticker") or not snapshot:
            raise ValueError(f"malformed GatePass ({msg.dedup_key})")
        ticker = thesis["ticker"]
        horizon = thesis["horizon"]
        origin = body.get("origin") or trace.get("origin") or "news"
        profile_name, profile = self.profile_for(horizon, origin)
        # v0.13: direction -> side. Down-theses only reach A3 past C3's
        # direction gate, so shorting is on for this lane — but mode decides
        # below whether a short becomes an intent or a SHADOW_SHORT journal.
        side = side_for(thesis.get("direction") or "up")
        if side == "SHORT" and self.short_mode not in ("shadow", "live"):
            await write_decision(
                signal_id=signal_id, item_id=item_id, item_revision=revision,
                ticker=ticker, stage="RISK", agent="A3", action="VETO",
                veto_reason="LONG_ONLY",
                payload={"detail": "down-thesis reached A3 with shorting off",
                         "origin": origin},
                reason="shorting disabled (defense in depth)",
                regime_id=body.get("regime_id"))
            log.warning("risk VETO short with shorting off",
                        extra=kv(signal_id=signal_id))
            return

        # v0.31.0: trend day mode (set by C10 from the index ETFs at 10:00 ET)
        trend = await trendday.active()
        capital_eff, scanner_eff, shorting_eff = self.capital, self.scanner_cfg, self.shorting
        if trend == "down":
            capital_eff, scanner_eff, shorting_eff = trendday.risk_overrides(
                self.capital, self.scanner_cfg, self.shorting, self.tcfg)
            if side == "LONG" and self.tcfg.get("block_new_longs", True):
                await write_decision(
                    signal_id=signal_id, item_id=item_id, item_revision=revision,
                    ticker=ticker, stage="RISK", agent="A3", action="VETO",
                    veto_reason="TREND_DAY_LONG",
                    payload={"origin": origin, "trend_day": trend},
                    reason="down trend day: no new longs",
                    regime_id=body.get("regime_id"))
                log.info("risk VETO trend day long", extra=kv(signal_id=signal_id, ticker=ticker))
                return

        controls = await read_controls()
        # v0.13.3: the account's own shorting permission (published by C4
        # reconciliation). Vetoing HERE — before the model call, before the
        # intent — is what turns a mis-configured account into one honest
        # journal row per signal instead of a broker 403 retry loop.
        if side == "SHORT" and controls.get("shorting_enabled") == "0":
            await write_decision(
                signal_id=signal_id, item_id=item_id, item_revision=revision,
                ticker=ticker, stage="RISK", agent="A3", action="VETO",
                veto_reason="ACCOUNT_NO_SHORTING",
                payload={"origin": origin,
                         "detail": "broker account reports shorting disabled "
                                   "(margin/cash config) — fix at Alpaca, "
                                   "then C4 reconcile clears this flag"},
                reason="account cannot short (broker-side setting)",
                regime_id=body.get("regime_id"))
            log.warning("risk VETO account cannot short",
                        extra=kv(signal_id=signal_id, ticker=ticker))
            return

        heat, deployed, short_heat, short_notional = await portfolio_state()

        # v0.19.0/v0.20.0: sector first (journal.sectors, EDGAR SIC), so the
        # cluster rule and the sector heat can use it.
        sector = await sectors.lookup_or_fetch(ticker)
        extra_flags: list[str] = []

        # v0.12.1: scanner-lane concurrency cap — checked before anything
        # burns tokens; the scanner borrows SHORT-lane heat, it does not
        # get its own bucket.
        if origin == "scanner":
            # v0.20.0: sector cluster rule (shadow by default)
            same = await sectors.open_scanner_in_sector(sector)
            blocked, cmode = cluster_verdict(same, self.scanner_cfg.get("sector_cluster"))
            if blocked and cmode == "veto":
                await write_decision(
                    signal_id=signal_id, item_id=item_id,
                    item_revision=revision, ticker=ticker, stage="RISK",
                    agent="A3", action="VETO",
                    veto_reason="SCANNER_SECTOR_CLUSTER",
                    payload={"origin": origin, "sector": sector, "open_same_sector": same},
                    reason=f"scanner sector cluster: {same} open in {sector}",
                    regime_id=body.get("regime_id"))
                log.info("risk VETO scanner sector cluster",
                         extra=kv(signal_id=signal_id, ticker=ticker, sector=sector))
                return
            if blocked:
                extra_flags.append("SCANNER_SECTOR_CLUSTER")
                log.info("scanner sector cluster (shadow)",
                         extra=kv(ticker=ticker, sector=sector, open_same_sector=same))
            max_conc = int(scanner_eff.get("max_concurrent_positions", 2))
            if await open_scanner_positions() >= max_conc:
                await write_decision(
                    signal_id=signal_id, item_id=item_id,
                    item_revision=revision, ticker=ticker, stage="RISK",
                    agent="A3", action="VETO",
                    veto_reason="SCANNER_CONCURRENT",
                    payload={"origin": origin, "max_concurrent": max_conc},
                    reason=f"scanner concurrency cap ({max_conc}) reached",
                    regime_id=body.get("regime_id"))
                log.info("risk VETO", extra=kv(signal_id=signal_id,
                                               reason="SCANNER_CONCURRENT"))
                return

        effective_capital = min(
            float(controls.get("broker_equity", "0") or 0),
            float(controls.get("trading_capital", "0") or 0))
        # v0.12.1: scalp lane sizes and stops off the 5-min ATR from the
        # scanner gate's snapshot (atr_method says whether it was measured
        # or early-session-estimated); news lanes keep daily ATR(14).
        if origin == "scanner":
            sizing_atr = snapshot.get("atr_5m") and float(snapshot["atr_5m"])
            atr_method = str(snapshot.get("atr_method") or "atr_5m")
        else:
            sizing_atr = snapshot.get("atr_14") and float(snapshot["atr_14"])
            atr_method = "atr"

        inp = SizingInputs(
            effective_capital=effective_capital,
            settled_cash=float(controls.get("settled_cash", "0") or 0),
            ref_price=float(snapshot["ref_price"]), bid=float(snapshot["bid"]),
            ask=float(snapshot["ask"]),
            spread_bps=float(snapshot["spread_bps"]),
            atr_14=sizing_atr,
            adv_20d=snapshot.get("adv_20d") and float(snapshot["adv_20d"]),
            open_heat=heat, deployed_notional=deployed,
            trades_today=await trades_today(),
            ticker_halted=await ticker_halted(ticker),
            kill_switch=controls.get("kill_switch") == "1",
            breaker=controls.get("drawdown_breaker") == "1",
            block_entries=controls.get("block_entries") == "1",
            max_trades_per_day=int(controls.get(
                "max_trades_per_day",
                str(self.limits["max_trades_per_day_default"]))),
            minutes_to_close=minutes_to_close(self.now_fn()),
            market_closed=minutes_to_close(self.now_fn()) is None,
            earnings_next_sessions=await earnings_next_sessions(ticker),
            side=side,
            # v0.19.0: sector from journal.sectors (EDGAR SIC), fetched on a
            # miss with a short timeout; sector heat from open positions in
            # the same sector. Unknown stays the D7 flag path.
            sector=sector,
            regt_buying_power=float(
                controls.get("regt_buying_power", "0") or 0),
            open_short_heat=short_heat,
            gross_short_notional=short_notional,
            ex_dividend_next_sessions=(
                await ex_dividend_next_sessions(ticker)
                if side == "SHORT" else None),
        )

        # hard gates BEFORE the model call: no tokens burned under a kill
        # switch, and operational vetoes dominate in the journal
        gate_veto, _, _ = hard_gates(
            inp, self.limits, profile,
            dividend_blackout_sessions=int(
                self.shorting.get("dividend_blackout_sessions", 2)))
        if gate_veto is not None:
            await write_decision(
                signal_id=signal_id, item_id=item_id, item_revision=revision,
                ticker=ticker, stage="RISK", agent="A3", action="VETO",
                veto_reason=gate_veto.veto_reason,
                payload={"sizing": gate_veto.numbers, "flags": gate_veto.flags,
                         "effective_capital": effective_capital},
                reason=gate_veto.veto_reason,
                regime_id=body.get("regime_id"))
            log.info("risk VETO", extra=kv(signal_id=signal_id,
                                           reason=gate_veto.veto_reason))
            return

        # thesis lineage is load-bearing (positions.thesis_decision_id NOT
        # NULL): a GatePass whose ANALYST decision can't be found must not size
        tdid = await thesis_decision_id(signal_id)
        if tdid is None:
            await write_decision(
                signal_id=signal_id, item_id=item_id, item_revision=revision,
                ticker=ticker, stage="RISK", agent="A3", action="VETO",
                veto_reason="NO_THESIS_LINEAGE",
                payload={"detail": "no ANALYST THESIS decision for signal"},
                reason="missing thesis lineage",
                regime_id=body.get("regime_id"))
            log.warning("risk VETO no thesis lineage",
                        extra=kv(signal_id=signal_id))
            return

        if origin == "scanner":
            # Scalp trades take profile defaults deterministically — the
            # discretion bands are session-scale and the whole point of this
            # lane is speed + small size; fewer moving parts, journaled as such.
            adj = RiskAdjustments(
                k=float(profile["initial_stop"]["k"]),
                realization_fraction=float(
                    profile["realization"]["target_fraction"]),
                time_window_sessions=1,
                reason="scalp_v1 profile defaults (no discretion on scanner lane)")
            model_used = False
            # v0.16.0: lane policy (risk multiplier + scanner notional cap)
            capital_cfg = scanner_capital_cfg(capital_eff, scanner_eff)
        else:
            adj, model_used = await self.discretion(thesis, gate, profile)
            # v0.27.0: news longs at long_risk_multiplier of the budget
            capital_cfg = (news_capital_cfg(capital_eff, self.news_cfg, side,
                                            lane=gate.get("lane"))
                           if origin == "news" else capital_eff)
        heat_bd = await sectors.open_sector_heat(inp.sector)
        mode = str(self.capital.get("sector_heat_mode", "net")).lower()
        inp.sector_heat = (heat_bd[mode] if heat_bd and mode in heat_bd else
                           (heat_bd["gross"] if heat_bd else None))
        result = size_entry(inp, capital_cfg, self.limits, profile,
                            horizon, adj.k, shorting_cfg=shorting_eff)
        if trend == "down":
            result.flags.append("TREND_DAY")
        result.numbers["sector_heat_breakdown"] = heat_bd
        result.flags.extend(extra_flags)

        payload = {"sizing": result.numbers, "flags": result.flags,
                   "adjustments": adj.model_dump(),
                   "model_used": model_used,
                   "origin": origin, "atr_method": atr_method,
                   "side": side,
                   "effective_capital": effective_capital}

        if result.verdict == "VETO":
            await write_decision(
                signal_id=signal_id, item_id=item_id, item_revision=revision,
                ticker=ticker, stage="RISK", agent="A3", action="VETO",
                veto_reason=result.veto_reason, payload=payload,
                reason=f"{result.veto_reason}",
                model_id=self.backend.model_id if model_used else None,
                regime_id=body.get("regime_id"))
            log.info("risk VETO", extra=kv(signal_id=signal_id,
                                           reason=result.veto_reason))
            return

        config_version = active_config_version()
        intent_id = hashlib.sha256(
            f"{signal_id}:{revision}:{config_version}".encode()).hexdigest()[:24]
        exit_policy = self.materialize_exit_policy(
            profile_name, profile, adj, result.limit_price,
            float(sizing_atr), thesis,
            atr_14=snapshot.get("atr_14") and float(snapshot["atr_14"]),
            atr_method=atr_method, origin=origin,
            prenews_price=(snapshot.get("prenews_price")
                           and float(snapshot["prenews_price"])),
            side=side)

        # -------------------------------------------------------------------
        # v0.13 SHADOW fork: a fully-sized short in shadow mode journals
        # everything a live one would — sizing payload, stops, exit policy —
        # then STOPS. No intents row, no exec.intent enqueue: C4 cannot see
        # it by construction (the v0.12.11 EH-shadow guarantee, applied to
        # the whole short book). The counterfactual row reuses the existing
        # sweep: rule='shadow_short', veto_reason='WOULD_TRADE' is the same
        # sentinel the EH shadow uses, priced from the REAL computed limit.
        # -------------------------------------------------------------------
        if side == "SHORT" and self.short_mode != "live":
            decision_id = await write_decision(
                signal_id=signal_id, item_id=item_id, item_revision=revision,
                ticker=ticker, stage="RISK", agent="A3",
                action="SHADOW_SHORT",
                payload={**payload, "exit_policy": exit_policy,
                         "thesis_decision_id": tdid,
                         "shadow": True, "mode": self.short_mode},
                reason=f"shadow short (mode={self.short_mode}): {adj.reason}",
                model_id=self.backend.model_id if model_used else None,
                regime_id=body.get("regime_id"))
            from c3_gate.counterfactual import record_veto
            await record_veto(
                decision_id=decision_id, signal_id=signal_id, item_id=item_id,
                ticker=ticker, direction="down", rule="shadow_short",
                veto_reason="WOULD_TRADE", veto_ts=self.now_fn(),
                price_at_veto=result.limit_price,
                prenews_price=(snapshot.get("prenews_price")
                               and float(snapshot["prenews_price"])),
                pct_move=gate.get("pct_move"),
                vol_mult=gate.get("vol_mult"))
            log.info("SHADOW short", extra=kv(
                signal_id=signal_id, ticker=ticker, qty=result.qty,
                limit=result.limit_price, stop=result.initial_stop,
                risk=result.actual_risk))
            return

        pool = await get_pool()
        async with pool.connection() as conn:
            async with conn.transaction():
                decision_id = await write_decision(
                    signal_id=signal_id, item_id=item_id, item_revision=revision,
                    ticker=ticker, stage="RISK", agent="A3", action="SIZE",
                    payload={**payload, "intent_id": intent_id,
                             "exit_policy": exit_policy,
                             "thesis_decision_id": tdid},
                    reason=adj.reason,
                    model_id=self.backend.model_id if model_used else None,
                    regime_id=body.get("regime_id"), conn=conn)
                # v0.13: BUY for longs, SELL_SHORT for shorts
                intent_side = ENTRY_INTENT[side]
                await conn.execute(
                    """INSERT INTO journal.intents
                       (intent_id, decision_id, ticker, side, qty, limit_price,
                        gate_snapshot, exit_policy, horizon, effective_capital,
                        risk_budget, status, config_version)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'PENDING',%s)
                       ON CONFLICT (intent_id) DO NOTHING""",
                    (intent_id, decision_id, ticker, intent_side, result.qty,
                     result.limit_price, json.dumps(snapshot),
                     json.dumps(exit_policy), horizon, effective_capital,
                     result.risk_budget, config_version))
                out = envelope(CONTRACT_INTENT, "A3", signal_id, item_id,
                               revision, {
                                   "intent_id": intent_id,
                                   "ticker": ticker, "side": intent_side,
                                   "qty": result.qty,
                                   "limit_price": result.limit_price,
                                   "exit_policy": exit_policy,
                                   "gate_snapshot": snapshot,
                                   "horizon": horizon,
                                   "origin": origin,
                                   "thesis_decision_id": tdid,
                                   "effective_capital": effective_capital,
                                   "risk_budget": result.risk_budget})
                out["envelope"]["trace"]["decision_id"] = decision_id
                out["envelope"]["trace"]["origin"] = origin
                await enqueue(OUT_QUEUE, intent_id, out, conn=conn)

        log.info("intent", extra=kv(signal_id=signal_id, ticker=ticker,
                                    qty=result.qty, limit=result.limit_price,
                                    risk=result.actual_risk,
                                    intent_id=intent_id))


async def consume_loop(svc: A3Service, stop: asyncio.Event) -> None:
    # v0.14.4: periodic heartbeat. A3 is the least observable service in the
    # pipeline — it logs nothing while idle and wrote 'risk' only at startup,
    # so a dead sizer looked exactly like a quiet news day.
    hb = Heartbeat("risk", f"consuming {IN_QUEUE}")
    await hb.start()
    while not stop.is_set():
        await hb.tick()
        msg = await claim(IN_QUEUE, CONSUMER)
        if msg is None:
            try:
                await asyncio.wait_for(wait_for_message(IN_QUEUE, timeout_secs=5.0), 6.0)
            except asyncio.TimeoutError:
                pass
            continue
        try:
            await svc.handle(msg)
            await ack(msg.msg_id)
        except Exception as e:
            log.error("message failed", extra=kv(msg_id=msg.msg_id, error=repr(e)[:300]))
            await fail(msg.msg_id, repr(e))


async def main() -> None:
    cfg = load_yaml(config_path("risk.yaml"))
    profiles = load_yaml(config_path("exit_profiles.yaml"))
    # v0.13: the shorting block (absent file / empty block = shorting off)
    try:
        cfg["shorting"] = (load_yaml(config_path("shorting.yaml"))
                           or {}).get("shorting") or {}
    except FileNotFoundError:
        cfg["shorting"] = {}
    await register_config_version("a3 risk service startup")
    svc = A3Service(cfg, profiles)
    log.info("A3 up", extra=kv(consumer=CONSUMER))
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (_signal.SIGTERM, _signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    await consume_loop(svc, stop)
    await set_health("risk", "DOWN", "clean shutdown")
    await close_pool()


if __name__ == "__main__":
    asyncio.run(main())

