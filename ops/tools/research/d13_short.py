"""Insider and 13D study, step 6: is the fall after a NEW Schedule 13D a
tradeable short? Borrow proxy (Alpaca easy_to_borrow TODAY), listing age,
stops on daily bars, tail. Raw short returns after cost, and against SPY.
Entry at the open (same rule as d13_an.py). READ ONLY.
Usage: d13_short.py daily.pkl edgar_13d.jsonl
"""
import json, os, sys
from zoneinfo import ZoneInfo
import httpx, numpy as np, pandas as pd

ET = ZoneInfo("America/New_York")
H = {"APCA-API-KEY-ID": os.environ["ALPACA_KEY_ID"], "APCA-API-SECRET-KEY": os.environ["ALPACA_SECRET_KEY"]}
r = httpx.get("https://paper-api.alpaca.markets/v2/assets", params={"status": "active", "asset_class": "us_equity"}, headers=H, timeout=60)
etb = {a["symbol"] for a in r.json() if a.get("easy_to_borrow") and a.get("shortable")}
raw = pd.read_pickle(sys.argv[1]).sort_values(["sym", "d"]).reset_index(drop=True)
raw["dv"] = raw.c * raw.v
g0 = raw.groupby("sym", sort=False)
raw["adv20"] = g0["dv"].transform(lambda s: s.shift(1).rolling(20).mean())
raw["pc"] = g0["c"].shift(1)
raw["i"] = g0.cumcount()
raw["ret60"] = raw.pc / g0["c"].shift(61) - 1
bars = {s: g[["o", "h", "l", "c"]].to_numpy(dtype=float) for s, g in raw.groupby("sym", sort=False)}
first_bar = g0["d"].min()
spy = raw[raw.sym == "SPY"].reset_index(drop=True)
days = list(spy.d); dayarr = np.array(days, dtype="datetime64[ns]"); spy_i = {d: i for i, d in enumerate(days)}
key = raw[(raw.sym != "SPY") & raw.adv20.notna() & raw.pc.notna()].set_index(["sym", "d"])
d13 = pd.DataFrame([json.loads(l) for l in open(sys.argv[2])])
d13 = d13[~d13.form.str.contains("/A")]
d13["ts"] = pd.to_datetime(d13.ts, utc=True)
out = []
for r_ in d13.itertuples():
    et = r_.ts.tz_convert(ET)
    i = int(np.searchsorted(dayarr, np.datetime64(pd.Timestamp(et.date()))))
    if i < len(days) and days[i] == pd.Timestamp(et.date()) and et.hour * 60 + et.minute >= 570:
        i += 1
    if i < len(days) and (r_.sym, days[i]) in key.index:
        row = key.loc[(r_.sym, days[i])]
        if row.pc >= 5 and row.adv20 >= 25e6:
            out.append({"sym": r_.sym, "d": days[i], "i": int(row.i), "adv20": row.adv20, "ret60": row.ret60,
                        "age": (days[i] - first_bar[r_.sym]).days, "etb": r_.sym in etb})
e = pd.DataFrame(out).sort_values(["sym", "d"])
keep, last = [], {}
for idx, s, i in zip(e.index, e.sym, e.i):
    if s not in last or i - last[s] > 20:
        keep.append(idx); last[s] = i
e = e.loc[keep]
e["year"] = np.select([e.d < "2024-12-01", e.d < "2025-12-01"], ["Y1", "Y2"], "Y3")
COST = 0.002


def trade(sym, i, hold, stop):
    b = bars[sym]
    if i + hold >= len(b):
        return None
    entry = b[i, 0]
    if stop:
        lvl = entry * (1 + stop)
        for j in range(i, i + hold + 1):
            if b[j, 1] >= lvl:
                return -(max(lvl, b[j, 0]) / entry - 1) - COST if j > i else -stop - COST
    return -(b[i + hold, 3] / entry - 1) - COST


def run(tag, g, hold=20, stop=None):
    rs, xs, idx = [], [], []
    for r_ in g.itertuples():
        v = trade(r_.sym, r_.i, hold, stop)
        if v is None:
            continue
        si = spy_i[r_.d]
        rs.append(v); xs.append(v + (spy.c[si + hold] / spy.o[si] - 1) if si + hold < len(spy) else np.nan); idx.append(r_.Index)
    if len(rs) < 30:
        print(f"  {tag:<44} n={len(rs):>4} too few"); return
    rs = pd.Series(rs, index=idx); xs = pd.Series(xs, index=idx)
    fy = " ".join(f"{y}:{rs[g.loc[rs.index,'year']==y].mean()*100:+5.1f}/{(g.loc[rs.index,'year']==y).sum()}" for y in ("Y1", "Y2", "Y3"))
    print(f"  {tag:<44} n={len(rs):>4} raw short mean {rs.mean()*100:+5.2f}% med {rs.median()*100:+5.2f}% win {100*(rs>0).mean():2.0f}% "
          f"worst {rs.min()*100:+6.0f}% p5 {rs.quantile(.05)*100:+5.0f}% | vs SPY {xs.mean()*100:+5.2f}% | by year mean/n {fy}")


print(f"new 13D events in liquid names: {len(e)}; easy to borrow today {100*e.etb.mean():.0f}%; listed under 1 year at the event {100*(e.age<365).mean():.0f}% "
      f"(price history starts 2023-10, so age is capped)")
print("\nSHORT at the open after a new 13D, liquid names, cost 0.20%:")
for h in (5, 10, 20, 40, 60):
    run(f"hold {h} sessions, no stop", e, h)
print("\nhold 20 sessions:")
run("easy to borrow today", e[e.etb]); run("NOT easy to borrow today", e[~e.etb])
run("listed under 1 year", e[e.age < 365]); run("listed 1 year or more", e[e.age >= 365])
run("ADV 25M to 100M", e[e.adv20 < 1e8]); run("ADV 100M or more", e[e.adv20 >= 1e8])
run("stock up 30%+ in prior 60 sessions", e[e.ret60 >= .3]); run("stock not up 30% in prior 60 sessions", e[~(e.ret60 >= .3)])
for st in (.15, .25, .40):
    run(f"all, stop {int(st*100)}%", e, 20, st)
    run(f"easy to borrow, stop {int(st*100)}%", e[e.etb], 20, st)
print("\nhold 60 sessions:")
run("easy to borrow today", e[e.etb], 60); run("NOT easy to borrow today", e[~e.etb], 60); run("easy to borrow, stop 40%", e[e.etb], 60, .40)
run("easy to borrow, listed 1 year or more", e[e.etb & (e.age >= 365)], 60)
print("\nsample of events:", ", ".join(f"{r_.sym} {r_.d.date()}" for r_ in e.sample(25, random_state=1).itertuples()))
print("top names by count:", e.sym.value_counts().head(12).to_dict())
