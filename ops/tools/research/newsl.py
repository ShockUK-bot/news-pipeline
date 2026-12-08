#!/usr/bin/env python3
"""Studies L and E: label checks, the freeze, and the event study on the labels.

Spec: docs/design_news-labels-spec-2026-12-07.md, sections 5 and 6.

Usage:
  newsl.py checks FROZEN.json    label checks (no price is read); writes checks.md, appendix.md and FROZEN.json.
                                 Exit 6: invalid share above 2 percent. Exit 7: a keyword gate failed.
  newsl.py study FROZEN.json PASSED.json
                                 the event study. Refuses to run unless labels.jsonl has the frozen hash
                                 and FROZEN.json is committed. Writes tables.md, verdicts.md and PASSED.json.
"""
import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import zlib

import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT = "/home/trader/research/newsl"
ITEMS, LABELS = f"{OUT}/items.jsonl", f"{OUT}/labels.jsonl"
DAILY = "/home/trader/research/combo/daily.pkl"
ASSETS = "/home/trader/research/combo/assets.json"
M30 = "/home/trader/research/combo4h/m30"
DISC = ("2026-08-03", "2026-10-30")
CHECK = ("2026-11-02", "2026-11-27")
LAST_BAR_DAY = "2026-12-04"
SUPPLIER_CUT = "2026-10-21"                      # Benzinga to this session, fiscal.ai after
EARLY_CLOSE = {"2026-11-27": 13 * 60}            # regular session ends 13:00 New York
OPEN_HM = 570
COST = 0.001
NREF = 10
EXITS = ("day", "5d")

LONG = ["guidance_raise", "analyst_upgrade", "contract_win", "clinical_regulatory_positive",
        "buyback_or_dividend_raise"]
SHORT = ["guidance_cut", "analyst_downgrade", "clinical_regulatory_negative", "offering_or_dilution",
         "legal_or_investigation"]
OTHER = ["earnings_results", "guidance_other", "analyst_target_raise", "analyst_target_cut", "analyst_initiation",
         "mna_target", "mna_acquirer", "partnership_or_product", "management_change", "holder_transaction",
         "commentary", "other"]
EVENT_TYPES = LONG + SHORT + OTHER
CELLS = [(t, "long", x) for t in LONG for x in EXITS] + [(t, "short", x) for t in SHORT for x in EXITS]

GATES = [("headline contains 'upgrades'", r"upgrades", "analyst_upgrade", 0.90),
         ("headline contains 'downgrades'", r"downgrades", "analyst_downgrade", 0.90),
         ("raises (fy|full|q[1-4]).*(guidance|outlook)", r"raises (fy|full|q[1-4]).*(guidance|outlook)",
          "guidance_raise", 0.85),
         ("(lowers|cuts) (fy|full|q[1-4]).*(guidance|outlook)", r"(lowers|cuts) (fy|full|q[1-4]).*(guidance|outlook)",
          "guidance_cut", 0.85),
         ("public offering|registered direct|private placement", r"public offering|registered direct|private placement",
          "offering_or_dilution", 0.85)]
GATE_MIN = 30


# ---------------------------------------------------------------- small helpers
def pct(x, nd=2):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{100 * x:.{nd}f}%"


def num(x, nd=2):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{nd}f}"


def md(header, rows):
    s = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    s += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(s) + "\n"


def period(day):
    if DISC[0] <= day <= DISC[1]:
        return "D"
    if CHECK[0] <= day <= CHECK[1]:
        return "C"
    return None


def tier(adv):
    return "25-100M" if adv < 100e6 else ("100M-1B" if adv <= 1e9 else ">1B")


def tstat(x):
    x = np.asarray(x, float)
    if len(x) < 2 or x.std(ddof=1) == 0:
        return float("nan")
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x))))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def read_jsonl(path):
    return [json.loads(x) for x in open(path) if x.strip()]


def load_classes():
    src = open(os.path.join(REPO, "ops/tools/research/news_study.py")).read()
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


