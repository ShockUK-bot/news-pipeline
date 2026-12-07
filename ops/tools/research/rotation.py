"""Rotation test, two arms. READ ONLY, offline: bar files in, tables out. No
network, no database, no orders.

Spec: docs/design_rotation-test-spec-2026-12-07.md (the source of truth).

Usage:
    rotation.py check FUNDS.pkl TLT_SPLIT.pkl
        data check of the fund file (dividends are in the adjusted prices).
    rotation.py a FUNDS.pkl OUT_DIR
        Arm A (A1 sectors, A2 asset classes), train and validation.
        Writes OUT_DIR/a.txt, a.json and the equity curves a_curves.json.
    rotation.py b DAILY.pkl OUT_DIR
        Arm B (B_rand_roll, B_rand_proj, B_lead_roll, B_lead_proj), train and
        validation. Writes OUT_DIR/b.txt, b.json, b_baskets.pkl.
    rotation.py ref DAILY.pkl OUT_DIR
        the hindsight reference of spec 4.10 (NOT TRADABLE, selects nothing).
    rotation.py freeze OUT_DIR PASSED.json
        stage 1 from a.json and b.json; writes the variants that passed.
    rotation.py charts OUT_DIR DOCS_DIR
        one SVG equity curve chart per Arm A variant, train and validation.
    rotation.py holdout FUNDS.pkl DAILY.pkl OUT_DIR PASSED.json
        the holdout for the variants in PASSED.json, once, after its commit.

How the spec is read (fixed before any result):
  Common
    * Cost: 0.0005 of the dollars traded, bought or sold. A rebalance to
      weights w of a portfolio worth V at the open costs 0.0005 times the sum
      of |w V - current dollars|, and the new holdings are w (V - cost).
    * Before the freeze every bar from 2025-01-01 on is dropped when the
      file is loaded, so no later value can be formed.
  Arm A
    * "252 sessions of history" for a 252 session return needs 253 closes.
      The first score is on the first month end where every fund of the
      list has one; the first rebalance is the next session's open.
    * Every month the three slots are reset to one third each. A top three
      fund with a score of zero or below gives its slot to BIL (BIL can hold
      one, two or three slots). Ties: list order.
    * Equity is 1 just before the first rebalance and is marked at each
      close. Train runs from the first rebalance to the last close of 2021,
      validation from there to the last close of 2024 (one continuous
      portfolio). Annual return is compound, 252 sessions a year; volatility
      is the standard deviation of daily returns times root 252; drawdown is
      on daily closes and starts fresh in each period.
    * Comparisons trade at the same opens with the same cost: SPY bought
      once; the list at equal weight; 60 percent SPY and 40 percent IEF.
    * Turnover is one way: half the dollars traded over the portfolio value.
  Arm B
    * Pool on formation date F: the flag of the earlier searches on day F
      (previous close 5 dollars, ADV20 25 million, top third of the liquid
      names by 60 session volatility, all from closes before F) and at
      least 504 bars up to and including F. The third is taken among all
      liquid names, then the history rule is applied.
    * "First quarter with a full pool": the first formation date on which a
      name present from the first day of the file has 504 sessions.
    * A basket is bought at the open of F + 1 and ends at the close of
      F + 504 (504 sessions). Train baskets run their full 504 sessions (the
      last ends in 2022); validation baskets stop at the last close of 2024.
    * rand: 200 baskets per formation date, seed (20261207, yyyymmdd of F),
      names drawn without replacement from the pool in symbol order.
    * Residual standard deviation: root of (sum of squared residuals over
      n - 2), n = 252.
    * proj: the line is fitted to sessions F - 252 .. F - 1.
    * Rotation: decided at the close of the last session of each calendar
      week inside the basket, traded at the next open if that open is inside
      the basket. The sale is 20 percent of the shares held, or less if
      that would leave fewer than 20 percent of the starting shares; if
      nothing can be sold there is no rotation that week. The sale pays
      0.0005 and the purchase pays 0.0005.
    * rebal: reset to equal dollars at the open of the first session of
      each month after the basket starts. hold: untouched.
    * All three and SPY pay the entry cost; nothing is sold at the end
      (final value at the last close).
    * A missing day keeps the last close (also as that day's open).
    * 4.10 item 2: the vendor basket is bought at the open of 2023-02-15
      (so F is the session before).
"""
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location("combo_search", Path(__file__).with_name("combo_search.py"))
cs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cs)

RATE = 0.0005
HOLD = np.datetime64("2025-01-01")

# ---------------------------------------------------------------- Arm A
A_LISTS = {"A1": ["XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB", "VNQ"],
           "A2": ["SPY", "QQQ", "IWM", "EFA", "EEM", "TLT", "IEF", "LQD", "HYG", "GLD", "DBC"]}
CASH = "BIL"
LOOKS = (21, 63, 126, 252)
TOP = 3
A_TRAIN_END = np.datetime64("2022-01-01")
FUNDS = sorted(set(A_LISTS["A1"]) | set(A_LISTS["A2"]) | {"SPY", CASH})

