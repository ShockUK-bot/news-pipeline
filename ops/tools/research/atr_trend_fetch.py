"""ATR trend flip study, data step. READ ONLY: market data GETs and the asset
list; no database, no orders. Run outside market hours. One request at a
time with a pause, well inside the Alpaca rate limit.

Usage:
    atr_trend_fetch.py daily DAILY.pkl ASSETS.json [START] [END] [N]
        daily bars (split adjusted only) for every active US common stock on
        NYSE / NASDAQ / AMEX plus SPY, from START (default 2021-05-01: three year
        test window from 2023-12-01 plus more than 600 bars of warm up; the
        combination search passes 2016-01-01), and today's
        shortable / easy_to_borrow flags. Resumable: finished batches are
        kept in DAILY.pkl.parts/ and a restart with the same arguments continues.
        N limits the run to the first N names (a test).
    atr_trend_fetch.py m30 DAILY.pkl M30_DIR [N]
        30 minute bars (split adjusted only, regular session kept) from
        2022-09-01 for the N (default 300) names with the highest mean daily
        dollar volume over the test window, plus SPY. One file per name, so
        a rerun resumes.
    atr_trend_fetch.py m30all DAILY.pkl M30_DIR START END [JOBS]
        the same 30 minute bars from START to END for EVERY name that has at
        least one liquid day in DAILY.pkl (previous close >= 5 and ADV20 >= 25
        million dollars), plus SPY: the 4 hour combination search. The list
        is not chosen by later liquidity; the search decides point in time.
        One file per name, so a rerun resumes; a name that fails is logged
        and left for the rerun. JOBS names at a time (default 12).
    atr_trend_fetch.py adjdaily OUT.pkl ADJUSTMENT START END SYM [SYM ...]
        daily bars for the named symbols with the given Alpaca adjustment
        ("all": splits and dividends; "split"): the rotation test's fund
        file, kept apart from the split adjusted DAILY.pkl. A handful of
        requests.
"""
import asyncio
import json
import os
import re
import sys

import httpx
import pandas as pd

BASE = "https://data.alpaca.markets"
H = {"APCA-API-KEY-ID": os.environ["ALPACA_KEY_ID"], "APCA-API-SECRET-KEY": os.environ["ALPACA_SECRET_KEY"]}
FEED = os.environ.get("ALPACA_FEED", "sip")
D_START, END = "2021-05-01", "2026-12-03"
M_START = "2022-09-01"
WIN_START = "2023-12-01"
PAUSE = 0.6
FUND = re.compile(r"\b(ETF|ETN|Fund|Trust|Shares|ProShares|Direxion|iShares|SPDR|Portfolio|Index|"
                  r"Warrant|Units?|Rights?|Preferred|Depositary|Notes?|Debentures?|2X|3X|Bull|Bear|Daily|Yield)\b", re.I)


async def get(client, url, params):
    for attempt in range(8):
        try:
            r = await client.get(url, params=params)
            if r.status_code == 429 or r.status_code >= 500:
                await asyncio.sleep(5 * (attempt + 1)); continue
            r.raise_for_status(); return r.json()
        except httpx.HTTPError:
            await asyncio.sleep(5 * (attempt + 1))
    raise RuntimeError(f"fetch failed {url}")


async def bars(client, syms, timeframe, start, end, adjustment="split"):
    token = None
    while True:
        p = {"symbols": ",".join(syms), "timeframe": timeframe, "start": start, "end": end,
             "limit": 10000, "adjustment": adjustment, "feed": FEED}
        if token:
            p["page_token"] = token
        d = await get(client, f"{BASE}/v2/stocks/bars", p)
        yield d.get("bars") or {}
        token = d.get("next_page_token")
        await asyncio.sleep(PAUSE)
        if not token:
            return


