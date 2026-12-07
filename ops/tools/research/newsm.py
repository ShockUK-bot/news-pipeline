"""Movers and news timing (study M) and scorecard (study S).

Spec: docs/design_news-timing-and-scorecard-spec-2026-12-07.md. READ ONLY:
SELECT on a read only connection, price files on disk, one paged GET of the
Alpaca news API for the feed check. No orders, no model call, nothing written
outside the output folder.

Usage:
  newsm.py feedcheck OUT_DIR            (section 1.2)
  newsm.py build OUT_DIR                (sections 3 and 4: days.pkl, signals.pkl)
  newsm.py report OUT_DIR PASSED.json   (tables of sections 3, 4, 5 as markdown)
"""
import ast, json, os, re, sys
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd

ET = ZoneInfo("America/New_York")
DAILY = "/home/trader/research/combo/daily.pkl"
ASSETS = "/home/trader/research/combo/assets.json"
M30 = "/home/trader/research/combo4h/m30"
DISC = ("2026-08-03", "2026-10-30")
CHECK = ("2026-11-02", "2026-11-27")
LAST_BAR_DAY = "2026-12-04"
EARLY_CLOSE = {"2026-11-27": 13 * 60}       # regular session ends 13:00 New York
COST = 0.001
OPEN_HM, CLOSE_HM, LAST_HM = 570, 960, 930

MOVER = [r"shares are trading", r"stock is trading", r"shares of .* are", r"why .* (shares|stock) (is|are)",
         r"what's going on with", r"what's happening with", r"movers", r"gainers", r"losers",
         r"moving (higher|lower)", r"trading (higher|lower)", r"stocks? (to watch|moving)",
         r"52.week (high|low)", r"hits? new (high|low)"]
MOVER_RE = re.compile("|".join(f"(?:{p})" for p in MOVER))


def is_mover(headline):
    return bool(MOVER_RE.search((headline or "").lower()))


def period(day):
    """'D' discovery, 'C' check, None outside both. day is 'YYYY-MM-DD'."""
    if DISC[0] <= day <= DISC[1]:
        return "D"
    if CHECK[0] <= day <= CHECK[1]:
        return "C"
    return None


def tier(adv):
    return "25-100M" if adv < 100e6 else ("100M-1B" if adv <= 1e9 else ">1B")


def session_close_hm(day):
    return EARLY_CLOSE.get(day, CLOSE_HM)


def move_bar(closes, pc, close):
    """Index of the first bar whose close is at least half of the day's final
    move away from the previous close, in the day's direction. If none does
    (the move came in the closing print), the last bar."""
    final = close / pc - 1
    sign = 1 if final >= 0 else -1
    for i, c in enumerate(closes):
        if sign * (c / pc - 1) >= 0.5 * abs(final):
            return i
    return len(closes) - 1


def day_class(first_real, has_mover, has_any, open_ts, move_start):
    """Class of a day (section 3). Times are comparable numbers."""
    if first_real is not None:
        if first_real < open_ts:
            return "A"
        return "B" if first_real < move_start else "C"
    if has_mover:
        return "D"
    return "D" if has_any else "E"


def find_signal(hm, c, pc):
    """First bar ending 10:00 to 15:00 whose close is 4 percent or more from
    the previous close. Returns (index, +1 or -1) or None."""
    for i in range(len(hm)):
        end = hm[i] + 30
        if 600 <= end <= 900 and abs(c[i] / pc - 1) >= 0.04:
            return i, (1 if c[i] > pc else -1)
    return None


def trades_for_name(sb, elig, sess_days, spy_open):
    """Part 2 signals and both exits for one name.

    sb: dict of arrays si (session index), hm, o, h, l, c, sorted in time, only
        bars inside the regular session. elig: {session index: previous close}
        for the sessions on which the name is liquid and inside discovery or
        check. sess_days: list of 'YYYY-MM-DD'. spy_open: {(si, hm): open}.
    """
    si, hm, o, h, l, c = (sb[k] for k in ("si", "hm", "o", "h", "l", "c"))
    out = []
    for s, pc in sorted(elig.items()):
        if period(sess_days[s]) is None:
            continue
        a, b = np.searchsorted(si, s), np.searchsorted(si, s + 1)
        if a == b:
            continue
        sig = find_signal(hm[a:b], c[a:b], pc)
        if sig is None:
            continue
        g = a + sig[0]
        rec = dict(si=s, day=sess_days[s], dirn=sig[1], sig_hm=int(hm[g]), sig_move=float(c[g] / pc - 1))
        e = g + 1
        if e >= b or (s, int(hm[e])) not in spy_open:
            rec["drop"] = "no entry bar"; out.append(rec); continue
        entry = float(o[e]); rec.update(entry_hm=int(hm[e]), entry=entry)
        se = spy_open[(s, int(hm[e]))]
        # day exit: open of the 15:30 bar of the same session
        x = [i for i in range(e + 1, b) if hm[i] == LAST_HM and LAST_HM < session_close_hm(sess_days[s])]
        if x and (s, LAST_HM) in spy_open:
            x = x[0]
            rec.update(ret_day=float(o[x] / entry - 1), spy_day=float(spy_open[(s, LAST_HM)] / se - 1),
                       lo_day=float(l[e:x].min() / entry - 1), hi_day=float(h[e:x].max() / entry - 1))
        # 5d exit: the 09:30 open five sessions later
        s5 = s + 5
        if s5 < len(sess_days) and sess_days[s5] <= LAST_BAR_DAY and (s5, OPEN_HM) in spy_open:
            a5, b5 = np.searchsorted(si, s5), np.searchsorted(si, s5 + 1)
            if a5 < b5 and hm[a5] == OPEN_HM:
                rec.update(ret_5d=float(o[a5] / entry - 1), spy_5d=float(spy_open[(s5, OPEN_HM)] / se - 1),
                           lo_5d=float(l[e:a5].min() / entry - 1), hi_5d=float(h[e:a5].max() / entry - 1))
        out.append(rec)
    return out


