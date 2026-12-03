"""Insider and 13D study, step 3: returns after insider purchases, insider
sales and new 13D stakes. READ ONLY, offline.

Insider events come from Form 4 filing DATES (no time of day), so the entry is
the OPEN of the first session after the filing date. 13D entries use the
acceptance time: that day's open when accepted before 09:30 ET on a session
day, else the next session's open. Exit at the close 1, 3, 5, 10, 20, 40, 60
sessions after the entry session. Returns against SPY; each tier's own
baseline (all stock days in the tier, same holds) is printed so the drift of
small stocks against SPY can be subtracted. t on daily means. First event per
name per 20 sessions.
Tiers: liquid = previous close >= 5 and ADV20 >= 25M; small = previous close
>= 2 and ADV20 between 1M and 25M.
Usage: insider_an.py daily.pkl insider.pkl [edgar_13d.jsonl]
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
raw["ret60"] = raw.pc / g0["c"].shift(61) - 1
raw["i"] = g0.cumcount()
spy = raw[raw.sym == "SPY"].reset_index(drop=True)
days = list(spy.d); dayarr = np.array(days, dtype="datetime64[ns]")
HOLDS = (1, 3, 5, 10, 20, 40, 60)
for k in HOLDS:
    raw[f"x{k}"] = g0["c"].shift(-k) / raw.o - 1
    s = (spy.c.shift(-k) / spy.o - 1); s.index = spy.d
    raw[f"x{k}"] = raw[f"x{k}"] - raw.d.map(s)
raw = raw[(raw.sym != "SPY") & raw.adv20.notna() & raw.pc.notna()]
raw = raw[(raw.c / raw.pc - 1).abs() < 1.5]
raw["tier"] = np.select([(raw.pc >= 5) & (raw.adv20 >= 25e6), (raw.pc >= 2) & (raw.adv20 >= 1e6) & (raw.adv20 < 25e6)],
                        ["liquid", "small"], "none")
raw = raw[raw.tier != "none"]
key = raw.set_index(["sym", "d"])


def w(x):
    lo, hi = x.quantile([.01, .99]); return x.clip(lo, hi)


BASE = {t: {k: w(g[f"x{k}"].dropna()).mean() for k in HOLDS} for t, g in raw.groupby("tier")}


def entries(ev, time_aware=False):
    """ev: DataFrame sym, d (filing date or timestamp) -> rows of raw at the entry session."""
    out = []
    for r in ev.itertuples():
        if time_aware:
            et = r.d.tz_convert(ET); day = np.datetime64(pd.Timestamp(et.date()))
            i = int(np.searchsorted(dayarr, day))
            if i < len(days) and days[i] == pd.Timestamp(et.date()) and et.hour * 60 + et.minute >= 570:
                i += 1
        else:
            i = int(np.searchsorted(dayarr, np.datetime64(r.d), side="right"))
        if i >= len(days) or (r.sym, days[i]) not in key.index:
            continue
        row = key.loc[(r.sym, days[i])]
        out.append({"sym": r.sym, "d": days[i], **{c: row[c] for c in ("tier", "i", "ret60", "adv20", *[f"x{k}" for k in HOLDS])},
                    **{c: getattr(r, c) for c in ev.columns if c not in ("sym", "d")}})
    e = pd.DataFrame(out).sort_values(["sym", "d"])
    keep, last = [], {}
    for idx, s, i in zip(e.index, e.sym, e.i):
        if s not in last or i - last[s] > 20:
            keep.append(idx); last[s] = i
    e = e.loc[keep]
    e["year"] = np.select([e.d < "2024-10-01", e.d < "2025-10-01"], ["Y1", "Y2"], "Y3")
    return e


def cell(g, k, side, base):
    x = (side * (g[f"x{k}"] - base[k])).dropna()
    if len(x) < 40:
        return "     n/a      "
    dm = w(x).groupby(g.loc[x.index, "d"]).mean()
    t = dm.mean() / (dm.std(ddof=1) / np.sqrt(len(dm))) if len(dm) > 15 else float("nan")
    return f"{w(x).mean()*100:+5.2f} t{t:+4.1f} {100*(x>0).mean():2.0f}%"


def row(tag, g, tier, side=1, years=True):
    g = g[g.tier == tier]; b = BASE[tier]
    print(f"  {tag:<44} n={len(g):>5} | " + " | ".join(cell(g, k, side, b) for k in HOLDS))
    if years and len(g) >= 200:
        for y, gy in g.groupby("year"):
            print(f"      {y:<40} n={len(gy):>5} | " + " | ".join(cell(gy, k, side, b) for k in HOLDS))


print("Returns are percent vs SPY MINUS the tier baseline; t on daily means; percent of trades above baseline.")
print("holds: " + " | ".join(f"{k}d" for k in HOLDS))
for t in BASE:
    print(f"baseline {t}: " + " ".join(f"{k}d {BASE[t][k]*100:+.2f}" for k in HOLDS))

ins = pd.read_pickle(sys.argv[2])
ins = ins[ins.officer | ins.director]                       # drop pure 10 percent holders (funds)
b = ins[ins.buy > 0]
per = b.groupby(["sym", "d"]).agg(n=("owner", "nunique"), usd=("buy", "sum"), chief=("chief", "max")).reset_index()
# cluster: distinct insiders buying in the 10 calendar days ending on d
b2 = b.sort_values("d")
cl = []
for s, g in b2.groupby("sym"):
    ds = g.d.values; ow = g.owner.values
    for d in np.unique(ds):
        m = (ds <= d) & (ds > d - np.timedelta64(10, "D"))
        cl.append((s, pd.Timestamp(d), len(set(ow[m])), g.buy.values[m].sum()))
cl = pd.DataFrame(cl, columns=["sym", "d", "n10", "usd10"])
per = per.merge(cl, on=["sym", "d"])
eb = entries(per)
print(f"\ninsider purchase events with prices (first per name per 20 sessions): {len(eb):,}; tiers {eb.tier.value_counts().to_dict()}")
for tier in ("liquid", "small"):
    print(f"\n==== INSIDER PURCHASES, {tier} tier, LONG")
    row("any officer or director purchase", eb, tier)
    row("purchase >= $100k", eb[eb.usd >= 1e5], tier)
    row("purchase >= $500k", eb[eb.usd >= 5e5], tier)
    row("CEO, CFO or president buys >= $50k", eb[eb.chief & (eb.usd >= 5e4)], tier)
    row("cluster: 2+ insiders in 10 days", eb[eb.n10 >= 2], tier)
    row("cluster: 3+ insiders in 10 days", eb[eb.n10 >= 3], tier)
    row("cluster 2+ and >= $250k in 10 days", eb[(eb.n10 >= 2) & (eb.usd10 >= 2.5e5)], tier)
    row(">= $100k after a 20% fall in 60 sessions", eb[(eb.usd >= 1e5) & (eb.ret60 <= -.2)], tier)
    row(">= $100k with the stock up in 60 sessions", eb[(eb.usd >= 1e5) & (eb.ret60 > 0)], tier)

s_ = ins[(ins.sell > 0) & ~ins.plan]
pers = s_.groupby(["sym", "d"]).agg(n=("owner", "nunique"), usd=("sell", "sum"), chief=("chief", "max")).reset_index()
es = entries(pers)
for tier in ("liquid", "small"):
    print(f"\n==== INSIDER SALES (not under a 10b5-1 plan), {tier} tier, SHORT")
    row("any sale >= $1M", es[es.usd >= 1e6], tier, -1)
    row("3+ insiders sell the same day", es[es.n >= 3], tier, -1)
    row("CEO, CFO or president sells >= $1M", es[es.chief & (es.usd >= 1e6)], tier, -1)

if len(sys.argv) > 3:
    rows = [json.loads(l) for l in open(sys.argv[3])]
    d13 = pd.DataFrame(rows)
    d13["d"] = pd.to_datetime(d13.ts, utc=True)
    d13["initial"] = ~d13.form.str.contains("/A")
    e13 = entries(d13[d13.initial][["sym", "d"]], time_aware=True)
    ea = entries(d13[~d13.initial][["sym", "d"]], time_aware=True)
    print(f"\n13D filings: initial {d13.initial.sum():,}, amended {(~d13.initial).sum():,}; with prices initial {len(e13):,}")
    for tier in ("liquid", "small"):
        print(f"\n==== SCHEDULE 13D, {tier} tier, LONG")
        row("new 13D stake (initial filing)", e13, tier)
        row("new 13D after a 20% fall in 60 sessions", e13[e13.ret60 <= -.2], tier)
        row("13D amendment", ea, tier, years=False)
