"""Earnings test, step 1: historical Benzinga headlines from the Alpaca news
API, keeping only earnings result and guidance headlines. READ ONLY.
Usage: earn_fetch.py OUT.jsonl START END   (dates, month chunks, 4 workers)
"""
import asyncio, json, os, re, sys
from datetime import date
import httpx

H = {"APCA-API-KEY-ID": os.environ["ALPACA_KEY_ID"], "APCA-API-SECRET-KEY": os.environ["ALPACA_SECRET_KEY"]}
KEEP = re.compile(r"\bEPS\b|\b(Raises|Lowers|Cuts|Narrows|Reaffirms|Affirms|Sees|Withdraws|Guides)\b", re.I)


def months(a: date, b: date):
    y, m = a.year, a.month
    while (y, m) <= (b.year, b.month):
        ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
        yield max(a, date(y, m, 1)).isoformat(), min(b, date(ny, nm, 1)).isoformat()
        y, m = ny, nm


async def chunk(client, sem, start, end, f):
    async with sem:
        token, n, kept = None, 0, 0
        while True:
            p = {"start": f"{start}T00:00:00Z", "end": f"{end}T00:00:00Z", "limit": 50, "sort": "asc",
                 "include_content": "false"}
            if token:
                p["page_token"] = token
            for attempt in range(10):
                try:
                    r = await client.get("https://data.alpaca.markets/v1beta1/news", params=p)
                    if r.status_code == 429 or r.status_code >= 500:
                        await asyncio.sleep(3 * (attempt + 1)); continue
                    r.raise_for_status(); break
                except httpx.HTTPError:
                    await asyncio.sleep(3 * (attempt + 1))
            else:
                raise RuntimeError(f"news fetch failed {start}")
            d = r.json()
            for it in d.get("news") or []:
                n += 1
                if it.get("symbols") and KEEP.search(it.get("headline") or ""):
                    kept += 1
                    f.write(json.dumps({"ts": it["created_at"], "symbols": it["symbols"], "headline": it["headline"]}) + "\n")
            token = d.get("next_page_token")
            if not token:
                break
        f.flush()
        print(start, n, kept, flush=True)


async def main():
    out, a, b = sys.argv[1], date.fromisoformat(sys.argv[2]), date.fromisoformat(sys.argv[3])
    sem = asyncio.Semaphore(4)
    with open(out, "w") as f:
        async with httpx.AsyncClient(headers=H, timeout=60) as client:
            await asyncio.gather(*(chunk(client, sem, s, e, f) for s, e in months(a, b)))
    print("done", flush=True)

asyncio.run(main())