async def daily(out, assets_out, start=D_START, end=END, limit=None):
    """Resumable: the symbol list and every finished batch of 200 names are
    saved in OUT.parts/, so a restart with the same arguments skips what is
    already there. OUT is written from the parts at the end."""
    parts = out + ".parts"
    os.makedirs(parts, exist_ok=True)
    plan = os.path.join(parts, "plan.json")
    async with httpx.AsyncClient(headers=H, timeout=60) as client:
        if os.path.exists(plan):
            p = json.load(open(plan))
            if (p["start"], p["end"]) != (start, end):
                sys.exit(f"{parts} holds a fetch for {p['start']} to {p['end']}; remove it or use the same dates")
            syms = p["syms"]
            print("resuming, symbols", len(syms), flush=True)
        else:
            assets = await get(client, "https://paper-api.alpaca.markets/v2/assets",
                               {"status": "active", "asset_class": "us_equity"})
            keep = [a for a in assets
                    if a["exchange"] in ("NYSE", "NASDAQ", "AMEX") and a["tradable"]
                    and re.fullmatch(r"[A-Z]{1,5}", a["symbol"]) and not FUND.search(a.get("name") or "")]
            json.dump({a["symbol"]: {"shortable": a.get("shortable"), "easy_to_borrow": a.get("easy_to_borrow")}
                       for a in keep}, open(assets_out, "w"))
            syms = sorted({a["symbol"] for a in keep})
            if limit:
                syms = syms[:int(limit)]
            syms = sorted(set(syms) | {"SPY"})
            json.dump({"start": start, "end": end, "syms": syms}, open(plan + ".tmp", "w"))
            os.replace(plan + ".tmp", plan)
            print("symbols", len(syms), flush=True)
        total = 0
        for i in range(0, len(syms), 200):
            path = os.path.join(parts, f"part_{i:05d}.pkl")
            if os.path.exists(path):
                total += len(pd.read_pickle(path))
                print(i, total, "(already saved)", flush=True)
                continue
            rows = []
            async for page in bars(client, syms[i:i + 200], "1Day", start, end):
                for s, bs in page.items():
                    rows += [(s, b["t"][:10], b["o"], b["h"], b["l"], b["c"], b["v"]) for b in bs]
            pd.DataFrame(rows, columns=["sym", "d", "o", "h", "l", "c", "v"]).to_pickle(path + ".tmp")
            os.replace(path + ".tmp", path)
            total += len(rows)
            print(i, total, flush=True)
    df = pd.concat([pd.read_pickle(os.path.join(parts, f"part_{i:05d}.pkl")) for i in range(0, len(syms), 200)],
                   ignore_index=True)
    df["d"] = pd.to_datetime(df["d"])
    df.to_pickle(out + ".tmp")
    os.replace(out + ".tmp", out)
    print("done", len(df), df.sym.nunique(), flush=True)


def liquid_names(daily_path):
    """Every name with at least one day of previous close >= 5 and ADV20 >= 25
    million dollars (the first two universe tests, point in time)."""
    d = pd.read_pickle(daily_path).sort_values(["sym", "d"])
    g = d.groupby("sym", sort=False)
    pc = g["c"].shift(1)
    adv = (d["c"] * d["v"]).groupby(d["sym"], sort=False).transform(lambda s: s.shift(1).rolling(20).mean())
    ok = (pc >= 5) & (adv >= 25e6) & (d.sym != "SPY")
    return sorted(d.sym[ok].unique())


