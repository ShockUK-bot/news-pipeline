"""Insider and 13D study, step 5: returns after Schedule 13D filings. Plain
return against SPY after a round trip cost, no baseline subtraction. Entry at
that day's open when accepted before 09:30 ET on a session day, else the next
session's open; exit at the close N sessions after. First event per name per
20 sessions. READ ONLY, offline.
Usage: d13_an.py daily.pkl edgar_13d.jsonl
"""
import json, sys
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd

ET = ZoneInfo("America/New_York")
raw = pd.read_pickle(sys.argv[1]).sort_values(["sym", "d"]).reset_index(drop=True)
raw["dv"] = raw.c * raw.v
g0 = raw.groupby("sym", sort=False)
raw["adv20"] = g0["dv"].transform(lambda s: s.shift(1).rolling(20).mean())
raw["pc"] = g0["c"].shift(1)
raw["gap"] = raw.o / raw.pc - 1
raw["i"] = g0.cumcount()
spy = raw[raw.sym == "SPY"].reset_index(drop=True)
days = list(spy.d); dayarr = np.array(days, dtype="datetime64[ns]")
HOLDS = (1, 5, 10, 20, 40, 60)
for k in HOLDS:
    raw[f"r{k}"] = g0["c"].shift(-k) / raw.o - 1
    s = (spy.c.shift(-k) / spy.o - 1); s.index = spy.d
    raw[f"x{k}"] = raw[f"r{k}"] - raw.d.map(s)
raw = raw[(raw.sym != "SPY") & raw.adv20.notna() & raw.pc.notna() & ((raw.c / raw.pc - 1).abs() < 1.5)]
key = raw.set_index(["sym", "d"])
d13 = pd.DataFrame([json.loads(l) for l in open(sys.argv[2])])
d13["ts"] = pd.to_datetime(d13.ts, utc=True)
d13["initial"] = ~d13.form.str.contains("/A")
out = []
for r in d13.itertuples():
    et = r.ts.tz_convert(ET)
    i = int(np.searchsorted(dayarr, np.datetime64(pd.Timestamp(et.date()))))
    if i < len(days) and days[i] == pd.Timestamp(et.date()) and et.hour * 60 + et.minute >= 570:
        i += 1
    if i < len(days) and (r.sym, days[i]) in key.index:
        row = key.loc[(r.sym, days[i])]
        out.append({"sym": r.sym, "d": days[i], "initial": r.initial,
                    **{c: row[c] for c in ("i", "adv20", "pc", "gap", *[f"{p}{k}" for p in "rx" for k in HOLDS])}})
e = pd.DataFrame(out).sort_values(["sym", "d"])


def first(e):
    keep, last = [], {}
    for idx, s, i in zip(e.index, e.sym, e.i):
        if s not in last or i - last[s] > 20:
            keep.append(idx); last[s] = i
    return e.loc[keep]


e["year"] = np.select([e.d < "2024-12-01", e.d < "2025-12-01"], ["Y1", "Y2"], "Y3")
print(f"13D filings {len(d13):,} (initial {d13.initial.sum():,}); with prices {len(e):,}, {e.d.min().date()} to {e.d.max().date()}")


def line(tag, g, k, cost):
    x = (g[f"x{k}"] - cost).dropna()
    if len(x) < 40:
        print(f"  {tag:<34} hold {k:>2} n={len(x):>4} too few"); return
    dm = x.clip(*x.quantile([.01, .99])).groupby(g.loc[x.index, "d"]).mean()
    t = dm.mean() / (dm.std(ddof=1) / np.sqrt(len(dm)))
    fy = " ".join(f"{y}:{x[g.loc[x.index,'year']==y].mean()*100:+5.2f}/{x[g.loc[x.index,'year']==y].median()*100:+5.2f}" for y in ("Y1", "Y2", "Y3"))
    print(f"  {tag:<34} hold {k:>2} n={len(x):>4} vs SPY mean {x.mean()*100:+5.2f}% med {x.median()*100:+5.2f}% t{t:+4.1f} win {100*(x>0).mean():2.0f}% | mean/med {fy}")


ini, amd = first(e[e.initial]), first(e[~e.initial])
for name, g, cost in (("NEW 13D, liquid (ADV >= 25M, price >= 5)", ini[(ini.pc >= 5) & (ini.adv20 >= 25e6)], .001),
                      ("NEW 13D, small (ADV 1M to 25M, price >= 2)", ini[(ini.pc >= 2) & (ini.adv20 >= 1e6) & (ini.adv20 < 25e6)], .005),
                      ("NEW 13D, any tradable, entry gap under 5%", ini[(ini.pc >= 2) & (ini.adv20 >= 1e6) & (ini.gap.abs() < .05)], .005),
                      ("13D AMENDMENT, liquid", amd[(amd.pc >= 5) & (amd.adv20 >= 25e6)], .001),
                      ("13D AMENDMENT, small", amd[(amd.pc >= 2) & (amd.adv20 >= 1e6) & (amd.adv20 < 25e6)], .005)):
    print(f"\n== {name} (cost {cost*100:.2f}%)")
    for k in HOLDS:
        line("long", g, k, cost)
