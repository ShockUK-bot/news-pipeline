"""Nine years of company filings by type (study H1).

Spec: docs/design_filings-index-spec-2026-12-07.md. Research only. Network use
is the download step alone (SEC submissions index, 1 request a second, night
hours only). Prices come from daily.pkl and every row dated 2025-01-01 or
later is dropped when the file is loaded; filings accepted from that date on
are stored by the download and dropped when the index is loaded.

Usage:
  h1.py download                 (section 2; waits for 21:00 Central, pauses at 04:00, resumable)
  h1.py check                    (section 3; needs PIPELINE_DSN, SELECT only)
  h1.py analyse PASSED.json      (parts A and B, tables as markdown)
"""
import json, os, re, sys, time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd

OUT = "/home/trader/research/sec/h1"
DAILY = "/home/trader/research/combo/daily.pkl"
ASSETS = "/home/trader/research/combo/assets.json"
CIK_MAP = "/opt/pipeline/var/cik_map.json"
LOCK = pd.Timestamp("2025-01-01")
FIRST_ENTRY = pd.Timestamp("2016-03-01")
VAL_START = pd.Timestamp("2022-01-01")
COST = 0.001
CT, NY = ZoneInfo("America/Chicago"), ZoneInfo("America/New_York")

TYPES = [("A01", "1.01"), ("A02", "1.02"), ("A03", "2.01"), ("A04", "2.03"), ("A05", "2.05"), ("A06", "2.06"),
         ("A07", "3.02"), ("A08", "4.01"), ("A09", "4.02"), ("A10", "5.02"), ("A11", "7.01"), ("A12", "8.01")]
ONLY = {"A11", "A12"}


# ---------------------------------------------------------------- pure helpers
def parse_items(text):
    """Items text of the SEC index ('2.02,9.01') to a set of codes."""
    return set(re.findall(r"\d+\.\d+", text or ""))


def types_of(items):
    """Part A event types of one 8-K. Item 9.01 is ignored; a filing with 2.02 has none."""
    it = set(items) - {"9.01"}
    if "2.02" in it:
        return []
    out = []
    for name, code in TYPES:
        if name in ONLY:
            if it == {code}:
                out.append(name)
        elif code in it:
            out.append(name)
    return out


def entry_index(acc, sess):
    """Index of the first session whose 09:30 open is after the acceptance time.
    acc: New York wall clock times (datetime64). sess: sorted session dates
    (datetime64[D]). Returns -1 where no such session exists in sess."""
    acc = np.asarray(acc, "datetime64[s]"); day = acc.astype("datetime64[D]")
    mins = (acc - day).astype("timedelta64[s]").astype(int) / 60.0
    pos = np.searchsorted(sess, day, "left")
    is_sess = (pos < len(sess)) & (sess[np.minimum(pos, len(sess) - 1)] == day)
    e = np.where(is_sess & (mins < 570), pos, np.searchsorted(sess, day, "right"))
    return np.where(e < len(sess), e, -1)


def close_index(acc, sess):
    """Index of the first session whose 16:00 close is at or after the acceptance time."""
    acc = np.asarray(acc, "datetime64[s]"); day = acc.astype("datetime64[D]")
    mins = (acc - day).astype("timedelta64[s]").astype(int) / 60.0
    pos = np.searchsorted(sess, day, "left")
    is_sess = (pos < len(sess)) & (sess[np.minimum(pos, len(sess) - 1)] == day)
    c = np.where(is_sess & (mins <= 960), pos, np.searchsorted(sess, day, "right"))
    return np.where(c < len(sess), c, -1)


