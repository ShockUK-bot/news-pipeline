"""The ATR signal setup on 4 hour bars: four fixed rules (origin tag atrsetup).
READ ONLY research: reads the 4 hour store of combo_search.py and the daily
bar pickle, writes result files. No network, no database, no orders.

Spec: docs/design_atr-signal-setup-spec-2026-12-07.md. Four rules, nothing
else: S0 the displayed ATR signal alone, S1 with a buy dot on bars i - 20 to
i, S2 with a deep buy dot (line at or below minus 1.5) on those bars, S3 = S1
with the adaptive trend up on bar i. Entry at the open of bar i + 1, exit at
the open of the bar after the next displayed opposite signal, one open trade
per name per rule, no stop. The short side is the mirror image.

Usage:
    atr_setup.py tsla STORE.pkl
        spec section 7: S1 and S2 on TSLA alone, entries before 2025-01-01.
    atr_setup.py run STORE.pkl DAILY.pkl OUT_DIR long|short PASSED.json [JOBS]
        spec sections 5 and 6 stage 1 on train and validation: the four
        rules, the random reference, the 200 run dot shuffle, liquidity
        tiers, the figures without TSLA. Writes OUT_DIR/stage1.txt and .json
        and the list of rules that passed stage 1 to PASSED.json (to be
        committed). NEVER forms a trade entered on or after 2025-01-01.
        The shuffle is kept in OUT_DIR/shuffle.json and reused on a rerun.
    atr_setup.py holdout STORE.pkl DAILY.pkl OUT_DIR long|short PASSED.json
        stage 2. Refuses to run unless PASSED.json is committed and
        unchanged, and refuses to run twice. Only the rules in the file.

    atr_setup.py exits STORE.pkl DAILY.pkl OUT_DIR PASSED.json
        the exit study of 2026-12-07 (Ian's follow on task): S1 entries, long
        side. Part 1 fixed horizons for S0 and S1 entries, part 2 how much
        of each move the current exit keeps, part 3 seven exits E1 to E7.
        Writes OUT_DIR/exits.txt and .json and the exits that pass stage 1
        (without the shuffle condition) to PASSED.json.
    atr_setup.py exits_holdout STORE.pkl DAILY.pkl OUT_DIR PASSED.json
        the holdout for the exits in PASSED.json, once, after its commit.

The seven exits (entry S1, fill at the open of the bar after the condition;
conditions are looked at from the entry bar i + 1 on; one open trade per
name per exit):
    E1 next displayed ATR sell signal (the baseline)
    E2 first bar with the adaptive trend down (fast below slow)
    E3 first bar on which a displayed sell signal has occurred since entry
       and the adaptive trend is down
    E4 first neutral mean reversion sell dot (suppression 30)
    E5 40 bars after entry, E6 120 bars after entry
    E7 E1, or earlier the first bar that closes 10 percent or more below
       the entry price

How the spec is read (fixed before any result):
  * Displayed signals: accept(flip, 20) on the ATR flips, with every flip
    before bar 600 (the warm up) removed first, so the chain of accepted
    flips starts at the first bar after the warm up.
  * A signal bar needs the name eligible on it (the 4 hour store's volatile
    third flag, data up to the previous day's close).
  * One open trade per name per rule: a trade occupies the name from its
    signal bar to the bar of the opposite signal that closes it; a signal of
    the rule inside that span is ignored. The span is followed across the
    train and validation boundary, and across 2025-01-01 for the holdout.
  * A trade entered before 2025-01-01 whose exit would fall later (or that
    has no opposite signal) is closed at the close of the name's last bar of
    2024 for the train and validation figures; SPY the same. Counted.
    In the holdout a trade still open at the end is closed at the last close.
  * Random reference: for every trade 10 random names eligible on the same
    signal bar, held the same number of bars, truncated the same way.
  * Dot shuffle: per name, the buy dot series (and so the deep dots) moved
    later by one offset of 120 to 500 bars; ATR signals, the adaptive trend
    and eligibility untouched.
  * Short side: selection and pass mark on easy to borrow names (today's
    flag), the others beside them.
"""
import importlib.util
import json
import os
import pickle
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location("combo_search", Path(__file__).with_name("combo_search.py"))
cs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cs)
sb = cs.sb

