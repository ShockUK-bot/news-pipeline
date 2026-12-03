"""Earnings test, step 2: drift after earnings results and guidance, read from
structured Benzinga headlines (no model). READ ONLY.

Facts parsed per headline: EPS beat / miss / inline, sales surprise percent,
guidance raised / lowered, or "Sees ... vs ... Est" against the estimate.
One event per ticker and reaction session (the first session that can trade
the news: same day if published before 15:55 ET in regular hours, else next).
Entries: A = reaction session OPEN (only for news outside regular hours),
B = reaction session CLOSE. Exit at the close 1, 3, 5, 10, 20 sessions after
the reaction session. Returns against SPY. Liquid: previous close >= 5 and
ADV20 >= 25M. t on daily means.
Usage: earn_an.py daily.pkl [hist.jsonl]   (also reads news.news_items)
"""
import json, os, re, sys
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd, psycopg

ET = ZoneInfo("America/New_York")
NUM = r"\(?\$?\(?([\d,]+(?:\.\d+)?)\)?([KMB])?\)?"
EPS = re.compile(r"\b(?:Q[1-4]|H[12]|FY\d*|\d{4})\b.*?\bEPS\s+(\(?\$?\(?[\d,.]+\)?)\s*,?\s*(Beats|Misses|Inline|In-Line)", re.I)
SALES = re.compile(r"Sales\s+\$([\d,.]+)([KMB])\s+(Beat|Miss|Inline)\w*\s*\$?([\d,.]+)?([KMB])?", re.I)
GUIDE = re.compile(r"\b(Raises|Lowers|Cuts)\b.*\b(Guidance|Outlook|Forecast)\b", re.I)
SEES = re.compile(r"Sees\s+(?:Q[1-4]|FY\d*)\s+(?:Adj\.?\s+|GAAP\s+)?(EPS|Sales)\s+(\(?\$?\(?[\d,.]+\)?)([KMB])?(?:-\(?\$?\(?([\d,.]+)\)?([KMB])?)?\s+vs\s+(\(?\$?\(?[\d,.]+\)?)([KMB])?\s+Est", re.I)
MULT = {"K": 1e3, "M": 1e6, "B": 1e9, None: 1.0, "": 1.0}


def num(s, unit=None):
    neg = "(" in s
    v = float(re.sub(r"[^\d.]", "", s)) * MULT[(unit or "").upper() or None]
    return -v if neg else v


def parse(h):
    out = {}
    m = EPS.search(h)
    if m:
        out["eps"] = {"beats": 1, "misses": -1}.get(m.group(2).lower(), 0)
    m = SALES.search(h)
    if m:
        out["sales"] = {"beat": 1, "miss": -1}.get(m.group(3).lower(), 0)
        if m.group(4):
            a, e = num(m.group(1), m.group(2)), num(m.group(4), m.group(5) or m.group(2))
            if e > 0:
                out["sales_surp"] = a / e - 1
    m = GUIDE.search(h)
    if m:
        out["guide"] = 1 if m.group(1).lower() == "raises" else -1
    m = SEES.search(h)
    if m:
        lo = num(m.group(2), m.group(3)); hi = num(m.group(4), m.group(5) or m.group(3)) if m.group(4) else lo
        if m.group(4) and "(" in m.group(2):
            hi = -abs(hi)
        est = num(m.group(6), m.group(7) or m.group(3)); mid = (lo + hi) / 2
        if abs(est) > 1e-9:
            d = (mid - est) / abs(est)
            out["sees"] = 1 if d > 0.01 else (-1 if d < -0.01 else 0)
    return out


rows = []
with psycopg.connect(os.environ["PIPELINE_DSN"]) as conn:
    for ts, syms, h in conn.execute("SELECT published_ts, symbols, headline FROM news.news_items "
                                    "WHERE source='alpaca_benzinga' AND revision=1 AND cardinality(symbols)=1"):
        rows.append((ts, syms[0], h))
if len(sys.argv) > 2:
    for line in open(sys.argv[2]):
        it = json.loads(line)
        if len(it["symbols"]) == 1:
            rows.append((pd.Timestamp(it["ts"]), it["symbols"][0], it["headline"]))
raw = pd.read_pickle(sys.argv[1]).sort_values(["sym", "d"]).reset_index(drop=True)
raw["dv"] = raw.c * raw.v
g0 = raw.groupby("sym", sort=False)
raw["adv20"] = g0["dv"].transform(lambda s: s.shift(1).rolling(20).mean())
raw["pc"] = g0["c"].shift(1)
B = {s: g.reset_index(drop=True) for s, g in raw.groupby("sym", sort=False)}
spy = B["SPY"]; days = list(spy.d); spy_i = {d: i for i, d in enumerate(days)}
dayarr = np.array(days, dtype="datetime64[ns]")

ev = {}
for ts, sym, h in rows:
    f = parse(h or "")
    if not f or sym not in B:
        continue
    et = pd.Timestamp(ts).tz_convert(ET) if pd.Timestamp(ts).tzinfo else pd.Timestamp(ts, tz="UTC").tz_convert(ET)
    day = np.datetime64(pd.Timestamp(et.date())); hm = et.hour * 60 + et.minute
    i = int(np.searchsorted(dayarr, day))
    if i >= len(days):
        continue
    same = days[i] == pd.Timestamp(et.date())
    if same and hm >= 955:
        i += 1; pre = True                      # after the close: next session reacts
    elif same and hm >= 570:
        pre = False                             # inside regular hours
    else:
        pre = True                              # before the open, weekend or holiday
    if i >= len(days):
        continue
    e = ev.setdefault((sym, days[i]), {"pre": pre})
    e["pre"] = e["pre"] and pre
    for k, v in f.items():
        e.setdefault(k, v)

