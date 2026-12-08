"""Long horizon research, part 1 downloads (spec docs/design_long-horizon-data-and-fundamentals-spec-2026-12-08.md).

  lh_fetch.py sec       companyfacts.zip (1 request) and sub.txt of the 44 quarterly files 2014 Q1 to 2024 Q4
  lh_fetch.py tickers   the list of tickers to ask Alpaca for (no request)
  lh_fetch.py bars      daily bars 2015-01-01 to 2024-12-31, adjustment split and all

Rules (section 0): only after 16:00 and before 04:00 Central; SEC at most 1 request a second with the
pipeline's registered User-Agent, stop at once on 403 or 429; Alpaca at most 100 requests a minute.
THE LOCK: no bar after 2024-12-31 is asked for or kept.
Research only: reads nothing from and writes nothing to the pipeline.
"""
from __future__ import annotations

import io
import json
import os
import pickle
import re
import sys
import time
import zipfile
from collections import Counter, defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

CT = ZoneInfo("America/Chicago")
ROOT = "/home/trader/research/lh"
SEC = f"{ROOT}/sec"
RAW = f"{ROOT}/prices/raw"
TICKER_FILE = "/opt/pipeline/var/cik_map.json"      # the SEC's current ticker file as the pipeline keeps it
FACTS_URL = "https://www.sec.gov/Archives/edgar/daily-index/xbrl/companyfacts.zip"
FSDS_URL = "https://www.sec.gov/files/dera/data/financial-statement-data-sets/{q}.zip"
QUARTERS = [f"{y}q{n}" for y in range(2014, 2025) for n in (1, 2, 3, 4)]
BAR_START, BAR_END = "2015-01-01", "2024-12-31"
LOCK_DAY = "2025-01-01"                               # first day that may never be held
FORMS = ("10-K", "10-Q")
BATCH = 50
ALPACA_GAP = 0.65                                     # seconds between requests: about 92 a minute
SEC_GAP = 1.1


class Stop(Exception):
    pass


def allowed_now(now: datetime | None = None) -> bool:
    now = now or datetime.now(CT)
    return now.hour >= 16 or now.hour < 4


def wait_for_window():
    while not allowed_now():
        now = datetime.now(CT)
        nxt = now.replace(hour=16, minute=0, second=5, microsecond=0)
        print(f"{now:%m-%d %H:%M} outside the download window, waiting for 16:00 Central", flush=True)
        time.sleep(min(900, max(5, (nxt - now).total_seconds())))


def log(msg):
    print(f"{datetime.now(CT):%m-%d %H:%M:%S} {msg}", flush=True)


# ------------------------------------------------------------------ sub.txt and tickers

def read_sub(path: str) -> list[dict]:
    """Rows of one sub.txt: cik, form, filed (YYYY-MM-DD), instance. Forms 10-K and 10-Q only."""
    out = []
    with open(path, encoding="utf-8", errors="replace") as f:
        head = f.readline().rstrip("\n").split("\t")
        ix = {k: head.index(k) for k in ("cik", "form", "filed", "instance")}
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) <= max(ix.values()) or p[ix["form"]] not in FORMS:
                continue
            d = p[ix["filed"]]
            out.append(dict(cik=int(p[ix["cik"]]), form=p[ix["form"]], filed=f"{d[:4]}-{d[4:6]}-{d[6:8]}",
                            instance=p[ix["instance"]]))
    return out


def all_filings() -> list[dict]:
    rows = []
    for q in QUARTERS:
        rows += read_sub(f"{SEC}/sub/{q}_sub.txt")
    return [r for r in rows if "2014-01-01" <= r["filed"] <= "2024-12-31"]


def leading_letters(instance: str) -> str:
    m = re.match(r"[A-Za-z]+", instance or "")
    return m.group(0).upper() if m else ""


def candidate(instances: list[str]) -> str | None:
    """Spec 3.2: the leading letters of the instance file names, the most frequent one
    (ties: the alphabetically first, so the result does not depend on row order)."""
    c = Counter(x for x in map(leading_letters, instances) if x)
    if not c:
        return None
    top = max(c.values())
    return sorted(k for k, v in c.items() if v == top)[0]