class Market:
    """Daily bars before 2025 as session by name matrices."""

    def __init__(self, daily, assets=None):
        d = daily[daily.d < LOCK].sort_values(["sym", "d"]).reset_index(drop=True)      # the lock
        d["dv"] = d.c * d.v
        d["adv"] = d.groupby("sym", sort=False)["dv"].transform(lambda s: s.shift(1).rolling(20).mean())
        d["pc"] = d.groupby("sym", sort=False)["c"].shift(1)
        self.sess = np.array(sorted(d[d.sym == "SPY"].d.unique()), "datetime64[D]")
        self.names = sorted(set(d.sym) - {"SPY"}); self.col = {s: j for j, s in enumerate(self.names)}
        si = np.searchsorted(self.sess, d.d.values.astype("datetime64[D]"))
        ok = (si < len(self.sess)) & (self.sess[np.minimum(si, len(self.sess) - 1)] == d.d.values.astype("datetime64[D]"))
        spy = d[(d.sym == "SPY") & ok]
        self.S = np.full(len(self.sess), np.nan); self.S[si[spy.index]] = spy.o.values
        self.SC = np.full(len(self.sess), np.nan); self.SC[si[spy.index]] = spy.c.values
        x = d[(d.sym != "SPY") & ok]; r = si[x.index]; c = x.sym.map(self.col).values
        shape = (len(self.sess), len(self.names))
        self.O, self.C, self.PC, self.ADV = (np.full(shape, np.nan) for _ in range(4))
        self.O[r, c], self.C[r, c], self.PC[r, c], self.ADV[r, c] = x.o.values, x.c.values, x.pc.values, x.adv.values
        self.liq = (self.PC >= 5) & (self.ADV >= 25e6) & (self.O > 0)
        self.last = len(self.sess) - 1
        self.first = int(np.searchsorted(self.sess, np.datetime64(FIRST_ENTRY, "D")))
        nxt = np.full(shape, -1, int); cur = np.full(shape[1], -1, int)
        for i in range(shape[0] - 1, -1, -1):                 # first session at or after i with a bar
            cur = np.where(self.O[i] > 0, i, cur); nxt[i] = cur
        self.nxt = nxt
        a = assets or {}
        self.etb = np.array([bool(a.get(s, {}).get("easy_to_borrow", False)) for s in self.names])

    def trade(self, j, e, k):
        """Raw trade of name j entered at the open of session e and held k
        sessions; None if it has no exit bar. Side is applied later."""
        x0 = min(e + k, self.last); x = int(self.nxt[x0, j])
        if x < 0 or not self.O[e, j] > 0:
            return None
        entry = self.O[e, j]; cl = self.C[e:x, j]; cl = cl[~np.isnan(cl)]
        return dict(j=j, e=e, x=x, k=k, trunc=bool(e + k > self.last), ret=float(self.O[x, j] / entry - 1),
                    spy=float(self.S[x] / self.S[e] - 1), lo=float(cl.min() / entry - 1) if len(cl) else 0.0,
                    hi=float(cl.max() / entry - 1) if len(cl) else 0.0, adv=float(self.ADV[e, j]))


def part_a(M, F, typ, k):
    """Trades of one event type and hold: one trade per name at a time."""
    out = []
    f = F[F.types.map(lambda t: typ in t) & (F.e >= M.first)].sort_values(["j", "acc"])
    busy, prev_j, prev_e = -1, -1, -1
    for j, e in zip(f.j.values, f.e.values):
        if j != prev_j:
            busy, prev_j, prev_e = -1, j, -1
        if e < busy or e == prev_e or not M.liq[e, j]:
            continue
        t = M.trade(int(j), int(e), k)
        if t is None:
            continue
        busy, prev_e = t["x"], e
        out.append(t)
    return pd.DataFrame(out)


def part_b_signals(M, F, covered):
    """Large moves against SPY, one per name per 10 sessions, with the filing group.
    covered: columns of the names whose filing index was downloaded."""
    spy_r = M.SC[1:] / M.SC[:-1] - 1
    adj = M.C / M.PC - 1; adj[1:] -= spy_r[:, None]; adj[0] = np.nan
    groups = {}
    f = F[F.cs >= 0]
    for j, cs, earn in zip(f.j.values, f.cs.values, f.earn.values):
        groups[(j, cs)] = "E" if earn or groups.get((j, cs)) == "E" else "F"
    out = []
    for j in covered:
        nxt_ok = -1
        for D in np.flatnonzero(np.abs(adj[:, j]) >= 0.05):
            e = D + 1
            if D < M.first or e > M.last or D < nxt_ok or not M.liq[e, j]:
                continue
            nxt_ok = D + 10
            out.append(dict(j=int(j), D=int(D), e=int(e), dirn=1 if adj[D, j] > 0 else -1, group=groups.get((j, D), "X")))
    return pd.DataFrame(out)


def part_b_trades(M, sig, k):
    rows = []
    for r in sig.itertuples():
        t = M.trade(r.j, r.e, k)
        if t is not None:
            t.update(dirn=r.dirn, group=r.group); rows.append(t)
    return pd.DataFrame(rows)


