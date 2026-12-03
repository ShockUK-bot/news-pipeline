"""Insider and 13D study, step 1: Schedule 13D filings (initial and amended)
about every listed common stock in the price file, from SEC EDGAR. READ ONLY.
Uses the pipeline's registered EDGAR User-Agent, under 8 requests a second.
Usage: edgar_13d.py daily.pkl OUT.jsonl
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
                    for form, acc in zip(rec.get("form", []), rec.get("acceptanceDateTime", [])):
                        if "13D" in form.upper() and acc >= "2023-10":
                            f.write(json.dumps({"sym": s, "ts": acc, "form": form}) + "\n"); n += 1
            await asyncio.gather(*(one(s) for s in syms))
    print("symbols", len(syms), "13D filings", n)

asyncio.run(main())
