"""Long horizon research, part 1 build (spec docs/design_long-horizon-data-and-fundamentals-spec-2026-12-08.md).

  lh_build.py facts    reported figures as first reported, by quarter      -> /home/trader/research/lh/quarters.pkl
  lh_build.py prices   the price store, one series per company            -> /home/trader/research/lh/prices/store.pkl
  lh_build.py report   data report and gate of section 4 (no returns)     -> /home/trader/research/lh/data_report.md
                       exit code 4 when the gate fails

THE LOCK: every figure filed on or after 2025-01-01 is dropped when the file is loaded, and the
store holds no bar after 2024-12-31. This file computes no return.
"""
from __future__ import annotations

import bisect
import glob
import json
import os
import pickle
import statistics
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import date

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lh_fetch as F  # noqa: E402

ROOT = F.ROOT
QUARTERS_PKL = f"{ROOT}/quarters.pkl"
STORE = f"{ROOT}/prices/store.pkl"
PIECES_JSON = f"{ROOT}/prices/pieces.json"
LOCK = "2025-01-01"                       # first day that is locked
LOCK_ORD = date(2025, 1, 1).toordinal()
FACT_FORMS = ("10-Q", "10-K", "10-Q/A", "10-K/A")
TAGS = dict(
    sales=["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet",
           "RevenueFromContractWithCustomerIncludingAssessedTax"],
    op=["OperatingIncomeLoss"],
    eps=["EarningsPerShareDiluted"],
)
UNITS = dict(sales="USD", op="USD", eps="USD/shares")
METRICS = ("sales", "op", "eps")
SIGNALS = ("S1", "S2", "S3", "S4", "S5")
STALE_DAYS = 135
MIN_BASE_SALES = 10e6
GAP_SESSIONS = 10
CLAIM_DAYS = 200
LIQ_CLOSE, LIQ_ADV = 5.0, 25e6
TABLE_A = dict(XLNX="2022-02-11", CELG="2019-11-20", RHT="2019-07-08", ESRX="2018-12-20", TIF="2021-01-06",
               ALXN="2021-07-20", MXIM="2021-08-25", CERN="2022-06-07", VIAB="2019-12-04", APC="2019-08-08",
               RTN="2020-04-02", ETFC="2020-10-01", AGN="2020-05-08", TWTR="2022-10-27", ATVI="2023-10-13",
               MON="2018", TWX="2018-06-14", AET="2018-11-28", SIVB="2023-03-09", FRC="2023-04-28")


def ordn(s: str) -> int:
    return date(int(s[:4]), int(s[5:7]), int(s[8:10])).toordinal()


def iso(o: int) -> str:
    return date.fromordinal(int(o)).isoformat()


# ------------------------------------------------------------------ reported figures

def extract(doc: dict) -> dict[str, list[tuple]]:
    """One company facts document -> metric -> [(start, end, value, filed, tag rank)].
    THE LOCK: a figure filed on or after 2025-01-01 is dropped here, at loading."""
    out = {m: [] for m in METRICS}
    gaap = (doc.get("facts") or {}).get("us-gaap") or {}
    for m in METRICS:
        for rank, tag in enumerate(TAGS[m]):
            for x in ((gaap.get(tag) or {}).get("units") or {}).get(UNITS[m], []):
                if x.get("form") not in FACT_FORMS or "start" not in x or "filed" not in x or x.get("val") is None:
                    continue
                if x["filed"] >= LOCK:
                    continue
                out[m].append((x["start"], x["end"], float(x["val"]), x["filed"], rank))
    return out


def first_reported(rows: list[tuple]) -> list[tuple]:
    """Spec 2.4: for each period the value with the earliest filed date; later restated values are never
    used. Between the sales tags, the earliest filed wins and the order of preference breaks a tie.
    -> [(start ordinal, end ordinal, value, filed ordinal)]"""
    best: dict[tuple, tuple] = {}
    for start, end, val, filed, rank in rows:
        k = (start, end)
        if k not in best or (filed, rank) < (best[k][3], best[k][4]):
            best[k] = (start, end, val, filed, rank)
    return sorted((ordn(s), ordn(e), v, ordn(f)) for s, e, v, f, _ in best.values())


