"""v0.32.0: gap up shadow journal (journal.gap_shadow). SHADOW ONLY, no orders.

After the close A11 records every liquid stock that gapped up 8 percent or
more on 3x volume, with the broker's shortable / easy to borrow flags at that
moment, and 10 sessions later fills in what a short from the event close would
have returned. The three year back test (ops/tools/research/event_short.py)
found the whole short edge in names that are hard to borrow TODAY; only a
point in time flag can say whether any of it was reachable.
"""
from __future__ import annotations

import os
import re
from datetime import date, datetime, timedelta, timezone
from typing import Optional

import httpx

from common.log import get_logger, kv

log = get_logger("a11.gapshadow")
ASSETS_BASE = "https://paper-api.alpaca.markets"
CFG = {"min_gap_pct": 0.08, "min_rel_volume": 3.0, "min_prev_close": 5.0,
       "min_adv20_dollars": 25_000_000, "hold_sessions": 10}
_SYM = re.compile(r"[A-Z]{1,5}")
_FUND = re.compile(r"\b(ETF|ETN|Fund|Trust|Shares|ProShares|Direxion|iShares|SPDR|Portfolio|Index|"
                   r"Warrant|Units?|Rights?|Preferred|Depositary|Notes?|Debentures?|2X|3X|Bull|Bear|Daily|Yield)\b", re.I)


def universe(assets: list[dict]) -> dict[str, dict]:
    """Common stocks on the three listing exchanges, keyed by symbol. Pure."""
    return {a["symbol"]: a for a in assets
            if a.get("exchange") in ("NYSE", "NASDAQ", "AMEX") and a.get("tradable")
            and _SYM.fullmatch(a.get("symbol") or "") and not _FUND.search(a.get("name") or "")}


def gap_candidate(snap: dict, today: date, cfg: dict = CFG) -> Optional[dict]:
    """First screen from one snapshot: today's bar gapped up enough from a
    previous close above the price floor. None when it does not qualify or the
    daily bar is not today's. Pure."""
    d, p = (snap or {}).get("dailyBar") or {}, (snap or {}).get("prevDailyBar") or {}
    if not d or not p or str(d.get("t", ""))[:10] != today.isoformat():
        return None
    pc, o, h, l, c = (float(p.get("c") or 0), float(d.get("o") or 0), float(d.get("h") or 0),
                      float(d.get("l") or 0), float(d.get("c") or 0))
    if pc < float(cfg["min_prev_close"]) or o <= 0 or c <= 0:
        return None
    gap = o / pc - 1
    if gap < float(cfg["min_gap_pct"]):
        return None
    return {"gap_pct": round(gap, 5), "day_ret_pct": round(c / pc - 1, 5), "prev_close": pc, "close": c,
            "clv": round((c - l) / (h - l), 4) if h > l else None, "volume": float(d.get("v") or 0)}


def liquidity(prior_bars: list[dict], volume_today: float, cfg: dict = CFG) -> Optional[dict]:
    """Relative volume and ADV20 from the 20 sessions BEFORE the event. None
    when history is short or either bar is missed. Pure."""
    b = prior_bars[-20:]
    if len(b) < 20:
        return None
    avg_v = sum(float(x["v"]) for x in b) / 20
    adv = sum(float(x["c"]) * float(x["v"]) for x in b) / 20
    if avg_v <= 0:
        return None
    rel = volume_today / avg_v
    if rel < float(cfg["min_rel_volume"]) or adv < float(cfg["min_adv20_dollars"]):
        return None
    return {"rel_volume": round(rel, 2), "adv20_dollars": round(adv)}


def outcome(entry: float, later: list[dict], spy_entry: Optional[float], spy_later: list[dict],
            hold: int = 10) -> Optional[dict]:
    """Short from the event close over the next `hold` sessions. Returns are
    raw (positive = the short made money); short_x10 is against SPY; mae10 is
    the worst move against the short on daily highs. None until `hold`
    sessions exist. Pure."""
    if len(later) < hold or entry <= 0:
        return None
    r = lambda k: round(-(float(later[k - 1]["c"]) / entry - 1), 5)
    out = {"short_r1": r(1), "short_r3": r(3), "short_r5": r(5), "short_r10": r(hold),
           "mae10": round(max(float(x["h"]) for x in later[:hold]) / entry - 1, 5), "short_x10": None}
    if spy_entry and len(spy_later) >= hold:
        out["short_x10"] = round(out["short_r10"] + (float(spy_later[hold - 1]["c"]) / spy_entry - 1), 5)
    return out