RULES = ("S0", "S1", "S2", "S3")
WAIT = sb.at.WAIT["medium"]
LOOK = 21                               # bars i - 20 to i
DEEP = 1.5
MIN_N = {"S0": (300, 100), "S1": (300, 100), "S2": (150, 50), "S3": (300, 100)}
SHUFFLES = 200
TIERS = ((25e6, 100e6, "ADV 25 to 100 million"), (100e6, 1e9, "ADV 100 million to 1 billion"),
         (1e9, np.inf, "ADV above 1 billion"))
HOLD = np.datetime64(cs.HOLD_START)
PREP = None


def next_true(x):
    """For each bar q: the first bar at or after q where x is true (len(x) when none)."""
    n = len(x)
    idx = np.where(x, np.arange(n), n)
    return np.r_[np.minimum.accumulate(idx[::-1])[::-1], n]


def prepare(nm, adv=None):
    """Everything the four rules need for one name of the 4 hour store."""
    n, c = nm["n"], nm["c"]
    flip = sb.at.indicator(nm["h"], nm["l"], c)["flip"].copy()
    flip[:cs.WARMUP] = 0
    acc = sb.at.accept(flip, WAIT)
    line = sb.mr_line(c, norm=sb.MR_NORM_4H)
    dot = {1: sb.mr_dots(line, sb.MR_THRESHOLD["neutral"], 30, -1), -1: sb.mr_dots(line, sb.MR_THRESHOLD["neutral"], 30, 1)}
    with np.errstate(invalid="ignore"):
        deep = {1: dot[1] & (line <= -DEEP), -1: dot[-1] & (line >= DEEP)}
    return {"sym": nm["sym"], "etb": nm["etb"], "n": n, "t": nm["t"], "ts": nm["ts"], "o": nm["o"], "h": nm["h"],
            "l": nm["l"], "c": c, "spo": nm["spo"], "spc": nm["spc"], "elig": nm["vol"], "acc": acc,
            "nx": {1: cs.next_flip(acc, 1), -1: cs.next_flip(acc, -1)}, "dot": dot, "deep": deep,
            "ad": nm["state"][:, 3], "cap": int(np.searchsorted(nm["t"], HOLD)) - 1,
            "nad": next_true(nm["state"][:, 3] == -1), "nsd": next_true(dot[-1]),
            "adv": np.full(n, np.nan) if adv is None else adv}


def seen(x, look=LOOK):
    """True on bar i when x is true on any of bars i - look + 1 to i."""
    k = np.r_[0, np.cumsum(x)]
    ar = np.arange(len(x))
    return (k[ar + 1] - k[np.maximum(ar + 1 - look, 0)]) > 0


def shifted(x, off):
    if not off:
        return x
    out = np.zeros_like(x)
    if off < len(x):
        out[off:] = x[:len(x) - off]
    return out


def condition(p, rule, side, off=0):
    if rule == "S0":
        return np.ones(p["n"], bool)
    if rule == "S2":
        return seen(shifted(p["deep"][side], off))
    s1 = seen(shifted(p["dot"][side], off))
    return s1 & (p["ad"] == side) if rule == "S3" else s1


def rule_trades(p, rule, side, off=0, holdout=False):
    """Trades of one rule in one name. Returns (i, x, ret, ex, truncated):
    i the signal bar, x the exit bar (entry is the open of i + 1).
    holdout False: only entries before 2025-01-01 are ever formed, closed at
    the latest on the last bar of 2024. holdout True: entries from 2025-01-01."""
    n, o, c = p["n"], p["o"], p["c"]
    sig = (p["acc"] == side) & condition(p, rule, side, off) & p["elig"]
    sig[n - 1] = False
    if not holdout:
        sig[:n - 1] &= p["t"][1:] < HOLD
    i = np.flatnonzero(sig)
    empty = (np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0), np.zeros(0), np.zeros(0, bool))
    if not len(i):
        return empty
    j = p["nx"][side][i]
    first = np.r_[True, j[1:] != j[:-1]]                    # later signals before the same exit signal are ignored
    i, j = i[first], j[first]
    if holdout:
        keep = p["t"][i + 1] >= HOLD
        i, j = i[keep], j[keep]
        if not len(i):
            return empty
    cap = n - 1 if holdout else p["cap"]
    trunc = j + 1 > cap
    x = np.where(trunc, cap, np.minimum(j + 1, n - 1))
    raw = np.where(trunc, c[cap], o[x]) / o[i + 1] - 1.0
    sret = np.where(trunc, p["spc"][cap], p["spo"][x]) / p["spo"][i + 1] - 1.0
    return i, x, side * raw - cs.COST, side * (raw - sret) - cs.COST, trunc