def build_quarters(first: list[tuple]) -> list[tuple]:
    """Spec 2.5 -> [(quarter end ordinal, value, public ordinal)], one per quarter end, by end.
    A quarter is a period of 80 to 100 days. The fourth quarter is the annual figure (350 to 380 days)
    minus the nine month figure (260 to 290 days, same start), or minus the three quarters inside the
    year; it becomes public on the filed date of the annual figure."""
    direct: dict[int, tuple] = {}
    for s, e, v, f in first:
        if 80 <= e - s <= 100 and (e not in direct or f < direct[e][2]):
            direct[e] = (s, v, f)
    out = {e: (v, f) for e, (s, v, f) in direct.items()}
    nine = [(s, e, v, f) for s, e, v, f in first if 260 <= e - s <= 290]
    for s, e, v, f in first:
        if not 350 <= e - s <= 380:
            continue
        cand = [n for n in nine if abs(n[0] - s) <= 7 and 75 <= e - n[1] <= 105]
        if cand:
            n = min(cand, key=lambda n: n[3])
            val, pub = v - n[2], max(f, n[3])
        else:
            three = [(qe, qv, qf) for qe, (qs, qv, qf) in direct.items() if qs >= s - 7 and qe <= e - 75]
            if len(three) != 3:
                continue
            val, pub = v - sum(q[1] for q in three), max([f] + [q[2] for q in three])
        near = [qe for qe in out if abs(qe - e) <= 3]
        if near and min(out[qe][1] for qe in near) <= pub:
            continue                                  # the quarter was reported alone no later: keep that
        for qe in near:
            del out[qe]
        out[e] = (val, pub)
    return sorted((e, v, p) for e, (v, p) in out.items())


def quarter_table(doc: dict, *more: dict) -> dict:
    """-> dict(ends=[ordinal], sales=[(value, public)|None], op=[...], eps=[...])
    Further documents are earlier SEC numbers of the same company (amendment of 2026-12-08): their
    figures are pooled before the first reported value of each period is chosen."""
    ex = extract(doc)
    for d in more:
        for m, rows in extract(d).items():
            ex[m] += rows
    q = {m: {e: (v, p) for e, v, p in build_quarters(first_reported(ex[m]))} for m in METRICS}
    ends = sorted(set().union(*[set(q[m]) for m in METRICS]))
    merged: list[int] = []                            # ends of the three figures within 3 days are one quarter
    for e in ends:
        if not merged or e - merged[-1] > 3:
            merged.append(e)
    def pick(m, e):
        c = [q[m][x] for x in ends if 0 <= x - e <= 3 and x in q[m]]
        return c[0] if c else None
    return dict(ends=merged, **{m: [pick(m, e) for e in merged] for m in METRICS})


def facts_stage():
    comp = json.load(open(f"{ROOT}/companies.json"))
    want = {int(c) for c in comp}
    merged = {int(k): v for k, v in json.load(open(PIECES_JSON))["merged"].items()} if os.path.exists(PIECES_JSON) else {}
    out, missing, n = {}, 0, 0
    with zipfile.ZipFile(f"{F.SEC}/companyfacts.zip") as z:
        names = set(z.namelist())
        for cik in sorted(want):
            name = f"CIK{cik:010d}.json"
            if name not in names:
                missing += 1; continue
            try:
                doc = json.loads(z.read(name))
            except Exception:
                missing += 1; continue
            older = [json.loads(z.read(f"CIK{c:010d}.json")) for c in merged.get(cik, []) if f"CIK{c:010d}.json" in names]
            t = quarter_table(doc, *older)
            if t["ends"]:
                out[cik] = t
            n += 1
            if n % 2000 == 0:
                F.log(f"facts {n} companies read")
    worst = max((p for t in out.values() for m in METRICS for x in t[m] if x for p in [x[1]]), default=0)
    assert worst < LOCK_ORD, "a figure filed in 2025 or later survived loading"
    with open(QUARTERS_PKL, "wb") as f:
        pickle.dump(out, f)
    F.log(f"FACTS DONE companies asked {len(want)}, no facts file {missing}, with quarters {len(out)}, "
          f"companies with an earlier SEC number pooled {sum(1 for c in merged if c in out)}, "
          f"latest public date {iso(worst)}")


# ------------------------------------------------------------------ signals (no prices, no returns)

def _known(t, m, i, f_ord):
    x = t[m][i]
    return x[0] if x is not None and x[1] < f_ord else None


def _lag(t, i0, k):
    """Index of the quarter k quarters before quarter i0 (end within 20 days of the expected end)."""
    target = t["ends"][i0] - round(k * 91.3125)
    j = bisect.bisect_left(t["ends"], target)
    best = None
    for c in (j - 1, j):
        if 0 <= c < len(t["ends"]) and abs(t["ends"][c] - target) <= 20:
            if best is None or abs(t["ends"][c] - target) < abs(t["ends"][best] - target):
                best = c
    return best


