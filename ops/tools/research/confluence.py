"""The Confluence confirmed buy on 4 hour bars. READ ONLY, offline: the 4 hour
store in, tables out. No network, no database, no orders.

Spec: docs/design_confluence-test-spec-2026-12-07.md (the source of truth).
The signal is a port of ops/tools/research/confluence_ref.py; the store,
universe, periods, costs, statistics and random entry reference are those of
atr_setup.py, reused and not copied.

Usage:
    confluence.py fixtures tests/fixtures/confluence
        the match table of spec section 3 from the port.
    confluence.py tsla STORE.pkl
        spec section 8: C1-40 on TSLA alone, entries before 2025-01-01 only.
    confluence.py run STORE.pkl DAILY.pkl OUT_DIR PASSED.json
        the five rules and the short side mirror, train and validation.
        Writes OUT_DIR/stage1.txt and .json and the rules that pass stage 1.
    confluence.py holdout STORE.pkl DAILY.pkl OUT_DIR PASSED.json
        the holdout for the rules in PASSED.json, once, after its commit.

How the spec is read (fixed before any result):
  * The indicator runs on each name's 4 hour closes from its first bar in
    the store. A signal on a bar before bar 300 of the name does not count
    (an unconfirmed buy before bar 300 can still confirm a buy on or after
    it, as in the reference check).
  * Signal bar i: the signal is on bar i and the name is in the volatile
    third on bar i. Entry at the open of i + 1, exit at the open of
    i + 1 + H. A signal on a bar before the exit bar is ignored (the trade
    is still open at that bar's close); a signal on the exit bar or later
    can start the next trade.
  * C1-X: exit at the open of the bar after the first confirmed sell on a
    bar after i (eligible or not), or at the open of i + 1 + 240 if there
    is none on bars i + 1 to i + 240.
  * Before the freeze only entries before 2025-01-01 are formed; a trade
    that would exit later is closed at the close of the name's last bar of
    2024, SPY the same, and so is its random reference.
  * Ten busiest entry weeks: calendar weeks (Monday to Sunday) by number of
    entries, counted for each rule and each period separately; ties go to
    the earlier week.
  * Short mirror (information only): confirmed sell, 40 bars, the same
    rules with the sign turned; easy to borrow is today's flag.
"""
import importlib.util
import glob
import json
import os
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location("atr_setup", Path(__file__).with_name("atr_setup.py"))
st = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(st)
cs = st.cs
HOLD = st.HOLD

BAND_LEN, RSI_LEN, CONFIRM_WINDOW, WARMUP = 100, 14, 9, 300
BIAS = {"neutral": (2.0, 2.0, 75.0, 25.0), "bullish": (2.5, 1.0, 75.0, 30.0), "bearish": (1.0, 3.0, 70.0, 25.0)}
MAX_X = 240
# rule: (signal, bars held or None for the confirmed sell exit, side)
RULES = {"C1-20": ("cb", 20, 1), "C1-40": ("cb", 40, 1), "C1-80": ("cb", 80, 1), "C1-X": ("cb", None, 1),
         "C0-40": ("ub", 40, 1), "CS-40": ("cs", 40, -1)}
LONG = ("C1-20", "C1-40", "C1-80", "C1-X", "C0-40")
TESTED = ("C1-20", "C1-40", "C1-80")
SHORT = "CS-40"
BUSY_WEEKS = 10


def confluence(c, bias="neutral"):
    """Port of confluence_ref.confluence: upper band, lower band, unconfirmed buy, unconfirmed sell,
    confirmed buy, confirmed sell, as arrays. Closes only, backward looking."""
    c = pd.Series(np.asarray(c, float))
    ku, kl, hi, lo = BIAS[bias]
    mid, sd = c.rolling(BAND_LEN).mean(), c.rolling(BAND_LEN).std(ddof=0)
    upper, lower = mid + ku * sd, mid - kl * sd
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1.0 / RSI_LEN, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1.0 / RSI_LEN, adjust=False).mean()
    rsi = 100.0 - 100.0 / (1.0 + up / dn)
    prev = c.shift()
    sell_bar = ((c > upper) & (c < prev) & (rsi.shift() > hi)).values
    buy_bar = ((c < lower) & (c > prev) & (rsi.shift() < lo)).values
    first = lambda x: x & ~np.r_[False, x[:-1]]                 # the first bar of a run
    unc_buy, unc_sell = first(buy_bar), first(sell_bar)
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    hist = (macd - macd.ewm(span=9, adjust=False).mean()).values
    ph = np.r_[np.nan, hist[:-1]]
    with np.errstate(invalid="ignore"):
        cross_up, cross_dn = (hist > 0) & (ph <= 0), (hist < 0) & (ph >= 0)
    recent = lambda x: st.seen(x, CONFIRM_WINDOW + 1)           # on this bar or one of the 9 before
    return upper.values, lower.values, unc_buy, unc_sell, cross_up & recent(unc_buy), cross_dn & recent(unc_sell)