# ---------------------------------------------------------------- section 5: label checks (no price is read)
def gate_results(items, labels):
    """items, labels: lists of dicts. Benzinga items only. Returns list of dicts."""
    lab = {l["item_id"]: l["event_type"] for l in labels}
    out = []
    for name, pat, want, bar in GATES:
        rx = re.compile(pat)
        hit = [it for it in items if it.get("supplier") == "benzinga" and rx.search((it["headline"] or "").lower())]
        ok = sum(1 for it in hit if lab.get(it["item_id"]) == want)
        share = ok / len(hit) if hit else float("nan")
        out.append(dict(gate=name, pat=pat, want=want, bar=bar, n=len(hit), ok=ok, share=share,
                        counted=len(hit) >= GATE_MIN, passed=(len(hit) < GATE_MIN) or share >= bar))
    return out


def cmd_checks(frozen_path):
    items, labels = read_jsonl(ITEMS), read_jsonl(LABELS)
    ids = [l["item_id"] for l in labels]
    if len(ids) != len(set(ids)) or set(ids) != {it["item_id"] for it in items}:
        raise SystemExit(f"labels ({len(ids)}, distinct {len(set(ids))}) do not cover the items ({len(items)}) exactly")
    lab = {l["item_id"]: l for l in labels}
    S = []
    inv = sum(1 for l in labels if l["event_type"] == "invalid")
    retried = sum(1 for l in labels if l.get("attempts", 1) > 1)
    share = inv / len(labels)
    S.append("### Check 1: replies that were not valid\n")
    S.append(md(["Items", "Invalid after one retry", "Share", "Valid only on the retry", "Limit"],
                [[f"{len(labels):,}", inv, pct(share), retried, "2%"]]))
    gates = gate_results(items, labels)
    S.append("### Check 2: keyword gates (Benzinga period only)\n")
    S.append(md(["Gate", "Expected label", "Headlines", "With that label", "Share", "Needed", "Result"],
                [[f"`{g['gate']}`", g["want"], g["n"], g["ok"], pct(g["share"], 1), pct(g["bar"], 0),
                  ("pass" if g["passed"] else "FAIL") if g["counted"] else "fewer than 30 headlines, not counted"]
                 for g in gates]))
    for g in gates:
        if g["n"]:
            rx = re.compile(g["pat"])
            miss = [it for it in items if it.get("supplier") == "benzinga" and rx.search((it["headline"] or "").lower())
                    and lab[it["item_id"]]["event_type"] != g["want"]][:8]
            if miss:
                S.append(f"Examples labelled otherwise, gate `{g['gate']}`:\n")
                S.append("".join(f"* {lab[it['item_id']]['event_type']}: {it['headline'][:160]}\n" for it in miss))
    classes = load_classes()
    cn = [c for c, _ in classes] + ["other"]
    df = pd.DataFrame([dict(event=lab[it["item_id"]]["event_type"], cls=headline_class(it["headline"], classes),
                            supplier=it.get("supplier") or "unknown",
                            about=lab[it["item_id"]]["about_company"], new=lab[it["item_id"]]["new_information"])
                       for it in items])
    order = EVENT_TYPES + ["invalid"]
    S.append("### Check 3a: model label (rows) against the headline pattern class of `news_study.py` (columns)\n")
    ct = pd.crosstab(df.event, df.cls).reindex(index=order, columns=cn, fill_value=0)
    S.append(md(["Label"] + cn + ["All"], [[e] + [f"{int(v):,}" for v in ct.loc[e]] + [f"{int(ct.loc[e].sum()):,}"]
                                             for e in order]))
    S.append("### Check 3b: label counts for each supplier, with the two yes or no fields\n")
    sup = sorted(df.supplier.unique())
    rows = []
    for e in order:
        g = df[df.event == e]
        usable = g[(g.about == True) & (g.new == True)]            # noqa: E712
        rows.append([e] + [f"{int((g.supplier == s).sum()):,}" for s in sup] + [f"{len(g):,}"]
                    + [f"{int((g.about == True).sum()):,}", f"{int((g.new == True).sum()):,}", f"{len(usable):,}"]  # noqa: E712
                    + [f"{int((usable.supplier == s).sum()):,}" for s in sup])
    S.append(md(["Label"] + sup + ["All", "about_company true", "new_information true", "both true"]
                + [f"both true, {s}" for s in sup], rows))
    rng = np.random.default_rng(20261207)
    A = ["### Appendix: 10 random items for each event type\n",
         "Fields after the headline: about_company, new_information. Supplier in brackets.\n"]
    by = {}
    for it in items:
        by.setdefault(lab[it["item_id"]]["event_type"], []).append(it)
    for e in order:
        pool = by.get(e, [])
        A.append(f"\n**{e}** ({len(pool):,} items)\n")
        for i in sorted(rng.choice(len(pool), size=min(10, len(pool)), replace=False)) if pool else []:
            it = pool[int(i)]; l = lab[it["item_id"]]
            A.append(f"* {it['ticker']}: {it['headline'][:200]} | about {l['about_company']}, new {l['new_information']} "
                     f"[{it.get('supplier')}]")
    open(f"{OUT}/checks.md", "w").write("\n".join(S))
    open(f"{OUT}/appendix.md", "w").write("\n".join(A) + "\n")
    print("\n".join(S))
    if share > 0.02:
        print("STOP: invalid share above 2 percent")
        sys.exit(6)
    if not all(g["passed"] for g in gates):
        print("STOP: a keyword gate failed")
        sys.exit(7)
    json.dump(dict(spec="docs/design_news-labels-spec-2026-12-07.md", file=LABELS, sha256=sha256(LABELS),
                   items=len(labels)), open(frozen_path, "w"), indent=1)
    print(f"CHECKS DONE, frozen file written: {frozen_path}")