# ---------------------------------------------------------------- statistics
def cell_frame(sig, group, mode, leg, ex, etb=True):
    """Trades of one cell. mode 'follow' or 'fade'; leg 'long' or 'short'."""
    side = 1 if leg == "long" else -1
    dirn = side if mode == "follow" else -side
    g = sig[(sig.group == group) & (sig.dirn == dirn) & sig[f"ret_{ex}"].notna()]
    if leg == "short":
        g = g[g.etb == etb]
    g = g.copy()
    g["plain"] = side * g[f"ret_{ex}"] - COST
    g["excess"] = g["plain"] - side * g[f"spy_{ex}"]
    g["adverse"] = (g[f"lo_{ex}"] < -0.05) if side == 1 else (g[f"hi_{ex}"] > 0.05)
    return g


def tstat(x):
    x = np.asarray(x, float)
    if len(x) < 2 or x.std(ddof=1) == 0:
        return float("nan")
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x))))


def summary(g):
    if len(g) == 0:
        return dict(n=0, names=0, sessions=0)
    dm = g.groupby("day").excess.mean()
    return dict(n=len(g), names=g.sym.nunique(), sessions=g.day.nunique(), mean=g.excess.mean(),
                median=g.excess.median(), t=tstat(dm.values), pmean=g.plain.mean(), pmedian=g.plain.median(),
                win=(g.plain > 0).mean(), worst=g.plain.min(), adverse=g.adverse.mean())


def diff_t(g, other):
    a, b = g.groupby("day").excess.mean(), other.groupby("day").excess.mean()
    d = (a - b).dropna()
    return tstat(d.values), len(d)


def pass_lines(g, other):
    """The six lines of the pass mark. Returns (list of bool, detail dict)."""
    D, C, oD, oC = g[g.period == "D"], g[g.period == "C"], other[other.period == "D"], other[other.period == "C"]
    sD, sC = summary(D), summary(C)
    l1 = sD["n"] >= 300 and sD["sessions"] >= 40 and sC["n"] >= 100 and sC["sessions"] >= 12
    l2 = sD["n"] > 0 and sD["mean"] > 0 and sD["median"] > 0
    l3 = sD["n"] > 0 and sD["t"] >= 3.0
    dt, dn = diff_t(D, oD) if len(D) and len(oD) else (float("nan"), 0)
    l4 = len(D) > 0 and len(oD) > 0 and D.excess.mean() > oD.excess.mean() and dt >= 2.0
    top = D.groupby("day").size().sort_values(ascending=False, kind="stable").index[:10]
    rest = D[~D.day.isin(top)]
    med_rest = rest.excess.median() if len(rest) else float("nan")
    l5 = len(rest) > 0 and med_rest > 0
    l6 = (sC["n"] > 0 and sC["mean"] > 0 and sC["median"] > 0 and len(oC) > 0 and C.excess.mean() > oC.excess.mean())
    det = dict(D=sD, C=sC, other_mean_D=oD.excess.mean() if len(oD) else float("nan"), diff_t=dt, diff_days=dn,
               median_less_top10=med_rest, other_mean_C=oC.excess.mean() if len(oC) else float("nan"))
    return [bool(x) for x in (l1, l2, l3, l4, l5, l6)], det


CELLS = [(1, "N", "follow", "long", "day"), (2, "N", "follow", "short", "day"),
         (3, "N", "follow", "long", "5d"), (4, "N", "follow", "short", "5d"),
         (5, "X", "fade", "long", "day"), (6, "X", "fade", "short", "day"),
         (7, "X", "fade", "long", "5d"), (8, "X", "fade", "short", "5d")]


# ---------------------------------------------------------------- data
def load_classes():
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "news_study.py")).read()
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "CLASSES":
            return ast.literal_eval(node.value)
    raise SystemExit("CLASSES not found in news_study.py")


def headline_class(h, classes):
    h = h.lower() if isinstance(h, str) else ""
    for name, pat in classes:
        if re.search(pat, h):
            return name
    return "other"


def connect():
    import psycopg
    conn = psycopg.connect(os.environ["PIPELINE_DSN"], options="-c default_transaction_read_only=on")
    return conn


def ns(ts):
    """tz aware timestamps to int64 nanoseconds UTC."""
    return pd.to_datetime(ts, utc=True).dt.tz_localize(None).astype("datetime64[ns]").astype("int64").values


def et_ns(day, hm):
    t = pd.Timestamp(day).tz_localize(ET) + pd.Timedelta(minutes=hm)
    return int(t.tz_convert("UTC").tz_localize(None).value)


def session_part(t_ns):
    t = pd.Timestamp(t_ns, tz="UTC").tz_convert(ET); hm = t.hour * 60 + t.minute
    if t.weekday() >= 5:
        return "weekend"
    if 240 <= hm < 570:
        return "04:00-09:30"
    if 570 <= hm < 960:
        return "09:30-16:00"
    if 960 <= hm < 1200:
        return "16:00-20:00"
    return "overnight"


def load_all():
    d = pd.read_pickle(DAILY).sort_values(["sym", "d"]).reset_index(drop=True)
    d["dv"] = d.c * d.v
    d["adv20"] = d.groupby("sym", sort=False)["dv"].transform(lambda s: s.shift(1).rolling(20).mean())
    d["pc"] = d.groupby("sym", sort=False)["c"].shift(1)
    d = d[(d.d >= "2026-07-01") & (d.d <= LAST_BAR_DAY)].copy()
    d["day"] = d.d.dt.strftime("%Y-%m-%d")
    spy = d[d.sym == "SPY"].set_index("day")
    sess = [x for x in spy.index if x >= "2026-07-31"]
    sidx = {x: i for i, x in enumerate(sess)}
    assets = json.load(open(ASSETS))
    have = {f[4:-4] for f in os.listdir(M30) if f.startswith("m30_") and f.endswith(".pkl")}
    d = d[d.day.isin(sidx) & d.sym.isin(have) & (d.sym != "SPY")]
    d["liquid"] = (d.pc >= 5) & (d.adv20 >= 25e6)
    return d, spy, sess, sidx, assets