def attach(p):
    """Adds the four signals (from bar 300 on) to one prepared name of the 4 hour store."""
    _, _, ub, us, cb, csell = confluence(p["c"])
    for k, x in (("ub", ub), ("us", us), ("cb", cb), ("cs", csell)):
        x = x.copy()
        x[:WARMUP] = False
        p[k] = x
    p["ncs"] = st.next_true(p["cs"])
    return p


def trades(p, rule, holdout=False):
    """Trades of one rule in one name: (i, x, ret, ex, truncated), i the signal bar, x the exit bar."""
    key, hold, side = RULES[rule]
    n, o, c = p["n"], p["o"], p["c"]
    sig = p[key] & p["elig"]
    sig[n - 1] = False
    if not holdout:
        sig[:n - 1] &= p["t"][1:] < HOLD
    I, J, busy = [], [], -1
    for i in np.flatnonzero(sig):
        if i <= busy:
            continue
        busy = int(i) + hold if hold else min(int(p["ncs"][i + 1]), int(i) + MAX_X)   # the last bar the trade is open
        if not holdout or p["t"][i + 1] >= HOLD:
            I.append(i); J.append(busy)
    if not I:
        return (np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0), np.zeros(0), np.zeros(0, bool))
    i, j = np.array(I, np.int64), np.array(J, np.int64)
    cap = n - 1 if holdout else p["cap"]
    trunc = j + 1 > cap
    x = np.where(trunc, cap, np.minimum(j + 1, n - 1))
    raw = np.where(trunc, c[cap], o[x]) / o[i + 1] - 1.0
    sret = np.where(trunc, p["spc"][cap], p["spo"][x]) / p["spo"][i + 1] - 1.0
    return i, x, side * raw - cs.COST, side * (raw - sret) - cs.COST, trunc


def all_trades(rule, holdout=False):
    parts = [st.frame(k, p, *r) for k, p in enumerate(st.PREP) for r in [trades(p, rule, holdout)] if len(r[0])]
    cols = ["name", "i", "x", "ret", "ex", "trunc", "ts", "d", "adv", "etb", "sym"]
    tr = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=cols)
    if not holdout:
        tr = tr[tr.d >= np.datetime64(cs.TRAIN[0])].copy()
        tr["valid"] = tr.d >= np.datetime64(cs.VALID[0])
    return tr


def week_of(d):
    d = pd.DatetimeIndex(d)
    return (d - pd.to_timedelta(d.dayofweek, unit="D")).normalize().values          # the Monday of the entry's week


def busiest(tr, k=BUSY_WEEKS):
    """(share of trades in the k busiest entry weeks, the trades outside them, those weeks with their counts)."""
    if not len(tr):
        return 0.0, tr, []
    w = week_of(tr.d.values)
    cnt = pd.Series(w).value_counts().sort_index().sort_values(ascending=False, kind="stable").head(k)
    inside = np.isin(w, cnt.index.values)
    return float(inside.mean()), tr[~inside], [(str(a)[:10], int(b)) for a, b in cnt.items()]


def describe(tr, side, ny=None, ref=None):
    d = st.describe(tr, side, ny, ref)
    if d.get("n"):
        d["names"] = int(tr.sym.nunique())
    return d


def stage1(d):
    out = st.stage1(d, None, "S0")
    for label, name in (("train", "train"), ("valid", "valid")):
        out[f"{name} median above zero without the ten busiest weeks"] = bool(d[label + "_calm"].get("ex_med", -1) > 0)
    return out