def verify_frozen(labels_path, frozen_path):
    """The event study refuses to run when the label file's hash differs from the frozen one."""
    if not os.path.exists(frozen_path):
        raise SystemExit("REFUSED: no frozen label file; run the checks and commit it first")
    fr = json.load(open(frozen_path))
    if sha256(labels_path) != fr["sha256"]:
        raise SystemExit("REFUSED: labels.jsonl does not have the frozen hash")
    return fr


def verify_committed(frozen_path):
    rel = os.path.relpath(os.path.abspath(frozen_path), REPO)
    a = subprocess.run(["git", "-C", REPO, "ls-files", "--error-unmatch", rel], capture_output=True)
    b = subprocess.run(["git", "-C", REPO, "status", "--porcelain", "--", rel], capture_output=True, text=True)
    if a.returncode != 0 or b.stdout.strip():
        raise SystemExit("REFUSED: the frozen label file is not committed")


# ---------------------------------------------------------------- section 6: prices
def exit_hm(day):
    """Start of the bar whose open is the 'day' exit: 15:30, or the last bar of an early close session."""
    return EARLY_CLOSE[day] - 30 if day in EARLY_CLOSE else 930


def pick_bars(x, sidx):
    """x: frame with t (UTC naive) and o. Returns (entry, dayexit) arrays over sessions.
    Only the 09:30 open and the open of the day exit bar of each session are taken; no other bar is used."""
    n = len(sidx)
    e, dx = np.full(n, np.nan), np.full(n, np.nan)
    if len(x) == 0:
        return e, dx
    et = x.t.dt.tz_localize("UTC").dt.tz_convert("America/New_York")
    day = et.dt.strftime("%Y-%m-%d").values
    hm = (et.dt.hour * 60 + et.dt.minute).values
    o = x.o.values.astype(float)
    for d, m, v in zip(day, hm, o):
        i = sidx.get(d)
        if i is None:
            continue
        if m == OPEN_HM:
            e[i] = v
        elif m == exit_hm(d) and d <= CHECK[1]:
            dx[i] = v
    return e, dx