def load_bars(sym, sidx):
    x = pd.read_pickle(f"{M30}/m30_{sym}.pkl")
    x = x[(x.t >= "2026-07-31") & (x.t < "2026-12-05")]
    et = x.t.dt.tz_localize("UTC").dt.tz_convert(ET)
    day = et.dt.strftime("%Y-%m-%d").values; hm = (et.dt.hour * 60 + et.dt.minute).values
    keep = np.array([dd in sidx and OPEN_HM <= m < session_close_hm(dd) for dd, m in zip(day, hm)], bool)
    x = x[keep]
    return dict(si=np.array([sidx[dd] for dd in day[keep]], int), hm=hm[keep].astype(int), o=x.o.values.astype(float),
                h=x.h.values.astype(float), l=x.l.values.astype(float), c=x.c.values.astype(float))


def load_news(conn, source, extra=""):
    rows = conn.execute(f"""SELECT item_id, received_ts, headline, symbols FROM news.news_items
        WHERE source = %s AND revision = 1 {extra}
          AND received_ts >= '2026-07-30 00:00+00' AND received_ts < '2026-12-05 00:00+00'
        ORDER BY received_ts""", (source,)).fetchall()
    n = pd.DataFrame(rows, columns=["item_id", "ts", "headline", "symbols"])
    n["t"] = ns(n.ts)
    n["mover"] = n.headline.map(is_mover) if source == "alpaca_benzinga" else False
    e = n.explode("symbols").rename(columns={"symbols": "sym"}).dropna(subset=["sym"])
    by = {s: g.reset_index(drop=True) for s, g in e.groupby("sym", sort=False)}
    return n, by


def window(g, t0, t1):
    """Rows of a per ticker news frame received in [t0, t1]."""
    if g is None:
        return None
    a, b = np.searchsorted(g.t.values, t0, "left"), np.searchsorted(g.t.values, t1, "right")
    return g.iloc[a:b]


def build(out):
    os.makedirs(out, exist_ok=True)
    d, spy, sess, sidx, assets = load_all()
    conn = connect()
    news, nby = load_news(conn, "alpaca_benzinga")
    _, eby = load_news(conn, "edgar", "AND raw->>'form' IN ('8-K','6-K')")
    tri = dict(conn.execute("""SELECT DISTINCT ON (item_id) item_id, action FROM journal.decisions
        WHERE stage='TRIAGE' AND item_id IS NOT NULL ORDER BY item_id, ts""").fetchall())
    def pairs(where):
        return set(conn.execute(f"SELECT DISTINCT item_id, ticker FROM journal.decisions WHERE {where} AND item_id IS NOT NULL").fetchall())
    thesis = pairs("stage='ANALYST' AND action='THESIS'"); gate = pairs("stage='GATE'"); order = pairs("stage='ORDER'")
    gaps = conn.execute("""SELECT gap_start, coalesce(gap_end, detected_ts) FROM news.ingestion_gaps
        WHERE source='alpaca_benzinga' ORDER BY gap_start""").fetchall()
    conn.close()
    g0 = np.array([pd.Timestamp(a).tz_convert("UTC").tz_localize(None).value for a, _ in gaps])
    g1 = np.array([pd.Timestamp(b).tz_convert("UTC").tz_localize(None).value for _, b in gaps])
    def in_gap(t):
        i = np.searchsorted(g0, t, "right") - 1
        return bool(i >= 0 and t <= g1[i])
    print(f"news items {len(news):,}, mover headlines {int(news.mover.sum()):,}; gaps {len(gaps)}; sessions {len(sess)}", flush=True)

    sb_spy = load_bars("SPY", sidx)
    spy_open = {(int(s), int(m)): float(o) for s, m, o in zip(sb_spy["si"], sb_spy["hm"], sb_spy["o"])}
    spy_close = {(int(s), int(m)): float(c) for s, m, c in zip(sb_spy["si"], sb_spy["hm"], sb_spy["c"])}
    open_ns = {i: et_ns(x, OPEN_HM) for i, x in enumerate(sess)}
    c16_ns = {i: et_ns(x, CLOSE_HM) for i, x in enumerate(sess)}
    json.dump(dict(sess=sess, spy_open=[[k[0], k[1], v] for k, v in spy_open.items()],
                   spy_close=[[k[0], k[1], v] for k, v in spy_close.items()]), open(f"{out}/spy.json", "w"))

    days, sigs, drops = [], [], {}
    liq = d[d.liquid & d.day.map(lambda x: period(x) is not None)]
    names = sorted(liq.sym.unique())
    for k, sym in enumerate(names):
        rows = liq[liq.sym == sym]
        sb = load_bars(sym, sidx)
        nb, eb = nby.get(sym), eby.get(sym)
        etb = bool(assets.get(sym, {}).get("easy_to_borrow", False))
        elig = {}
        for r in rows.itertuples():
            s = sidx[r.day]; elig[s] = float(r.pc)
            sp = spy.loc[r.day]; adj = (r.c / r.pc - 1) - (sp.c / sp.pc - 1)
            if abs(adj) < 0.05:
                continue
            a, b = np.searchsorted(sb["si"], s), np.searchsorted(sb["si"], s + 1)
            if a == b:
                drops["day without bars"] = drops.get("day without bars", 0) + 1; continue
            mb = move_bar(sb["c"][a:b], r.pc, r.c); mhm = int(sb["hm"][a + mb]); mstart = et_ns(r.day, mhm)
            t0, t1 = c16_ns[s - 1], c16_ns[s]
            rec = dict(sym=sym, day=r.day, si=s, period=period(r.day), up=bool(adj > 0), adj=float(adj), raw=float(r.c / r.pc - 1),
                       tier=tier(r.adv20), gap_share=float((r.o / r.pc - 1) / (r.c / r.pc - 1)) if r.c != r.pc else np.nan,
                       move_hm=mhm, silence=in_gap(mstart))
            for tag, by in (("b", nb), ("e", eb)):
                w = window(by, t0, t1)
                real = w[~w.mover] if w is not None else None
                first = real.iloc[0] if real is not None and len(real) else None
                cl = day_class(None if first is None else int(first.t), bool(w is not None and w.mover.any()),
                               bool(w is not None and len(w)), open_ns[s], mstart)
                rec[f"class_{tag}"] = cl
                if tag == "e":
                    continue
                rec.update(item_id=None, headline=None, recv=None, triage=None, thesis=False, gate=False, order=False, togo=np.nan)
                if first is not None:
                    rec.update(item_id=first.item_id, headline=first.headline, recv=int(first.t),
                               triage=tri.get(first.item_id, "never sent"), thesis=(first.item_id, sym) in thesis,
                               gate=(first.item_id, sym) in gate, order=(first.item_id, sym) in order)
                    if cl == "A":
                        rec["togo"] = float((r.c - r.o) / (r.c - r.pc))
                    elif cl == "B":
                        j = [i for i in range(a, b) if et_ns(r.day, int(sb["hm"][i])) > int(first.t)]
                        if j:
                            rec["togo"] = float((r.c - sb["o"][j[0]]) / (r.c - r.pc))
            days.append(rec)
        for t in trades_for_name(sb, elig, sess, spy_open):
            if "drop" in t:
                drops[t["drop"]] = drops.get(t["drop"], 0) + 1; continue
            s = t["si"]; row = rows[rows.day == t["day"]].iloc[0]
            w = window(nb, c16_ns[s - 1], et_ns(t["day"], t["sig_hm"] + 30))
            real = w[~w.mover] if w is not None else None
            t.update(sym=sym, period=period(t["day"]), etb=etb, tier=tier(row.adv20), month=t["day"][:7],
                     group="N" if real is not None and len(real) else "X",
                     n_real=0 if real is None else len(real), n_mover=0 if w is None else int(w.mover.sum()),
                     headline=None if real is None or not len(real) else real.iloc[0].headline,
                     recv=None if real is None or not len(real) else int(real.iloc[0].t))
            sigs.append(t)
        if k % 200 == 0:
            print(f"  {k}/{len(names)} names, days {len(days):,}, signals {len(sigs):,}", flush=True)
    pd.DataFrame(days).to_pickle(f"{out}/days.pkl"); pd.DataFrame(sigs).to_pickle(f"{out}/signals.pkl")
    json.dump(dict(drops=drops, news_items=len(news), mover_items=int(news.mover.sum()), liquid_days=len(liq),
                   liquid_names=len(names)), open(f"{out}/build.json", "w"))
    print("done", drops, flush=True)