def alpaca_symbol(ticker: str) -> str:
    return ticker.upper().replace("-", ".")         # the SEC writes BRK-B, Alpaca BRK.B


def current_tickers(path: str = TICKER_FILE) -> dict[int, str]:
    """Company number -> ticker from the SEC's current file; a company with several share
    classes gets the one the file lists first."""
    out: dict[int, str] = {}
    data = json.load(open(path))
    for k in sorted(data, key=lambda s: int(s)):
        v = data[k]
        out.setdefault(int(v["cik_str"]), alpaca_symbol(v["ticker"]))
    return out


def company_tickers(filings: list[dict], current: dict[int, str]) -> dict[int, dict]:
    """Spec 3.1 and 3.2. cik -> {ticker, source: current|candidate|none, filed: [dates]}"""
    by = defaultdict(list)
    for r in filings:
        by[r["cik"]].append(r)
    out = {}
    for cik, rows in by.items():
        if cik in current:
            t, src = current[cik], "current"
        else:
            t = candidate([r["instance"] for r in rows]); src = "candidate" if t else "none"
        out[cik] = dict(ticker=t, source=src, filed=sorted(r["filed"] for r in rows))
    return out


# ------------------------------------------------------------------ SEC downloads

def sec_stage():
    import httpx
    sys.path.insert(0, "/opt/pipeline/src")
    from c1_ingestion.sources.edgar import user_agent
    os.makedirs(f"{SEC}/sub", exist_ok=True)
    state = dict(last=0.0, requests=0)

    def stream(cl, url, dest):
        wait_for_window()
        gap = SEC_GAP - (time.monotonic() - state["last"])
        if gap > 0:
            time.sleep(gap)
        state["last"] = time.monotonic(); state["requests"] += 1
        with cl.stream("GET", url) as r:
            if r.status_code in (403, 429):
                raise Stop(f"{r.status_code} on {url}")
            if r.status_code != 200:
                raise RuntimeError(f"status {r.status_code} on {url}")
            n = 0
            with open(dest + ".part", "wb") as f:
                for chunk in r.iter_bytes(1 << 20):
                    f.write(chunk); n += len(chunk)
        os.replace(dest + ".part", dest)
        return n

    with httpx.Client(headers={"User-Agent": user_agent()}, timeout=httpx.Timeout(120, read=300), follow_redirects=True) as cl:
        for q in QUARTERS:
            dest = f"{SEC}/sub/{q}_sub.txt"
            if os.path.exists(dest):
                continue
            tmp = f"{SEC}/sub/{q}.zip"
            for attempt in range(3):
                try:
                    n = stream(cl, FSDS_URL.format(q=q), tmp); break
                except (httpx.HTTPError, RuntimeError) as ex:
                    log(f"{q}: {ex!r}, attempt {attempt + 1}")
                    if attempt == 2:
                        raise
                    time.sleep(30 * (attempt + 1))
            with zipfile.ZipFile(tmp) as z:
                data = z.read("sub.txt")
            with open(dest + ".part", "wb") as f:
                f.write(data)
            os.replace(dest + ".part", dest); os.remove(tmp)
            log(f"{q}: zip {n / 1e6:.0f} MB, sub.txt {len(data) / 1e6:.1f} MB kept, zip deleted")
        dest = f"{SEC}/companyfacts.zip"
        if not os.path.exists(dest):
            log("companyfacts.zip: starting")
            n = stream(cl, FACTS_URL, dest)
            log(f"companyfacts.zip: {n / 1e9:.2f} GB")
    log(f"SEC DONE requests {state['requests']}")


# ------------------------------------------------------------------ tickers