HOLDS = (1, 3, 5, 10, 20)
out = []
for (sym, d), f in ev.items():
    b = B[sym]; m = b.index[b.d == d]
    if len(m) == 0:
        continue
    bi = int(m[0]); si = spy_i[d]
    if pd.isna(b.pc[bi]) or pd.isna(b.adv20[bi]):
        continue
    rec = {"sym": sym, "d": d, **f, "liquid": bool(b.pc[bi] >= 5 and b.adv20[bi] >= 25e6),
           "react": (b.c[bi] / b.pc[bi] - 1) - (spy.c[si] / spy.c[si - 1] - 1) if si > 0 else np.nan,
           "gap": b.o[bi] / b.pc[bi] - 1}
    for k in HOLDS:
        ok = bi + k < len(b) and si + k < len(days) and b.d[bi + k] == days[si + k]
        rec[f"b{k}"] = (b.c[bi + k] / b.c[bi] - 1) - (spy.c[si + k] / spy.c[si] - 1) if ok else np.nan
        rec[f"a{k}"] = (b.c[bi + k] / b.o[bi] - 1) - (spy.c[si + k] / spy.o[si] - 1) if ok and f["pre"] else np.nan
    rec["a0"] = (b.c[bi] / b.o[bi] - 1) - (spy.c[si] / spy.o[si] - 1) if f["pre"] else np.nan
    out.append(rec)
e = pd.DataFrame(out)
for c in ("eps", "sales", "guide", "sees", "sales_surp"):
    if c not in e:
        e[c] = np.nan
e["year"] = np.select([e.d < "2024-12-01", e.d < "2025-12-01"], ["Y1", "Y2"], "Y3")
L = e[e.liquid]
print(f"events {len(e):,} ({e.d.min().date()} to {e.d.max().date()}), liquid {len(L):,}; "
      f"with EPS {L.eps.notna().sum():,}, sales {L.sales.notna().sum():,}, guidance {L.guide.notna().sum():,}, sees {L.sees.notna().sum():,}")


def w(x):
    lo, hi = x.quantile([.01, .99]); return x.clip(lo, hi)


def cell(g, col, side):
    x = (side * g[col]).dropna()
    if len(x) < 40:
        return "      n/a       "
    dm = w(x).groupby(g.loc[x.index, "d"]).mean()
    t = dm.mean() / (dm.std(ddof=1) / np.sqrt(len(dm))) if len(dm) > 15 else float("nan")
    return f"{w(x).mean()*100:+5.2f}% t{t:+4.1f} {100*(x>0).mean():2.0f}%"


def row(tag, g, side=1, pre="b"):
    cols = ([f"{pre}0"] if pre == "a" else []) + [f"{pre}{k}" for k in HOLDS]
    print(f"  {tag:<44} n={len(g):>5} | " + " | ".join(cell(g, c, side) for c in cols))
    if e.year.nunique() > 1:
        for y, gy in g.groupby("year"):
            if len(gy) >= 60:
                print(f"      {y:<40} n={len(gy):>5} | " + " | ".join(cell(gy, c, side) for c in cols))


def block(title, pre):
    hdr = ("day0 | " if pre == "a" else "") + " | ".join(f"{k}d" for k in HOLDS)
    print(f"\n==== {title}   [mean vs SPY, t, percent right; holds: {hdr}]")
    row("EPS beat: long", L[L.eps == 1], 1, pre)
    row("EPS miss: short", L[L.eps == -1], -1, pre)
    row("EPS beat AND sales beat: long", L[(L.eps == 1) & (L.sales == 1)], 1, pre)
    row("EPS miss AND sales miss: short", L[(L.eps == -1) & (L.sales == -1)], -1, pre)
    row("sales surprise >= +5%: long", L[L.sales_surp >= .05], 1, pre)
    row("sales surprise <= -5%: short", L[L.sales_surp <= -.05], -1, pre)
    up = (L.guide == 1) | (L.sees == 1); dn = (L.guide == -1) | (L.sees == -1)
    row("guidance raised or above estimate: long", L[up], 1, pre)
    row("guidance lowered or below estimate: short", L[dn], -1, pre)
    row("beat + beat + guidance up: long", L[(L.eps == 1) & (L.sales == 1) & up], 1, pre)
    row("miss + miss, or any miss + guidance down: short", L[((L.eps == -1) & (L.sales == -1)) | (((L.eps == -1) | (L.sales == -1)) & dn)], -1, pre)
    if pre == "b":
        good = (L.eps == 1) & (L.sales == 1); bad = (L.eps == -1) & (L.sales == -1)
        row("beat + beat AND stock up >=5% on the day: long", L[good & (L.react >= .05)], 1, pre)
        row("beat + beat BUT stock down >=5% on the day: long", L[good & (L.react <= -.05)], 1, pre)
        row("miss + miss AND stock down >=5% on the day: short", L[bad & (L.react <= -.05)], -1, pre)
        row("miss + miss BUT stock up >=5% on the day: short", L[bad & (L.react >= .05)], -1, pre)
        row("guidance up AND stock up >=5%: long", L[up & (L.react >= .05)], 1, pre)
        row("guidance down AND stock down >=5%: short", L[dn & (L.react <= -.05)], -1, pre)


block("ENTRY AT THE REACTION DAY OPEN (news outside regular hours)", "a")
block("ENTRY AT THE REACTION DAY CLOSE (drift after the first day)", "b")
e.to_pickle(sys.argv[1].replace("daily.pkl", "earn_events.pkl"))