# ---------------------------------------------------------------- report
def pct(x, nd=1):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{100 * x:.{nd}f}%"


def md(header, rows):
    s = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    s += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(s) + "\n"


def groups(df, tier_col="tier"):
    """(label, frame) rows: period, then direction, tier and their crosses."""
    out = []
    for p, pn in (("D", "Discovery"), ("C", "Check")):
        P = df[df.period == p]
        out.append((f"{pn}, all", P))
        for u, un in ((True, "up"), (False, "down")):
            out.append((f"{pn}, {un}", P[P.up == u]))
        for t in ("25-100M", "100M-1B", ">1B"):
            out.append((f"{pn}, {t}", P[P[tier_col] == t]))
        for u, un in ((True, "up"), (False, "down")):
            for t in ("25-100M", "100M-1B", ">1B"):
                out.append((f"{pn}, {un}, {t}", P[(P.up == u) & (P[tier_col] == t)]))
    return out


def share_row(label, g, col, values):
    n = len(g)
    return [label, f"{n:,}"] + [f"{(g[col] == v).sum():,} ({pct((g[col] == v).mean()) if n else 'n/a'})" for v in values]


def report(out, passed_path):
    W = []
    def add(title, text):
        W.append(f"\n### {title}\n\n{text}")
    days = pd.read_pickle(f"{out}/days.pkl"); sig = pd.read_pickle(f"{out}/signals.pkl")
    meta = json.load(open(f"{out}/build.json")); classes = load_classes()
    add("Build counts", md(["Item", "Count"], [[k, f"{v:,}" if isinstance(v, int) else json.dumps(v)] for k, v in meta.items()]
        + [["days in the part 1 population", f"{len(days):,}"], ["part 2 signals", f"{len(sig):,}"]]))

    # ---- part 1
    cl = list("ABCDE")
    add("M1.1 Class of the day (Benzinga)", md(["Group", "Days"] + cl, [share_row(l, g, "class_b", cl) for l, g in groups(days)]))
    AB = days[days.class_b.isin(["A", "B"])]
    rows = []
    for l, g in groups(AB):
        n = len(g)
        rows.append([l, f"{n:,}"] + [pct((g.triage == v).mean()) if n else "n/a" for v in ("ESCALATE", "DISCARD", "SUPPRESS", "never sent")]
                    + [f"{int(g[c].sum()):,} ({pct(g[c].mean()) if n else 'n/a'})" for c in ("thesis", "gate", "order")])
    add("M1.2 Classes A and B: what triage did with the earliest item",
        md(["Group", "Days", "ESCALATE", "DISCARD", "SUPPRESS", "never sent", "analyst thesis", "gate decision", "order"], rows))
    for c in ("A", "B"):
        rows = []
        for l, g in groups(days[days.class_b == c]):
            n = len(g)
            rows.append([l, f"{n:,}"] + [pct((g.triage == v).mean()) if n else "n/a" for v in ("ESCALATE", "DISCARD", "SUPPRESS", "never sent")]
                        + [f"{int(g[k].sum()):,}" for k in ("thesis", "gate", "order")])
        add(f"M1.2{c.lower()} Class {c} alone", md(["Group", "Days", "ESCALATE", "DISCARD", "SUPPRESS", "never sent", "analyst thesis", "gate decision", "order"], rows))
    rows = []
    for l, g in groups(days):
        rows.append([l] + [f"{int(g[g.class_b == c].silence.sum()):,} of {(g.class_b == c).sum():,} ({pct(g[g.class_b == c].silence.mean()) if (g.class_b == c).sum() else 'n/a'})" for c in "CDE"])
    add("M1.3 Classes C, D, E: a recorded Benzinga silence covers the start of the move bar", md(["Group", "C", "D", "E"], rows))
    rows = []
    for l, g in groups(AB):
        r = [l]
        for c in ("A", "B"):
            x = g[g.class_b == c]
            r += [f"{len(x):,}", pct(x.gap_share.median()) if len(x) else "n/a", pct(x.togo.median()) if x.togo.notna().any() else "n/a"]
        rows.append(r)
    add("M1.4 Classes A and B: gap share and share of the move still to come (description only, not a trading result)",
        md(["Group", "A days", "A median gap share", "A median share still to come from the 09:30 open", "B days", "B median gap share",
            "B median share still to come from the first bar after receipt"], rows))
    ce = ["A", "B", "C", "E"]
    add("M1.5 Class of the day with an SEC 8-K or 6-K in place of Benzinga (no mover headlines exist there, so no class D)",
        md(["Group", "Days"] + ce, [share_row(l, g, "class_e", ce) for l, g in groups(days)]))
    mh = sorted(days.move_hm.unique())
    add("M1.6 Start of the move bar, all days", md(["Bar start (New York)", "Days", "Share"],
        [[f"{m // 60:02d}:{m % 60:02d}", f"{(days.move_hm == m).sum():,}", pct((days.move_hm == m).mean())] for m in mh]))

    # ---- part 2
    def frame(group, mode, leg, ex, etb=True):
        return cell_frame(sig, group, mode, leg, ex, etb)
    def stat_row(label, g):
        s = summary(g)
        if s["n"] == 0:
            return [label, 0] + [""] * 11
        return [label, f"{s['n']:,}", s["names"], s["sessions"], pct(s["mean"], 2), pct(s["median"], 2), f"{s['t']:.2f}", pct(s["pmean"], 2),
                pct(s["pmedian"], 2), pct(s["win"]), pct(s["worst"]), pct(s["adverse"])]
    H = ["Trade", "Trades", "Names", "Sessions", "Mean excess", "Median excess", "t (daily means)", "Mean plain", "Median plain",
         "Winners (plain above zero)", "Worst trade", "More than 5% against"]
    add("M2.0 Signals", md(["Period", "Signals", "Group N", "Group X", "Up", "Down", "Easy to borrow", "With a day exit", "With a 5d exit"],
        [[pn, f"{len(P):,}", f"{(P.group == 'N').sum():,}", f"{(P.group == 'X').sum():,}", f"{(P.dirn == 1).sum():,}", f"{(P.dirn == -1).sum():,}",
          f"{P.etb.sum():,}", f"{P.ret_day.notna().sum():,}", f"{P.ret_5d.notna().sum():,}"]
         for pn, P in (("Discovery", sig[sig.period == "D"]), ("Check", sig[sig.period == "C"]))]))
    passed, verdict, main, lines = [], [], [], []
    for num, grp, mode, leg, ex in CELLS:
        g = frame(grp, mode, leg, ex); other = frame("X" if grp == "N" else "N", mode, leg, ex)
        ok, det = pass_lines(g, other)
        name = f"Cell {num}: {grp} {mode} {leg} {ex}"
        for p, pn in (("D", "discovery"), ("C", "check")):
            main.append(stat_row(f"{name}, {pn}", g[g.period == p]))
            main.append(stat_row(f"same trade in group {'X' if grp == 'N' else 'N'}, {pn}", other[other.period == p]))
        lines.append([name] + ["pass" if x else "FAIL" for x in ok] + [pct(det["other_mean_D"], 2), f"{det['diff_t']:.2f} ({det['diff_days']} days)",
                     pct(det["median_less_top10"], 2), pct(det["other_mean_C"], 2), "PASS" if all(ok) else "fail"])
        if all(ok):
            passed.append(dict(cell=num, group=grp, trade=mode, leg=leg, exit=ex))
        verdict.append((num, name, ok, det))
    add("M2.1 The eight cells and the same trade in the other group", md(H, main))
    add("M2.2 Pass mark, line by line", md(["Cell", "1 counts", "2 mean and median above zero", "3 t of 3.0", "4 beats other group, t of 2.0",
        "5 median without top ten sessions", "6 check", "Other group mean (discovery)", "t of daily differences", "Median without top ten sessions",
        "Other group mean (check)", "Verdict"], lines))
    rows = []
    for num, grp, mode, leg, ex in CELLS:
        if leg == "short":
            g = frame(grp, mode, leg, ex, etb=False)
            for p, pn in (("D", "discovery"), ("C", "check")):
                rows.append(stat_row(f"Cell {num} trade on names NOT easy to borrow, {pn}", g[g.period == p]))
    add("M2.3 For information: the short legs on names that are not easy to borrow", md(H, rows))
    for split, title in (("tier", "M2.4 The eight cells by liquidity tier"), ("month", "M2.5 The eight cells by month")):
        rows = []
        for num, grp, mode, leg, ex in CELLS:
            g = frame(grp, mode, leg, ex)
            for v in (("25-100M", "100M-1B", ">1B") if split == "tier" else sorted(g.month.unique())):
                rows.append(stat_row(f"Cell {num}, {v}", g[g[split] == v]))
        add(title, md(H, rows))
    json.dump(dict(spec="docs/design_news-timing-and-scorecard-spec-2026-12-07.md", passed=passed), open(passed_path, "w"), indent=1)

    # ---- S1
    days["cls"] = days.headline.map(lambda h: headline_class(h, classes))
    AB = days[days.class_b.isin(["A", "B"])].copy()
    AB["part"] = AB.recv.map(lambda t: session_part(int(t)))
    AB["prompt"] = AB.recv.map(lambda t: "before 2026-09-22" if pd.Timestamp(int(t), tz="UTC").tz_convert(ET).strftime("%Y-%m-%d") < "2026-09-22" else "from 2026-09-22")
    acts = ("ESCALATE", "DISCARD", "SUPPRESS", "never sent")
    rows = [["All"] + [f"{len(AB):,}"] + [pct((AB.triage == a).mean()) for a in acts]]
    for col, nm in (("class_b", "Class"), ("cls", "Headline class"), ("part", "Session part"), ("tier", "Tier"), ("prompt", "Prompt period"), ("period", "Period")):
        for v, g in sorted(AB.groupby(col), key=lambda p: -len(p[1])):
            rows.append([f"{nm}: {v}", f"{len(g):,}"] + [pct((g.triage == a).mean()) for a in acts])
    add("S1 recall: triage outcome of the earliest real news item on class A and B days", md(["Split", "Days"] + list(acts), rows))
    prec = pd.read_pickle(f"{out}/precision.pkl")
    prec["cls"] = prec.headline.map(lambda h: headline_class(h, classes))
    rows = []
    def prow(label, g):
        r = [label]
        for a in ("ESCALATE", "DISCARD"):
            x = g[g.triage == a]
            r += [f"{len(x):,}", pct(x.moved.mean()) if len(x) else "n/a"]
        return r
    rows.append(prow("All", prec))
    for col, nm in (("cls", "Headline class"), ("part", "Session part"), ("tier", "Tier"), ("prompt", "Prompt period")):
        for v, g in sorted(prec.groupby(col), key=lambda p: -len(p[1])):
            rows.append(prow(f"{nm}: {v}", g))
    add("S1 precision: share of items followed by a move of 5 percent or more against SPY by the close of the next session",
        md(["Split", "Escalated item and ticker pairs", "Share followed by a move", "Discarded pairs", "Share followed by a move"], rows))

    # ---- S2
    th = pd.read_pickle(f"{out}/theses.pkl")
    rows = []
    for pr in ("to 2026-08-21", "2026-08-22 to 2026-10-04", "2026-10-05 to 2026-11-01", "from 2026-11-02"):
        for dr in ("up", "down"):
            g = th[(th.pr == pr) & (th.direction == dr)]
            r = [pr, dr, f"{len(g):,}"]
            for k in (1, 5):
                x = g[f"x{k}"].dropna()
                r += [f"{len(x):,}", pct((x > 0).mean()) if len(x) else "n/a", pct((x - COST).mean(), 2) if len(x) else "n/a",
                      f"{tstat((x - COST).groupby(g.loc[x.index, 'd']).mean().values):.2f}" if len(x) > 20 else "n/a"]
            rows.append(r)
    add("S2 analyst direction by period (liquid names, one per ticker, session and direction; entries from 2026-08-03)",
        md(["Period", "Call", "Theses", "With 1 session", "Right at 1", "Mean excess at 1", "t at 1", "With 5 sessions", "Right at 5", "Mean excess at 5", "t at 5"], rows))

    # ---- S3
    cf = pd.read_pickle(f"{out}/vetoes.pkl")
    rows = []
    for (rule, reason), g in sorted(cf.groupby(["rule", "veto_reason"], dropna=False), key=lambda p: (p[0][0], -len(p[1]))):
        if len(g) < 50:
            continue
        r = [rule, reason, f"{len(g):,}"]
        for k in ("m30", "m2h", "meod"):
            r += [pct(g[k].mean(), 2), pct(g[k].median(), 2)]
        rows.append(r)
    for rule, g in sorted(cf.groupby("rule"), key=lambda p: -len(p[1])):
        r = [rule, "(all reasons)", f"{len(g):,}"]
        for k in ("m30", "m2h", "meod"):
            r += [pct(g[k].mean(), 2), pct(g[k].median(), 2)]
        rows.append(r)
    add("S3 vetoes: move in the direction of the vetoed trade after the veto, less 0.10 percent (NOT against SPY)",
        md(["Kind", "Veto reason", "Rows", "Mean 30 min", "Median 30 min", "Mean 2 h", "Median 2 h", "Mean close", "Median close"], rows))

    # ---- appendix
    rng = np.random.default_rng(20261207)
    def tm(t):
        return pd.Timestamp(int(t), tz="UTC").tz_convert(ET).strftime("%m-%d %H:%M:%S")
    B = days[days.class_b == "B"]
    pick = B.iloc[sorted(rng.choice(len(B), min(20, len(B)), replace=False))]
    add("Appendix 1: 20 random class B days", md(["Stock", "Day", "Move against SPY", "Move bar starts", "News received", "Triage", "Headline"],
        [[r.sym, r.day, pct(r.adj), f"{r.move_hm // 60:02d}:{r.move_hm % 60:02d}", tm(r.recv), r.triage, (r.headline or "").replace("|", "/")] for r in pick.itertuples()]))
    N = sig[sig.group == "N"]
    pick = N.iloc[sorted(rng.choice(len(N), min(20, len(N)), replace=False))]
    add("Appendix 2: 20 random group N signals", md(["Stock", "Day", "Signal bar ends", "Move at the signal", "Earliest real news received", "Real items", "Headline"],
        [[r.sym, r.day, f"{(r.sig_hm + 30) // 60:02d}:{(r.sig_hm + 30) % 60:02d}", pct(r.sig_move), tm(r.recv), r.n_real, (r.headline or "").replace("|", "/")] for r in pick.itertuples()]))
    open(f"{out}/tables.md", "w").write("\n".join(W))
    print("\n".join(W))
    print("\nPASSED:", passed)