def reference(M, T, side, etb_only, seed):
    """10 random liquid names per trade, same open, same hold, same side.
    Returns the array of reference excess returns."""
    if not len(T):
        return np.array([])
    rng = np.random.default_rng(seed)
    pool = M.liq & M.etb[None, :] if etb_only else M.liq
    e, k = T.e.values, T.k.values
    n = pool.sum(1)[e]
    pick = np.floor(rng.random((len(T), 10)) * n[:, None]).astype(int)
    cache = M.__dict__.setdefault("_order", {})
    if etb_only not in cache:
        cache[etb_only] = np.argsort(~pool, axis=1, kind="stable")   # liquid columns first, in name order
    order = cache[etb_only]
    cols = order[e[:, None], pick]
    x0 = np.minimum(e + k, M.last)
    x = M.nxt[x0[:, None], cols]
    ok = (x >= 0) & (n[:, None] > 0)
    xs = np.where(ok, x, 0)
    ret = M.O[xs, cols] / M.O[e[:, None], cols] - 1
    spy = M.S[xs] / M.S[e][:, None] - 1
    ex = side * ret - COST - side * spy
    return ex[ok]


# ---------------------------------------------------------------- statistics
def sided(M, T, side, etb=None):
    """Apply the side. etb True: easy to borrow names only; False: the others."""
    if not len(T):
        return T.assign(plain=[], excess=[], adverse=[], d=[], month=[], week=[], val=[])
    g = T if etb is None else T[M.etb[T.j.values] == etb]
    g = g.copy()
    g["plain"] = side * g.ret - COST
    g["excess"] = g.plain - side * g.spy
    g["adverse"] = (g.lo < -0.15) if side == 1 else (g.hi > 0.15)
    d = pd.to_datetime(M.sess[g.e.values])
    g["d"] = d; g["month"] = d.strftime("%Y-%m"); iso = d.isocalendar()
    g["week"] = (iso.year.astype(str) + "-" + iso.week.astype(str).str.zfill(2)).values
    g["val"] = d >= VAL_START
    return g


def tstat(x):
    x = np.asarray(x, float)
    if len(x) < 2 or x.std(ddof=1) == 0:
        return float("nan")
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x))))


def less_top_weeks(g):
    top = g.groupby("week").size().sort_values(ascending=False, kind="stable").index[:10]
    return g[~g.week.isin(top)]


def summary(g, ref):
    if not len(g):
        return dict(n=0, names=0, months=0)
    r = less_top_weeks(g)
    return dict(n=len(g), names=g.j.nunique(), months=g.month.nunique(), trunc=int(g.trunc.sum()), pmean=g.plain.mean(),
                pmedian=g.plain.median(), mean=g.excess.mean(), median=g.excess.median(), win=(g.plain > 0).mean(),
                t=tstat(g.groupby("month").excess.mean().values), worst=g.plain.min(), adverse=g.adverse.mean(),
                rmean=float(np.mean(ref)) if len(ref) else float("nan"), rmedian=float(np.median(ref)) if len(ref) else float("nan"),
                wmean=r.excess.mean() if len(r) else float("nan"), wmedian=r.excess.median() if len(r) else float("nan"))


def pass_lines(st, sv, other_diff_t=None, other_mean=None):
    """Lines 1 to 8 (and 9 for part B) from the train and validation summaries."""
    def has(s, n, m):
        return s["n"] >= n and s["months"] >= m
    L = [has(st, 500, 48) and has(sv, 250, 24)]
    if st["n"] == 0 or sv["n"] == 0:
        return L + [False] * (7 if other_diff_t is None else 8)
    L += [st["mean"] > 0 and st["median"] > 0, st["t"] >= 3.0, st["mean"] > st["rmean"] and st["median"] > st["rmedian"],
          st["wmedian"] > 0, sv["mean"] > 0 and sv["median"] > 0, sv["mean"] > sv["rmean"] and sv["median"] > sv["rmedian"],
          sv["wmedian"] > 0]
    if other_diff_t is not None:
        L.append(bool(st["mean"] > other_mean and other_diff_t >= 2.0))
    return [bool(x) for x in L]


def month_diff_t(a, b):
    d = (a.groupby("month").excess.mean() - b.groupby("month").excess.mean()).dropna()
    return tstat(d.values), len(d)


# ---------------------------------------------------------------- download
def allowed_now(now=None):
    now = now or datetime.now(CT)
    # H1_EARLY_DATE=YYYY-MM-DD: Ian's permission to start before 21:00 on that one Central date
    if os.environ.get("H1_EARLY_DATE") == now.strftime("%Y-%m-%d") and now.hour >= 4:
        return True
    return now.hour >= 21 or now.hour < 4


def wait_for_window():
    while not allowed_now():
        now = datetime.now(CT); nxt = now.replace(hour=21, minute=0, second=5, microsecond=0)
        time.sleep(min(600, max(5, (nxt - now).total_seconds())))