EXITS = ("E1", "E2", "E3", "E4", "E5", "E6", "E7")
EXIT_NAME = {"E1": "next displayed ATR sell signal", "E2": "adaptive trend down", "E3": "ATR sell signal and adaptive trend down",
             "E4": "first sell dot", "E5": "40 bars", "E6": "120 bars", "E7": "E1 or a close 10 percent below entry"}
HORIZONS = (10, 20, 40, 80, 120)
STOP7 = 0.10


def exit_bar(p, ex, i):
    """The bar whose close meets the exit condition for a long trade with signal bar i (n or more: never)."""
    n, e = p["n"], i + 1
    j1 = int(p["nx"][1][i])
    if ex == "E1":
        return j1
    if ex == "E2":
        return int(p["nad"][e])
    if ex == "E3":
        return int(p["nad"][j1]) if j1 < n else n
    if ex == "E4":
        return int(p["nsd"][e])
    if ex in ("E5", "E6"):
        return i + (40 if ex == "E5" else 120)
    hit = p["c"][e:min(j1, n - 1) + 1] <= (1.0 - STOP7) * p["o"][e]
    return min(j1, e + int(hit.argmax())) if hit.any() else j1


def exit_trades(p, ex, holdout=False, rule="S1"):
    """Long trades of the S1 entry with exit ex in one name; same return as rule_trades."""
    n, o, c = p["n"], p["o"], p["c"]
    sig = (p["acc"] == 1) & condition(p, rule, 1) & p["elig"]
    sig[n - 1] = False
    if not holdout:
        sig[:n - 1] &= p["t"][1:] < HOLD
    I, J, busy = [], [], -1
    for i in np.flatnonzero(sig):
        if i <= busy:
            continue
        busy = exit_bar(p, ex, int(i))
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
    return i, x, raw - cs.COST, raw - sret - cs.COST, trunc


def exit_all(ex, holdout=False):
    parts = [frame(k, p, *r) for k, p in enumerate(PREP) for r in [exit_trades(p, ex, holdout)] if len(r[0])]
    tr = pd.concat(parts, ignore_index=True)
    if not holdout:
        tr = tr[tr.d >= np.datetime64(cs.TRAIN[0])].copy()
        tr["valid"] = tr.d >= np.datetime64(cs.VALID[0])
    return tr


def at_horizon(tr, k):
    """The entries of tr held k bars from the entry open (closed at the end of 2024 if that comes first)."""
    out = tr.copy()
    x, ret, ex, tc = [], [], [], []
    for ni, i in zip(tr.name.values, tr.i.values):
        p = PREP[ni]
        e, cap = i + 1, p["cap"]
        t_ = e + k > cap
        q = cap if t_ else e + k
        raw = (p["c"][cap] if t_ else p["o"][q]) / p["o"][e] - 1.0
        sret = (p["spc"][cap] if t_ else p["spo"][q]) / p["spo"][e] - 1.0
        x.append(q); ret.append(raw - cs.COST); ex.append(raw - sret - cs.COST); tc.append(t_)
    out["x"], out["ret"], out["ex"], out["trunc"] = x, ret, ex, tc
    return out


def path_stats(tr):
    """Part 2: best and worst close between entry and exit, and the gain captured, before costs."""
    best, worst = np.empty(len(tr)), np.empty(len(tr))
    for q, (ni, i, x, tc) in enumerate(zip(tr.name.values, tr.i.values, tr.x.values, tr.trunc.values)):
        p = PREP[ni]
        seg = p["c"][i + 1:x + 1] if tc else p["c"][i + 1:x]
        best[q], worst[q] = seg.max() / p["o"][i + 1] - 1.0, seg.min() / p["o"][i + 1] - 1.0
    got = tr.ret.values + cs.COST
    return {"n": int(len(tr)), "best_med": float(np.median(best)), "best_mean": float(best.mean()),
            "worst_med": float(np.median(worst)), "worst_mean": float(worst.mean()),
            "got_med": float(np.median(got)), "got_mean": float(got.mean()),
            "up10_closed_at_loss": float(((best >= 0.10) & (got < 0)).mean()), "up10": float((best >= 0.10).mean()),
            "up10_kept_half": float(((best >= 0.10) & (got >= 0.5 * best)).mean())}


