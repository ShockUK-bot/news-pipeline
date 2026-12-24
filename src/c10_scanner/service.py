"""C10 Momentum Scanner service (v0.12.1).

Every scan_interval_secs during the scan window (09:50–15:15 ET):
  1. read controls — scanner_enabled off or kill_switch on -> idle
  2. circuit breaker — >= N losing scanner trades today -> idle until tomorrow
  3. fetch top gainers UNION top most-actives-by-volume from the Alpaca
     Screener API (v0.12.17 — the gainers list alone fills with >25%
     microcap spikes, blinding the scanner to liquid single-digit movers)
  4. per ticker: deterministic metrics (quote/daily/minute via MarketData +
     common.ta), filters (rules.filter_candidate), news cross-check
  5. rank survivors, apply emission caps (top-N/scan, M/day, 1/ticker/day,
     concurrent-position cap)
  6. EMIT: one transaction — synthetic news item (source='scanner', Tier 1:
     the tape does not lie about prices) + signal.scanner enqueue +
     scanner_candidates EMITTED row

Everything C10 *sees* is journaled to journal.scanner_candidates (first
occurrence per ticker/day/status — a 60s rescan of the same reject is not
new evidence). The scanner proposes; A1/A2/C3/A3/C4 dispose, exactly like
every other input. Zero emissions is a correct day.
"""
from __future__ import annotations

import asyncio
import os
import signal as _signal
from datetime import timedelta
from zoneinfo import ZoneInfo

from common.clock import session_open, utcnow
from common.config import config_path, load_yaml
from common.contracts import content_hash, envelope
from common.db import get_pool, jb, close_pool
from common.journal import register_config_version
from common.log import get_logger, kv
from common.marketdata import adv20, get_marketdata
from common import trendday
from common.queue import enqueue
from common.ta import day_vwap, rel_volume_day, resample_5m
from c1_ingestion.heartbeat import set_health

from .rules import (cooloff_calendar_days, CandidateMetrics, catalyst_shadow_lane,
                    emission_disposition, filter_candidate, in_catalyst_window,
                    in_early_window, in_scan_window, looks_like_derivative, luld_headroom,
                    scan_mode, scanner_headline, score_candidate)
from .screener import get_screener

log = get_logger("c10.service")

OUT_QUEUE = "signal.scanner"
CONTRACT_SCANNER = "signal.scanner/1"
ET = ZoneInfo("America/New_York")


def merge_universe(movers: list[dict], *active_legs: list[dict]) -> list[dict]:
    """v0.12.17: the scan universe is top-gainers UNION most-actives.
    Movers come first (they carry the screener's own change_pct); anything
    that duplicates an earlier entry is dropped. Pure — unit-tested without
    a DB.

    v0.12.28: variadic, so additional most-actives rankings (by=trades) join
    the same union. Called with one actives list it behaves exactly as
    before."""
    out = list(movers)
    seen = {m["symbol"] for m in out}
    for leg in active_legs:
        for a in leg or []:
            if a["symbol"] in seen:
                continue
            seen.add(a["symbol"])
            out.append(a)
    return out