def liquid_names():
    d = pd.read_pickle(DAILY); d = d[d.d < LOCK].sort_values(["sym", "d"])
    d["dv"] = d.c * d.v; d["adv"] = d.groupby("sym", sort=False)["dv"].transform(lambda s: s.shift(1).rolling(20).mean())
    d["pc"] = d.groupby("sym", sort=False)["c"].shift(1)
    x = d[(d.d >= FIRST_ENTRY) & (d.pc >= 5) & (d.adv >= 25e6) & (d.sym != "SPY")]
    return sorted(x.sym.unique())


class Stop(Exception):
    pass


def download():
    import httpx
    sys.path.insert(0, "/opt/pipeline/src")
    from c1_ingestion.sources.edgar import user_agent
    os.makedirs(OUT, exist_ok=True)
    cik = {v["ticker"]: int(v["cik_str"]) for v in json.load(open(CIK_MAP)).values()}
    names = liquid_names()
    nocik = [s for s in names if s not in cik]
    json.dump(dict(asked=len(names), no_sec_number=nocik), open(f"{OUT}/names.json", "w"))
    prog = f"{OUT}/progress.txt"
    done = set(open(prog).read().split()) if os.path.exists(prog) else set()
    skipped = json.load(open(f"{OUT}/skipped.json")) if os.path.exists(f"{OUT}/skipped.json") else {}
    todo = [s for s in names if s in cik and s not in done]
    print(f"{datetime.now(CT):%m-%d %H:%M} names {len(names)}, no SEC number {len(nocik)}, done {len(done)}, to do {len(todo)}", flush=True)
    state = dict(last=0.0, requests=0)

    def get(cl, url):
        for attempt in range(4):
            wait_for_window()
            gap = 1.05 - (time.monotonic() - state["last"])
            if gap > 0:
                time.sleep(gap)
            state["last"] = time.monotonic(); state["requests"] += 1
            try:
                r = cl.get(url)
            except httpx.HTTPError as ex:
                err = repr(ex)
            else:
                if r.status_code in (403, 429):
                    raise Stop(f"{r.status_code} on {url}")
                if r.status_code == 200:
                    return r.json()
                err = f"status {r.status_code}"
            if attempt < 3:
                time.sleep(10 * 3 ** attempt)
        raise RuntimeError(err)

    with httpx.Client(headers={"User-Agent": user_agent(), "Accept-Encoding": "gzip, deflate"}, timeout=30,
                      limits=httpx.Limits(max_connections=1)) as cl, open(f"{OUT}/8k_index.jsonl", "a") as out:
        for n, s in enumerate(todo):
            try:
                doc = get(cl, f"https://data.sec.gov/submissions/CIK{cik[s]:010d}.json")
                blocks = [doc.get("filings", {}).get("recent", {})]
                for f in doc.get("filings", {}).get("files", []):
                    blocks.append(get(cl, f"https://data.sec.gov/submissions/{f['name']}"))
            except Stop as ex:
                msg = f"{datetime.now(CT):%Y-%m-%d %H:%M} STOPPED: SEC answered {ex}. Nothing more is asked tonight."
                open(f"{OUT}/STOPPED.txt", "w").write(msg + "\n"); print(msg, flush=True); sys.exit(3)
            except Exception as ex:
                skipped[s] = repr(ex)[:200]; json.dump(skipped, open(f"{OUT}/skipped.json", "w")); continue
            lines = []
            for b in blocks:
                for form, acc, fd, at, items in zip(b.get("form", []), b.get("accessionNumber", []), b.get("filingDate", []),
                                                    b.get("acceptanceDateTime", []), b.get("items", [])):
                    if form in ("8-K", "8-K/A"):
                        lines.append(json.dumps(dict(sym=s, cik=cik[s], acc=acc, form=form, filed=fd, accepted=at, items=items)))
            out.write("".join(x + "\n" for x in lines)); out.flush()
            with open(prog, "a") as p:
                p.write(s + "\n")
            skipped.pop(s, None)
            if n % 50 == 0:
                print(f"{datetime.now(CT):%m-%d %H:%M} {n}/{len(todo)} {s} pages {len(blocks)} filings {len(lines)} requests {state['requests']}", flush=True)
    json.dump(skipped, open(f"{OUT}/skipped.json", "w"))
    print(f"{datetime.now(CT):%m-%d %H:%M} DOWNLOAD COMPLETE requests {state['requests']} skipped {len(skipped)}", flush=True)