async def m30(daily_path, folder, n, start=M_START, end=END, jobs=6):
    os.makedirs(folder, exist_ok=True)
    if n is None:
        syms = ["SPY"] + liquid_names(daily_path)
        print("symbols", len(syms), "every name with a liquid day", start, "to", end, flush=True)
    else:
        d = pd.read_pickle(daily_path)
        w = d[(d.d >= WIN_START) & (d.sym != "SPY")]
        days = w.d.nunique()
        rank = (w.c * w.v).groupby(w.sym).sum().div(days).sort_values(ascending=False)
        syms = ["SPY"] + list(rank.index[:n])
        print("symbols", len(syms), "least liquid mean dollar volume", f"{rank.iloc[n - 1]:,.0f}", flush=True)
    plan = os.path.join(folder, "plan.json")
    if os.path.exists(plan) and json.load(open(plan)) != [start, end]:
        sys.exit(f"{folder} holds a fetch for other dates; use a new folder")
    json.dump([start, end], open(plan, "w"))
    json.dump(syms, open(os.path.join(folder, "symbols.json"), "w"))
    # Alpaca pages by the underlying minute bars (10,000 a page, about 19 days of a liquid
    # name whatever the timeframe), so this is about 90 pages a name. Six names at a time,
    # no pause inside a name: about 10 requests a second against a limit of 10,000 a minute.
    sem = asyncio.Semaphore(jobs)
    failed = []

    async def one(client, sym):
        path = os.path.join(folder, f"m30_{sym}.pkl")
        if os.path.exists(path):
            return
        async with sem:
          try:
            cols = {k: [] for k in ("t", "o", "h", "l", "c")}
            token = None
            while True:
                p = {"symbols": sym, "timeframe": "30Min", "start": start, "end": end + "T23:59:00Z",
                     "limit": 10000, "adjustment": "split", "feed": FEED}
                if token:
                    p["page_token"] = token
                d = await get(client, f"{BASE}/v2/stocks/bars", p)
                for b in (d.get("bars") or {}).get(sym, []):
                    for k in cols:
                        cols[k].append(b[k])
                token = d.get("next_page_token")
                if not token:
                    break
            df = pd.DataFrame(cols)
            df.insert(0, "sym", sym)
            df["t"] = pd.to_datetime(df["t"], utc=True)
            et = df["t"].dt.tz_convert("America/New_York")
            mins = et.dt.hour * 60 + et.dt.minute
            df = df[(mins >= 570) & (mins < 960)].copy()
            df["t"] = df["t"].dt.tz_localize(None).astype("datetime64[ns]")
            df.to_pickle(path + ".tmp"); os.replace(path + ".tmp", path)
            print(sym, len(df), flush=True)
          except Exception as e:                # left for the rerun
            failed.append(sym)
            print("FAILED", sym, repr(e)[:120], flush=True)

    async with httpx.AsyncClient(headers=H, timeout=90) as client:
        await asyncio.gather(*(one(client, s) for s in syms))
    print("done" if not failed else f"INCOMPLETE, {len(failed)} names failed, run again", flush=True)


async def adjdaily(out, adjustment, start, end, syms):
    rows = []
    async with httpx.AsyncClient(headers=H, timeout=60) as client:
        async for page in bars(client, sorted(set(syms)), "1Day", start, end, adjustment):
            for sym, bs in page.items():
                rows += [(sym, b["t"][:10], b["o"], b["h"], b["l"], b["c"], b["v"]) for b in bs]
    df = pd.DataFrame(rows, columns=["sym", "d", "o", "h", "l", "c", "v"])
    df["d"] = pd.to_datetime(df["d"])
    df = df.drop_duplicates(["sym", "d"]).sort_values(["sym", "d"]).reset_index(drop=True)
    missing = sorted(set(syms) - set(df.sym))
    df.to_pickle(out + ".tmp")
    os.replace(out + ".tmp", out)
    print(f"{out}: {len(df)} rows, {df.sym.nunique()} symbols, {df.d.min().date()} to {df.d.max().date()}, missing {missing or 'none'}", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "daily":
        asyncio.run(daily(sys.argv[2], sys.argv[3], *sys.argv[4:7]))
    elif sys.argv[1] == "m30":
        asyncio.run(m30(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 300))
    elif sys.argv[1] == "m30all":
        asyncio.run(m30(sys.argv[2], sys.argv[3], None, sys.argv[4], sys.argv[5],
                        int(sys.argv[6]) if len(sys.argv) > 6 else 12))
    elif sys.argv[1] == "adjdaily":
        asyncio.run(adjdaily(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6:]))
    else:
        sys.exit(__doc__)
