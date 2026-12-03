"""Earnings test, step 4: three year drift after earnings announcements (SEC
8-K item 2.02 times), sorted by the stock's own reaction. READ ONLY, offline.

Reaction session: the first session that can trade the filing (same day when
accepted before 15:55 ET in regular hours, else the next). Reaction = that
session's close to close return minus SPY. Entry at the reaction session
CLOSE; exit at the close 1, 3, 5, 10, 20 sessions later; returns against SPY.
Liquid: previous close >= 5 and ADV20 >= 25M. t on daily means.
Usage: edgar_an.py daily.pkl edgar_earn.jsonl
"""
import json, sys
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd

ET = ZoneInfo("America/New_York")
raw = pd.read_pickle(sys.argv[1]).sort_values(["sym", "d"]).reset_index(drop=True)
raw["dv"] = raw.c * raw.v
g0 = raw.groupby("sym", sort=False)
raw["adv20"] = g0["dv"].transform(lambda s: s.shift(1).rolling(20).mean())
raw["relvol"] = raw.v / g0["v"].transform(lambda s: s.shift(1).rolling(20).mean())
raw["pc"] = g0["c"].shift(1)
B = {s: g.reset_index(drop=True) for s, g in raw.groupby("sym", sort=False)}
spy = B["SPY"]; days = list(spy.d); spy_i = {d: i for i, d in enumerate(days)}
dayarr = np.array(days, dtype="datetime64[ns]")
HOLDS = (1, 3, 5, 10, 20)
seen, out = set(), []
for line in open(sys.argv[2]):
    it = json.loads(line); sym = it["sym"]
    et = pd.Timestamp(it["ts"]).tz_convert(ET)
    i = int(np.searchsorted(dayarr, np.datetime64(pd.Timestamp(et.date()))))
    if i >= len(days):
        continue
    if days[i] == pd.Timestamp(et.date()) and et.hour * 60 + et.minute >= 955:
        i += 1
    if i >= len(days) or i == 0 or (sym, days[i]) in seen:
        continue
    seen.add((sym, days[i]))
    b = B[sym]; m = b.index[b.d == days[i]]
    if len(m) == 0:
        continue
    bi = int(m[0])
    if pd.isna(b.pc[bi]) or pd.isna(b.adv20[bi]) or not (b.pc[bi] >= 5 and b.adv20[bi] >= 25e6):
        continue
    rec = {"sym": sym, "d": days[i], "react": (b.c[bi] / b.pc[bi] - 1) - (spy.c[i] / spy.c[i - 1] - 1),
           "gap": b.o[bi] / b.pc[bi] - 1, "relvol": b.relvol[bi], "adv": b.adv20[bi],
           "clv": (b.c[bi] - b.l[bi]) / (b.h[bi] - b.l[bi]) if b.h[bi] > b.l[bi] else np.nan}
    for k in HOLDS:
        ok = bi + k < len(b) and i + k < len(days) and b.d[bi + k] == days[i + k]
        rec[f"x{k}"] = (b.c[bi + k] / b.c[bi] - 1) - (spy.c[i + k] / spy.c[i] - 1) if ok else np.nan
    out.append(rec)
e = pd.DataFrame(out)
e["year"] = np.select([e.d < "2024-12-01", e.d < "2025-12-01"], ["Y1", "Y2"], "Y3")
print(f"liquid earnings events {len(e):,}, {e.sym.nunique()} names, {e.d.min().date()} to {e.d.max().date()}; by year {e.year.value_counts().to_dict()}")


def w(x):
    lo, hi = x.quantile([.01, .99]); return x.clip(lo, hi)


def cell(g, k, side):
    x = (side * g[f"x{k}"]).dropna()
    if len(x) < 40:
        return "      n/a       "
    dm = w(x).groupby(g.loc[x.index, "d"]).mean()
    t = dm.mean() / (dm.std(ddof=1) / np.sqrt(len(dm))) if len(dm) > 15 else float("nan")
    return f"{w(x).mean()*100:+5.2f}% t{t:+4.1f} {100*(x>0).mean():2.0f}%"


def row(tag, g, side=1, years=True):
    print(f"  {tag:<46} n={len(g):>5} | " + " | ".join(cell(g, k, side) for k in HOLDS))
    if years:
        for y, gy in g.groupby("year"):
            print(f"      {y:<42} n={len(gy):>5} | " + " | ".join(cell(gy, k, side) for k in HOLDS))


print("\n[mean vs SPY, t, percent positive; holds 1d | 3d | 5d | 10d | 20d; all rows LONG unless marked]")
print("\n== All earnings events (baseline)"); row("all", e)
print("\n== By reaction on the day (stock minus SPY), long")
for lab, lo, hi in (("down 10% or more", -9, -.10), ("down 5 to 10%", -.10, -.05), ("down 2 to 5%", -.05, -.02),
                    ("flat, within 2%", -.02, .02), ("up 2 to 5%", .02, .05), ("up 5 to 10%", .05, .10), ("up 10% or more", .10, 9)):
    row(lab, e[(e.react >= lo) & (e.react < hi)], 1, years=False)
print("\n== Candidates, with yearly folds")
row("up 5% or more: follow long", e[e.react >= .05])
row("up 5% or more, closed top 30% of range: long", e[(e.react >= .05) & (e.clv >= .7)])
row("up 5% or more, volume 3x: long", e[(e.react >= .05) & (e.relvol >= 3)])
row("down 5% or more: follow SHORT", e[e.react <= -.05], -1)
row("down 5% or more: bounce long", e[e.react <= -.05])
row("down 10% or more: bounce long", e[e.react <= -.10])
row("down 5% or more, closed top 30% of range: long", e[(e.react <= -.05) & (e.clv >= .7)])
row("gap up 5%+ then faded (close below open): SHORT", e[(e.gap >= .05) & (e.clv <= .3)], -1)
row("ADV over 1B, up 5% or more: long", e[(e.react >= .05) & (e.adv >= 1e9)])
row("ADV over 1B, down 5% or more: long", e[(e.react <= -.05) & (e.adv >= 1e9)])
e.to_pickle(sys.argv[1].replace("daily.pkl", "edgar_events.pkl"))
