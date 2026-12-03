"""Event study, step 1: daily bars (split adjusted) for every active US common
stock on NYSE / NASDAQ / AMEX, three years. READ ONLY, no database access.
Usage: event_fetch.py OUT.pkl   (pandas DataFrame: sym, d, o, h, l, c, v)
The liquidity filter is applied point in time by the analysis step, not here.
"""
import asyncio, os, re, sys
import httpx, pandas as pd

BASE = "https://data.alpaca.markets"
H = {"APCA-API-KEY-ID": os.environ["ALPACA_KEY_ID"], "APCA-API-SECRET-KEY": os.environ["ALPACA_SECRET_KEY"]}
FEED = os.environ.get("ALPACA_FEED", "sip")
START, END = "2023-10-01", "2026-12-03"
FUND = re.compile(r"\b(ETF|ETN|Fund|Trust|Shares|ProShares|Direxion|iShares|SPDR|Portfolio|Index|"
                  r"Warrant|Units?|Rights?|Preferred|Depositary|Notes?|Debentures?|2X|3X|Bull|Bear|Daily|Yield)\b", re.I)


async def get(client, url, params):
    for attempt in range(8):
        try:
            r = await client.get(url, params=params)
            if r.status_code == 429 or r.status_code >= 500:
                await asyncio.sleep(4 * (attempt + 1)); continue
            r.raise_for_status(); return r.json()
        except httpx.HTTPError:
            await asyncio.sleep(4 * (attempt + 1))
    raise RuntimeError(f"fetch failed {url}")


async def main():
    async with httpx.AsyncClient(headers=H, timeout=60) as client:
        assets = await get(client, "https://paper-api.alpaca.markets/v2/assets",
                           {"status": "active", "asset_class": "us_equity"})
        syms = sorted(a["symbol"] for a in assets
                      if a["exchange"] in ("NYSE", "NASDAQ", "AMEX") and a["tradable"]
                      and re.fullmatch(r"[A-Z]{1,5}", a["symbol"]) and not FUND.search(a.get("name") or ""))
        syms = sorted(set(syms) | {"SPY"})
        print("symbols", len(syms), flush=True)
        rows = []
        for i in range(0, len(syms), 200):
            token = None
            while True:
                p = {"symbols": ",".join(syms[i:i + 200]), "timeframe": "1Day", "start": START, "end": END,
                     "limit": 10000, "adjustment": "split", "feed": FEED}
                if token:
                    p["page_token"] = token
                d = await get(client, f"{BASE}/v2/stocks/bars", p)
                for s, bs in (d.get("bars") or {}).items():
                    rows += [(s, b["t"][:10], b["o"], b["h"], b["l"], b["c"], b["v"]) for b in bs]
                token = d.get("next_page_token")
                await asyncio.sleep(0.2)
                if not token:
                    break
            print(i, len(rows), flush=True)
    df = pd.DataFrame(rows, columns=["sym", "d", "o", "h", "l", "c", "v"])
    df["d"] = pd.to_datetime(df["d"])
    df.to_pickle(sys.argv[1])
    print("done", len(df), df.sym.nunique())

asyncio.run(main())