# ---------------------------------------------------------------- Arm B
SEED = 20261207
N_RAND, SIZE, LIFE, FIT, HIST = 200, 5, 504, 252, 504
GAP, SELL, KEEP = 1.5, 0.20, 0.20
B_TRAIN_END, B_VALID_END = np.datetime64("2021-01-01"), np.datetime64("2024-01-01")
VENDOR = ("TSLA", "MSTR", "PLTR", "NVDA", "HIMS")
VENDOR_START = np.datetime64("2023-02-15")
B_VARIANTS = ("B_rand_roll", "B_rand_proj", "B_lead_roll", "B_lead_proj")


def last_of(key):
    """True on the last row of each run of equal keys; the final row is False (what follows is not known)."""
    return np.r_[key[1:] != key[:-1], False]


def first_of(key):
    return np.r_[False, key[1:] != key[:-1]]


def months(dates):
    d = pd.DatetimeIndex(dates)
    return (d.year * 12 + d.month - 1).values


# ======================================================================
# Arm A
# ======================================================================
def load_funds(path, holdout=False):
    df = pd.read_pickle(path)
    if not holdout:
        df = df[df.d < HOLD]
    cal = np.sort(df.d[df.sym == "SPY"].unique())
    c = df.pivot(index="d", columns="sym", values="c").reindex(cal).ffill()
    o = df.pivot(index="d", columns="sym", values="o").reindex(cal)
    o = o.where(o.notna(), c)
    return {"dates": cal, "syms": list(c.columns), "O": o.values, "C": c.values}


def scores(c):
    """Spec 3.3: the average of the returns over the past 21, 63, 126 and 252 sessions (nan until all exist)."""
    s = np.zeros_like(c)
    for k in LOOKS:
        r = np.full_like(c, np.nan)
        r[k:] = c[k:] / c[:-k] - 1.0
        s += r
    return s / len(LOOKS)


def plan_rotation(d, names):
    """[(rebalance bar, weights over d['syms'])]: decided on each month end, traded at the next open."""
    cols = [d["syms"].index(s) for s in names]
    cash = d["syms"].index(CASH)
    sc = scores(d["C"][:, cols])
    plan = []
    for t in np.flatnonzero(last_of(months(d["dates"]))):
        if np.isnan(sc[t]).any():
            continue
        w = np.zeros(len(d["syms"]))
        for j in np.argsort(-sc[t], kind="stable")[:TOP]:
            w[cols[j] if sc[t, j] > 0 else cash] += 1.0 / TOP
        plan.append((int(t) + 1, w))
    return plan


def fixed_plan(d, bars, weights):
    w = np.zeros(len(d["syms"]))
    for s, x in weights.items():
        w[d["syms"].index(s)] = x
    return [(t, w) for t in bars]


def run_weights(o, c, plan):
    """Equity at each close (nan before the first trade; 1 just before it) and the one way turnover of each trade."""
    n = len(c)
    eq, turn = np.full(n, np.nan), {}
    sh, v = np.zeros(c.shape[1]), 1.0
    for q, (t, w) in enumerate(plan):
        cur = np.where(sh > 0, sh * o[t], 0.0)
        if q:
            v = cur.sum()
        traded = np.abs(w * v - cur).sum()
        sh = np.where(w > 0, w * (v - RATE * traded) / o[t], 0.0)
        turn[t] = traded / v / 2.0
        t2 = plan[q + 1][0] if q + 1 < len(plan) else n
        eq[t:t2] = np.where(sh > 0, c[t:t2] * sh, 0.0).sum(axis=1)
    return eq, turn


def curve_stats(eq, dates, i0, i1, base):
    """One period of an equity curve: bars i0..i1, value `base` just before i0."""
    seg = eq[i0:i1 + 1]
    prev = np.r_[base, seg[:-1]]
    r = seg / prev - 1.0
    years = len(seg) / 252.0
    dd = float((seg / np.maximum.accumulate(np.r_[base, seg])[1:]).min() - 1.0)
    d = pd.DatetimeIndex(dates[i0:i1 + 1])
    by = lambda key: pd.Series(seg).groupby(key).last()
    ym, yy = by(d.year * 100 + d.month), by(d.year)
    mret = ym.values / np.r_[base, ym.values[:-1]] - 1.0
    yret = yy.values / np.r_[base, yy.values[:-1]] - 1.0
    return {"years": years, "ann": float((seg[-1] / base) ** (1.0 / years) - 1.0), "vol": float(r.std(ddof=1) * np.sqrt(252.0)),
            "dd": dd, "worst_year": float(yret.min()), "worst_year_is": int(yy.index[int(yret.argmin())]),
            "months": [int(x) for x in ym.index], "mret": [float(x) for x in mret],
            "year_ret": {int(k): float(v) for k, v in zip(yy.index, yret)}}


