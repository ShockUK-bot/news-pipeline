"""Event study, step 3: robustness of the short side findings from event_an.py.
First event per name per 10 sessions, returns winsorised at 1/99 percent, raw
and market adjusted, medians, liquidity buckets, worst adverse move in the hold.
Usage: event_robust.py daily_events.pkl
"""
import sys
import numpy as np, pandas as pd

u = pd.read_pickle(sys.argv[1]).sort_values(["sym", "d"])
g = u.groupby("sym", sort=False)
# worst move against a short over the next 10 sessions (highest high vs entry close)
hmax = g["h"].transform(lambda s: s[::-1].rolling(10, min_periods=1).max()[::-1].shift(-1))
u["mae10"] = hmax / u["c"] - 1
u["idx"] = g.cumcount()


def first_only(e, gap=10):
    keep, last = [], {}
    for i, (s, k) in zip(e.index, zip(e.sym, e.idx)):
        if s not in last or k - last[s] > gap:
            keep.append(i); last[s] = k
    return e.loc[keep]


def w(x):
    lo, hi = x.quantile([.01, .99]); return x.clip(lo, hi)


def line(tag, e, k=10):
    x = (-e[f"x{k}"]).dropna(); r = (-e.loc[x.index, f"f{k}"])
    dm = w(x).groupby(e.loc[x.index, "d"]).mean()
    t = dm.mean() / (dm.std(ddof=1) / np.sqrt(len(dm))) if len(dm) > 20 else float("nan")
    fy = " ".join(f"{f}:{w(x)[e.loc[x.index,'fold']==f].mean()*100:+5.2f}" for f in ("Y1", "Y2", "Y3"))
    mae = e.loc[x.index, "mae10"]
    print(f"{tag:<46} n={len(x):>5} adj {w(x).mean()*100:+5.2f}% med {x.median()*100:+5.2f}% t {t:+4.1f} win {100*(x>0).mean():3.0f}% "
          f"raw {w(r).mean()*100:+5.2f}% | {fy} | against >15%: {100*(mae>.15).mean():3.0f}% >30%: {100*(mae>.30).mean():3.0f}%")


big = u.relvol >= 2
sets = {
    "A gap up >=8%, relvol>=3": (u.gap >= .08) & (u.relvol >= 3),
    "B gap up >=4%, relvol>=2, weak close": (u.gap >= .04) & big & (u.clv <= .3),
    "C gap up >=8%, relvol>=3, weak close": (u.gap >= .08) & (u.relvol >= 3) & (u.clv <= .3),
    "D gap up >=8%, relvol>=3, strong close": (u.gap >= .08) & (u.relvol >= 3) & (u.clv >= .7),
    "E gap up >=15%, relvol>=3": (u.gap >= .15) & (u.relvol >= 3),
    "F day up >=15% any, relvol>=3": (u.ret0 >= .15) & (u.relvol >= 3),
    "G 5d <= -15% (falling knife)": (u.ret5 <= -.15),
}
print("SHORT at the event day close, hold 10 sessions, first event per name per 10 sessions\n")
for name, m in sets.items():
    e = first_only(u[m]); line(name, e)
    for lab, mm in (("  ADV 25M to 100M", e.adv20 < 1e8), ("  ADV 100M to 1B", (e.adv20 >= 1e8) & (e.adv20 < 1e9)), ("  ADV over 1B", e.adv20 >= 1e9)):
        if mm.sum() > 60:
            line(lab, e[mm])
print("\nSet A by hold length:")
e = first_only(u[sets["A gap up >=8%, relvol>=3"]])
for k in (1, 3, 5, 10):
    line(f"  hold {k}d", e, k)