def signals_at(t: dict, f_ord: int) -> dict[str, float]:
    """S1 to S4 of one company on formation day f_ord, from figures public BEFORE that day."""
    assert f_ord < LOCK_ORD, "formation day inside the locked period"
    q0 = None
    for i in range(len(t["ends"]) - 1, -1, -1):
        pubs = [t[m][i][1] for m in METRICS if t[m][i] is not None and t[m][i][1] < f_ord]
        if pubs:
            q0, pub0 = i, min(pubs); break
    if q0 is None or f_ord - pub0 > STALE_DAYS:
        return {}
    idx = {k: _lag(t, q0, k) for k in range(1, 12)}; idx[0] = q0

    def val(m, k):
        return None if idx.get(k) is None else _known(t, m, idx[k], f_ord)

    def growth(k):
        a, b = val("sales", k), val("sales", k + 4)
        return None if a is None or b is None or b < MIN_BASE_SALES else a / b - 1

    out = {}
    g0, g1 = growth(0), growth(1)
    if g0 is not None:
        out["S2"] = g0
        if g1 is not None:
            out["S1"] = g0 - g1
    s0, s4, o0, o4 = val("sales", 0), val("sales", 4), val("op", 0), val("op", 4)
    if None not in (s0, s4, o0, o4) and s0 > 0 and s4 > 0:
        out["S3"] = o0 / s0 - o4 / s4
    ch = []
    for k in range(8):                                # the last 8 yearly changes, q0's own included
        a, b = val("eps", k), val("eps", k + 4)
        ch.append(None if a is None or b is None else a - b)
    have = [c for c in ch if c is not None]
    if ch[0] is not None and len(have) >= 6:
        sd = statistics.stdev(have)
        if sd > 0:
            out["S4"] = ch[0] / sd
    return out


def add_s5(rows: dict[int, dict]) -> None:
    """S5: the average percentile rank on S1, S3 and S4 among the companies given that have all three."""
    full = [c for c, s in rows.items() if all(k in s for k in ("S1", "S3", "S4"))]
    if not full:
        return
    tot = np.zeros(len(full))
    for k in ("S1", "S3", "S4"):
        tot += pd.Series([rows[c][k] for c in full]).rank(pct=True).to_numpy()
    for c, v in zip(full, tot / 3):
        rows[c]["S5"] = float(v)


# ------------------------------------------------------------------ prices

def split_pieces(idx: list[int]) -> list[tuple[int, int]]:
    """Session numbers of a ticker's bars -> [(first position, last position)] of each piece;
    a new piece starts after every gap of more than 10 sessions."""
    out, a = [], 0
    for i in range(1, len(idx)):
        if idx[i] - idx[i - 1] - 1 > GAP_SESSIONS:
            out.append((a, i - 1)); a = i
    if idx:
        out.append((a, len(idx) - 1))
    return out


def claimants(first_ord: int, last_ord: int, companies: dict[int, list[int]]) -> list[int]:
    """Companies with a 10-K or 10-Q filed inside the piece or within 200 days before or after it."""
    lo, hi = first_ord - CLAIM_DAYS, last_ord + CLAIM_DAYS
    return sorted(c for c, filed in companies.items() if any(lo <= f <= hi for f in filed))


def resolve(who: list[int], info: dict[int, dict]) -> tuple[int, list[int], str] | None:
    """Several companies claim one piece (amendment of 2026-12-08, Ian: use Claude's recommendations).
    info: cik -> dict(source, filed=[ordinals]). -> (company that gets the piece, earlier SEC numbers of
    the same company, rule used), or None when the piece is dropped.
      1. Exactly one claimant is in the SEC's current ticker file: it wins over companies that only have
         a candidate ticker. A candidate whose last filing is before the winner's first filing, and not
         more than 200 days before it, is the same company under its earlier SEC number.
      2. No claimant is in the current file: if they hold the ticker one after the other (each one's
         last filing before the next one's first, not more than 200 days apart) they are one company,
         named by its latest number. Otherwise the piece is dropped, as before."""
    span = {c: (min(info[c]["filed"]), max(info[c]["filed"])) for c in who}
    follows = lambda a, b: span[a][1] < span[b][0] and span[b][0] - span[a][1] <= CLAIM_DAYS
    cur = [c for c in who if info[c].get("source") == "current"]
    if len(cur) == 1:
        chain, head = [], cur[0]
        while True:
            prev = [c for c in who if c not in chain and c != cur[0] and follows(c, head)]
            if len(prev) != 1:
                break
            chain.append(prev[0]); head = prev[0]
        return cur[0], chain, "current"
    if not cur:
        order = sorted(who, key=lambda c: span[c])
        if all(follows(a, b) for a, b in zip(order, order[1:])):
            return order[-1], order[:-1], "chain"
    return None