def load(store_path, daily_path=None):
    store = st.load(store_path, daily_path)
    for p in st.PREP:
        attach(p)
    return store


def run(store_path, daily_path, out_dir, passed_path):
    os.makedirs(out_dir, exist_ok=True)
    store = load(store_path, daily_path)
    index = cs.date_index(store, "vol")
    ny = {False: st.names_years(*cs.TRAIN), True: st.names_years(*cs.VALID)}
    lines, res = [], {}
    say = lambda s="": (lines.append(s), print(s, flush=True))
    periods = (("train", False), ("valid", True))
    say(f"Confluence confirmed buy, {len(st.PREP)} names, train {cs.TRAIN[0]} to {cs.TRAIN[1]}, validation {cs.VALID[0]} to "
        f"{cs.VALID[1]} (end dates exclusive); no entry on or after {cs.HOLD_START} is formed")
    passed = []
    for q, rule in enumerate(LONG):
        tr = all_trades(rule)
        d = {}
        say(f"\n{rule}")
        for label, v in periods:
            t = tr[tr.valid == v]
            d[label] = describe(t, 1, ny[v], st.reference(t, 1, index, 7000 + 10 * q + v))
            say(f"  {label}: {st.fmt(d[label])} | names {d[label].get('names', 0)}")
            share, calm, weeks = busiest(t)
            d[label + "_calm"] = describe(calm, 1)
            d[label + "_busy"] = {"share": share, "weeks": weeks}
            say(f"  {label}, ten busiest entry weeks hold {100 * share:.0f}% of trades ({', '.join(f'{a} {b}' for a, b in weeks[:5])} ...); "
                f"without them: {st.fmt(d[label + '_calm'])}")
            d[label + "_no_tsla"] = describe(t[t.sym != "TSLA"], 1)
            say(f"  {label}, TSLA removed: {st.fmt(d[label + '_no_tsla'])}")
            for lo, hi, name in st.TIERS:
                d[f"{label}_{name}"] = describe(t[(t.adv >= lo) & (t.adv < hi)], 1)
                say(f"  {label}, {name}: {st.fmt(d[f'{label}_{name}'])}")
        if rule in TESTED:
            d["stage1"] = stage1(d)
            bad = [k for k, ok in d["stage1"].items() if not ok]
            say(f"  stage 1: {'PASS' if not bad else 'FAIL'}; not met: {', '.join(bad) or 'nothing'}")
            if not bad:
                passed.append(rule)
        res[rule] = d
    say(f"\n{SHORT}: short side mirror, confirmed sell, 40 bars. INFORMATION ONLY, no pass mark")
    tr = all_trades(SHORT)
    d = {}
    for label, v in periods:
        t = tr[tr.valid == v]
        for name, g, etb in (("easy to borrow", t[t.etb], True), ("not easy to borrow", t[~t.etb], False)):
            ref = st.reference(g, -1, index, 7900 + v, etb_only=True) if etb else None
            d[f"{label} {name}"] = describe(g, -1, None, ref)
            say(f"  {label}, {name}: {st.fmt(d[f'{label} {name}'])}")
    res[SHORT] = d
    say(f"\nrules that passed stage 1: {passed or 'none'}")
    json.dump({"study": "confluence", "passed": passed}, open(passed_path, "w"), indent=1)
    json.dump(res, open(os.path.join(out_dir, "stage1.json"), "w"), indent=1)
    open(os.path.join(out_dir, "stage1.txt"), "w").write("\n".join(lines) + "\n")


