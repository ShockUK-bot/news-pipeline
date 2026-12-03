"""Event study, step 4: the gap up short under a borrow proxy and with stops.
Borrow proxy: Alpaca's easy_to_borrow flag TODAY (not point in time).
Stop: percent above the entry close, checked on daily bars; filled at the stop,
or at the open when the stock gaps through it. Hold 10 sessions. Raw returns
(no market hedge), 0.10 percent round trip cost. READ ONLY.
Usage: event_short.py daily.pkl daily_events.pkl
"""
import os, sys
import httpx, numpy as np, pandas as pd

H = {"APCA-API-KEY-ID": os.environ["ALPACA_KEY_ID"], "APCA-API-SECRET-KEY": os.environ["ALPACA_SECRET_KEY"]}
r = httpx.get("https://paper-api.alpaca.markets/v2/assets", params={"status": "active", "asset_class": "us_equity"},
              headers=H, timeout=60)
r.raise_for_status()
etb = {a["symbol"] for a in r.json() if a.get("easy_to_borrow") and a.get("shortable")}

raw = pd.read_pickle(sys.argv[1]).sort_values(["sym", "d"]).reset_index(drop=True)
bars = {s: g[["o", "h", "l", "c"]].to_numpy(dtype=float) for s, g in raw.groupby("sym", sort=False)}
pos = {s: {d: i for i, d in enumerate(g["d"])} for s, g in raw.groupby("sym", sort=False)}
u = pd.read_pickle(sys.argv[2]).sort_values(["sym", "d"])
HOLD, COST = 10, 0.001
O, HI, C = 0, 1, 3


def first_only(e, gap=10):
    keep, last = [], {}
    for i, s, d in zip(e.index, e.sym, e.d):
        k = pos[s][d]
        if s not in last or k - last[s] > gap:
            keep.append(i); last[s] = k
    return e.loc[keep]


def trade(sym, d, stop):
    """Return of a short from the event close; None when the hold is not complete."""
    b = bars[sym]; i = pos[sym][d]
    if i + HOLD >= len(b):
        return None
    entry = b[i, C]
    if stop:
        lvl = entry * (1 + stop)
        for j in range(i + 1, i + HOLD + 1):
            if b[j, HI] >= lvl:
                fill = max(lvl, b[j, O])          # gap through the stop fills at the open
                return -(fill / entry - 1) - COST
    return -(b[i + HOLD, C] / entry - 1) - COST


def run(name, e):
    e = first_only(e)
    print(f"\n== {name}: {len(e)} events, {100 * e.sym.isin(etb).mean():.0f}% easy to borrow today")
    for lab, ee in (("all names", e), ("easy to borrow only", e[e.sym.isin(etb)]), ("NOT easy to borrow", e[~e.sym.isin(etb)])):
        print(f"  {lab} (n={len(ee)})")
        for stop in (None, 0.10, 0.15, 0.20, 0.30):
            rs = pd.Series({i: trade(s, d, stop) for i, s, d in zip(ee.index, ee.sym, ee.d)}).dropna().astype(float)
            if len(rs) < 30:
                continue
            fold = ee.loc[rs.index, "fold"]
            fy = " ".join(f"{f}:{rs[fold == f].mean() * 100:+5.2f}" for f in ("Y1", "Y2", "Y3"))
            stopped = "" if not stop else f" stopped {100 * (rs <= -(stop) + 0.0011 - COST * 0).mean():3.0f}%"
            print(f"    stop {'none' if not stop else f'{int(stop*100)}%':>4}: mean {rs.mean()*100:+5.2f}% med {rs.median()*100:+5.2f}% win {100*(rs>0).mean():3.0f}% "
                  f"worst {rs.min()*100:+7.1f}% p5 {rs.quantile(.05)*100:+6.1f}% | {fy}{stopped}")


big3 = u.relvol >= 3
run("A gap up >=8%, relvol>=3", u[(u.gap >= .08) & big3])
run("C gap up >=8%, relvol>=3, weak close (clv<=0.3)", u[(u.gap >= .08) & big3 & (u.clv <= .3)])
run("E gap up >=15%, relvol>=3", u[(u.gap >= .15) & big3])
