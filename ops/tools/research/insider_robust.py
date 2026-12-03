"""Insider and 13D study, step 4: robustness of the insider purchase long.
No baseline subtraction and no trimming of the mean here: plain return against
SPY and plain absolute return, entry at the open after the filing date, exit
at the close N sessions after the entry session, minus a round trip cost.
Usage: insider_robust.py daily.pkl insider.pkl
"""
import sys
import numpy as np, pandas as pd

raw = pd.read_pickle(sys.argv[1]).sort_values(["sym", "d"]).reset_index(drop=True)
raw["dv"] = raw.c * raw.v
g0 = raw.groupby("sym", sort=False)
raw["adv20"] = g0["dv"].transform(lambda s: s.shift(1).rolling(20).mean())
raw["pc"] = g0["c"].shift(1)
raw["i"] = g0.cumcount()
spy = raw[raw.sym == "SPY"].reset_index(drop=True)
days = list(spy.d); dayarr = np.array(days, dtype="datetime64[ns]")
HOLDS = (5, 10, 20, 40, 60)
for k in HOLDS:
    raw[f"r{k}"] = g0["c"].shift(-k) / raw.o - 1
    s = (spy.c.shift(-k) / spy.o - 1); s.index = spy.d
    raw[f"x{k}"] = raw[f"r{k}"] - raw.d.map(s)
    lo = g0["l"].transform(lambda s_, k=k: s_[::-1].rolling(k + 1, min_periods=1).min()[::-1])
    raw[f"dd{k}"] = lo / raw.o - 1
raw = raw[(raw.sym != "SPY") & raw.adv20.notna() & raw.pc.notna() & ((raw.c / raw.pc - 1).abs() < 1.5)]
key = raw.set_index(["sym", "d"])
ins = pd.read_pickle(sys.argv[2])
ins = ins[(ins.officer | ins.director) & (ins.buy > 0)]
per = ins.groupby(["sym", "d"]).agg(n=("owner", "nunique"), usd=("buy", "sum"), chief=("chief", "max")).reset_index()
out = []
for r in per.itertuples():
    i = int(np.searchsorted(dayarr, np.datetime64(r.d), side="right"))
    if i < len(days) and (r.sym, days[i]) in key.index:
        row = key.loc[(r.sym, days[i])]
        out.append({"sym": r.sym, "d": days[i], "usd": r.usd, "n": r.n, "chief": r.chief,
                    **{c: row[c] for c in ("i", "adv20", "pc", "o", *[f"{p}{k}" for p in "rx" for k in HOLDS], *[f"dd{k}" for k in HOLDS])}})
e = pd.DataFrame(out).sort_values(["sym", "d"])
keep, last = [], {}
for idx, s, i in zip(e.index, e.sym, e.i):
    if s not in last or i - last[s] > 20:
        keep.append(idx); last[s] = i
e = e.loc[keep]
e["year"] = np.select([e.d < "2024-10-01", e.d < "2025-10-01"], ["Y1", "Y2"], "Y3")


def line(tag, g, k=20, cost=0.005):
    x = (g[f"x{k}"] - cost).dropna(); r = (g.loc[x.index, f"r{k}"] - cost)
    if len(x) < 40:
        print(f"  {tag:<40} n={len(x):>5} too few"); return
    dm = x.clip(*x.quantile([.01, .99])).groupby(g.loc[x.index, "d"]).mean()
    t = dm.mean() / (dm.std(ddof=1) / np.sqrt(len(dm)))
    fy = " ".join(f"{y}:{x[g.loc[x.index,'year']==y].mean()*100:+5.2f}/{x[g.loc[x.index,'year']==y].median()*100:+5.2f}" for y in ("Y1", "Y2", "Y3"))
    dd = g.loc[x.index, f"dd{k}"]
    print(f"  {tag:<40} n={len(x):>5} vs SPY mean {x.mean()*100:+5.2f}% med {x.median()*100:+5.2f}% t{t:+4.1f} win {100*(x>0).mean():2.0f}% | "
          f"absolute mean {r.mean()*100:+5.2f}% med {r.median()*100:+5.2f}% win {100*(r>0).mean():2.0f}% | by year mean/med {fy} | fell >15%: {100*(dd<-.15).mean():2.0f}% worst {r.min()*100:+.0f}%")


small = e[(e.pc >= 2) & (e.adv20 >= 1e6) & (e.adv20 < 25e6)]
liquid = e[(e.pc >= 5) & (e.adv20 >= 25e6)]
print("After a 0.50% round trip cost (small names), entry at the open after the filing date.\n")
print("SMALL tier (previous close >= 2, ADV 1M to 25M), any officer or director purchase, by hold:")
for k in HOLDS:
    line(f"hold {k} sessions", small, k)
print("\nSMALL tier, hold 20 sessions, splits:")
line("ADV 1M to 5M", small[small.adv20 < 5e6]); line("ADV 5M to 25M", small[small.adv20 >= 5e6])
line("price under 5", small[small.pc < 5]); line("price 5 or more", small[small.pc >= 5])
line("purchase under $25k", small[small.usd < 25e3]); line("purchase $25k to $100k", small[(small.usd >= 25e3) & (small.usd < 1e5)])
line("purchase $100k or more", small[small.usd >= 1e5]); line("CEO, CFO or president", small[small.chief])
line("2+ insiders same day", small[small.n >= 2])
line("price >= 5 and ADV 5M to 25M", small[(small.pc >= 5) & (small.adv20 >= 5e6)])
print("\nLIQUID tier (cost 0.10%), by hold:")
for k in HOLDS:
    line(f"hold {k} sessions", liquid, k, cost=0.001)
print("\nEvents per month, small tier:", round(len(small) / 30, 1), "| distinct names:", small.sym.nunique())
small.to_pickle(sys.argv[1].replace("daily.pkl", "insider_small.pkl"))
