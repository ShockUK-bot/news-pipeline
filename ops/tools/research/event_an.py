"""Event study, step 2: multi day returns after daily events, market adjusted.
READ ONLY, offline. Usage: event_an.py daily.pkl

Universe point in time: previous close >= 5 and ADV20 (dollars, prior 20
sessions) >= 25M. Entry at the CLOSE of the event day (the event is known by
15:55 ET) and, as a check, at the next OPEN. Excess = stock return minus SPY
over the same span. Hold 1, 3, 5, 10 sessions. t is on daily means (one vote
per day), per year fold. Costs not included: allow about 0.10% round trip.
Limit: today's listed names only (no delisted stocks), so long results on
falling stocks are flattered.
"""
import sys
import numpy as np, pandas as pd

df = pd.read_pickle(sys.argv[1]).sort_values(["sym", "d"]).reset_index(drop=True)
g = df.groupby("sym", sort=False)
df["pc"] = g["c"].shift(1)
df["gap"] = df["o"] / df["pc"] - 1
df["ret0"] = df["c"] / df["pc"] - 1
df["dv"] = df["c"] * df["v"]
df["adv20"] = g["dv"].transform(lambda s: s.shift(1).rolling(20).mean())
df["relvol"] = df["v"] / g["v"].transform(lambda s: s.shift(1).rolling(20).mean())
df["clv"] = (df["c"] - df["l"]) / (df["h"] - df["l"]).replace(0, np.nan)
df["hi252"] = g["h"].transform(lambda s: s.shift(1).rolling(252, min_periods=200).max())
df["ret5"] = df["c"] / g["c"].shift(5) - 1
df["ret60"] = g["c"].shift(1) / g["c"].shift(61) - 1
df["no1"] = g["o"].shift(-1)
spy = df[df.sym == "SPY"].set_index("d")
HOLDS = (1, 3, 5, 10)
for k in HOLDS:
    df[f"f{k}"] = g["c"].shift(-k) / df["c"] - 1
    df[f"fo{k}"] = g["c"].shift(-k) / df["no1"] - 1
    s = (spy["c"].shift(-k) / spy["c"] - 1).rename(f"s{k}")
    so = (spy["c"].shift(-k) / spy["o"].shift(-1) - 1).rename(f"so{k}")
    df = df.join(s, on="d").join(so, on="d")
    df[f"x{k}"] = df[f"f{k}"] - df[f"s{k}"]
    df[f"xo{k}"] = df[f"fo{k}"] - df[f"so{k}"]
u = df[(df.pc >= 5) & (df.adv20 >= 25e6) & (df.sym != "SPY") & df.relvol.notna()].copy()
u = u[u.ret0.abs() < 1.5]                      # bad prints / unadjusted actions
u["fold"] = np.select([u.d < "2024-12-01", u.d < "2025-12-01"], ["Y1", "Y2"], "Y3")
print(f"universe: {u.sym.nunique()} names, {len(u):,} stock days, {u.d.min().date()} to {u.d.max().date()}")


def stat(x, days):
    dm = x.groupby(days).mean().dropna()
    if len(dm) < 20:
        return None
    return x.mean() * 100, dm.mean() / (dm.std(ddof=1) / np.sqrt(len(dm))), (x > 0).mean() * 100


def report(name, m, side=1):
    e = u[m]
    print(f"\n== {name}  (n={len(e):,}, {e.d.nunique()} days, side={'long' if side > 0 else 'short'})")
    print("   hold  | all: mean%   t   win% | " + " | ".join(f"{f}: mean%    t" for f in ("Y1", "Y2", "Y3")) + " | next open entry mean%")
    for k in HOLDS:
        x = (side * e[f"x{k}"]).dropna()
        a = stat(x, e.loc[x.index, "d"])
        if a is None:
            print(f"   {k:>2}d   | too few days"); continue
        parts = []
        for f in ("Y1", "Y2", "Y3"):
            xf = x[e.loc[x.index, "fold"] == f]
            sf = stat(xf, e.loc[xf.index, "d"])
            parts.append(f"{sf[0]:+6.2f} {sf[1]:+5.1f}" if sf else "   n/a      ")
        xo = (side * e[f"xo{k}"]).dropna().mean() * 100
        print(f"   {k:>2}d   |     {a[0]:+6.2f} {a[1]:+5.1f} {a[2]:4.0f} | " + " | ".join(parts) + f" | {xo:+6.2f}")


big = u.relvol >= 2
report("BASELINE all liquid stock days", u.ret0.notna())
report("GAP UP >=4%, relvol>=2, closed strong (clv>=0.7): follow long", (u.gap >= .04) & big & (u.clv >= .7))
report("GAP UP >=4%, relvol>=2, closed weak (clv<=0.3): fade short", (u.gap >= .04) & big & (u.clv <= .3), -1)
report("GAP UP >=8%, relvol>=3: follow long", (u.gap >= .08) & (u.relvol >= 3))
report("GAP DOWN <=-4%, relvol>=2, closed weak (clv<=0.3): follow short", (u.gap <= -.04) & big & (u.clv <= .3), -1)
report("GAP DOWN <=-4%, relvol>=2, closed strong (clv>=0.7): bounce long", (u.gap <= -.04) & big & (u.clv >= .7))
report("GAP DOWN <=-8%, relvol>=3: follow short", (u.gap <= -.08) & (u.relvol >= 3), -1)
report("GAP DOWN <=-8%, relvol>=3: bounce long", (u.gap <= -.08) & (u.relvol >= 3))
report("DAY UP >=6% no gap (|gap|<2%), relvol>=2: follow long", (u.ret0 >= .06) & (u.gap.abs() < .02) & big)
report("DAY DOWN <=-6% no gap, relvol>=2: follow short", (u.ret0 <= -.06) & (u.gap.abs() < .02) & big, -1)
report("NEW 252d HIGH close, relvol>=2, up day: long", (u.c > u.hi252) & big & (u.ret0 > 0))
report("NEW 252d HIGH via gap up >=4%: long", (u.c > u.hi252) & (u.gap >= .04) & big)
report("OVERSOLD 5d <= -15%: bounce long", (u.ret5 <= -.15))
report("GAP UP >=4% strong close AND 60d trend up (ret60>0): long", (u.gap >= .04) & big & (u.clv >= .7) & (u.ret60 > 0))
report("GAP DOWN <=-4% weak close AND 60d trend down: short", (u.gap <= -.04) & big & (u.clv <= .3) & (u.ret60 < 0), -1)
u.to_pickle(sys.argv[1].replace(".pkl", "_events.pkl"))
