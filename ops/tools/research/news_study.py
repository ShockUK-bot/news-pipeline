"""News content study: every analyst thesis on a news item since July 2026,
measured over days against SPY. READ ONLY (one journal SELECT).

Entry: thesis during regular hours (09:30 to 15:55 ET) enters at that day's
close; otherwise at the next session's open. Exit at the close 1, 3, 5, 10
sessions after the entry session. Return is signed by the analyst's direction
and market adjusted. One thesis per ticker, session and direction (the first).
Liquid means previous close >= 5 and ADV20 >= 25M at the entry session.
Usage: news_study.py daily.pkl
"""
import os, re, sys
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd, psycopg

ET = ZoneInfo("America/New_York")
raw = pd.read_pickle(sys.argv[1]).sort_values(["sym", "d"]).reset_index(drop=True)
raw["dv"] = raw.c * raw.v
raw["adv20"] = raw.groupby("sym", sort=False)["dv"].transform(lambda s: s.shift(1).rolling(20).mean())
raw["pc"] = raw.groupby("sym", sort=False)["c"].shift(1)
B = {s: g.reset_index(drop=True) for s, g in raw.groupby("sym", sort=False)}
spy = B["SPY"]; spy_i = {d: i for i, d in enumerate(spy.d)}
days = list(spy.d)

CLASSES = [
    ("offering", r"public offering|offering of|registered direct|private placement|at[- ]the[- ]market|convertible (senior )?notes|reverse (stock )?split"),
    ("guidance", r"guidance|outlook|raises (fy|full|q\d)|lowers|cuts (fy|full|forecast)|reaffirm|preliminary"),
    ("earnings", r"\bq[1-4]\b|quarter(ly)? results|earnings|\beps\b|fiscal (20\d\d|year)|financial results"),
    ("m&a", r"acqui|merger|to be acquired|takeover|buyout|tender offer|13d|strategic alternatives"),
    ("rating", r"upgrade|downgrade|price target|initiates|reiterates|maintains|overweight|underweight|outperform"),
    ("clinical", r"\bfda\b|phase [123i]|clinical|trial|topline|approval|pdufa"),
    ("contract", r"contract|award|order from|partnership|collaboration|agreement with|selected by"),
    ("buyback", r"repurchase|buyback|dividend"),
    ("insider", r"form 4|insider|stake|\b13g\b"),
]


def cls(h):
    h = (h or "").lower()
    for name, pat in CLASSES:
        if re.search(pat, h):
            return name
    return "other"


with psycopg.connect(os.environ["PIPELINE_DSN"]) as conn:
    rows = conn.execute("""
        SELECT d.ts, d.ticker, coalesce(d.payload->>'origin','news') origin,
               d.payload->'thesis'->>'direction' direction,
               (d.payload->'thesis'->>'confidence')::float conf,
               (d.payload->'thesis'->>'magnitude_est')::float mag,
               d.payload->'thesis'->>'horizon' horizon,
               n.source, n.headline
        FROM journal.decisions d
        LEFT JOIN LATERAL (SELECT source, headline FROM news.news_items n
                           WHERE n.item_id = d.item_id ORDER BY revision DESC LIMIT 1) n ON true
        WHERE d.stage='ANALYST' AND d.action='THESIS'
          AND coalesce(d.payload->>'origin','news') IN ('news','eh_shadow')
          AND d.payload->'thesis'->>'direction' IN ('up','down')
        ORDER BY d.ts""").fetchall()
t = pd.DataFrame(rows, columns=["ts", "sym", "origin", "direction", "conf", "mag", "horizon", "source", "headline"])
t["et"] = pd.to_datetime(t.ts, utc=True).dt.tz_convert(ET)
HOLDS = (0, 1, 3, 5, 10)
out = []
for r in t.itertuples():
    b = B.get(r.sym)
    if b is None:
        continue
    day = pd.Timestamp(r.et.date()); hm = r.et.hour * 60 + r.et.minute
    in_rth = day in spy_i and 570 <= hm < 955
    si = spy_i.get(day)
    if in_rth:
        ei, use_open = si, False
    else:
        nxt = [i for i, d in enumerate(days) if (d > day) or (d == day and hm < 570)]
        if not nxt:
            continue
        ei, use_open = nxt[0], True
    ed = days[ei]
    m = b.index[b.d == ed]
    if len(m) == 0:
        continue
    bi = int(m[0])
    entry = b.o[bi] if use_open else b.c[bi]
    sentry = spy.o[ei] if use_open else spy.c[ei]
    if not entry or pd.isna(b.pc[bi]):
        continue
    rec = dict(sym=r.sym, d=ed, origin=r.origin, direction=r.direction, conf=r.conf, mag=r.mag, horizon=r.horizon,
               source=r.source or "?", cls=cls(r.headline), rth=in_rth, month=str(ed)[:7],
               liquid=bool(b.pc[bi] >= 5 and b.adv20[bi] >= 25e6))
    sign = 1 if r.direction == "up" else -1
    for k in HOLDS:
        if use_open is False and k == 0:
            rec["x0"] = np.nan; continue
        if bi + k < len(b) and ei + k < len(spy) and b.d[bi + k] == days[ei + k]:
            rec[f"x{k}"] = sign * ((b.c[bi + k] / entry - 1) - (spy.c[ei + k] / sentry - 1))
        else:
            rec[f"x{k}"] = np.nan
    out.append(rec)
e = pd.DataFrame(out).drop_duplicates(["sym", "d", "direction"])
print(f"theses {len(t):,}; with prices, one per ticker, session and direction: {len(e):,}; liquid: {e.liquid.sum():,}; "
      f"{e.d.min().date()} to {e.d.max().date()}")


def w(x):
    lo, hi = x.quantile([.01, .99]); return x.clip(lo, hi)


def row(tag, g):
    parts = []
    for k in (1, 3, 5, 10):
        x = g[f"x{k}"].dropna()
        if len(x) < 40:
            parts.append("      n/a        "); continue
        dm = w(x).groupby(g.loc[x.index, "d"]).mean()
        tt = dm.mean() / (dm.std(ddof=1) / np.sqrt(len(dm))) if len(dm) > 15 else float("nan")
        parts.append(f"{w(x).mean()*100:+5.2f}% t{tt:+4.1f} {100*(x>0).mean():2.0f}%")
    print(f"  {tag:<34} n={len(g):>5} | " + " | ".join(parts))


def table(title, g, col):
    print(f"\n== {title}   (columns: hold 1d | 3d | 5d | 10d; mean with the call vs SPY, t, percent right)")
    for v, gg in sorted(g.groupby(col), key=lambda p: -len(p[1])):
        if len(gg) >= 60:
            row(str(v), gg)


L = e[e.liquid]
print("\n== ALL (liquid names)"); row("all calls", L); row("up calls", L[L.direction == "up"]); row("down calls", L[L.direction == "down"])
print("\n== ALL (illiquid names)"); I = e[~e.liquid]; row("up calls", I[I.direction == "up"]); row("down calls", I[I.direction == "down"])
for d in ("up", "down"):
    g = L[L.direction == d]
    table(f"{d.upper()} calls by headline class, liquid", g, "cls")
    table(f"{d.upper()} calls by source, liquid", g, "source")
    table(f"{d.upper()} calls by confidence, liquid", g, "conf")
    table(f"{d.upper()} calls by month, liquid", g, "month")
    table(f"{d.upper()} calls by session (True = regular hours), liquid", g, "rth")
e.to_pickle(sys.argv[1].replace("daily.pkl", "news_theses.pkl"))