def tickers_stage():
    filings = all_filings()
    comp = company_tickers(filings, current_tickers())
    syms = sorted({v["ticker"] for v in comp.values() if v["ticker"]} | {"SPY"})
    json.dump({str(k): v for k, v in comp.items()}, open(f"{ROOT}/companies.json", "w"))
    json.dump(syms, open(f"{ROOT}/tickers.json", "w"))
    c = Counter(v["source"] for v in comp.values())
    log(f"TICKERS DONE filings {len(filings)}, companies {len(comp)}, {dict(c)}, distinct tickers {len(syms)}")


# ------------------------------------------------------------------ Alpaca bars

def keep_bar(b: dict) -> bool:
    """THE LOCK: nothing dated 2025-01-01 or later is kept."""
    return b["t"][:10] < LOCK_DAY


def bars_stage():
    import httpx
    H = {"APCA-API-KEY-ID": os.environ["ALPACA_KEY_ID"], "APCA-API-SECRET-KEY": os.environ["ALPACA_SECRET_KEY"]}
    syms = json.load(open(f"{ROOT}/tickers.json"))
    batches = [syms[i:i + BATCH] for i in range(0, len(syms), BATCH)]
    state = dict(last=0.0, requests=0, dropped=0)

    def page(cl, symbols, adj, tok):
        p = dict(symbols=",".join(symbols), timeframe="1Day", start=BAR_START, end=BAR_END, adjustment=adj,
                 feed="sip", limit=10000)
        if tok:
            p["page_token"] = tok
        for attempt in range(6):
            wait_for_window()
            gap = ALPACA_GAP - (time.monotonic() - state["last"])
            if gap > 0:
                time.sleep(gap)
            state["last"] = time.monotonic(); state["requests"] += 1
            try:
                r = cl.get("https://data.alpaca.markets/v2/stocks/bars", params=p)
            except httpx.HTTPError as ex:
                log(f"network {ex!r}"); time.sleep(20 * (attempt + 1)); continue
            if r.status_code == 200:
                return r.json()
            if r.status_code == 429:
                log("429 from Alpaca, waiting 60 s"); time.sleep(60); continue
            if r.status_code in (400, 422):
                return None
            log(f"status {r.status_code}"); time.sleep(20 * (attempt + 1))
        raise Stop("Alpaca kept failing")

    def fetch(cl, symbols, adj):
        out = defaultdict(list); tok = None
        while True:
            j = page(cl, symbols, adj, tok)
            if j is None:
                return None
            for s, bs in (j.get("bars") or {}).items():
                for b in bs:
                    if keep_bar(b):
                        out[s].append((b["t"][:10], b["o"], b["h"], b["l"], b["c"], b["v"]))
                    else:
                        state["dropped"] += 1
            tok = j.get("next_page_token")
            if not tok:
                return out

    with httpx.Client(headers=H, timeout=90) as cl:
        for adj in ("split", "all"):
            os.makedirs(f"{RAW}/{adj}", exist_ok=True)
            for i, bt in enumerate(batches):
                dest = f"{RAW}/{adj}/batch_{i:04d}.pkl"
                if os.path.exists(dest):
                    continue
                out = fetch(cl, bt, adj)
                refused = []
                if out is None:                       # one symbol Alpaca refuses: ask one at a time
                    out = defaultdict(list)
                    for s in bt:
                        o = fetch(cl, [s], adj)
                        if o is None:
                            refused.append(s)
                        else:
                            out.update(o)
                with open(dest + ".part", "wb") as f:
                    pickle.dump(dict(symbols=bt, bars=dict(out), refused=refused), f)
                os.replace(dest + ".part", dest)
                if i % 10 == 0 or i == len(batches) - 1:
                    log(f"{adj} batch {i + 1}/{len(batches)} requests {state['requests']} "
                        f"with bars {len(out)}/{len(bt)} refused {len(refused)}")
    log(f"BARS DONE requests {state['requests']} bars dropped by the lock {state['dropped']}")


if __name__ == "__main__":
    try:
        dict(sec=sec_stage, tickers=tickers_stage, bars=bars_stage)[sys.argv[1]]()
    except Stop as ex:
        log(f"STOPPED: {ex}")
        sys.exit(5)