def load_raw(adj: str) -> dict[str, list[tuple]]:
    out = {}
    for p in sorted(glob.glob(f"{F.RAW}/{adj}/batch_*.pkl")):
        out.update(pickle.load(open(p, "rb"))["bars"])
    return out


def assemble(split: dict, alla: dict, comp: dict) -> tuple[pd.DataFrame, dict]:
    """-> (store frame, piece record). comp: cik -> {ticker, filed:[iso]}"""
    sessions = [b[0] for b in split["SPY"] if b[0] < LOCK]
    pos = {d: i for i, d in enumerate(sessions)}
    by_ticker = defaultdict(dict)
    for cik, v in comp.items():
        if v["ticker"]:
            by_ticker[v["ticker"]][int(cik)] = [ordn(x) for x in v["filed"]]
    info = {int(c): dict(source=v.get("source", "candidate"), filed=[ordn(x) for x in v["filed"]]) for c, v in comp.items()}
    frames, rec = [], dict(given=0, unclaimed=[], two_claims=[], no_bars=[], merged={}, current_wins=[], chains=[])
    for sym in sorted(by_ticker):
        bars = [b for b in split.get(sym, []) if b[0] in pos]          # market sessions only; the lock is in `pos`
        if not bars:
            rec["no_bars"].append(sym); continue
        adj = {b[0]: b for b in alla.get(sym, [])}
        idx = [pos[b[0]] for b in bars]
        for a, z in split_pieces(idx):
            first, last = bars[a][0], bars[z][0]
            who = claimants(ordn(first), ordn(last), by_ticker[sym])
            if len(who) == 0:
                rec["unclaimed"].append([sym, first, last]); continue
            if len(who) > 1:
                res = resolve(who, info)
                if res is None:
                    rec["two_claims"].append([sym, first, last, who]); continue
                winner, older, rule = res
                rec["current_wins" if rule == "current" else "chains"].append([sym, first, last, winner, older, len(who)])
                if older:
                    rec["merged"][winner] = sorted(set(rec["merged"].get(winner, [])) | set(older))
                who = [winner]
            rows = [(who[0], sym, b[0], b[1], b[2], b[3], b[4], b[5], adj[b[0]][1], adj[b[0]][4])
                    for b in bars[a:z + 1] if b[0] in adj]
            frames.append(rows); rec["given"] += 1
    spy_adj = {b[0]: b for b in alla["SPY"]}
    frames.append([(0, "SPY", b[0], b[1], b[2], b[3], b[4], b[5], spy_adj[b[0]][1], spy_adj[b[0]][4])
                   for b in split["SPY"] if b[0] in pos and b[0] in spy_adj])
    df = pd.DataFrame([r for fr in frames for r in fr], columns=["cik", "sym", "d", "o", "h", "l", "c", "v", "ao", "ac"])
    df = lock_filter(df)
    return df, rec


def lock_filter(df: pd.DataFrame) -> pd.DataFrame:
    """THE LOCK: the store holds no bar after 2024-12-31."""
    return df[df.d < LOCK].reset_index(drop=True)


def load_store() -> pd.DataFrame:
    df = pd.read_pickle(STORE)
    assert df.d.max() < LOCK, "the store holds a bar after 2024-12-31"
    return df


def prices_stage():
    comp = json.load(open(f"{ROOT}/companies.json"))
    split, alla = load_raw("split"), load_raw("all")
    df, rec = assemble(split, alla, comp)
    assert df.d.max() < LOCK
    df.to_pickle(STORE)
    json.dump(rec, open(PIECES_JSON, "w"))
    F.log(f"PRICES DONE rows {len(df)}, companies {df.cik.nunique() - 1}, pieces given {rec['given']}, "
          f"current file wins {len(rec['current_wins'])}, chains {len(rec['chains'])}, companies with an earlier number {len(rec['merged'])}, "
          f"unclaimed {len(rec['unclaimed'])}, two claims {len(rec['two_claims'])}, tickers without bars {len(rec['no_bars'])}, "
          f"last bar {df.d.max()}")