class Prices:
    """E[sym, session] 09:30 open, X[sym, session] open of the day exit bar, plus liquidity facts from the daily file."""

    def __init__(self, sess, syms, E, X, liq, adv, pc, etb):
        self.sess, self.syms = list(sess), list(syms)
        self.sidx = {d: i for i, d in enumerate(self.sess)}
        self.yidx = {s: i for i, s in enumerate(self.syms)}
        self.E, self.X, self.liq, self.adv, self.pc = E, X, liq, adv, pc
        self.etb = np.asarray(etb, bool)
        self.spy = self.yidx["SPY"]

    def span(self, i, j, ex):
        """(entry, exit, spy entry, spy exit) for symbol rows i and session columns j (arrays)."""
        i, j = np.asarray(i), np.asarray(j)
        e = self.E[i, j]; se = self.E[self.spy, j]
        if ex == "day":
            x = self.X[i, j]; sx = self.X[self.spy, j]
        else:
            j5 = j + 5
            ok = j5 < len(self.sess)
            jj = np.where(ok, j5, 0)
            x = np.where(ok, self.E[i, jj], np.nan); sx = np.where(ok, self.E[self.spy, jj], np.nan)
        return e, x, se, sx


def load_prices():
    d = pd.read_pickle(DAILY)
    d = d[d.d <= LAST_BAR_DAY].sort_values(["sym", "d"]).reset_index(drop=True)
    d["dv"] = d.c * d.v
    d["adv20"] = d.groupby("sym", sort=False)["dv"].transform(lambda s: s.shift(1).rolling(20).mean())
    d["pc"] = d.groupby("sym", sort=False)["c"].shift(1)
    d["day"] = d.d.dt.strftime("%Y-%m-%d")
    d = d[d.day >= DISC[0]]
    sess = sorted(d[d.sym == "SPY"].day.unique())
    have = {f[4:-4] for f in os.listdir(M30) if f.startswith("m30_") and f.endswith(".pkl")}
    d["liquid"] = (d.pc >= 5) & (d.adv20 >= 25e6)
    syms = sorted((set(d[d.liquid].sym) & have) | {"SPY"})
    sidx = {x: i for i, x in enumerate(sess)}; yidx = {s: i for i, s in enumerate(syms)}
    n, m = len(syms), len(sess)
    E, X = np.full((n, m), np.nan), np.full((n, m), np.nan)
    for k, s in enumerate(syms):
        x = pd.read_pickle(f"{M30}/m30_{s}.pkl")
        x = x[(x.t >= DISC[0]) & (x.t < "2026-12-05")]
        E[k], X[k] = pick_bars(x, sidx)
    liq, adv, pc = np.zeros((n, m), bool), np.full((n, m), np.nan), np.full((n, m), np.nan)
    dd = d[d.sym.isin(yidx) & d.day.isin(sidx)]
    ii, jj = dd.sym.map(yidx).values, dd.day.map(sidx).values
    liq[ii, jj] = dd.liquid.values; adv[ii, jj] = dd.adv20.values; pc[ii, jj] = dd.pc.values
    assets = json.load(open(ASSETS))
    etb = [bool((assets.get(s) or {}).get("easy_to_borrow")) for s in syms]
    return Prices(sess, syms, E, X, liq, adv, pc, etb)


# ---------------------------------------------------------------- section 6: signals and trades
def signals(items, labels):
    """One row per ticker, session and event type that has at least one item with both fields true."""
    it = {x["item_id"]: x for x in items}
    rows = {(it[l["item_id"]]["ticker"], it[l["item_id"]]["session"], l["event_type"]) for l in labels
            if l["event_type"] in EVENT_TYPES and l["about_company"] is True and l["new_information"] is True}
    return pd.DataFrame(sorted(rows), columns=["sym", "day", "event"])