async def _daily(md, symbols: list[str], start: date, end: date) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    token = None
    while True:
        p = {"symbols": ",".join(symbols), "timeframe": "1Day", "start": start.isoformat(),
             "end": end.isoformat(), "limit": 10000, "adjustment": "split"}
        if token:
            p["page_token"] = token
        d = await md._get("/v2/stocks/bars", p)
        for s, bs in (d.get("bars") or {}).items():
            out.setdefault(s, []).extend(bs)
        token = d.get("next_page_token")
        if not token:
            return out


async def detect_pass(conn, md, today: date, dry: bool) -> list[dict]:
    hdr = {"APCA-API-KEY-ID": os.environ["ALPACA_KEY_ID"], "APCA-API-SECRET-KEY": os.environ["ALPACA_SECRET_KEY"]}
    async with httpx.AsyncClient(timeout=60.0, headers=hdr) as client:
        r = await client.get(f"{ASSETS_BASE}/v2/assets", params={"status": "active", "asset_class": "us_equity"})
        r.raise_for_status()
    uni = universe(r.json())
    syms = sorted(uni)
    cands: dict[str, dict] = {}
    for i in range(0, len(syms), 200):
        snaps = await md._get("/v2/stocks/snapshots", {"symbols": ",".join(syms[i:i + 200])})
        for s, snap in (snaps or {}).items():
            c = gap_candidate(snap, today)
            if c:
                cands[s] = c
    if not cands:
        return []
    hist = await _daily(md, sorted(cands) + ["SPY"], today - timedelta(days=45), today)
    spy_close = next((float(b["c"]) for b in reversed(hist.get("SPY", [])) if b["t"][:10] == today.isoformat()), None)
    rows = []
    for s, c in sorted(cands.items()):
        prior = [b for b in hist.get(s, []) if b["t"][:10] < today.isoformat()]
        liq = liquidity(prior, c["volume"])
        if not liq:
            continue
        a = uni[s]
        row = {"event_date": today, "ticker": s, **{k: v for k, v in c.items() if k != "volume"}, **liq,
               "shortable": bool(a.get("shortable")), "easy_to_borrow": bool(a.get("easy_to_borrow")),
               "spy_close": spy_close}
        rows.append(row)
        if not dry:
            await conn.execute(
                """INSERT INTO journal.gap_shadow (event_date, ticker, gap_pct, day_ret_pct, rel_volume, clv,
                       prev_close, close, adv20_dollars, shortable, easy_to_borrow, spy_close)
                   VALUES (%(event_date)s, %(ticker)s, %(gap_pct)s, %(day_ret_pct)s, %(rel_volume)s, %(clv)s,
                       %(prev_close)s, %(close)s, %(adv20_dollars)s, %(shortable)s, %(easy_to_borrow)s, %(spy_close)s)
                   ON CONFLICT (event_date, ticker) DO NOTHING""", row)
    return rows


async def outcome_pass(conn, md, today: date, dry: bool) -> int:
    cur = await conn.execute(
        "SELECT event_date, ticker, close, spy_close FROM journal.gap_shadow "
        "WHERE NOT complete AND event_date <= %s ORDER BY event_date", (today - timedelta(days=13),))
    pend = await cur.fetchall()
    done = 0
    for ev, ticker, close, spy_close in pend:
        bars = await _daily(md, [ticker, "SPY"], ev, today)
        later = [b for b in bars.get(ticker, []) if b["t"][:10] > ev.isoformat()]
        spy_later = [b for b in bars.get("SPY", []) if b["t"][:10] > ev.isoformat()]
        o = outcome(float(close), later, float(spy_close) if spy_close else None, spy_later, CFG["hold_sessions"])
        if o is None:
            continue
        done += 1
        if not dry:
            await conn.execute(
                """UPDATE journal.gap_shadow SET short_r1=%(short_r1)s, short_r3=%(short_r3)s, short_r5=%(short_r5)s,
                       short_r10=%(short_r10)s, short_x10=%(short_x10)s, mae10=%(mae10)s, complete=true,
                       computed_ts=now() WHERE event_date=%(ev)s AND ticker=%(t)s""", {**o, "ev": ev, "t": ticker})
    return done


async def gap_shadow_pass(conn, md, now: datetime, dry: bool) -> dict:
    """Never raises: a failure here must not cost A11 its other passes."""
    from zoneinfo import ZoneInfo
    et = now.astimezone(ZoneInfo("America/New_York"))
    out = {"events": 0, "completed": 0}
    try:
        async with conn.transaction():        # savepoint: an error here cannot poison A11's connection
            if et.weekday() < 5 and (et.hour, et.minute) >= (16, 5):
                out["events"] = len(await detect_pass(conn, md, et.date(), dry))
            out["completed"] = await outcome_pass(conn, md, et.date(), dry)
    except Exception as e:                                   # noqa: BLE001
        log.error("gap shadow pass failed", extra=kv(error=repr(e)[:300]))
        out["error"] = repr(e)[:120]
    return out