# ------------------------------------------------------------------ formation days and the liquid rule

def formation_days(sessions: list[str]) -> list[str]:
    """The last session of each month, 2016-03-31 to 2024-11-29."""
    last = {}
    for d in sessions:
        last[d[:7]] = d
    return [d for m, d in sorted(last.items()) if "2016-03" <= m <= "2024-11"]


def liquid_on(df: pd.DataFrame, days: list[str]) -> dict[str, set[int]]:
    """Day -> companies liquid on it: split adjusted close 5 or more and the average dollar volume
    of the 20 sessions ending that day 25 million or more."""
    x = df[df.cik != 0].sort_values(["cik", "d"])
    dv = (x.c * x.v)
    adv = dv.groupby(x.cik, sort=False).transform(lambda s: s.rolling(20).mean())
    ok = x[(x.c >= LIQ_CLOSE) & (adv >= LIQ_ADV) & x.d.isin(days)]
    return {d: set(g.cik) for d, g in ok.groupby("d")}


def signal_table(quarters: dict, liquid: dict[str, set[int]]) -> dict[str, dict[int, dict]]:
    """Day -> cik -> signals, for the liquid companies of the day (S5 ranked among them)."""
    out = {}
    for d, ciks in sorted(liquid.items()):
        f_ord = ordn(d)
        rows = {}
        for c in ciks:
            if c in quarters:
                s = signals_at(quarters[c], f_ord)
                if s:
                    rows[c] = s
        add_s5(rows)
        out[d] = rows
    return out


# ------------------------------------------------------------------ data report and gate

def gate(df: pd.DataFrame, sessions: list[str]) -> list[tuple]:
    pos = {d: i for i, d in enumerate(sessions)}
    ends = df[df.cik != 0].groupby(["sym", "cik"]).d.max()
    out = []
    for sym, want in TABLE_A.items():
        got = sorted(ends[sym].tolist()) if sym in ends.index.get_level_values(0) else []
        if sym == "MON":
            ok = any(g[:4] == "2018" for g in got)
        else:
            w = bisect.bisect_left(sessions, want)
            ok = any(abs(pos[g] - w) <= 5 for g in got)
        out.append((sym, want, ", ".join(got) if got else "not in the store", ok))
    return out