def trades(sig, P, ex):
    """Long side raw trades for one exit: ret is exit over entry minus one, spy the same for SPY.
    Signals outside discovery and check, without a price row, or without both opens are dropped."""
    s = sig[sig.day.map(lambda d: period(d) is not None) & sig.sym.isin(P.yidx) & sig.day.isin(P.sidx)].copy()
    i, j = s.sym.map(P.yidx).values.astype(int), s.day.map(P.sidx).values.astype(int)
    e, x, se, sx = P.span(i, j, ex)
    s["i"], s["j"] = i, j
    s["ret"], s["spy"] = x / e - 1, sx / se - 1
    s["gap"] = e / P.pc[i, j] - 1
    s["adv"] = P.adv[i, j]
    s["etb"] = P.etb[i]
    s["exit"] = ex
    s = s[np.isfinite(s.ret) & np.isfinite(s.spy)].copy()
    s["period"] = s.day.map(period)
    s["tier"] = s.adv.map(lambda a: tier(a) if np.isfinite(a) else "n/a")
    s["supplier"] = np.where(s.day <= SUPPLIER_CUT, "to 10-21", "from 10-22")
    return s.reset_index(drop=True)


def sided(T, side):
    """Adds plain (after cost) and excess (minus SPY) with the sign of the side."""
    g = T.copy()
    sign = 1.0 if side == "long" else -1.0
    g["plain"] = sign * g.ret - COST
    g["excess"] = sign * (g.ret - g.spy) - COST
    return g


def reference(T, P, side, ex, etb_only, seed):
    """For each trade, NREF random liquid names entered at the same open with the same exit and side.
    Returns frame with day, period, excess. Short legs draw from easy to borrow names when etb_only."""
    rng = np.random.default_rng(seed)
    sign = 1.0 if side == "long" else -1.0
    out = []
    for j, g in T.groupby("j"):
        j = int(j)
        allsym = np.arange(len(P.syms))
        e, x, se, sx = P.span(allsym, np.full(len(allsym), j), ex)
        ok = P.liq[:, j] & np.isfinite(e) & np.isfinite(x) & (allsym != P.spy)
        if etb_only:
            ok &= P.etb
        pool = allsym[ok]
        if len(pool) == 0:
            continue
        pick = rng.choice(pool, size=len(g) * NREF, replace=True)
        r = x[pick] / e[pick] - 1
        s = sx[0] / se[0] - 1
        out.append(pd.DataFrame(dict(day=g.day.iloc[0], period=g.period.iloc[0], excess=sign * (r - s) - COST)))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=["day", "period", "excess"])


def less_busiest(g, k=10):
    top = g.groupby("day").size().sort_values(ascending=False, kind="stable").index[:k]
    return g[~g.day.isin(top)]


def summary(g, ref=None):
    if len(g) == 0:
        return dict(n=0, names=0, sessions=0)
    rest = less_busiest(g)
    d = dict(n=len(g), names=g.sym.nunique(), sessions=g.day.nunique(), pmean=g.plain.mean(), pmedian=g.plain.median(),
             mean=g.excess.mean(), median=g.excess.median(), win=(g.plain > 0).mean(),
             t=tstat(g.groupby("day").excess.mean().values), worst=g.plain.min(), gap=g.gap.median(),
             rest_mean=rest.excess.mean() if len(rest) else float("nan"),
             rest_median=rest.excess.median() if len(rest) else float("nan"))
    if ref is not None and len(ref):
        d.update(rmean=ref.excess.mean(), rmedian=ref.excess.median())
    else:
        d.update(rmean=float("nan"), rmedian=float("nan"))
    return d