def versus(s, ref):
    """Monthly excess of one curve's statistics over another's (spec 3.6)."""
    x = np.array(s["mret"]) - np.array(ref["mret"])
    sd = x.std(ddof=1)
    return {"mean": float(x.mean()), "med": float(np.median(x)), "ahead": float((x > 0).mean()),
            "t": float(x.mean() / (sd / np.sqrt(len(x)))) if sd > 0 else 0.0, "n": int(len(x))}


def a_periods(d, first, holdout=False):
    """[(label, i0, i1)] of bar ranges; first is the first rebalance bar."""
    dates = d["dates"]
    cut = int(np.searchsorted(dates, A_TRAIN_END))
    hold = int(np.searchsorted(dates, HOLD))
    if holdout:
        return [("holdout", hold, len(dates) - 1)]
    return [("train", first, cut - 1), ("valid", cut, hold - 1)]


def run_a_variant(d, name, holdout=False):
    names = A_LISTS[name]
    plan = plan_rotation(d, names)
    bars = [t for t, _ in plan]
    first = bars[0]
    plans = {"rotation": plan, "SPY": fixed_plan(d, bars[:1], {"SPY": 1.0}),
             "equal weight": fixed_plan(d, bars, {s: 1.0 / len(names) for s in names}),
             CASH: fixed_plan(d, bars[:1], {CASH: 1.0})}
    if name == "A2":
        plans["60/40"] = fixed_plan(d, bars, {"SPY": 0.6, "IEF": 0.4})
    curves = {k: run_weights(d["O"], d["C"], p) for k, p in plans.items()}
    out = {"first_rebalance": str(d["dates"][first])[:10], "periods": {}}
    for label, i0, i1 in a_periods(d, first, holdout):
        res = {}
        for k, (eq, turn) in curves.items():
            s = curve_stats(eq, d["dates"], i0, i1, 1.0 if i0 == first else eq[i0 - 1])
            s["turnover"] = float(sum(v for t, v in turn.items() if i0 <= t <= i1) / s["years"])
            res[k] = s
        for k in res:
            res[k]["sharpe"] = (res[k]["ann"] - res[CASH]["ann"]) / res[k]["vol"] if res[k]["vol"] > 0 else float("nan")
            res[k]["vs_spy"] = versus(res[k], res["SPY"])
        held = {s: 0 for s in names + [CASH]}
        slots, nreb = 0, 0
        for t, w in plan:
            if i0 <= t <= i1:
                nreb += 1
                for s in held:
                    x = w[d["syms"].index(s)]
                    held[s] += int(x > 0)
                    slots += round(x * TOP) if s == CASH else 0
        res["held"], res["rebalances"], res["cash_slots"] = held, nreb, int(slots)
        res["from"], res["to"] = str(d["dates"][i0])[:10], str(d["dates"][i1])[:10]
        rot, spy, ew = res["rotation"], res["SPY"], res["equal weight"]
        res["beats_spy_return"] = bool(rot["ann"] > spy["ann"])
        res["drawdown_ok"] = bool(rot["dd"] >= spy["dd"])
        res["beats_equal_weight"] = bool(rot["ann"] > ew["ann"])
        out["periods"][label] = res
    out["curves"] = {k: [None if np.isnan(x) else round(float(x), 6) for x in eq] for k, (eq, _) in curves.items()}
    return out


def a_stage1(v, labels=("train", "valid")):
    return {f"{p} {k}": v["periods"][p][c] for p in labels
            for k, c in (("return above SPY", "beats_spy_return"), ("drawdown no deeper than SPY", "drawdown_ok"))}


def a_lines(name, v):
    out = [f"{name}: first rebalance {v['first_rebalance']}"]
    for label, r in v["periods"].items():
        out.append(f"  {label}, {r['from']} to {r['to']}, {r['rebalances']} rebalances")
        for k in [x for x in ("rotation", "SPY", "equal weight", "60/40", CASH) if x in r]:
            s, e = r[k], r[k]["vs_spy"]
            out.append(f"    {k:13s} annual {100 * s['ann']:+6.2f} | vol {100 * s['vol']:5.2f} | (return - BIL) / vol {s['sharpe']:+.2f} | "
                       f"drawdown {100 * s['dd']:+6.1f} | worst year {100 * s['worst_year']:+6.1f} ({s['worst_year_is']}) | "
                       f"monthly vs SPY mean {100 * e['mean']:+.2f} med {100 * e['med']:+.2f} ahead {100 * e['ahead']:.0f}% "
                       f"t {e['t']:+.1f} | turnover {s['turnover']:.2f} a year")
        out.append("    months held: " + ", ".join(f"{s} {n}" for s, n in sorted(r["held"].items(), key=lambda x: -x[1]))
                   + f" (BIL slots {r['cash_slots']} of {TOP * r['rebalances']})")
        out.append(f"    return above SPY: {r['beats_spy_return']} | drawdown no deeper than SPY: {r['drawdown_ok']} | "
                   f"return above its own equal weight list: {r['beats_equal_weight']}")
    return out