# ---------------------------------------------------------------- index
def read_index(path=None):
    """The 8-K index, one row per filing, raw acceptance text kept."""
    rows = [json.loads(l) for l in open(path or f"{OUT}/8k_index.jsonl")]
    f = pd.DataFrame(rows).drop_duplicates(["sym", "acc"]).reset_index(drop=True)
    f["raw_t"] = pd.to_datetime(f.accepted.str.slice(0, 19))
    return f


def to_ny(f, zone):
    """Acceptance time as New York wall clock. zone: 'utc' or 'ny' (what the index text holds)."""
    if zone == "ny":
        return f.raw_t
    return f.raw_t.dt.tz_localize("UTC").dt.tz_convert(NY).dt.tz_localize(None)


def load_filings(M, f, zone):
    """Filings ready for the study: 8-K only, accepted before 2025, with entry session, close session, types."""
    f = f[f.form == "8-K"].copy()
    f["acc_ny"] = to_ny(f, zone)
    f = f[f.acc_ny < LOCK]                                           # the lock
    f = f[f.sym.isin(M.col)].copy()
    f["j"] = f.sym.map(M.col).astype(int)
    f["itemset"] = f["items"].map(parse_items)
    f["types"] = f.itemset.map(types_of); f["earn"] = f.itemset.map(lambda s: "2.02" in s)
    a = f.acc_ny.values.astype("datetime64[s]")
    f["e"] = entry_index(a, M.sess); f["cs"] = close_index(a, M.sess)
    return f.rename(columns={"acc": "accno"}).assign(acc=f.acc_ny.values)


def check():
    import psycopg
    W = []
    f = read_index()
    names = json.load(open(f"{OUT}/names.json")); done = set(open(f"{OUT}/progress.txt").read().split())
    skipped = json.load(open(f"{OUT}/skipped.json")) if os.path.exists(f"{OUT}/skipped.json") else {}
    k8 = f[f.form == "8-K"]
    W.append("### Download report\n\n" + md(["Item", "Count"], [
        ["Names asked (a liquid day between 2016-03-01 and 2024-12-31)", f"{names['asked']:,}"],
        ["Names found and read", f"{len(done):,}"], ["Names with no SEC number in the ticker file", f"{len(names['no_sec_number']):,}"],
        ["Names skipped after three retries", f"{len(skipped):,}" + (": " + ", ".join(sorted(skipped)) if skipped else "")],
        ["Names read that have at least one 8-K", f"{k8.sym.nunique():,}"],
        ["Filings kept, 8-K", f"{len(k8):,}"], ["Filings kept, 8-K/A (stored, not used)", f"{(f.form == '8-K/A').sum():,}"],
        ["First filing date", f.filed.min()], ["Last filing date", f.filed.max()]]))
    W.append("Names with no SEC number: " + ", ".join(names["no_sec_number"]) + "\n")
    by = f.assign(y=f.filed.str.slice(0, 4)).groupby(["y", "form"]).size().unstack(fill_value=0)
    W.append("### Filings kept by year of filing\n\n" + md(["Year", "8-K", "8-K/A"], [[y, f"{r.get('8-K', 0):,}", f"{r.get('8-K/A', 0):,}"] for y, r in by.iterrows()]))

    # check 1: time zone
    conn = psycopg.connect(os.environ["PIPELINE_DSN"], options="-c default_transaction_read_only=on")
    rows = conn.execute("""SELECT substr(item_id, 7), raw->>'updated' FROM news.news_items
        WHERE source='edgar' AND revision=1 AND raw->>'form'='8-K' AND raw->>'updated' IS NOT NULL""").fetchall()
    conn.close()
    feed = {a: pd.Timestamp(u) for a, u in rows}
    both = k8[k8.acc.isin(feed)].drop_duplicates("acc")
    both = both.sample(min(200, len(both)), random_state=20261207)
    ft = pd.to_datetime([feed[a] for a in both.acc], utc=True)
    res = {}
    for zone in ("utc", "ny"):
        it = both.raw_t.dt.tz_localize("UTC") if zone == "utc" else both.raw_t.dt.tz_localize(NY, ambiguous=True, nonexistent="shift_forward")
        diff = np.abs((it.dt.tz_convert("UTC").dt.tz_localize(None).values.astype("datetime64[s]") - ft.tz_convert("UTC").tz_localize(None).values.astype("datetime64[s]")).astype(int))
        res[zone] = dict(within=float((diff <= 300).mean()), median=float(np.median(diff)))
    zone = max(res, key=lambda z: res[z]["within"]); bad = 1 - res[zone]["within"]
    json.dump(dict(zone=zone, sample=len(both), result=res), open(f"{OUT}/tz.json", "w"))
    W.append("### Check 1: time zone of the acceptance time\n\n" + md(["Reading of the index time", "Filings compared", "Within five minutes of the feed's time", "Median difference, seconds"],
             [[("UTC" if z == "utc" else "New York"), len(both), f"{100 * res[z]['within']:.1f}%", f"{res[z]['median']:.0f}"] for z in res]))
    # check 2: item codes (filings accepted before 2025 only)
    k = k8[k8.filed < "2025-01-01"].copy(); k["y"] = k.filed.str.slice(0, 4); k["set"] = k["items"].map(parse_items)
    k = k[k.y >= "2016"]
    years = sorted(k.y.unique()); codes = sorted({c for s in k.set for c in s})
    rows = [[c] + [f"{sum(c in s for s in k[k.y == y].set):,}" for y in years] for c in codes]
    rows.append(["no item text"] + [f"{(k[k.y == y].set.map(len) == 0).sum():,} ({100 * (k[k.y == y].set.map(len) == 0).mean():.1f}%)" for y in years])
    rows.append(["all 8-K"] + [f"{(k.y == y).sum():,}" for y in years])
    W.append("### Check 2: 8-K filings by item code and year, 2016 to 2024\n\n" + md(["Item"] + years, rows))
    # check 3: old filings
    d = pd.read_pickle(DAILY); d = d[d.d < LOCK]; d["y"] = d.d.dt.year.astype(str)
    live = d.groupby("y").sym.unique()
    rows, per = [], {}
    for y in years:
        nm = set(live[y]) & done; n = k[(k.y == y) & k.sym.isin(nm)]
        per[y] = len(n) / max(len(nm), 1)
        rows.append([y, f"{len(nm):,}", f"{len(n):,}", f"{per[y]:.1f}", f"{n.sym.nunique():,}"])
    old, new = (per["2016"] + per["2017"]) / 2, (per["2022"] + per["2023"]) / 2
    W.append("### Check 3: old filings\n\n" + md(["Year", "Names read that have price bars that year", "8-K filings", "Filings per name", "Names with at least one"], rows)
             + f"\n2016 and 2017 hold {old:.1f} filings per name a year, 2022 and 2023 hold {new:.1f} ({100 * old / new:.0f} percent).\n")
    open(f"{OUT}/checks.md", "w").write("\n".join(W)); print("\n".join(W))
    if bad > 0.05:
        print(f"CHECK 1 FAILED: {100 * bad:.1f} percent of the sample disagree by more than five minutes. STOP."); sys.exit(4)
    print(f"CHECKS DONE zone={zone} old/new={old / new:.2f}")