def frozen_commit(path):
    path = os.path.abspath(path)
    repo = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=os.path.dirname(path), capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--", path], cwd=repo, capture_output=True, text=True).stdout
    commit = subprocess.run(["git", "log", "-1", "--format=%H", "--", path], cwd=repo, capture_output=True, text=True).stdout.strip()
    if dirty.strip() or not commit:
        sys.exit("the list is not committed or has changed since the commit; freeze it first")
    return commit


def run_exits(store_path, daily_path, out_dir, passed_path):
    os.makedirs(out_dir, exist_ok=True)
    store = load(store_path, daily_path)
    index = cs.date_index(store, "vol")
    ny = {False: names_years(*cs.TRAIN), True: names_years(*cs.VALID)}
    lines, res = [], {"part1": {}, "part2": {}, "part3": {}}
    say = lambda s="": (lines.append(s), print(s, flush=True))
    periods = (("train", False), ("valid", True))
    say(f"exit study, long side, {len(PREP)} names; no entry on or after {cs.HOLD_START} is formed")
    say("\nPART 1: fixed horizons from the entry open, excess over SPY after costs")
    for rule in ("S0", "S1"):
        base = all_trades(rule, 1)
        for k in HORIZONS:
            h = at_horizon(base, k)
            for label, v in periods:
                t = h[h.valid == v]
                d = describe(t, 1, None, reference(t, 1, index, 5000 + k + v + 500 * (rule == "S1")))
                res["part1"][f"{rule} {k} {label}"] = d
                say(f"  {rule}, {k:3d} bars, {label}: {fmt(d)}")
    say("\nPART 2: S1 with the current exit, closes between entry and exit, before costs")
    e1 = exit_all("E1")
    for label, v in periods:
        d = path_stats(e1[e1.valid == v])
        res["part2"][label] = d
        say(f"  {label}: n {d['n']:,} | best gain median {100 * d['best_med']:+.2f} mean {100 * d['best_mean']:+.2f} | worst loss median "
            f"{100 * d['worst_med']:+.2f} mean {100 * d['worst_mean']:+.2f} | captured median {100 * d['got_med']:+.2f} mean "
            f"{100 * d['got_mean']:+.2f} | up 10 percent or more at some close {100 * d['up10']:.1f}% | of all trades, up 10 percent "
            f"and closed at a loss {100 * d['up10_closed_at_loss']:.1f}% | up 10 percent and kept at least half of the best gain "
            f"{100 * d['up10_kept_half']:.1f}%")
    say("\nPART 3: seven exits, S1 entry")
    passed = []
    for ex in EXITS:
        tr = e1 if ex == "E1" else exit_all(ex)
        d = {}
        say(f"\n{ex} ({EXIT_NAME[ex]})")
        for label, v in periods:
            t = tr[tr.valid == v]
            d[label] = describe(t, 1, ny[v], reference(t, 1, index, 5500 + 10 * EXITS.index(ex) + v))
            d[label]["one_bar"] = float(((t.x - t.i - 1) <= 1).mean())
            say(f"  {label}: {fmt(d[label])}" + (f" | held one bar or less {100 * d[label]['one_bar']:.0f}%" if d[label]["one_bar"] > 0.01 else ""))
            d[label + "_no_tsla"] = describe(t[t.sym != "TSLA"], 1)
        d["stage1"] = stage1(d, None, "S0")
        ok = all(d["stage1"].values())
        say(f"  stage 1 (no shuffle condition): {'PASS' if ok else 'FAIL'}; not met: "
            + (", ".join(k for k, v in d["stage1"].items() if not v) or "nothing"))
        if ok:
            passed.append(ex)
        res["part3"][ex] = d
    say(f"\nexits that passed stage 1: {passed or 'none'}")
    json.dump({"study": "exits", "side": "long", "entry": "S1", "passed": passed}, open(passed_path, "w"), indent=1)
    json.dump(res, open(os.path.join(out_dir, "exits.json"), "w"), indent=1)
    open(os.path.join(out_dir, "exits.txt"), "w").write("\n".join(lines) + "\n")


