"""Earnings test, step 3: earnings announcement times from SEC EDGAR (8-K with
item 2.02, Results of Operations) for the liquid universe. READ ONLY.
Uses the pipeline's registered EDGAR User-Agent and stays under 8 requests/s.
Usage: edgar_earn.py daily_events.pkl OUT.jsonl
"""
import asyncio, json, sys
import httpx, pandas as pd

sys.path.insert(0, "/opt/pipeline/src")
from c1_ingestion.sources.edgar import user_agent

cik = {v["ticker"]: int(v["cik_str"]) for v in json.load(open("/opt/pipeline/var/cik_map.json")).values()}
syms = sorted(set(pd.read_pickle(sys.argv[1]).sym.unique()) & set(cik))


async def main():
    sem = asyncio.Semaphore(4)
    n = 0
    with open(sys.argv[2], "w") as f:
        async with httpx.AsyncClient(headers={"User-Agent": user_agent(), "Accept-Encoding": "gzip, deflate"}, timeout=30) as c:
            async def one(s):
                nonlocal n
                async with sem:
                    for attempt in range(5):
                        try:
                            r = await c.get(f"https://data.sec.gov/submissions/CIK{cik[s]:010d}.json")
                            if r.status_code in (429, 403) or r.status_code >= 500:
                                await asyncio.sleep(10 * (attempt + 1)); continue
                            r.raise_for_status(); break
                        except httpx.HTTPError:
                            await asyncio.sleep(5 * (attempt + 1))
                    else:
                        return
                    await asyncio.sleep(0.5)
                    rec = r.json().get("filings", {}).get("recent", {})
                    for form, items, acc in zip(rec.get("form", []), rec.get("items", []), rec.get("acceptanceDateTime", [])):
                        if form == "8-K" and "2.02" in (items or "") and acc >= "2023-11":
                            f.write(json.dumps({"sym": s, "ts": acc}) + "\n"); n += 1
            await asyncio.gather(*(one(s) for s in syms))
    print("symbols", len(syms), "earnings 8-Ks", n)

asyncio.run(main())