# ---------------------------------------------------------------- report
def pct(x, nd=2):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{100 * x:.{nd}f}%"


def md(header, rows):
    s = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    s += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(s) + "\n"


HEAD = ["Cell", "Period", "Trades", "Names", "Months", "Truncated", "Mean plain", "Median plain", "Mean excess", "Median excess", "Winners",
        "t (monthly)", "Worst", "15% against", "Random mean", "Random median", "Mean less 10 weeks", "Median less 10 weeks"]


def stat_cells(name, period, s):
    if s["n"] == 0:
        return [name, period, 0] + [""] * 15
    return [name, period, f"{s['n']:,}", s["names"], s["months"], s["trunc"], pct(s["pmean"]), pct(s["pmedian"]), pct(s["mean"]), pct(s["median"]),
            pct(s["win"], 1), f"{s['t']:.2f}", pct(s["worst"], 1), pct(s["adverse"], 1), pct(s["rmean"]), pct(s["rmedian"]), pct(s["wmean"]), pct(s["wmedian"])]


def evaluate(M, T, side, etb, seed):
    g = sided(M, T, side, etb)
    out = {}
    for tag, val in (("train", False), ("val", True)):
        x = g[g.val == val]
        out[tag] = (x, summary(x, reference(M, x, side, etb is True, seed + (1 if val else 0))))
    return out


def tier(a):
    return "25-100M" if a < 100e6 else ("100M-1B" if a <= 1e9 else ">1B")