# ---------------------------------------------------------------- scorecard data
def scorecard(out):
    """Precision items (S1), theses (S2), vetoes (S3). Written as pickles for report()."""
    d, spy, sess, sidx, assets = load_all()
    conn = connect()
    news, nby = load_news(conn, "alpaca_benzinga")
    tri = dict(conn.execute("""SELECT DISTINCT ON (item_id) item_id, action FROM journal.decisions
        WHERE stage='TRIAGE' AND item_id IS NOT NULL ORDER BY item_id, ts""").fetchall())
    sp = json.load(open(f"{out}/spy.json"))
    spy_close = {(a, b): v for a, b, v in sp["spy_close"]}
    c_ns = np.array([et_ns(x, session_close_hm(x)) for x in sess]); o_ns = np.array([et_ns(x, OPEN_HM) for x in sess])
    dd = {s: g.set_index("day") for s, g in d.groupby("sym", sort=False)}
    rows = []
    for sym, g in nby.items():
        if sym not in dd:
            continue
        g = g[~g.mover]; g = g[g.item_id.map(lambda i: tri.get(i) in ("ESCALATE", "DISCARD"))]
        if not len(g):
            continue
        D = dd[sym]; sb = None
        for r in g.itertuples():
            s0 = int(np.searchsorted(c_ns, r.t, "left"))        # first session whose close is after receipt
            if s0 >= len(sess) or s0 < 1 or period(sess[s0]) is None or sess[s0] not in D.index:
                continue
            row0 = D.loc[sess[s0]]
            if not (row0.pc >= 5 and row0.adv20 >= 25e6):
                continue
            T = int(np.searchsorted(o_ns, r.t, "right"))        # first session that opens after receipt
            if T >= len(sess) or sess[T] not in D.index:
                continue
            in_sess = r.t >= o_ns[s0]
            ref, sref = float(row0.pc), float(spy.loc[sess[s0]].pc)
            if in_sess:
                ref, sref = float(row0.o), float(spy.loc[sess[s0]].o)   # before the first bar is complete: the open
                if sb is None:
                    sb = load_bars(sym, sidx)
                a, b = np.searchsorted(sb["si"], s0), np.searchsorted(sb["si"], s0 + 1)
                done = [i for i in range(a, b) if et_ns(sess[s0], int(sb["hm"][i]) + 30) <= r.t]
                if done and (s0, int(sb["hm"][done[-1]])) in spy_close:
                    ref, sref = float(sb["c"][done[-1]]), spy_close[(s0, int(sb["hm"][done[-1]]))]
            mv = (float(D.loc[sess[T]].c) / ref - 1) - (float(spy.loc[sess[T]].c) / sref - 1)
            day = pd.Timestamp(int(r.t), tz="UTC").tz_convert(ET).strftime("%Y-%m-%d")
            rows.append(dict(item_id=r.item_id, sym=sym, headline=r.headline, triage=tri[r.item_id], moved=bool(abs(mv) >= 0.05),
                             part=session_part(int(r.t)), tier=tier(row0.adv20),
                             prompt="before 2026-09-22" if day < "2026-09-22" else "from 2026-09-22"))
    pd.DataFrame(rows).to_pickle(f"{out}/precision.pkl"); print("precision pairs", len(rows), flush=True)

    # S2: the selection of news_study.py
    full = pd.read_pickle(DAILY).sort_values(["sym", "d"]).reset_index(drop=True)
    full = full[full.d >= "2026-06-01"].copy(); full["dv"] = full.c * full.v
    full["adv20"] = full.groupby("sym", sort=False)["dv"].transform(lambda s: s.shift(1).rolling(20).mean())
    full["pc"] = full.groupby("sym", sort=False)["c"].shift(1)
    Bk = {s: g.reset_index(drop=True) for s, g in full.groupby("sym", sort=False)}
    sp_ = Bk["SPY"]; days_ = list(sp_.d); spy_i = {x: i for i, x in enumerate(days_)}
    rws = conn.execute("""SELECT d.ts, d.ticker, d.payload->'thesis'->>'direction' direction
        FROM journal.decisions d WHERE d.stage='ANALYST' AND d.action='THESIS'
          AND coalesce(d.payload->>'origin','news') IN ('news','eh_shadow')
          AND d.payload->'thesis'->>'direction' IN ('up','down') ORDER BY d.ts""").fetchall()
    t = pd.DataFrame(rws, columns=["ts", "sym", "direction"]); t["et"] = pd.to_datetime(t.ts, utc=True).dt.tz_convert(ET)
    o = []
    for r in t.itertuples():
        b = Bk.get(r.sym)
        if b is None:
            continue
        day = pd.Timestamp(r.et.date()); hm = r.et.hour * 60 + r.et.minute
        in_rth = day in spy_i and 570 <= hm < 955
        if in_rth:
            ei, use_open = spy_i[day], False
        else:
            nxt = [i for i, x in enumerate(days_) if (x > day) or (x == day and hm < 570)]
            if not nxt:
                continue
            ei, use_open = nxt[0], True
        ed = days_[ei]; m = b.index[b.d == ed]
        if len(m) == 0 or ed < pd.Timestamp("2026-08-03"):
            continue
        bi = int(m[0]); entry = b.o[bi] if use_open else b.c[bi]; sentry = sp_.o[ei] if use_open else sp_.c[ei]
        if not entry or pd.isna(b.pc[bi]) or not (b.pc[bi] >= 5 and b.adv20[bi] >= 25e6):
            continue
        ds = r.et.strftime("%Y-%m-%d")
        pr = ("to 2026-08-21" if ds <= "2026-08-21" else "2026-08-22 to 2026-10-04" if ds <= "2026-10-04"
              else "2026-10-05 to 2026-11-01" if ds <= "2026-11-01" else "from 2026-11-02")
        rec = dict(sym=r.sym, d=ed, direction=r.direction, pr=pr); sign = 1 if r.direction == "up" else -1
        for k in (1, 5):
            ok = bi + k < len(b) and ei + k < len(sp_) and b.d[bi + k] == days_[ei + k]
            rec[f"x{k}"] = sign * ((b.c[bi + k] / entry - 1) - (sp_.c[ei + k] / sentry - 1)) if ok else np.nan
        o.append(rec)
    pd.DataFrame(o).drop_duplicates(["sym", "d", "direction"]).reset_index(drop=True).to_pickle(f"{out}/theses.pkl")
    print("theses", len(o), flush=True)

    cf = pd.DataFrame(conn.execute("""SELECT rule, veto_reason, direction, price_at_veto, price_30m, price_2h, price_eod
        FROM journal.gate_counterfactuals WHERE complete AND price_at_veto > 0""").fetchall(),
        columns=["rule", "veto_reason", "direction", "p0", "p30", "p2h", "peod"])
    conn.close()
    sgn = cf.direction.map({"up": 1, "down": -1}).astype(float)
    for k, c in (("m30", "p30"), ("m2h", "p2h"), ("meod", "peod")):
        cf[k] = sgn * (cf[c].astype(float) / cf.p0.astype(float) - 1) - COST
    cf.to_pickle(f"{out}/vetoes.pkl"); print("vetoes", len(cf), cf.direction.value_counts(dropna=False).to_dict(), flush=True)