class C10Service:
    def __init__(self, cfg: dict, md=None, screener=None, now_fn=None):
        self.cfg = cfg["scanner"]
        self.md = md or get_marketdata()
        self.screener = screener or get_screener()
        self.now_fn = now_fn or utcnow
        # per-day memory (rebuilt from the journal on restart where it matters)
        self._journaled: set[tuple] = set()      # (date, ticker, status, reason)
        self._static_reject: dict[str, str] = {} # ticker -> static reject code (today)
        self._asset_names: dict[str, str | None] = {}  # v0.12.14: name cache
        self._day = None
        # v0.13.8: borrow/SSR pre-check (emission-stage). Lazy so the service
        # still runs where broker creds are absent (tests, dev boxes).
        self._assets = None
        self._assets_unavailable = False
        self._shadow_seen: set[tuple] = set()      # v0.28.0 (day, ticker)
        self.tcfg = trendday.load_cfg()              # v0.31.0 trend day mode
        self._live_warned = False

    # ------------------------------------------------------------------ state
    def _roll_day(self, today: str) -> None:
        if self._day != today:
            self._day = today
            self._journaled.clear()
            self._static_reject.clear()
            self._asset_names.clear()   # re-resolve daily (listings change)

    async def _controls(self) -> dict:
        pool = await get_pool()
        async with pool.connection() as conn:
            cur = await conn.execute(
                "SELECT key, value FROM journal.control WHERE key IN "
                "('scanner_enabled','kill_switch')")
            return {k: v for k, v in await cur.fetchall()}

    async def _emitted_today(self) -> tuple[int, set[str]]:
        pool = await get_pool()
        async with pool.connection() as conn:
            cur = await conn.execute(
                """SELECT ticker FROM journal.scanner_candidates
                   WHERE status='EMITTED'
                     AND scan_date=(now() AT TIME ZONE 'America/New_York')::date""")
            tickers = [r[0] for r in await cur.fetchall()]
        return len(tickers), set(tickers)

    async def _emitted_last_hour(self) -> int:
        """v0.13.8 pacing: EMITTED rows in the trailing rolling hour."""
        pool = await get_pool()
        async with pool.connection() as conn:
            cur = await conn.execute(
                """SELECT count(*) FROM journal.scanner_candidates
                   WHERE status='EMITTED'
                     AND ts > now() - interval '1 hour'""")
            return (await cur.fetchone())[0]

    async def _etb_ok(self, ticker: str) -> bool | None:
        """v0.13.8: is this name shortable easy-to-borrow RIGHT NOW? Same
        client + policy bar as C3's gate check (common/assets.py, 30-min TTL,
        conservative not-shortable on fetch failure). Returns None — 'could
        not look it up at all' (no creds) — so the pure disposition skips the
        borrow verdict rather than fabricating one; C3 still fails closed
        downstream."""
        if self._assets_unavailable:
            return None
        if self._assets is None:
            try:
                from common.assets import AssetsClient
                self._assets = AssetsClient(
                    ttl_secs=int(self.cfg.get("assets_ttl_secs", 1800)))
            except RuntimeError as e:
                self._assets_unavailable = True
                log.warning("assets client unavailable — short-side "
                            "pre-check disabled", extra=kv(error=repr(e)[:120]))
                return None
        info = await self._assets.get(ticker)
        return bool(info.etb_shortable)

    async def _scanner_losses_today(self) -> int:
        pool = await get_pool()
        async with pool.connection() as conn:
            cur = await conn.execute(
                """SELECT count(*) FROM journal.positions
                   WHERE origin='scanner' AND status='CLOSED'
                     AND realized_pnl < 0
                     AND (closed_ts AT TIME ZONE 'America/New_York')::date =
                         (now() AT TIME ZONE 'America/New_York')::date""")
            return (await cur.fetchone())[0]

    async def _open_scanner_positions(self) -> int:
        pool = await get_pool()
        async with pool.connection() as conn:
            cur = await conn.execute(
                """SELECT count(*) FROM journal.positions
                   WHERE origin='scanner' AND status='OPEN'""")
            return (await cur.fetchone())[0]

    async def _cooloff_tickers(self) -> set[str]:
        """v0.27.0: names with a LOSING scanner trade closed within the last
        `stop_out_cooloff_sessions` sessions are not re-entered (CRWV: three
        stop-outs on 10-15, 10-16 and 10-20 for -1,327). The window is
        counted in calendar days with weekends added, so a holiday makes it
        a day longer, never shorter. 0 or absent = off."""
        n = int(self.cfg.get("stop_out_cooloff_sessions", 0) or 0)
        if n <= 0:
            return set()
        pool = await get_pool()
        async with pool.connection() as conn:
            cur = await conn.execute(
                """SELECT DISTINCT ticker FROM journal.positions
                   WHERE origin='scanner' AND status='CLOSED'
                     AND realized_pnl < 0
                     AND (closed_ts AT TIME ZONE 'America/New_York')::date
                         > ((now() AT TIME ZONE 'America/New_York')::date
                            - make_interval(days => %s))""",
                (cooloff_calendar_days(n),))
            return {r[0] for r in await cur.fetchall()}

    async def _open_tickers(self) -> set[str]:
        pool = await get_pool()
        async with pool.connection() as conn:
            cur = await conn.execute(
                "SELECT ticker FROM journal.positions WHERE status='OPEN'")
            return {r[0] for r in await cur.fetchall()}

    # -------------------------------------------------------------- journaling
    async def _journal_candidate(self, ticker: str, status: str,
                                 reason: str | None, metrics: dict,
                                 item_id: str | None = None,
                                 conn=None) -> None:
        """First occurrence per (day, ticker, status, reason) only — a 60s
        rescan repeating the same reject is not new evidence."""
        key = (self._day, ticker, status, reason)
        if key in self._journaled:
            return
        self._journaled.add(key)
        sql = """INSERT INTO journal.scanner_candidates
                 (ticker, status, reject_reason, metrics, item_id)
                 VALUES (%s,%s,%s,%s,%s)"""
        args = (ticker, status, reason, jb(metrics), item_id)
        if conn is not None:
            await conn.execute(sql, args)
            return
        pool = await get_pool()
        async with pool.connection() as c:
            await c.execute(sql, args)

    # ------------------------------------------------------------ measurement
    async def _measure(self, ticker: str, price_hint: float | None
                       ) -> CandidateMetrics | None:
        now = self.now_fn()
        open_utc = session_open(now)
        if open_utc is None:
            return None
        try:
            quote = await self.md.snapshot(ticker)
            prev = await self.md.prev_close(ticker)
            daily = await self.md.daily_bars(ticker, 25)
            minute = await self.md.minute_bars(ticker, open_utc, now)
        except Exception as e:
            log.warning("measure failed", extra=kv(ticker=ticker,
                                                   error=repr(e)[:150]))
            return None
        last = quote.price or price_hint or 0.0
        elapsed = (now - open_utc).total_seconds() / 60
        adv_sh = adv20(daily)
        hod_min = lod_min = None
        day_high = day_low = None
        if minute:
            day_high = max(b["high"] for b in minute)
            hod_bar = max(minute, key=lambda b: b["high"])
            hod_min = int((now - hod_bar["ts"]).total_seconds() // 60)
            # v0.13: the loser leg's freshness reference is the day's LOW
            day_low = min(b["low"] for b in minute)
            lod_bar = min(minute, key=lambda b: b["low"])
            lod_min = int((now - lod_bar["ts"]).total_seconds() // 60)
        bars5 = resample_5m(minute, now)
        ref5 = bars5[-1]["close"] if bars5 else None
        move = round(last / prev - 1, 5) if (prev and last) else None
        return CandidateMetrics(
            ticker=ticker, price=last, prev_close=prev,
            move_pct=move,
            adv20_dollars=round(adv_sh * prev, 0) if (adv_sh and prev) else None,
            rel_volume=rel_volume_day(minute, daily, elapsed),
            minutes_since_hod=hod_min,
            spread_bps=quote.spread_bps,
            luld_headroom_pct=luld_headroom(
                last, ref5, "down" if (move or 0) < 0 else "up"),
            vwap=day_vwap(minute),
            day_high=day_high,
            detected_ts=now.isoformat(),
            minutes_since_lod=lod_min,
            day_low=day_low)

    async def _news_match(self, ticker: str) -> tuple[str, list[dict]]:
        """strong: the news pipeline ESCALATED something for this ticker
        recently (it genuinely owns the move — an analyst saw or will see
        it). weak: news naming the ticker exists but was not escalated —
        attach headlines as A2 context. none: a true dark mover.

        v0.12.17: only action='ESCALATE' counts as ownership. The old test
        (action <> 'DISCARD') also matched SUPPRESS rows, so a suppressed
        duplicate of a DISCARDED story told the scanner the news lane was
        handling the ticker when it had actually thrown it away (SPCX and
        AEVA, 2026-08-06: scanner stood down NEWS_OWNS_IT behind discarded
        clusters). A discard/suppress history is exactly when the scanner
        backstop must stay live.

        v0.12.28 — ownership EXPIRES on a veto. WDAY 2026-08-13: the news
        lane escalated at 14:36 and the gate vetoed at 15:05. For that whole
        half hour the scanner would have stood down NEWS_OWNS_IT for a lane
        that was in the process of declining the trade, and after the veto
        nobody owned it at all. Both lanes behaved correctly on their own
        terms and the combination traded nothing. An escalation only counts
        as ownership while it is still ALIVE: a later terminal GATE VETO on
        the same ticker hands the name back to the scanner, which then judges
        it on its own tape-based merits (and may well still reject it)."""
        pool = await get_pool()
        async with pool.connection() as conn:
            cur = await conn.execute(
                """SELECT max(ts) FROM journal.decisions
                   WHERE ticker=%s AND stage='TRIAGE' AND action = 'ESCALATE'
                     AND (item_id IS NULL OR item_id NOT LIKE 'scanner:%%')
                     AND ts > now() - make_interval(hours => %s)""",
                (ticker, int(self.cfg["news_strong_window_hours"])))
            escalated_ts = (await cur.fetchone())[0]
            if escalated_ts is not None:
                if not self.cfg.get("news_owns_it_until_veto", True):
                    return "strong", []
                cur = await conn.execute(
                    """SELECT count(*) FROM journal.decisions
                       WHERE ticker=%s AND stage='GATE' AND action='VETO'
                         AND ts >= %s""", (ticker, escalated_ts))
                if (await cur.fetchone())[0] == 0:
                    return "strong", []      # still live in the news lane
                log.info("news ownership released by gate veto",
                         extra=kv(ticker=ticker,
                                  escalated_ts=escalated_ts.isoformat()))
            cur = await conn.execute(
                """SELECT headline, source, published_ts FROM news.news_items
                   WHERE %s = ANY(symbols) AND source <> 'scanner'
                     AND received_ts > now() - make_interval(hours => %s)
                   ORDER BY received_ts DESC LIMIT 3""",
                (ticker, int(self.cfg["news_weak_window_hours"])))
            rows = await cur.fetchall()
        if rows:
            return "weak", [{"headline": r[0], "source": r[1],
                             "published_ts": r[2].isoformat()} for r in rows]
        return "none", []

    # ---------------------------------------------------------------- emission
    async def _emit(self, m: CandidateMetrics, score: float,
                    news_match: str, related: list[dict]) -> None:
        now = self.now_fn()
        item_id = f"scanner:{m.ticker}:{self._day}"
        headline = scanner_headline(m, news_match)
        summary = (f"Deterministic momentum detection. price={m.price} "
                   f"prev_close={m.prev_close} move={m.move_pct:+.2%} "
                   f"rel_volume={m.rel_volume}x vwap={m.vwap} "
                   f"spread_bps={m.spread_bps} news_match={news_match}. "
                   f"NOT a news event: the driver is unknown by construction.")
        body = {"scanner": {**m.payload(), "score": score,
                            "news_match": news_match,
                            "related_headlines": related},
                "item_ref": {"item_id": item_id, "revision": 1},
                "ticker": m.ticker}
        out = envelope(CONTRACT_SCANNER, "C10", item_id, item_id, 1, body)

        pool = await get_pool()
        async with pool.connection() as conn:
            async with conn.transaction():
                await conn.execute(
                    """INSERT INTO news.news_items
                       (item_id, revision, source, source_tier, headline,
                        summary, content_hash, symbols, channels,
                        published_ts, received_ts)
                       VALUES (%s,1,'scanner',1,%s,%s,%s,%s,%s,%s,%s)
                       ON CONFLICT DO NOTHING""",
                    (item_id, headline, summary,
                     content_hash(headline, summary), [m.ticker], ["scanner"],
                     now, now))
                await enqueue(OUT_QUEUE, item_id, out, conn=conn)
                await self._journal_candidate(m.ticker, "EMITTED", None,
                                              {**m.payload(), "score": score,
                                               "news_match": news_match},
                                              item_id=item_id, conn=conn)
        log.info("scanner EMIT", extra=kv(
            ticker=m.ticker, move=f"{(m.move_pct or 0):+.2%}",
            rel_vol=m.rel_volume, score=score, news=news_match))

    # -------------------------------------------------------------------- scan
    async def scan_once(self) -> int:
        """One scan cycle. Returns number of emissions (for tests)."""
        now_et = self.now_fn().astimezone(ET)
        self._roll_day(now_et.date().isoformat())
        if not in_scan_window(now_et.strftime("%H:%M"), self.cfg, now_et):
            return 0

        controls = await self._controls()
        if controls.get("scanner_enabled", "1") != "1":
            await set_health("scanner", "OK", "disabled by operator")
            return 0
        if controls.get("kill_switch") == "1":
            await set_health("scanner", "OK", "idle (kill switch armed)")
            return 0

        losses = await self._scanner_losses_today()
        if losses >= int(self.cfg["breaker_max_losses_per_day"]):
            await self._journal_candidate("*", "BREAKER", "MAX_LOSSES",
                                          {"losses_today": losses})
            await set_health("scanner", "DEGRADED",
                             f"circuit breaker: {losses} scanner losses today")
            return 0

        # v0.31.0: trend day detection (sets journal.control trend_day once a day)
        try:
            trend = await trendday.evaluate_and_set(self.md, self.now_fn(), self.tcfg, "C10")
        except Exception as e:                                    # noqa: BLE001
            log.warning("trend day evaluation failed", extra=kv(error=repr(e)[:150]))
            trend = None
        caps_cfg = trendday.scanner_caps(self.cfg, self.tcfg) if trend == "down" else self.cfg

        emitted_count, emitted_tickers = await self._emitted_today()
        # v0.13.8 — the daily cap no longer blinds the scanner. Before this,
        # cap-reached meant an early return: on 2026-08-19 all 6 emissions
        # were spent by 09:54:23 ET and the scanner journaled NOTHING for the
        # remaining 5h20m of the session (MSTR +12.4% that afternoon: no row,
        # no measurement, invisible). The cap limits TRADING; observation is
        # the doctrine ('everything C10 sees is journaled') and A9's food.
        mode = scan_mode(emitted_count, self.cfg)
        if mode == "IDLE":
            await set_health("scanner", "OK",
                             f"daily cap reached ({emitted_count}), "
                             "observe_after_cap off")
            return 0

        try:
            movers = await self.screener.movers(
                top=int(self.cfg.get("movers_top", 50)),
                include_losers=bool(self.cfg.get("include_losers", False)))
        except Exception as e:
            log.warning("screener fetch failed", extra=kv(error=repr(e)[:200]))
            await set_health("scanner", "DEGRADED",
                             f"screener error: {repr(e)[:120]}")
            return 0
        # v0.12.17: the movers list is ranked by percent change, so on any
        # normal day its 20 slots are all >25% microcap spikes — a liquid
        # mega-cap at +7% (SPCX, 2026-08-06 unlock day) can NEVER enter it,
        # making min_move_pct decorative. Most-actives by volume is where
        # those names always appear; the same filter pipeline judges both.
        # v0.12.28: one leg per ranking. 'volume' ranks by share count and is
        # structurally blind to high-priced large caps (WDAY 2026-08-13: +25%
        # on ~$1.8bn, absent from every leg, never even journaled); 'trades'
        # is price-neutral and is where those names appear. A failing leg
        # degrades the scan, it never aborts it.
        active_legs: list[list[dict]] = []
        actives_top = int(self.cfg.get("most_actives_top", 50))
        legs = [str(b) for b in (self.cfg.get("most_actives_by")
                                 or ["volume"])]
        if actives_top > 0:
            for by in legs:
                try:
                    active_legs.append(
                        await self.screener.most_actives(top=actives_top,
                                                         by=by))
                except Exception as e:
                    log.warning("most-actives fetch failed (leg skipped)",
                                extra=kv(by=by, error=repr(e)[:200]))
        universe = merge_universe(movers, *active_legs)
        await set_health(
            "scanner", "OK",
            (f"observing — daily cap reached "
             f"({emitted_count}/{self.cfg['max_per_day']})"
             if mode == "OBSERVE" else
             f"scanning ({emitted_count}/{self.cfg['max_per_day']} today)"))

        open_tickers = await self._open_tickers()
        cooloff_tickers = await self._cooloff_tickers()
        survivors: list[tuple[float, CandidateMetrics, str, list]] = []
        for mv in universe:
            t = mv["symbol"]
            if t in emitted_tickers or t in self._static_reject:
                continue
            if t in open_tickers:
                continue                    # never add to a held name
            if t in cooloff_tickers:
                # v0.27.0: journaled once per day per name (self._journaled dedups)
                await self._journal_candidate(t, "FILTERED", "TICKER_COOLOFF",
                                              dict(mv))
                continue
            # v0.12.28: warrants / rights / units / preferreds are excluded by
            # the spec and can never clear min_price or ADV, but before this
            # they still cost four market-data calls each to discover that.
            # Rejected on symbol shape alone, before any I/O.
            if self.cfg.get("exclude_derivative_shapes", True) \
                    and looks_like_derivative(t):
                self._static_reject[t] = "INSTRUMENT_SHAPE"
                await self._journal_candidate(t, "FILTERED",
                                              "INSTRUMENT_SHAPE", dict(mv))
                continue
            # cheap pre-filters straight off the screener row (v0.13: the
            # move bar applies to MAGNITUDE — a -6% loser clears a 4% bar;
            # down-movers only exist in the universe when include_losers)
            if mv.get("change_pct") is not None \
                    and abs(mv["change_pct"]) < float(self.cfg["min_move_pct"]):
                continue
            if mv.get("price") is not None \
                    and mv["price"] < float(self.cfg["min_price"]):
                self._static_reject[t] = "PRICE_FLOOR"
                await self._journal_candidate(t, "FILTERED", "PRICE_FLOOR",
                                              dict(mv))
                continue
            m = await self._measure(t, mv.get("price"))
            if m is None:
                continue
            earn = await self._earnings(t)
            # v0.12.14: official asset name (cached per day) feeds the
            # name-based ETF exclusion — the layer that catches leveraged
            # single-stock wrappers like PTIR/PLTU whose tickers no static
            # set can enumerate. Lookup failure -> None -> ticker-set fallback.
            if t not in self._asset_names:
                self._asset_names[t] = await self.screener.asset_name(t)
            reject = filter_candidate(m, self.cfg,
                                      earnings_next_sessions=earn,
                                      asset_name=self._asset_names[t])
            if reject:
                if reject in ("ETF_EXCLUDED", "PRICE_FLOOR", "DOLLAR_VOLUME",
                              "EARNINGS_SOON"):
                    self._static_reject[t] = reject   # won't change today
                await self._journal_candidate(t, "FILTERED", reject, m.payload())
                continue
            news_match, related = await self._news_match(t)
            if news_match == "strong":
                await self._journal_candidate(t, "SUPPRESSED_NEWS",
                                              "NEWS_OWNS_IT", m.payload())
                continue
            survivors.append((score_candidate(m, self.cfg), m, news_match,
                              related))

        survivors.sort(key=lambda s: s[0], reverse=True)
        emitted = 0
        open_scanner = await self._open_scanner_positions()
        emitted_hour = await self._emitted_last_hour()
        for score, m, news_match, related in survivors:
            # v0.13.8: one pure decision (rules.emission_disposition) replaces
            # the inline cap ladder — quality floor and short-side viability
            # are checked BEFORE the caps so they never consume budget, and
            # per-hour pacing joins the cap family. The borrow lookup is
            # deferred: only a candidate that would otherwise EMIT spends the
            # (cached) assets-API call.
            # v0.31.0: down movers get the trend day caps on a down trend day
            dcfg = caps_cfg if (trend == "down" and m.is_down) else self.cfg
            # v0.31.7: the early window flag reaches EVERY candidate. Before
            # this only the down mover re-check below carried it, so up movers
            # were emitted live from 09:45 ET (37 emissions and four losing
            # trades, -1,442, between 2026-11-16 and 2026-12-03). A down mover
            # still gets its borrow verdict first, so its journal row is
            # unchanged.
            early = in_early_window(now_et.strftime("%H:%M"), self.cfg)
            borrow_check = m.is_down \
                and self.cfg.get("precheck_short_availability", True)
            disp = emission_disposition(
                score, m, dcfg,
                emitted_this_scan=emitted,
                emitted_today=emitted_count + emitted,
                emitted_last_hour=emitted_hour + emitted,
                open_scanner=open_scanner, etb_ok=None,
                early=early and not borrow_check)
            if disp is None and borrow_check:
                disp = emission_disposition(
                    score, m, dcfg,
                    emitted_this_scan=emitted,
                    emitted_today=emitted_count + emitted,
                    emitted_last_hour=emitted_hour + emitted,
                    open_scanner=open_scanner,
                    etb_ok=await self._etb_ok(m.ticker),
                    early=early)
            if disp is None and early:
                # last line of defence: nothing is emitted before session_start_et
                disp = ("CAPPED", "EARLY_WINDOW")
            if disp is not None:
                status, reason = disp
                await self._journal_candidate(m.ticker, status, reason,
                                              {**m.payload(), "score": score})
                continue
            await self._emit(m, score, news_match, related)
            emitted += 1
        return emitted

    # ------------------------------------------------------ v0.28.0 shadows
    async def catalyst_shadow_pass(self) -> int:
        """v0.28.0: between 09:45 and 10:05 ET journal every liquid name that
        is 8 percent or more from the previous close on its earnings
        reaction day (EARNINGS_CONTINUATION) or 15 percent or more up with no
        earnings (GAP_FADE) as scanner_candidates status SHADOW. Nothing is
        emitted; A11 replays each row with the lane's own exits and A9 holds
        the go-live bar. Returns the number of rows journaled (tests)."""
        c = self.cfg.get("catalyst_shadow") or {}
        now_et = self.now_fn().astimezone(ET)
        self._roll_day(now_et.date().isoformat())
        if not in_catalyst_window(now_et.strftime("%H:%M"), self.cfg, now_et):
            return 0
        if str(c.get("mode", "shadow")).lower() != "shadow" and not self._live_warned:
            self._live_warned = True
            log.warning("catalyst_shadow.mode is not 'shadow'; v0.28.0 only "
                        "journals (no order path yet)")
        try:
            movers = await self.screener.movers(
                top=int(self.cfg.get("movers_top", 50)), include_losers=True)
            legs = []
            for by in [str(b) for b in (self.cfg.get("most_actives_by") or ["volume"])]:
                try:
                    legs.append(await self.screener.most_actives(
                        top=int(self.cfg.get("most_actives_top", 50)), by=by))
                except Exception as e:
                    log.warning("shadow most-actives fetch failed",
                                extra=kv(by=by, error=repr(e)[:120]))
        except Exception as e:
            log.warning("shadow screener fetch failed", extra=kv(error=repr(e)[:160]))
            return 0
        floor = min(float(c.get("min_move_pct", 0.08)),
                    float(c.get("gap_fade_min_move_pct", 0.15)))
        rows = 0
        for mv in merge_universe(movers, *legs):
            t = mv["symbol"]
            if (self._day, t) in self._shadow_seen:
                continue
            if mv.get("change_pct") is not None and abs(mv["change_pct"]) < floor:
                continue
            if looks_like_derivative(t):
                continue
            m = await self._measure(t, mv.get("price"))
            # one look per name per day: the study's selection is the 09:45
            # print, and re-measuring every minute would quadruple the load
            self._shadow_seen.add((self._day, t))
            if m is None or m.move_magnitude is None or m.move_magnitude < floor:
                continue
            from c1_ingestion.earnings import reported_recently
            report_date = await reported_recently(t, self.now_fn())
            if t not in self._asset_names:
                self._asset_names[t] = await self.screener.asset_name(t)
            lane = catalyst_shadow_lane(m, report_date is not None, self.cfg,
                                        asset_name=self._asset_names[t])
            if lane is None:
                continue
            direction = "down" if m.is_down else "up"
            await self._journal_candidate(t, "SHADOW", lane, {
                **m.payload(), "lane": lane, "move_direction": direction,
                "shadow_side": ("SHORT" if lane == "GAP_FADE"
                                else ("SHORT" if m.is_down else "LONG")),
                "earnings_report_date": report_date.isoformat() if report_date else None,
                "entry_px": m.price})
            rows += 1
            log.info("catalyst shadow", extra=kv(ticker=t, lane=lane,
                                                  move=f"{m.move_pct:+.3f}",
                                                  earnings=str(report_date)))
        return rows

    async def _earnings(self, ticker: str) -> int | None:
        try:
            from c1_ingestion.earnings import earnings_next_sessions
            return await earnings_next_sessions(ticker)
        except Exception:
            return None


async def main() -> None:
    cfg = load_yaml(config_path("scanner.yaml"))
    await register_config_version("c10 scanner service startup")
    svc = C10Service(cfg)
    log.info("C10 up", extra=kv(window=f"{svc.cfg['session_start_et']}-"
                                       f"{svc.cfg['session_end_et']} ET",
                                caps=f"{svc.cfg['max_per_scan']}/scan "
                                     f"{svc.cfg['max_per_day']}/day"))
    await set_health("scanner", "OK", "started")
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (_signal.SIGTERM, _signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    interval = float(svc.cfg.get("scan_interval_secs", 60))
    while not stop.is_set():
        try:
            await svc.scan_once()
        except Exception as e:
            log.error("scan cycle error", extra=kv(error=repr(e)[:300]))
        try:
            await svc.catalyst_shadow_pass()          # v0.28.0
        except Exception as e:
            log.error("catalyst shadow error", extra=kv(error=repr(e)[:300]))
        try:
            await asyncio.wait_for(stop.wait(), timeout=interval)
        except asyncio.TimeoutError:
            pass
    await set_health("scanner", "DOWN", "clean shutdown")
    await close_pool()


if __name__ == "__main__":
    asyncio.run(main())