def analyse(passed_path):
    zone = json.load(open(f"{OUT}/tz.json"))["zone"]
    M = Market(pd.read_pickle(DAILY), json.load(open(ASSETS)))
    F = load_filings(M, read_index(), zone)
    done = set(open(f"{OUT}/progress.txt").read().split())
    covered = [M.col[s] for s in sorted(done) if s in M.col]
    assert F.acc.max() < LOCK and pd.Timestamp(M.sess[-1]) < LOCK
    W, passed, verdicts = [], [], []
    def add(title, text):
        W.append(f"\n### {title}\n\n{text}")
    add("Study counts", md(["Item", "Count"], [["8-K filings accepted before 2025 on names in the price file", f"{len(F):,}"],
        ["of which earnings filings (item 2.02)", f"{int(F.earn.sum()):,}"], ["sessions in the price matrix", f"{len(M.sess):,} ({M.sess[0]} to {M.sess[-1]})"],
        ["names with a downloaded index", f"{len(covered):,}"], ["time zone of the index", zone]]
        + [[f"{n} (item {c}) filings", f"{int(F.types.map(lambda t: n in t).sum()):,}"] for n, c in TYPES]))
    main, lines, info_etb, info_tier, info_year = [], [], [], [], []
    seed = 1000
    for typ, code in TYPES:
        for k in (5, 20):
            T = part_a(M, F, typ, k)
            for side, sname, etb in ((1, "long", None), (-1, "short", True)):
                seed += 10; name = f"{typ} item {code}, {k} sessions, {sname}"
                ev = evaluate(M, T, side, etb, seed) if len(T) else None
                if ev is None:
                    lines.append([name] + ["FAIL"] * 8 + ["fail"]); verdicts.append((name, [False] * 8, None)); continue
                (gt, st), (gv, sv) = ev["train"], ev["val"]
                main += [stat_cells(name, "train", st), stat_cells(name, "validation", sv)]
                L = pass_lines(st, sv)
                lines.append([name] + ["pass" if x else "FAIL" for x in L] + ["PASS" if all(L) else "fail"])
                verdicts.append((name, L, (st, sv)))
                if all(L):
                    passed.append(dict(part="A", type=typ, item=code, hold=k, side=sname))
                g = pd.concat([gt, gv])
                for tr in ("25-100M", "100M-1B", ">1B"):
                    x = g[g.adv.map(tier) == tr]
                    info_tier.append([name, tr, f"{len(x):,}", pct(x.excess.mean()) if len(x) else "", pct(x.excess.median()) if len(x) else ""])
                for y, x in g.groupby(g.d.dt.year):
                    info_year.append([name, y, f"{len(x):,}", pct(x.excess.mean()), pct(x.excess.median())])
            g = sided(M, T, -1, False) if len(T) else T
            for tag, val in (("train", False), ("validation", True)):
                x = g[g.val == val] if len(g) else g
                info_etb.append([f"{typ} item {code}, {k} sessions, short, NOT easy to borrow", tag, f"{len(x):,}"]
                                + ([pct(x.plain.mean()), pct(x.plain.median()), pct(x.excess.mean()), pct(x.excess.median())] if len(x) else [""] * 4))
    add("A1 The 48 cells of part A", md(HEAD, main))
    LH = ["Cell", "1 counts", "2 train above zero", "3 train t of 3.0", "4 train beats random", "5 train without 10 weeks", "6 validation above zero",
          "7 validation beats random", "8 validation without 10 weeks"]
    add("A2 Pass mark, part A", md(LH + ["Verdict"], lines))
    add("A3 For information: short side on names that are not easy to borrow", md(["Cell", "Period", "Trades", "Mean plain", "Median plain", "Mean excess", "Median excess"], info_etb))

    # ---- part B
    sig = part_b_signals(M, F, covered)
    sd = pd.to_datetime(M.sess[sig.D.values])
    add("B0 Signals of part B", md(["Period", "Signals", "Group F", "Group E", "Group X", "Up", "Down"],
        [[pn, f"{m.sum():,}"] + [f"{(sig[m].group == g).sum():,}" for g in "FEX"] + [f"{(sig[m].dirn == 1).sum():,}", f"{(sig[m].dirn == -1).sum():,}"]
         for pn, m in (("Train", pd.to_datetime(M.sess[sig.e.values]) < VAL_START), ("Validation", pd.to_datetime(M.sess[sig.e.values]) >= VAL_START))]))
    bmain, blines, binfo, betb = [], [], [], []
    for k in (5, 10):
        T = part_b_trades(M, sig, k)
        def cell(group, mode, leg, etb="auto"):
            side = 1 if leg == "long" else -1
            dirn = side if mode == "follow" else -side
            return T[(T.group == group) & (T.dirn == dirn)], side, ((True if side == -1 else None) if etb == "auto" else etb)
        for group, mode in (("F", "follow"), ("X", "fade")):
            for leg in ("long", "short"):
                seed += 10; name = f"B {mode} group {group}, {k} sessions, {leg}"
                t_, side, etb = cell(group, mode, leg); ev = evaluate(M, t_, side, etb, seed)
                o_, _, _ = cell("X" if group == "F" else "F", mode, leg); other = sided(M, o_, side, etb); ot = other[~other.val]
                (gt, st), (gv, sv) = ev["train"], ev["val"]
                dt, dn = month_diff_t(gt, ot) if len(gt) and len(ot) else (float("nan"), 0)
                om = ot.excess.mean() if len(ot) else float("nan")
                L = pass_lines(st, sv, dt, om)
                bmain += [stat_cells(name, "train", st), stat_cells(name, "validation", sv)]
                blines.append([name] + ["pass" if x else "FAIL" for x in L] + [pct(om), f"{dt:.2f} ({dn} months)", "PASS" if all(L) else "fail"])
                verdicts.append((name, L, (st, sv)))
                if all(L):
                    passed.append(dict(part="B", group=group, trade=mode, hold=k, leg=leg))
                g = pd.concat([gt, gv])
                for tr in ("25-100M", "100M-1B", ">1B"):
                    x = g[g.adv.map(tier) == tr]
                    info_tier.append([name, tr, f"{len(x):,}", pct(x.excess.mean()) if len(x) else "", pct(x.excess.median()) if len(x) else ""])
                for y, x in g.groupby(g.d.dt.year):
                    info_year.append([name, y, f"{len(x):,}", pct(x.excess.mean()), pct(x.excess.median())])
                t2, side, _ = cell(group, mode, leg, etb=False)
                if leg == "short":
                    g2 = sided(M, t2, side, False)
                    for tag, val in (("train", False), ("validation", True)):
                        x = g2[g2.val == val]
                        betb.append([name + ", NOT easy to borrow", tag, f"{len(x):,}"] + ([pct(x.plain.mean()), pct(x.plain.median()), pct(x.excess.mean()), pct(x.excess.median())] if len(x) else [""] * 4))
        for group, mode in (("F", "fade"), ("X", "follow"), ("E", "follow"), ("E", "fade")):
            for leg in ("long", "short"):
                seed += 10; name = f"B {mode} group {group}, {k} sessions, {leg} (information)"
                t_, side, etb = cell(group, mode, leg); ev = evaluate(M, t_, side, etb, seed)
                binfo += [stat_cells(name, "train", ev["train"][1]), stat_cells(name, "validation", ev["val"][1])]
    add("B1 The 8 cells of part B", md(HEAD, bmain))
    add("B2 Pass mark, part B", md(LH + ["9 beats the other group, t of 2.0", "Other group mean (train)", "t of monthly differences", "Verdict"], blines))
    add("B3 For information: mirror trades and group E (earnings filings)", md(HEAD, binfo))
    add("B4 For information: short legs on names that are not easy to borrow", md(["Cell", "Period", "Trades", "Mean plain", "Median plain", "Mean excess", "Median excess"], betb))
    add("C1 For information: every cell by liquidity tier (train and validation together)", md(["Cell", "Tier", "Trades", "Mean excess", "Median excess"], info_tier))
    add("C2 For information: every cell by year of entry", md(["Cell", "Year", "Trades", "Mean excess", "Median excess"], info_year))
    json.dump(dict(spec="docs/design_filings-index-spec-2026-12-07.md", passed=passed), open(passed_path, "w"), indent=1)
    V = []
    for name, L, s in verdicts:
        if s is None or s[0]["n"] == 0:
            V.append([name, "fail", "no trades", "", "", "", ""]); continue
        st, sv = s
        V.append([name, "PASS" if all(L) else "fail", ", ".join(str(i + 1) for i, x in enumerate(L) if not x) or "none",
                  f"{st['n']:,}", pct(st["mean"]), f"{st['t']:.2f}", pct(sv["mean"]) if sv["n"] else "n/a"])
    open(f"{OUT}/verdicts.md", "w").write(md(["Cell", "Verdict", "Lines failed", "Train trades", "Train mean excess", "Train t", "Validation mean excess"], V))
    open(f"{OUT}/tables.md", "w").write("\n".join(W))
    print(open(f"{OUT}/verdicts.md").read()); print("PASSED:", passed); print("ANALYSIS COMPLETE")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "download":
        download()
    elif cmd == "check":
        check()
    elif cmd == "analyse":
        analyse(sys.argv[2])