def run_exits_holdout(store_path, daily_path, out_dir, passed_path):
    mark = os.path.join(out_dir, "holdout.json")
    if os.path.exists(mark):
        sys.exit("the holdout has already been run once: " + mark)
    commit = frozen_commit(passed_path)
    fin = json.load(open(passed_path))
    assert fin["study"] == "exits"
    out, lines = {"commit": commit, "exits": {}}, [f"freeze commit {commit}"]
    if not fin["passed"]:
        lines.append("no exit passed stage 1: the holdout stays locked, nothing is computed")
    else:
        store = load(store_path, daily_path)
        index = cs.date_index(store, "vol")
        for ex in fin["passed"]:
            tr = exit_all(ex, holdout=True)
            for label, t in (("all names", tr), ("TSLA removed", tr[tr.sym != "TSLA"])):
                d = describe(t, 1, None, reference(t, 1, index, 9500 + EXITS.index(ex), True))
                ok = bool(d["n"] and d["ex_mean"] > 0 and d["ex_med"] > 0 and d["t_month"] >= 2.0
                          and d["ex_mean"] > d["ref_ex_mean"] and d["ex_med"] > d["ref_ex_med"])
                lines.append(f"{ex}, holdout, {label}: {fmt(d)}\n  stage 2: {'PASS' if ok else 'FAIL'}")
                out["exits"][f"{ex} {label}"] = {"stats": d, "pass": ok}
    json.dump(out, open(mark + ".tmp", "w"), indent=1)
    os.replace(mark + ".tmp", mark)
    open(os.path.join(out_dir, "holdout.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


def frame(k, p, i, x, ret, ex, trunc):
    return pd.DataFrame({"name": k, "i": i, "x": x, "ret": ret, "ex": ex, "trunc": trunc, "ts": p["ts"][i],
                         "d": p["t"][i + 1], "adv": p["adv"][i], "etb": p["etb"], "sym": p["sym"]})


def all_trades(rule, side, off=None, holdout=False, etb_only=False):
    parts = []
    for k, p in enumerate(PREP):
        if etb_only and not p["etb"]:
            continue
        r = rule_trades(p, rule, side, 0 if off is None else int(off[k]), holdout)
        if len(r[0]):
            parts.append(frame(k, p, *r))
    cols = ["name", "i", "x", "ret", "ex", "trunc", "ts", "d", "adv", "etb", "sym"]
    tr = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=cols)
    if not holdout:
        tr = tr[tr.d >= np.datetime64(cs.TRAIN[0])]
        tr["valid"] = tr.d >= np.datetime64(cs.VALID[0])
    return tr


def adverse(tr, side):
    """Worst move against the position between entry and exit, per trade."""
    out = np.empty(len(tr))
    for q, (k, i, x, tc) in enumerate(zip(tr.name.values, tr.i.values, tr.x.values, tr.trunc.values)):
        p = PREP[k]
        arr = p["l"] if side == 1 else p["h"]
        seg = arr[i + 1:x + 1] if tc else np.r_[arr[i + 1:x], p["o"][x]]
        out[q] = side * ((seg.min() if side == 1 else seg.max()) / p["o"][i + 1] - 1.0)
    return out


def reference(tr, side, index, seed, holdout=False, etb_only=False):
    """Spec 5.2: per trade 10 random names eligible on the same signal bar,
    held the same number of bars, truncated at the same boundary."""
    days, start, ni, bi = index
    rng = np.random.default_rng(seed)
    ret, ex = [], []
    pos = np.searchsorted(days, tr.ts.values.astype(days.dtype))
    for q, hold in zip(pos, (tr.x.values - tr.i.values - 1)):
        for r in rng.integers(start[q], start[q + 1], cs.REF_PER):
            p = PREP[ni[r]]
            if etb_only and not p["etb"]:
                continue
            cap = p["n"] - 1 if holdout else p["cap"]
            e = int(bi[r]) + 1
            if e > cap:
                continue
            x = e + int(hold)
            px, sp = (p["o"][x], p["spo"][x]) if x <= cap else (p["c"][cap], p["spc"][cap])
            raw, sret = px / p["o"][e] - 1.0, sp / p["spo"][e] - 1.0
            ret.append(side * raw - cs.COST); ex.append(side * (raw - sret) - cs.COST)
    return np.array(ret), np.array(ex)


def names_years(a, b, etb_only=False):
    a, b = np.datetime64(a), np.datetime64(b)
    k = sum(bool((p["elig"] & (p["t"] >= a) & (p["t"] < b)).any()) for p in PREP if p["etb"] or not etb_only)
    return k * (b - a).astype(int) / 365.25


def describe(tr, side, ny=None, ref=None):
    if not len(tr):
        return {"n": 0}
    d = {"n": int(len(tr)), "ret_mean": float(tr.ret.mean()), "ret_med": float(tr.ret.median()),
         "ex_mean": float(tr.ex.mean()), "ex_med": float(tr.ex.median()), "win": float((tr.ret > 0).mean()),
         "t_month": cs.tstat(tr.ex.values, tr.d.values.astype("datetime64[M]")),
         "hold": float((tr.x - tr.i - 1).mean()), "worst": float(tr.ret.min()),
         "against15": float((adverse(tr, side) <= cs.AGAINST).mean()), "truncated": int(tr.trunc.sum())}
    if ny:
        d["per_name_year"] = float(len(tr) / ny)
    if ref is not None and len(ref[1]):
        d.update(ref_n=int(len(ref[1])), ref_ret_mean=float(ref[0].mean()), ref_ret_med=float(np.median(ref[0])),
                 ref_ex_mean=float(ref[1].mean()), ref_ex_med=float(np.median(ref[1])))
    return d


def fmt(d):
    if not d.get("n"):
        return "n 0"
    s = f"n {d['n']:,}"
    if "per_name_year" in d:
        s += f" ({d['per_name_year']:.2f} per name and year)"
    s += (f" | ret mean {100 * d['ret_mean']:+.2f} med {100 * d['ret_med']:+.2f} | vs SPY mean {100 * d['ex_mean']:+.2f} "
          f"med {100 * d['ex_med']:+.2f} | win {100 * d['win']:.0f}% | t {d['t_month']:+.1f} | hold {d['hold']:.0f} bars | "
          f"worst {100 * d['worst']:+.0f} | >15% against {100 * d['against15']:.0f}% | truncated {d['truncated']}")
    if "ref_n" in d:
        s += f" | random ref vs SPY mean {100 * d['ref_ex_mean']:+.2f} med {100 * d['ref_ex_med']:+.2f}"
    return s


def shuffle_run(args):
    side, k, etb_only = args
    rng = np.random.default_rng(1000 + k)
    off = rng.integers(cs.SHUFFLE_LO, cs.SHUFFLE_HI + 1, len(PREP))
    out = {"k": k}
    for rule in RULES[1:]:
        tr = all_trades(rule, side, off, etb_only=etb_only)
        for label, t in (("train", tr[~tr.valid]), ("valid", tr[tr.valid])):
            out[f"{rule}_{label}"] = [int(len(t)), float(t.ex.mean()) if len(t) else None,
                                      float(t.ex.median()) if len(t) else None]
    return out


def load(store_path, daily_path=None):
    global PREP
    cs.use_store(store_path)
    assert cs.WINDOWS == (6, 10, 20, 40), "a 4 hour store is needed"
    store = pickle.load(open(store_path, "rb"))
    adv = {}
    if daily_path:
        df = cs.daily_flags(daily_path, cs.WARMUP // 2)
        adv = {s: g.set_index("d")["adv20"] for s, g in df[df.sym.isin({nm["sym"] for nm in store})].groupby("sym")}
    PREP = [prepare(nm, adv[nm["sym"]].reindex(pd.DatetimeIndex(nm["t"])).values if nm["sym"] in adv else None)
            for nm in store]
    return store


def stage1(d, sh_p95, rule):
    a, b = d["train"], d["valid"]
    mt, mv = MIN_N[rule]
    checks = {
        "train trades": a.get("n", 0) >= mt, "valid trades": b.get("n", 0) >= mv,
        "train mean above zero": a.get("ex_mean", -1) > 0, "train median above zero": a.get("ex_med", -1) > 0,
        "train t of 2": a.get("t_month", 0) >= 2.0,
        "train beats random mean": a.get("ex_mean", -1) > a.get("ref_ex_mean", 9),
        "train beats random median": a.get("ex_med", -1) > a.get("ref_ex_med", 9),
        "valid mean above zero": b.get("ex_mean", -1) > 0, "valid median above zero": b.get("ex_med", -1) > 0,
        "valid beats random mean": b.get("ex_mean", -1) > b.get("ref_ex_mean", 9),
        "valid beats random median": b.get("ex_med", -1) > b.get("ref_ex_med", 9)}
    if rule != "S0":
        checks["valid median above shuffle p95"] = sh_p95 is not None and b.get("ex_med", -1) > sh_p95
    return {k: bool(v) for k, v in checks.items()}


def run(store_path, daily_path, out_dir, side, passed_path, jobs=8):
    os.makedirs(out_dir, exist_ok=True)
    store = load(store_path, daily_path)
    etb_only = side == -1
    index = cs.date_index(store, "vol")
    ny = {False: names_years(*cs.TRAIN, etb_only), True: names_years(*cs.VALID, etb_only)}
    lines, res = [], {}
    say = lambda s="": (lines.append(s), print(s, flush=True))
    say(f"ATR signal setup, {'long' if side == 1 else 'short'} side, {len(PREP)} names, train {cs.TRAIN[0]} to {cs.TRAIN[1]}, "
        f"validation {cs.VALID[0]} to {cs.VALID[1]} (end dates exclusive); no entry on or after {cs.HOLD_START} is formed")
    sh_path = os.path.join(out_dir, "shuffle.json")
    if os.path.exists(sh_path):
        sh = json.load(open(sh_path))
    else:
        os.nice(19)
        with Pool(jobs) as pool:
            sh = sorted(pool.imap_unordered(shuffle_run, [(side, k, etb_only) for k in range(1, SHUFFLES + 1)]),
                        key=lambda r: r["k"])
        json.dump(sh, open(sh_path + ".tmp", "w"))
        os.replace(sh_path + ".tmp", sh_path)
    passed = []
    for rule in RULES:
        tr_all = all_trades(rule, side)
        tr = tr_all[tr_all.etb] if etb_only else tr_all
        d = {}
        say(f"\n{rule}" + (" (easy to borrow)" if etb_only else ""))
        for label, v in (("train", False), ("valid", True)):
            t = tr[tr.valid == v]
            d[label] = describe(t, side, ny[v], reference(t, side, index, 4000 + 10 * RULES.index(rule) + v, False, etb_only))
            say(f"  {label}: {fmt(d[label])}")
            no = t[t.sym != "TSLA"]
            d[label + "_no_tsla"] = describe(no, side, None, None)
            say(f"  {label}, TSLA removed: {fmt(d[label + '_no_tsla'])}")
            for lo, hi, name in TIERS:
                d[f"{label}_{name}"] = describe(t[(t.adv >= lo) & (t.adv < hi)], side)
                say(f"  {label}, {name}: {fmt(d[f'{label}_{name}'])}")
            if etb_only:
                other = tr_all[(~tr_all.etb) & (tr_all.valid == v)]
                d[label + "_not_etb"] = describe(other, side)
                say(f"  {label}, not easy to borrow: {fmt(d[label + '_not_etb'])}")
        p95 = None
        if rule != "S0":
            for label in ("train", "valid"):
                v = np.array([r[f"{rule}_{label}"][2] for r in sh if r[f"{rule}_{label}"][2] is not None], float)
                m = np.array([r[f"{rule}_{label}"][1] for r in sh if r[f"{rule}_{label}"][1] is not None], float)
                nn = np.array([r[f"{rule}_{label}"][0] for r in sh], float)
                real = d[label]["ex_med"]
                q = np.percentile(v, [0, 5, 25, 50, 75, 95, 100])
                d[label + "_shuffle"] = {"q": [float(x) for x in q], "at_or_above": int((v >= real).sum()), "runs": int(len(v)),
                                         "mean_q": [float(x) for x in np.percentile(m, [5, 50, 95])],
                                         "mean_at_or_above": int((m >= d[label]["ex_mean"]).sum()), "n_med": float(np.median(nn))}
                say(f"  {label}, dot shuffle ({len(v)} runs, median {np.median(nn):.0f} trades): median excess lowest, 5th, 25th, "
                    f"50th, 75th, 95th, highest " + " ".join(f"{100 * x:+.2f}" for x in q)
                    + f"; real {100 * real:+.2f}, {int((v >= real).sum())} runs at or above; mean excess 5th, 50th, 95th "
                    + " ".join(f"{100 * x:+.2f}" for x in np.percentile(m, [5, 50, 95]))
                    + f", real {100 * d[label]['ex_mean']:+.2f}, {int((m >= d[label]['ex_mean']).sum())} runs at or above")
                if label == "valid":
                    p95 = float(q[5])
        d["stage1"] = stage1(d, p95, rule)
        ok = all(d["stage1"].values())
        say(f"  stage 1: {'PASS' if ok else 'FAIL'}; not met: " + (", ".join(k for k, v in d["stage1"].items() if not v) or "nothing"))
        if ok:
            passed.append(rule)
        res[rule] = d
    say(f"\nrules that passed stage 1: {passed or 'none'}")
    json.dump({"side": "long" if side == 1 else "short", "passed": passed}, open(passed_path, "w"), indent=1)
    json.dump(res, open(os.path.join(out_dir, "stage1.json"), "w"), indent=1)
    open(os.path.join(out_dir, "stage1.txt"), "w").write("\n".join(lines) + "\n")


def run_holdout(store_path, daily_path, out_dir, side, passed_path):
    mark = os.path.join(out_dir, "holdout.json")
    if os.path.exists(mark):
        sys.exit("the holdout has already been run once: " + mark)
    passed_path = os.path.abspath(passed_path)
    repo = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=os.path.dirname(passed_path),
                          capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--", passed_path], cwd=repo, capture_output=True, text=True).stdout
    commit = subprocess.run(["git", "log", "-1", "--format=%H", "--", passed_path], cwd=repo, capture_output=True, text=True).stdout.strip()
    if dirty.strip() or not commit:
        sys.exit("the list of passed rules is not committed or has changed since the commit; freeze it first")
    fin = json.load(open(passed_path))
    assert fin["side"] == ("long" if side == 1 else "short")
    out = {"commit": commit, "rules": {}}
    lines = [f"freeze commit {commit}"]
    if not fin["passed"]:
        lines.append("no rule passed stage 1: the holdout stays locked, nothing is computed")
    else:
        store = load(store_path, daily_path)
        etb_only = side == -1
        index = cs.date_index(store, "vol")
        for rule in fin["passed"]:
            tr = all_trades(rule, side, holdout=True, etb_only=etb_only)
            for label, t in (("all names", tr), ("TSLA removed", tr[tr.sym != "TSLA"])):
                d = describe(t, side, None, reference(t, side, index, 9000 + RULES.index(rule), True, etb_only))
                ok = bool(d["n"] and d["ex_mean"] > 0 and d["ex_med"] > 0 and d["t_month"] >= 2.0
                          and d["ex_mean"] > d["ref_ex_mean"] and d["ex_med"] > d["ref_ex_med"])
                lines.append(f"{rule}, holdout, {label}: {fmt(d)}\n  stage 2: {'PASS' if ok else 'FAIL'}")
                out["rules"][f"{rule} {label}"] = {"stats": d, "pass": ok}
    json.dump(out, open(mark + ".tmp", "w"), indent=1)
    os.replace(mark + ".tmp", mark)
    open(os.path.join(out_dir, "holdout.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


def run_tsla(store_path):
    cs.use_store(store_path)
    nm = [x for x in pickle.load(open(store_path, "rb")) if x["sym"] == "TSLA"][0]
    p = prepare(nm)
    print(f"TSLA alone, entries before {cs.HOLD_START} only; bars where TSLA was in the volatile third: "
          f"{int(p['elig'][:p['cap'] + 1].sum())} of {p['cap'] + 1 - cs.WARMUP} after the warm up")
    for rule in ("S1", "S2"):
        for label, elig in (("eligible bars only (as in the run)", p["elig"]), ("every bar after the warm up", np.arange(p["n"]) >= cs.WARMUP)):
            q = dict(p, elig=elig)
            i, x, ret, ex, trunc = rule_trades(q, rule, 1)
            print(f"\n{rule}, {label}: {len(i)} trades")
            for a, b, r, tc in zip(i, x, ret, trunc):
                if p["t"][a] >= np.datetime64("2023-07-01"):
                    print(f"  buy signal {p['ts'][a]}  entry {p['o'][a + 1]:.1f}  sell signal "
                          f"{'none before 2025' if tc else p['ts'][b - 1]}  exit {(p['c'][b] if tc else p['o'][b]):.1f}  "
                          f"return {100 * (r + cs.COST):+.1f} percent")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    side = {"long": 1, "short": -1}.get(sys.argv[5]) if len(sys.argv) > 5 else None
    if mode == "tsla":
        run_tsla(sys.argv[2])
    elif mode == "run":
        run(sys.argv[2], sys.argv[3], sys.argv[4], side, sys.argv[6], int(sys.argv[7]) if len(sys.argv) > 7 else 8)
    elif mode == "exits":
        run_exits(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
    elif mode == "exits_holdout":
        run_exits_holdout(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
    elif mode == "holdout":
        run_holdout(sys.argv[2], sys.argv[3], sys.argv[4], side, sys.argv[6])
    else:
        sys.exit(__doc__)
