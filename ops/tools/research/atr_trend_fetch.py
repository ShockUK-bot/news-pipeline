"""ATR trend flip study, data step. READ ONLY: market data GETs and the asset
list; no database, no orders. Run outside market hours. One request at a
time with a pause, well inside the Alpaca rate limit.

Usage:
    atr_trend_fetch.py daily DAILY.pkl ASSETS.json
        daily bars (split adjusted only) for every active US common stock on
        NYSE / NASDAQ / AMEX plus SPY, from 2021-05-01 (three year test window
        from 2023-12-01 plus more than 600 bars of warm up), and today's
        shortable / easy_to_borrow flags.
    atr_trend_fetch.py m30 DAILY.pkl M30_DIR [N]
        30 minute bars (split adjusted only, regular session kept) from
        2022-09-01 for the N (default 300) names with the highest mean daily
        dollar volume over the test window, plus SPY. One file per name, so
        a rerun resumes.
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


async def bars(client, syms, timeframe, start, end):
    token = None
    while True:
        p = {"symbols": ",".join(syms), "timeframe": timeframe, "start": start, "end": end,
             "limit": 10000, "adjustment": "split", "feed": FEED}
        if token:
            p["page_token"] = token
        d = await get(client, f"{BASE}/v2/stocks/bars", p)
        yield d.get("bars") or {}
        token = d.get("next_page_token")
        await asyncio.sleep(PAUSE)
        if not token:
            return


async def daily(out, assets_out):
    async with httpx.AsyncClient(headers=H, timeout=60) as client:
        assets = await get(client, "https://paper-api.alpaca.markets/v2/assets",
                           {"status": "active", "asset_class": "us_equity"})
        keep = [a for a in assets
                if a["exchange"] in ("NYSE", "NASDAQ", "AMEX") and a["tradable"]
                and re.fullmatch(r"[A-Z]{1,5}", a["symbol"]) and not FUND.search(a.get("name") or "")]
        json.dump({a["symbol"]: {"shortable": a.get("shortable"), "easy_to_borrow": a.get("easy_to_borrow")}
                   for a in keep}, open(assets_out, "w"))
        syms = sorted({a["symbol"] for a in keep} | {"SPY"})
        print("symbols", len(syms), flush=True)
        rows = []
        for i in range(0, len(syms), 200):
            async for page in bars(client, syms[i:i + 200], "1Day", D_START, END):
                for s, bs in page.items():
                    rows += [(s, b["t"][:10], b["o"], b["h"], b["l"], b["c"], b["v"]) for b in bs]
            print(i, len(rows), flush=True)
    df = pd.DataFrame(rows, columns=["sym", "d", "o", "h", "l", "c", "v"])
    df["d"] = pd.to_datetime(df["d"])
    df.to_pickle(out)
    print("done", len(df), df.sym.nunique(), flush=True)


async def m30(daily_path, folder, n):
    d = pd.read_pickle(daily_path)
    w = d[(d.d >= WIN_START) & (d.sym != "SPY")]
    days = w.d.nunique()
    rank = (w.c * w.v).groupby(w.sym).sum().div(days).sort_values(ascending=False)
    syms = ["SPY"] + list(rank.index[:n])
    os.makedirs(folder, exist_ok=True)
    json.dump(syms, open(os.path.join(folder, "symbols.json"), "w"))
    print("symbols", len(syms), "least liquid mean dollar volume", f"{rank.iloc[n - 1]:,.0f}", flush=True)
    # Alpaca pages by the underlying minute bars (10,000 a page, about 19 days of a liquid
    # name whatever the timeframe), so this is about 90 pages a name. Six names at a time,
    # no pause inside a name: about 10 requests a second against a limit of 10,000 a minute.
    sem = asyncio.Semaphore(6)

    async def one(client, sym):
        path = os.path.join(folder, f"m30_{sym}.pkl")
        if os.path.exists(path):
            return
        async with sem:
            cols = {k: [] for k in ("t", "o", "h", "l", "c")}
            token = None
            while True:
                p = {"symbols": sym, "timeframe": "30Min", "start": M_START, "end": END + "T23:59:00Z",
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

    async with httpx.AsyncClient(headers=H, timeout=90) as client:
        await asyncio.gather(*(one(client, s) for s in syms))
    print("done", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "daily":
        asyncio.run(daily(sys.argv[2], sys.argv[3]))
    elif sys.argv[1] == "m30":
        asyncio.run(m30(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 300))
    else:
        sys.exit(__doc__)