def run_a(funds_path, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    d = load_funds(funds_path)
    res, lines = {}, [f"Arm A, fund rotation; bars {str(d['dates'][0])[:10]} to {str(d['dates'][-1])[:10]}; nothing from 2025-01-01 on is loaded"]
    curves = {"dates": [str(x)[:10] for x in d["dates"]]}
    for name in A_LISTS:
        v = run_a_variant(d, name)
        curves[name] = v.pop("curves")
        v["stage1"] = a_stage1(v)
        res[name] = v
        lines += [""] + a_lines(name, v)
        bad = [k for k, ok in v["stage1"].items() if not ok]
        lines.append(f"  stage 1: {'PASS' if not bad else 'FAIL'}; not met: {', '.join(bad) or 'nothing'}")
    json.dump(res, open(os.path.join(out_dir, "a.json"), "w"), indent=1)
    json.dump(curves, open(os.path.join(out_dir, "a_curves.json"), "w"))
    open(os.path.join(out_dir, "a.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


def run_check(funds_path, split_path):
    """Dividends are in the adjusted file: a bond fund's adjusted return exceeds its price return by about its yield."""
    a, s = pd.read_pickle(funds_path), pd.read_pickle(split_path)
    print("funds:", a.sym.nunique(), "symbols;", ", ".join(f"{k} {str(v)[:10]}" for k, v in a.groupby("sym").d.min().items()))
    print("last bar:", str(a.d.max())[:10], "| rows per symbol:", a.groupby("sym").d.count().min(), "to", a.groupby("sym").d.count().max())
    for sym in sorted(s.sym.unique()):
        x, y = a[a.sym == sym].set_index("d").c, s[s.sym == sym].set_index("d").c
        for yr in range(2017, 2025):
            xa, ya = x[x.index.year == yr], y[y.index.year == yr]
            x0, y0 = x[x.index.year == yr - 1].iloc[-1], y[y.index.year == yr - 1].iloc[-1]
            tr, pr = xa.iloc[-1] / x0 - 1, ya.iloc[-1] / y0 - 1
            print(f"  {sym} {yr}: total return {100 * tr:+6.2f}  price return {100 * pr:+6.2f}  difference {100 * (tr - pr):+.2f}")


# ======================================================================
# Arm B
# ======================================================================
def load_stocks(daily_path, holdout=False):
    fl = cs.daily_flags(daily_path, 0)
    if not holdout:
        fl = fl[fl.d < HOLD]
    cal = np.sort(fl.d[fl.sym == "SPY"].unique())
    piv = lambda col: fl.pivot(index="d", columns="sym", values=col).reindex(cal)
    c = piv("c").ffill()
    o = piv("o")
    o = o.where(o.notna(), c)
    pool = (piv("vol") == True) & (piv("k") >= HIST - 1)          # noqa: E712
    d = {"dates": cal, "syms": list(c.columns), "O": o.values, "C": c.values, "pool": pool.values, "zroll": {}}
    d["logc"] = np.log(d["C"])
    d["spy"] = d["syms"].index("SPY")
    dt = pd.DatetimeIndex(cal)
    iso = dt.isocalendar()
    d["week_end"] = last_of((iso.year.values.astype(np.int64) * 100 + iso.week.values.astype(np.int64)))
    d["month_start"] = first_of(months(cal))
    d["quarter_start"] = first_of((dt.year * 4 + dt.quarter - 1).values)
    return d


def roll_z(logc):
    """Spec 4.3 roll: for each day the last residual of a line through the 252 sessions ending that day, over its residual deviation."""
    n = len(logc)
    out = np.full(n, np.nan)
    if n < FIT:
        return out
    w = np.lib.stride_tricks.sliding_window_view(logc, FIT)
    x = np.arange(FIT) - (FIT - 1) / 2.0
    b = (w @ x) / (x @ x)
    res = w - w.mean(axis=1)[:, None] - b[:, None] * x
    sd = np.sqrt((res * res).sum(axis=1) / (FIT - 2))
    with np.errstate(invalid="ignore", divide="ignore"):
        out[FIT - 1:] = res[:, -1] / sd
    return out


def line_z(logc, a, b, lo, hi):
    """z on bars lo..hi against the line fitted to bars a..b (inclusive), extended unchanged."""
    x = np.arange(a, b + 1, dtype=float)
    y = logc[a:b + 1]
    slope, icpt = np.polyfit(x, y, 1)
    res = y - (icpt + slope * x)
    sd = np.sqrt((res @ res) / (len(x) - 2))
    t = np.arange(lo, hi + 1, dtype=float)
    return (logc[lo:hi + 1] - (icpt + slope * t)) / sd


def basket_z(d, f, e, idx, kind):
    """z for the basket's bars f + 1 .. e, one column per name. kind: roll, proj, or hind (the future: NOT TRADABLE)."""
    cols = []
    for j in idx:
        lc = d["logc"][:, j]
        if kind == "roll":
            if j not in d["zroll"]:
                d["zroll"][j] = roll_z(lc)
            cols.append(d["zroll"][j][f + 1:e + 1])
        elif kind == "proj":
            cols.append(line_z(lc, f - FIT, f - 1, f + 1, e))
        else:
            cols.append(line_z(lc, f + 1, e, f + 1, e))
    return np.stack(cols, axis=1)


def simulate(o, c, z, week_end, month_start):
    """One basket. o, c, z: (days, names) from the entry day. Returns the daily close values of rotation, hold, rebal and the number of rotations."""
    n, m = c.shape
    sh0 = (1.0 / m) * (1.0 - RATE) / o[0]
    hold = c @ sh0
    cur, s = sh0.copy(), np.tile(sh0, (n, 1))
    nrot = 0
    for t in np.flatnonzero(week_end[:n - 1]):
        zz = z[t]
        if np.isnan(zz).all():
            continue
        hi, lo = int(np.nanargmax(zz)), int(np.nanargmin(zz))
        if not zz[hi] - zz[lo] >= GAP:
            continue
        sell = min(SELL * cur[hi], cur[hi] - KEEP * sh0[hi])
        if sell <= 1e-9 * sh0[hi]:
            continue
        cur = cur.copy()
        cur[hi] -= sell
        cur[lo] += sell * o[t + 1, hi] * (1.0 - RATE) / (o[t + 1, lo] * (1.0 + RATE))
        s[t + 1:] = cur
        nrot += 1
    rot = (s * c).sum(axis=1)
    cur, s = sh0.copy(), np.tile(sh0, (n, 1))
    for t in np.flatnonzero(month_start[:n]):
        if t == 0:
            continue
        dol = cur * o[t]
        v = dol.sum()
        cur = (v - RATE * np.abs(v / m - dol).sum()) / m / o[t]
        s[t:] = cur
    rebal = (s * c).sum(axis=1)
    return rot, hold, rebal, nrot


def drawdown(v):
    return float((v / np.maximum.accumulate(np.r_[1.0, v])[1:]).min() - 1.0)


def one_basket(d, f, idx, kinds, cap):
    e = min(f + LIFE, cap)
    sl = slice(f + 1, e + 1)
    idx = list(idx)
    o, c = d["O"][sl][:, idx], d["C"][sl][:, idx]
    spy = (1.0 - RATE) * d["C"][e, d["spy"]] / d["O"][f + 1, d["spy"]] - 1.0
    out = {}
    for kind in kinds:
        rot, hold, rebal, nrot = simulate(o, c, basket_z(d, f, e, idx, kind), d["week_end"][sl], d["month_start"][sl])
        out[kind] = {"rot": rot[-1] - 1.0, "hold": hold[-1] - 1.0, "rebal": rebal[-1] - 1.0, "spy": spy,
                     "dd_rot": drawdown(rot), "dd_hold": drawdown(hold), "dd_rebal": drawdown(rebal),
                     "nrot": nrot, "years": (e - f) / 252.0}
    return out


def formation_dates(d, holdout=False):
    """{period: [bar]} of the first sessions of calendar quarters (spec 4.7)."""
    dates = d["dates"]
    fs = [int(t) for t in np.flatnonzero(d["quarter_start"]) if t >= HIST - 1 and t + 1 < len(dates)]
    if holdout:
        return {"holdout": [t for t in fs if dates[t] >= HOLD]}
    return {"train": [t for t in fs if dates[t] < B_TRAIN_END],
            "valid": [t for t in fs if B_TRAIN_END <= dates[t] < B_VALID_END]}


def pool_of(d, f, without=()):
    drop = {d["syms"].index(s) for s in without if s in d["syms"]}
    return np.array([j for j in np.flatnonzero(d["pool"][f]) if j not in drop], dtype=np.int64)


def lead_basket(d, f, pool):
    r = d["C"][f, pool] / d["C"][f - 252, pool] - 1.0
    return pool[np.argsort(-r, kind="stable")[:SIZE]]


def rand_baskets(d, f, pool):
    rng = np.random.default_rng([SEED, int(str(d["dates"][f])[:10].replace("-", ""))])
    return [np.sort(rng.choice(pool, SIZE, replace=False)) for _ in range(N_RAND)]


def run_baskets(d, holdout=False, without=(), kinds=("roll", "proj"), which=("rand", "lead")):
    rows = []
    cap = len(d["dates"]) - 1
    for period, fs in formation_dates(d, holdout).items():
        for f in fs:
            pool = pool_of(d, f, without)
            sets = ([("lead", 0, lead_basket(d, f, pool))] if "lead" in which else []) + \
                   ([("rand", k, b) for k, b in enumerate(rand_baskets(d, f, pool))] if "rand" in which else [])
            for how, k, idx in sets:
                for kind, r in one_basket(d, f, idx, kinds, cap).items():
                    rows.append({"variant": f"B_{how}_{kind}", "period": period, "f": str(d["dates"][f])[:10], "pool": len(pool),
                                 "basket": k, "names": " ".join(d["syms"][j] for j in idx), **r})
    return pd.DataFrame(rows)


def tdate(x, f):
    v = pd.Series(x).groupby(np.asarray(f)).mean().values
    return float(v.mean() / (v.std(ddof=1) / np.sqrt(len(v)))) if len(v) > 1 and v.std(ddof=1) > 0 else float("nan")


def b_summary(g):
    """Spec 4.8 for one variant and period."""
    out = {"baskets": int(len(g)), "dates": int(g.f.nunique()), "from": g.f.min(), "to": g.f.max(),
           "pool_min": int(g.pool.min()), "pool_max": int(g.pool.max())}
    for key, ref in (("hold", g.hold), ("rebal", g.rebal)):
        x = (g.rot - ref).values
        out["vs_" + key] = {"mean": float(x.mean()), "med": float(np.median(x)), "ahead": float((x > 0).mean()), "t": tdate(x, g.f.values)}
    for k in ("rot", "hold", "rebal", "spy"):
        out[k] = {"mean": float(g[k].mean()), "med": float(g[k].median())}
    for k in ("dd_rot", "dd_hold", "dd_rebal"):
        out[k] = float(g[k].median())
    out["rot_per_year"] = float((g.nrot / g.years).mean())
    return out


def b_stage1(s, labels=("train", "valid"), with_t=True):
    out = {}
    for p in labels:
        h, r = s[p]["vs_hold"], s[p]["vs_rebal"]
        out[f"{p} mean above hold"] = h["mean"] > 0
        out[f"{p} median above hold"] = h["med"] > 0
        out[f"{p} more than 55 percent ahead of hold"] = h["ahead"] > 0.55
        out[f"{p} median above rebal"] = r["med"] > 0
    if with_t:
        out["train t of 2 against hold"] = s["train"]["vs_hold"]["t"] >= 2.0
    return {k: bool(v) for k, v in out.items()}


def b_line(label, s):
    h, r = s["vs_hold"], s["vs_rebal"]
    P = lambda x: f"{100 * x:+.2f}"
    return (f"  {label}: {s['baskets']:,} baskets, {s['dates']} formation dates {s['from']} to {s['to']}, pool {s['pool_min']} to {s['pool_max']} names\n"
            f"    rotation minus hold : mean {P(h['mean'])} med {P(h['med'])} ahead {100 * h['ahead']:.0f}% t {h['t']:+.1f}\n"
            f"    rotation minus rebal: mean {P(r['mean'])} med {P(r['med'])} ahead {100 * r['ahead']:.0f}% t {r['t']:+.1f}\n"
            f"    final return mean, median: rotation {P(s['rot']['mean'])}, {P(s['rot']['med'])} | hold {P(s['hold']['mean'])}, {P(s['hold']['med'])} | "
            f"rebal {P(s['rebal']['mean'])}, {P(s['rebal']['med'])} | SPY {P(s['spy']['mean'])}, {P(s['spy']['med'])}\n"
            f"    deepest drawdown (median basket): rotation {100 * s['dd_rot']:+.1f} hold {100 * s['dd_hold']:+.1f} rebal {100 * s['dd_rebal']:+.1f} | "
            f"rotations per basket per year {s['rot_per_year']:.1f}")


def b_report(df, labels, with_t=True):
    res, lines = {}, []
    for v in B_VARIANTS:
        g = df[df.variant == v]
        if not len(g):
            continue
        s = {p: b_summary(g[g.period == p]) for p in labels}
        s["stage1"] = b_stage1(s, labels, with_t)
        bad = [k for k, ok in s["stage1"].items() if not ok]
        only = bool(bad) and all("rebal" in k for k in bad)
        res[v] = s
        lines += ["", v] + [b_line(p, s[p]) for p in labels]
        lines.append(f"  {'stage 1' if with_t else 'stage 2'}: {'PASS' if not bad else 'FAIL'}"
                     + ("; REBALANCING ONLY" if only else "") + f"; not met: {', '.join(bad) or 'nothing'}")
    return res, lines


def run_b(daily_path, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    d = load_stocks(daily_path)
    df = run_baskets(d)
    df.to_pickle(os.path.join(out_dir, "b_baskets.pkl"))
    res, lines = b_report(df, ("train", "valid"))
    head = [f"Arm B, laggard rotation in baskets; bars {str(d['dates'][0])[:10]} to {str(d['dates'][-1])[:10]}; "
            f"nothing from 2025-01-01 on is loaded; random seed {SEED}"]
    res["seed"] = SEED
    json.dump(res, open(os.path.join(out_dir, "b.json"), "w"), indent=1)
    open(os.path.join(out_dir, "b.txt"), "w").write("\n".join(head + lines) + "\n")
    print("\n".join(head + lines))


def run_ref(daily_path, out_dir):
    """Spec 4.10. NOT TRADABLE: the hindsight line is fitted to the basket's own future."""
    d = load_stocks(daily_path)
    df = run_baskets(d, kinds=("proj", "hind"), which=("lead",))
    lines, res = ["HINDSIGHT REFERENCE (spec 4.10). NOT TRADABLE, selects nothing.", "",
                  "1. lead baskets: the honest proj line against a line fitted to the basket's own 504 session window"], {}
    for kind in ("proj", "hind"):
        for p in ("train", "valid"):
            s = b_summary(df[(df.variant == f"B_lead_{kind}") & (df.period == p)])
            res[f"lead {kind} {p}"] = s
            lines.append(f" {'honest proj' if kind == 'proj' else 'HINDSIGHT'}")
            lines.append(b_line(p, s))
    f = int(np.searchsorted(d["dates"], VENDOR_START)) - 1
    idx = [d["syms"].index(s) for s in VENDOR]
    r = one_basket(d, f, idx, ("proj", "hind"), len(d["dates"]) - 1)
    res["vendor"] = r
    lines += ["", f"2. vendor basket {', '.join(VENDOR)}, open of {str(d['dates'][f + 1])[:10]} to close of {str(d['dates'][-1])[:10]}"]
    for kind in ("proj", "hind"):
        x = r[kind]
        lines.append(f"  {'honest proj' if kind == 'proj' else 'HINDSIGHT  '}: rotation {100 * x['rot']:+.1f} | hold {100 * x['hold']:+.1f} | rebal "
                     f"{100 * x['rebal']:+.1f} | SPY {100 * x['spy']:+.1f} | rotations {x['nrot']} | drawdown rotation {100 * x['dd_rot']:+.1f} "
                     f"hold {100 * x['dd_hold']:+.1f}")
    json.dump(res, open(os.path.join(out_dir, "ref.json"), "w"), indent=1)
    open(os.path.join(out_dir, "ref.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


# ======================================================================
# Freeze, holdout, charts
# ======================================================================
def run_freeze(out_dir, passed_path):
    a, b = json.load(open(os.path.join(out_dir, "a.json"))), json.load(open(os.path.join(out_dir, "b.json")))
    passed = [k for k in A_LISTS if all(a[k]["stage1"].values())] + [k for k in B_VARIANTS if all(b[k]["stage1"].values())]
    json.dump({"study": "rotation", "passed": passed}, open(passed_path, "w"), indent=1)
    print("variants that passed stage 1:", passed or "none")


def frozen_commit(path):
    path = os.path.abspath(path)
    repo = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=os.path.dirname(path), capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--", path], cwd=repo, capture_output=True, text=True).stdout
    commit = subprocess.run(["git", "log", "-1", "--format=%H", "--", path], cwd=repo, capture_output=True, text=True).stdout.strip()
    if dirty.strip() or not commit:
        sys.exit("the list is not committed or has changed since the commit; freeze it first")
    return commit


def run_holdout(funds_path, daily_path, out_dir, passed_path):
    mark = os.path.join(out_dir, "holdout.json")
    if os.path.exists(mark):
        sys.exit("the holdout has already been run once: " + mark)
    commit = frozen_commit(passed_path)
    fin = json.load(open(passed_path))
    assert fin["study"] == "rotation"
    out, lines = {"commit": commit, "variants": {}}, [f"freeze commit {commit}"]
    if not fin["passed"]:
        lines.append("no variant passed stage 1: the holdout stays locked, nothing is computed")
    arm_a = [v for v in fin["passed"] if v in A_LISTS]
    arm_b = [v for v in fin["passed"] if v in B_VARIANTS]
    if arm_a:
        d = load_funds(funds_path, holdout=True)
        for name in arm_a:
            v = run_a_variant(d, name, holdout=True)
            v.pop("curves")
            st = a_stage1(v, ("holdout",))
            lines += a_lines(name, v) + [f"  stage 2: {'PASS' if all(st.values()) else 'FAIL'}"]
            out["variants"][name] = {"stats": v, "pass": all(st.values())}
    if arm_b:
        d = load_stocks(daily_path, holdout=True)
        for label, without in (("all names", ()), ("TSLA and NVDA removed from the pool", ("TSLA", "NVDA"))):
            df = run_baskets(d, holdout=True, without=without)
            df = df[df.variant.isin(arm_b)]
            res, ls = b_report(df, ("holdout",), with_t=False)
            lines += ["", label] + ls
            out["variants"][label] = res
    json.dump(out, open(mark + ".tmp", "w"), indent=1)
    os.replace(mark + ".tmp", mark)
    open(os.path.join(out_dir, "holdout.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SERIES = {"rotation": "#257de0", "SPY": "#f47230", "equal weight": "#00b894", "60/40": "#f2a600"}


def chart_svg(title, dates, curves, split):
    """A static line chart: growth of 1 dollar, one line per curve, log scale, the train and validation boundary marked."""
    w, h, ml, mr, mt, mb = 920, 470, 56, 150, 74, 40
    keys = [k for k in SERIES if k in curves]
    i0 = next(i for i, x in enumerate(curves["rotation"]) if x is not None)
    ys = {k: np.array(curves[k][i0:], float) for k in keys}
    ds = pd.DatetimeIndex(dates[i0:])
    n = len(ds)
    lo, hi = min(v.min() for v in ys.values()), max(v.max() for v in ys.values())
    lo, hi = np.log(min(lo, 1.0) * 0.97), np.log(hi * 1.03)
    X = lambda i: ml + (w - ml - mr) * i / (n - 1)
    Y = lambda v: mt + (h - mt - mb) * (1 - (np.log(v) - lo) / (hi - lo))
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" font-family="system-ui, -apple-system, Segoe UI, sans-serif">',
         f'<rect width="{w}" height="{h}" fill="#ffffff"/>',
         f'<text x="{ml}" y="26" font-size="16" font-weight="600" fill="{INK}">{title}</text>',
         f'<text x="{ml}" y="46" font-size="12" fill="{INK2}">Growth of 1 dollar after costs, dividends included, log scale. Train and validation only.</text>']
    for v in (0.75, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0):
        if lo <= np.log(v) <= hi:
            s.append(f'<line x1="{ml}" x2="{w - mr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{AXIS if v == 1.0 else GRID}" stroke-width="1"/>')
            s.append(f'<text x="{ml - 8}" y="{Y(v) + 4:.1f}" font-size="11" text-anchor="end" fill="{INK2}">{v:.2f}</text>')
    for yr in sorted(set(ds.year)):
        i = int(np.argmax(ds.year == yr))
        if i > 0 or ds[0].month == 1:
            s.append(f'<line x1="{X(i):.1f}" x2="{X(i):.1f}" y1="{h - mb}" y2="{h - mb + 5}" stroke="{AXIS}"/>')
            s.append(f'<text x="{X(i):.1f}" y="{h - mb + 18}" font-size="11" text-anchor="middle" fill="{INK2}">{yr}</text>')
    k = int(np.searchsorted(ds.values, np.datetime64(split)))
    s.append(f'<line x1="{X(k):.1f}" x2="{X(k):.1f}" y1="{mt - 6}" y2="{h - mb}" stroke="{INK2}" stroke-width="1" stroke-dasharray="4 4"/>')
    s.append(f'<text x="{X(k) - 6:.1f}" y="{h - mb - 8}" font-size="11" text-anchor="end" fill="{INK2}">train</text>')
    s.append(f'<text x="{X(k) + 6:.1f}" y="{h - mb - 8}" font-size="11" fill="{INK2}">validation</text>')
    ends = sorted(keys, key=lambda q: -ys[q][-1])
    ly, prev = {}, None
    for q in ends:                                   # direct labels, kept 15 px apart
        y = Y(ys[q][-1])
        y = y if prev is None else max(y, prev + 15)
        ly[q], prev = y, y
    for q in reversed(keys):
        pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(ys[q]))
        s.append(f'<polyline points="{pts}" fill="none" stroke="{SERIES[q]}" stroke-width="{2.5 if q == "rotation" else 2}" stroke-linejoin="round"/>')
    for q in keys:
        s.append(f'<circle cx="{X(n - 1):.1f}" cy="{Y(ys[q][-1]):.1f}" r="4" fill="{SERIES[q]}" stroke="#ffffff" stroke-width="2"/>')
        s.append(f'<text x="{X(n - 1) + 10:.1f}" y="{ly[q] + 4:.1f}" font-size="12" fill="{INK}">{q} {ys[q][-1]:.2f}</text>')
    x = ml
    for q in keys:                                   # legend
        s.append(f'<line x1="{x}" x2="{x + 18}" y1="60" y2="60" stroke="{SERIES[q]}" stroke-width="3"/>')
        s.append(f'<text x="{x + 24}" y="64" font-size="12" fill="{INK2}">{q}</text>')
        x += 40 + 7 * len(q) + 18
    return "\n".join(s + ["</svg>"]) + "\n"


def run_charts(out_dir, docs_dir, stamp):
    cv = json.load(open(os.path.join(out_dir, "a_curves.json")))
    titles = {"A1": "A1: top three of ten sector funds by trend, monthly", "A2": "A2: top three of eleven asset class funds by trend, monthly"}
    for name in A_LISTS:
        path = os.path.join(docs_dir, f"claude_rotation-test-{name}-{stamp}.svg")
        open(path, "w").write(chart_svg(titles[name], cv["dates"], cv[name], "2022-01-01"))
        print(path)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "check":
        run_check(sys.argv[2], sys.argv[3])
    elif mode == "a":
        run_a(sys.argv[2], sys.argv[3])
    elif mode == "b":
        run_b(sys.argv[2], sys.argv[3])
    elif mode == "ref":
        run_ref(sys.argv[2], sys.argv[3])
    elif mode == "freeze":
        run_freeze(sys.argv[2], sys.argv[3])
    elif mode == "charts":
        run_charts(sys.argv[2], sys.argv[3], sys.argv[4])
    elif mode == "holdout":
        run_holdout(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
    else:
        sys.exit(__doc__)