# ---------------------------------------------------------------- feed check
def feedcheck(out):
    import httpx
    os.makedirs(out, exist_ok=True)
    H = {"APCA-API-KEY-ID": os.environ["ALPACA_KEY_ID"], "APCA-API-SECRET-KEY": os.environ["ALPACA_SECRET_KEY"]}
    t0 = pd.Timestamp("2026-11-18", tz=ET); t1 = t0 + pd.Timedelta(days=1)
    items, tok = [], None
    with httpx.Client(headers=H, timeout=60) as cl:
        while True:
            p = dict(start=t0.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"), end=(t1 - pd.Timedelta(seconds=1)).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
                     limit=50, sort="asc", include_content="false")
            if tok:
                p["page_token"] = tok
            r = cl.get("https://data.alpaca.markets/v1beta1/news", params=p); r.raise_for_status(); j = r.json()
            items += j.get("news", []); tok = j.get("next_page_token")
            if not tok:
                break
    api = pd.DataFrame([dict(id=f"alpaca:{x['id']}", created=x["created_at"], source=x.get("source"), nsym=len(x.get("symbols") or []),
                             headline=x.get("headline")) for x in items]).drop_duplicates("id")
    conn = connect()
    jr = pd.DataFrame(conn.execute("""SELECT item_id, published_ts, received_ts FROM news.news_items
        WHERE source='alpaca_benzinga' AND revision=1 AND published_ts >= %s AND published_ts < %s""", (t0, t1)).fetchall(),
        columns=["id", "pub", "recv"])
    anyj = {r[0] for r in conn.execute("SELECT item_id FROM news.news_items WHERE source='alpaca_benzinga' AND item_id = ANY(%s)", (list(api.id),)).fetchall()}
    gaps = conn.execute("""SELECT gap_start, coalesce(gap_end, detected_ts) FROM news.ingestion_gaps WHERE source='alpaca_benzinga'
        AND gap_start < %s AND coalesce(gap_end, detected_ts) >= %s""", (t1, t0)).fetchall()
    conn.close()
    api["in_journal"] = api.id.isin(anyj)
    ct = pd.to_datetime(api.created, utc=True)
    api["in_gap"] = [any(a <= c <= b for a, b in gaps) for c in ct]
    api["mover"] = api.headline.map(is_mover)
    only = api[~api.in_journal]
    res = dict(api_items=len(api), in_both=int(api.in_journal.sum()), api_only=len(only), api_only_share=len(only) / max(len(api), 1),
               journal_items_published_that_day=len(jr), journal_only=int((~jr.id.isin(set(api.id))).sum()),
               api_only_in_silence=int(only.in_gap.sum()), silences_that_day=len(gaps),
               silence_minutes=round(sum((b - a).total_seconds() for a, b in gaps) / 60, 1),
               sources=api.source.value_counts().to_dict(), api_only_sources=only.source.value_counts().to_dict(),
               api_only_no_ticker=int((only.nsym == 0).sum()), api_no_ticker=int((api.nsym == 0).sum()),
               api_only_mover_headlines=int(only.mover.sum()),
               api_only_by_hour={f"{h:02d}": int(n) for h, n in ct[~api.in_journal].dt.tz_convert(ET).dt.hour.value_counts().sort_index().items()},
               api_by_hour={f"{h:02d}": int(n) for h, n in ct.dt.tz_convert(ET).dt.hour.value_counts().sort_index().items()})
    json.dump(res, open(f"{out}/feedcheck.json", "w"), indent=1); print(json.dumps(res, indent=1))


if __name__ == "__main__":
    cmd, out = sys.argv[1], sys.argv[2]
    if cmd == "feedcheck":
        feedcheck(out)
    elif cmd == "build":
        build(out)
    elif cmd == "scorecard":
        scorecard(out)
    elif cmd == "report":
        report(out, sys.argv[3])