def pass_lines(sD, sC):
    """The six lines of the pass mark, from the discovery and check summaries."""
    def pos(s, *keys):
        return s["n"] > 0 and all(s[k] > 0 for k in keys)
    l1 = sD["n"] >= 150 and sD["sessions"] >= 30 and sC["n"] >= 50 and sC["sessions"] >= 10
    l2 = pos(sD, "mean", "median")
    l3 = sD["n"] > 0 and sD["t"] >= 3.0
    l4 = sD["n"] > 0 and sD["mean"] > sD["rmean"] and sD["median"] > sD["rmedian"]
    l5 = sD["n"] > 0 and sD["rest_median"] > 0
    l6 = pos(sC, "mean", "median") and sC["mean"] > sC["rmean"] and sC["median"] > sC["rmedian"]
    return [bool(x) for x in (l1, l2, l3, l4, l5, l6)]


def cell_frames(T, P, event, side, ex, etb="yes"):
    """Trades of one row with its random reference. etb: 'yes' (short on easy to borrow only),
    'no' (short on the others), 'all' (long side)."""
    g = T[(T.event == event) & (T.exit == ex)]
    if side == "short":
        g = g[g.etb] if etb == "yes" else g[~g.etb]
    g = sided(g, side)
    seed = zlib.crc32(f"{event}|{side}|{ex}|{etb}".encode())
    ref = reference(g, P, side, ex, side == "short" and etb == "yes", seed)
    return g, ref


HEAD = ["Row", "Period", "Trades", "Names", "Sessions", "Mean plain", "Median plain", "Mean excess", "Median excess",
        "Winners", "t (daily)", "Worst", "Median gap at entry", "Random mean", "Random median",
        "Mean less 10 sessions", "Median less 10 sessions"]


def table_row(label, pname, s):
    if s["n"] == 0:
        return [label, pname, 0] + ["n/a"] * (len(HEAD) - 3)
    return [label, pname, f"{s['n']:,}", s["names"], s["sessions"], pct(s["pmean"]), pct(s["pmedian"]), pct(s["mean"]),
            pct(s["median"]), pct(s["win"], 1), num(s["t"]), pct(s["worst"], 1), pct(s["gap"]), pct(s["rmean"]),
            pct(s["rmedian"]), pct(s["rest_mean"]), pct(s["rest_median"])]


def split_rows(label, g):
    rows = []
    for col, vals in (("supplier", ("to 10-21", "from 10-22")), ("tier", ("25-100M", "100M-1B", ">1B"))):
        for v in vals:
            s = summary(g[g[col] == v])
            rows.append([label, v] + ([0, "n/a", "n/a", "n/a", "n/a"] if s["n"] == 0 else
                                      [f"{s['n']:,}", pct(s["mean"]), pct(s["median"]), pct(s["win"], 1), num(s["t"])]))
    return rows


def name(event, side, ex, etb="yes"):
    x = "same day" if ex == "day" else "5 sessions"
    extra = ", NOT easy to borrow" if (side == "short" and etb == "no") else ""
    return f"{event}, {side}, {x}{extra}"