def report_stage():
    comp = {int(k): v for k, v in json.load(open(f"{ROOT}/companies.json")).items()}
    rec = json.load(open(PIECES_JSON))
    df = load_store()
    quarters = pickle.load(open(QUARTERS_PKL, "rb"))
    sessions = sorted(df[df.cik == 0].d.unique())
    L = ["## Data report and gate (written before any return was computed)", ""]
    src = Counter(v["source"] for v in comp.values())
    L += ["### 1. Companies and tickers", "",
          "| | Count |", "|---|---|",
          f"| Companies that filed a 10-K or 10-Q from 2014-01-01 to 2024-12-31 | {len(comp):,} |",
          f"| With a ticker from the SEC's current ticker file | {src['current']:,} |",
          f"| With a candidate ticker from their file names | {src['candidate']:,} |",
          f"| Unmatched (no candidate) | {src['none']:,} |", ""]
    json.dump(sorted(c for c, v in comp.items() if v["source"] == "none"), open(f"{ROOT}/unmatched.json", "w"))
    cand_top = Counter(v["ticker"] for v in comp.values() if v["source"] == "candidate").most_common(15)
    L += ["The unmatched company numbers are listed in `/home/trader/research/lh/unmatched.json`.", "",
          "Most frequent candidate tickers (many companies sharing one candidate means the file names were given "
          "by a filing agent, not by the company): " + ", ".join(f"{t} {n:,}" for t, n in cand_top) + ".", ""]
    per = df[df.cik != 0].groupby("cik").agg(sym=("sym", "first"), first=("d", "min"), last=("d", "max"), n=("d", "size"))
    last_session = sessions[-1]
    gone = per[per["last"] < last_session]
    by_src = Counter(comp[c]["source"] for c in per.index)
    L += ["### 2. Bars", "", "| | Count |", "|---|---|",
          f"| Tickers asked for | {len({v['ticker'] for v in comp.values() if v['ticker']}):,} |",
          f"| Tickers for which Alpaca returned no bar | {len(rec['no_bars']):,} |",
          f"| Companies with bars in the store | {len(per):,} |",
          f"| of these, ticker from the current file | {by_src['current']:,} |",
          f"| of these, candidate ticker | {by_src['candidate']:,} |",
          f"| Companies whose bars end before {last_session} (recovered delisted) | {len(gone):,} |",
          f"| Pieces given to a company | {rec['given']:,} |",
          f"| of these, several claimants, given to the one in the current ticker file | {len(rec['current_wins']):,} |",
          f"| of these, several claimants holding the ticker one after the other, treated as one company | {len(rec['chains']):,} |",
          f"| Companies whose figures include an earlier SEC number | {len(rec['merged']):,} |",
          f"| Pieces dropped, no company claims them | {len(rec['unclaimed']):,} |",
          f"| Pieces dropped, two or more companies claim them and neither rule applies | {len(rec['two_claims']):,} |",
          f"| Bars in the store (SPY included) | {len(df):,} |",
          f"| First and last bar | {df.d.min()} and {df.d.max()} |", "",
          "Alpaca holds no bar before 2016-01-04, although bars were asked for from 2015-01-01.", ""]
    L += ["Companies whose bars end before the last session, by last year of trading:", "",
          "| Last year | Companies |", "|---|---|"]
    for y, n in sorted(Counter(d[:4] for d in gone["last"]).items()):
        L.append(f"| {y} | {n:,} |")
    L += ["", "Pieces still dropped because two or more companies claim them, by ticker (pieces, companies claiming):", ""]
    tc = defaultdict(lambda: [0, set()])
    for sym, a, z, who in rec["two_claims"]:
        tc[sym][0] += 1; tc[sym][1] |= set(who)
    L.append(", ".join(f"{s} ({n}, {len(w)})" for s, (n, w) in sorted(tc.items())) or "none")
    L += ["", f"Full lists of dropped pieces: `{PIECES_JSON}`.", ""]

    g = gate(df, sessions)
    passed = sum(1 for x in g if x[3])
    L += ["### 3. Gate", "", "| Symbol | Last bar in table A | Last bar of each series in the store | Pass |", "|---|---|---|---|"]
    L += [f"| {s} | {w if s != 'MON' else 'must end in 2018'} | {got} | {'yes' if ok else 'NO'} |" for s, w, got, ok in g]
    L += ["", f"**{passed} of 20 pass; 18 are needed. The gate {'PASSES' if passed >= 18 else 'FAILS'}.**", ""]

    days = [d for d in formation_days(sessions) if d[5:7] == "06"]
    liq = liquid_on(df, days)
    sig = signal_table(quarters, liq)
    L += ["### 4. Liquid names and signals at the last session of June", "",
          "| Day | Liquid | of these delisted later | S1 | S2 | S3 | S4 | S5 |", "|---|---|---|---|---|---|---|---|"]
    gone_set = set(gone.index)
    for d in days:
        n = {k: sum(1 for s in sig[d].values() if k in s) for k in SIGNALS}
        L.append(f"| {d} | {len(liq.get(d, ())):,} | {len(liq.get(d, set()) & gone_set):,} | " + " | ".join(f"{n[k]:,}" for k in SIGNALS) + " |")
    L += ["", "### 5. Quarterly sales as built, 2022 and 2023, for checking against the companies' own reports", "",
          "Quarters with an end date in 2022 or 2023. Sales in millions of dollars, as first reported.", "",
          "| Company | Quarter end | Sales, million | Public date |", "|---|---|---|---|"]
    cur = F.current_tickers()
    cik_of = {t: c for c, t in cur.items()}
    for sym in ("AAPL", "MU", "KO", "WMT", "CRM"):
        t = quarters.get(cik_of.get(sym))
        rows = [] if t is None else [(e, t["sales"][i]) for i, e in enumerate(t["ends"])
                                    if "2022-01-01" <= iso(e) <= "2023-12-31" and t["sales"][i] is not None]
        if not rows:
            L.append(f"| {sym} | none built | | |")
        for e, (v, p) in rows:
            L.append(f"| {sym} | {iso(e)} | {v / 1e6:,.0f} | {iso(p)} |")
    L.append("")
    open(f"{ROOT}/data_report.md", "w").write("\n".join(L))
    json.dump(dict(passed=passed, ok=passed >= 18), open(f"{ROOT}/gate.json", "w"))
    F.log(f"REPORT DONE gate {passed}/20 {'PASS' if passed >= 18 else 'FAIL'}")
    if passed < 18:
        sys.exit(4)


if __name__ == "__main__":
    dict(facts=facts_stage, prices=prices_stage, report=report_stage)[sys.argv[1]]()