def run_holdout(store_path, daily_path, out_dir, passed_path):
    mark = os.path.join(out_dir, "holdout.json")
    if os.path.exists(mark):
        sys.exit("the holdout has already been run once: " + mark)
    commit = st.frozen_commit(passed_path)
    fin = json.load(open(passed_path))
    assert fin["study"] == "confluence"
    out, lines = {"commit": commit, "rules": {}}, [f"freeze commit {commit}"]
    if not fin["passed"]:
        lines.append("no rule passed stage 1: the holdout stays locked, nothing is computed")
    else:
        store = load(store_path, daily_path)
        index = cs.date_index(store, "vol")
        for rule in fin["passed"]:
            tr = all_trades(rule, holdout=True)
            for label, t in (("all names", tr), ("TSLA removed", tr[tr.sym != "TSLA"])):
                d = describe(t, 1, None, st.reference(t, 1, index, 9700 + LONG.index(rule), True))
                ok = bool(d["n"] and d["ex_mean"] > 0 and d["ex_med"] > 0 and d["t_month"] >= 2.0
                          and d["ex_mean"] > d["ref_ex_mean"] and d["ex_med"] > d["ref_ex_med"])
                lines.append(f"{rule}, holdout, {label}: {st.fmt(d)}\n  stage 2: {'PASS' if ok else 'FAIL'}")
                out["rules"][f"{rule} {label}"] = {"stats": d, "pass": ok}
    json.dump(out, open(mark + ".tmp", "w"), indent=1)
    os.replace(mark + ".tmp", mark)
    open(os.path.join(out_dir, "holdout.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


def run_fixtures(folder):
    tot = np.zeros((4, 3), int)
    for path in sorted(glob.glob(os.path.join(folder, "*.csv"))):
        name = os.path.basename(path)[:-4]
        d = pd.read_csv(path)
        d.columns = ["t", "o", "h", "l", "c", "up", "lo", "ub", "us", "cb", "cs"]
        up, lo, *sig = confluence(d.c.values, name.split("_")[-1])
        band = max((np.abs(up - d.up.values) / d.c.values)[WARMUP:].max(), (np.abs(lo - d.lo.values) / d.c.values)[WARMUP:].max())
        res = []
        for mine, col in zip(sig, ("ub", "us", "cb", "cs")):
            act = d[col].notna().values
            res.append((int(act[WARMUP:].sum()), int((act & ~mine)[WARMUP:].sum()), int((mine & ~act)[WARMUP:].sum())))
        tot += np.array(res)
        print(f"{name:16s} bands {band:.1e} | unconfirmed buy {res[0]} sell {res[1]} | confirmed buy {res[2]} sell {res[3]}")
    print("each cell is (signals, missed, extra)")
    for name, row in zip(("unconfirmed buy", "unconfirmed sell", "confirmed buy", "confirmed sell"), tot):
        print(f"TOTAL {name}: {tuple(int(x) for x in row)}")
    return tot


def run_tsla(store_path):
    cs.use_store(store_path)
    nm = [x for x in pickle.load(open(store_path, "rb")) if x["sym"] == "TSLA"][0]
    p = attach(st.prepare(nm))
    last = p["cap"]
    print(f"TSLA alone, C1-40, entries before {cs.HOLD_START} only; confirmed buys before 2025: {int(p['cb'][:last + 1].sum())}, "
          f"of them on bars where TSLA was in the volatile third: {int((p['cb'] & p['elig'])[:last + 1].sum())}")
    for label, elig in (("every bar after the warm up (as the design chat's table)", np.ones(p["n"], bool)),
                        ("eligible bars only (as in the run)", p["elig"])):
        i, x, ret, ex, trunc = trades(dict(p, elig=elig), "C1-40")
        print(f"\n{label}: {len(i)} trades")
        for a, b, r, tc in zip(i, x, ret, trunc):
            print(f"  signal bar {str(p['ts'][a])[:16]}  entry {p['o'][a + 1]:.1f}  exit {str(p['t'][b])[:10]} "
                  f"{(p['c'][b] if tc else p['o'][b]):.1f}  return {100 * (r + cs.COST):+.1f} percent{'  (truncated)' if tc else ''}")
    skipped = np.flatnonzero(p["cb"][:last + 1])
    took = set(trades(dict(p, elig=np.ones(p["n"], bool)), "C1-40")[0].tolist())
    print("\nconfirmed buys inside an open trade (skipped):", ", ".join(str(p["ts"][a])[:16] for a in skipped if a not in took) or "none")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "fixtures":
        run_fixtures(sys.argv[2])
    elif mode == "tsla":
        run_tsla(sys.argv[2])
    elif mode == "run":
        run(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
    elif mode == "holdout":
        run_holdout(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
    else:
        sys.exit(__doc__)