def cmd_study(frozen_path, passed_path):
    fr = verify_frozen(LABELS, frozen_path)
    verify_committed(frozen_path)
    items, labels = read_jsonl(ITEMS), read_jsonl(LABELS)
    sig = signals(items, labels)
    P = load_prices()
    T = pd.concat([trades(sig, P, ex) for ex in EXITS], ignore_index=True)
    S = ["### E0 Counts\n"]
    S.append(md(["Item", "Count"],
                [["Labelled items (frozen)", f"{fr['items']:,}"], ["Frozen SHA-256", f"`{fr['sha256']}`"],
                 ["Signals (ticker, session, event type; both fields true)", f"{len(sig):,}"],
                 ["Signals with entry and same day exit", f"{int((T.exit == 'day').sum()):,}"],
                 ["Signals with entry and 5 session exit", f"{int((T.exit == '5d').sum()):,}"],
                 ["Sessions with prices", f"{len(P.sess)} ({P.sess[0]} to {P.sess[-1]})"]]))
    S.append(md(["Event type", "Signals", "Discovery", "Check", "Easy to borrow"],
                [[e, f"{int((sig.event == e).sum()):,}",
                  f"{int(((T.event == e) & (T.exit == 'day') & (T.period == 'D')).sum()):,}",
                  f"{int(((T.event == e) & (T.exit == 'day') & (T.period == 'C')).sum()):,}",
                  f"{int(((T.event == e) & (T.exit == 'day') & T.etb).sum()):,}"] for e in EVENT_TYPES]))

    def block(rows_spec):
        main, splits, res = [], [], []
        for event, side, ex, etb in rows_spec:
            g, ref = cell_frames(T, P, event, side, ex, etb)
            label = name(event, side, ex, etb)
            sD = summary(g[g.period == "D"], ref[ref.period == "D"])
            sC = summary(g[g.period == "C"], ref[ref.period == "C"])
            main += [table_row(label, "discovery", sD), table_row(label, "check", sC)]
            splits += split_rows(label, g)
            res.append((label, sD, sC))
        return main, splits, res

    SPLIT_HEAD = ["Row", "Split", "Trades", "Mean excess", "Median excess", "Winners", "t (daily)"]
    main, splits, res = block([(t, s, x, "yes") for t, s, x in CELLS])
    S.append("### E1 The 20 cells\n"); S.append(md(HEAD, main))
    verd, passed, prow = [], [], []
    for (label, sD, sC), (t, s, x) in zip(res, CELLS):
        L = pass_lines(sD, sC)
        ok = all(L)
        if ok:
            passed.append(dict(event_type=t, side=s, exit=x))
        prow.append([label] + ["pass" if v else "FAIL" for v in L] + ["PASS" if ok else "fail"])
        verd.append([label, "PASS" if ok else "fail", ", ".join(str(k + 1) for k, v in enumerate(L) if not v) or "none",
                     f"{sD['n']:,}", pct(sD.get("mean")), num(sD.get("t")), f"{sC['n']:,}", pct(sC.get("mean"))])
    S.append("### E2 Pass mark\n")
    S.append(md(["Cell", "1 counts", "2 discovery above zero", "3 discovery t of 3.0", "4 discovery beats random",
                 "5 discovery without 10 sessions", "6 check above zero and beats random", "Verdict"], prow))
    S.append("### E3 The 20 cells by supplier period and by liquidity tier (discovery and check together)\n")
    S.append(md(SPLIT_HEAD, splits))
    opp = [(t, "short" if s == "long" else "long", x, "yes") for t, s, x in CELLS]
    main, splits, _ = block(opp)
    S.append("### E4 For information: the opposite side of each cell\n"); S.append(md(HEAD, main))
    S.append(md(SPLIT_HEAD, splits))
    oth = [(t, s, x, "yes") for t in OTHER for s in ("long", "short") for x in EXITS]
    main, splits, _ = block(oth)
    S.append("### E5 For information: every other event type, both sides\n"); S.append(md(HEAD, main))
    S.append(md(SPLIT_HEAD, splits))
    neb = [(t, "short", x, "no") for t in EVENT_TYPES for x in EXITS]
    main, splits, _ = block(neb)
    S.append("### E6 For information: shorts on names that are not easy to borrow\n"); S.append(md(HEAD, main))
    S.append(md(SPLIT_HEAD, splits))
    open(f"{OUT}/tables.md", "w").write("\n".join(S))
    V = md(["Cell", "Verdict", "Lines failed", "Discovery trades", "Discovery mean excess", "Discovery t",
            "Check trades", "Check mean excess"], verd)
    open(f"{OUT}/verdicts.md", "w").write(V)
    T.drop(columns=["i", "j"]).to_pickle(f"{OUT}/trades.pkl")
    json.dump(dict(spec="docs/design_news-labels-spec-2026-12-07.md", labels_sha256=fr["sha256"], passed=passed),
              open(passed_path, "w"), indent=1)
    print(V)
    print(f"PASSED: {passed}")
    print("STUDY COMPLETE")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == "checks":
        cmd_checks(a[1])
    elif len(a) == 3 and a[0] == "study":
        cmd_study(a[1], a[2])
    else:
        sys.exit(__doc__)
