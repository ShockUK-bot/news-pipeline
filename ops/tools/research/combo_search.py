"""Signal combination search. READ ONLY research: reads a pickle of daily
bars, writes result files. No network, no database, no orders.

Spec: docs/design_signal-combination-search-spec-2026-12-04.md sections 6 to 9.

Usage:
    combo_search.py count
        the exact number of rules in the grid (spec 6.4).
    combo_search.py events DAILY.pkl ASSETS.json STORE.pkl
        every block, event and eligibility flag once per name (spec 10).
    combo_search.py events4h DAILY.pkl ASSETS.json M30_DIR STORE.pkl
        the same store on 4 HOUR bars (follow on task of 2026-12-07): regular
        session bars anchored at 09:30 ET built from the 30 minute files of
        atr_trend_fetch.py m30all. Also writes STORE.pkl.meta.json with the
        windows (6, 10, 20, 40 bars), the shuffle offsets (120 to 500 bars,
        the same 60 to 250 sessions) and the train and validation dates
        (first two thirds and last third of the sessions before 2025-01-01).
        Every other mode reads that file when it is beside the store, so the
        commands below are the same for daily and 4 hour stores.
    combo_search.py deep4h STORE.pkl STORE_B.pkl
        ANALYSIS B of the 4 hour search (deep pullback), from a 4 hour store:
        the Stretch group holds ONE event, mr_dot_deep, a neutral dot
        (suppression 30) whose line value on the dot bar is at or below
        minus 1.5 (short side: a sell dot at or above plus 1.5). Entry sets
        are mr_dot_deep with one to three Turn events: 896 rules. Minimum
        counts 150 train and 50 validation trades. The threshold is fixed.
        Everything else is unchanged; the meta file beside STORE_B.pkl
        carries the analysis, so the commands below are the same.
    combo_search.py atrdot STORE.pkl [SYMBOL]
        reference only, selects nothing: the ATR model's displayed Buy
        signal (wait 20 bars) with a neutral buy dot in the prior 20 bars,
        exit at the next displayed Sell signal, with the standard dot (A)
        and the deep dot (B), entries before 2025-01-01.
    combo_search.py search STORE.pkl OUT_DIR long|short [SHUFFLES] [JOBS]
        the real search on train and validation, then SHUFFLES (default 200)
        searches on shuffled events (spec 9.5). Appends one line per finished
        run to OUT_DIR/progress.log. NEVER reads an entry on or after
        2025-01-01. RESUMABLE: every finished run is saved at once as
        OUT_DIR/runs/run_NNN.json (the real run also as trades.npz and
        stats.npz); a restart with the same arguments skips the runs already
        saved. Only one search per OUT_DIR can run at a time (lock file).
    combo_search.py select STORE.pkl OUT_DIR long|short FINALISTS.json
        spec 9.3 and 9.4: top 20 on train, confirmation on validation,
        at most 3 finalists written to FINALISTS.json (to be committed).
    combo_search.py near STORE.pkl OUT_DIR long|short
        context for the review when few or no rules pass 9.3 (added after the
        long search found none; reporting only, selects nothing): how far the
        grid is from the train filter, and the 20 rules with the best train
        median among those with 300 train trades and a positive train mean
        (9.3 without the t condition), with validation and random reference.
    combo_search.py holdout STORE.pkl OUT_DIR long|short FINALISTS.json
        spec 9.6. Refuses to run unless FINALISTS.json is committed and
        unchanged, and refuses to run twice.

How the spec is read (fixed before any result was seen):
  * Signal bar: the FIRST bar of a run of armed bars. A trade is opened at the
    next open if the name is eligible on the signal bar and no trade of the
    same rule is open in the name. A new entry may fill at the same open as
    the previous exit.
  * Eligibility on the signal bar uses data up to the previous close: previous
    close >= 5, ADV20 >= 25 million dollars, and the 60 session standard
    deviation of daily returns at or above the two thirds point of all names
    passing the first two tests that day. 600 bars of warm up per name.
  * Exit: open of the bar after the exit indicator flips against the trade.
    Hard stop (on or off): first close from the entry bar on beyond
    entry price -/+ 2 * W (band half width on the signal bar); exit next open.
    A trade still open on the last bar is marked at the last close.
  * Random reference (9.2): for every trade of the rule, REF_PER random names
    that were eligible on the same signal date, held for the same number of
    bars. Same dates, same holding lengths, names at random.
  * Shuffle (9.5): per name, all seven entry events are moved later by one
    offset drawn from 60..250 bars. Prices, exit indicators and eligibility
    are untouched.
  * Short search: selection uses easy to borrow names only; the others are
    reported beside them.

4 hour bars, fixed before any result was seen:
  * Two bars a session (09:30 to 13:30 and 13:30 to 16:00 ET; one bar on an
    early close). A signal on the last bar of a day fills at the next day's
    open, a signal on the first bar fills at 13:30 ET.
  * Eligibility is the daily test, unchanged, from data up to the previous
    day's close; both bars of a day share it. Warm up 600 four hour bars; the
    volatility pool needs 300 daily bars (the same 300 sessions).
  * SPY excess on SPY's own 4 hour bars, same entry open to same exit open.
  * Random reference: names eligible on the same signal BAR.
  * Blocks: signal_blocks.blocks(four_hour=True); see that file for the
    adaptive trend reading.
"""
import fcntl
import importlib.util
import itertools
import json
import os
import pickle
import subprocess
import sys
import time
import warnings
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location("signal_blocks", Path(__file__).with_name("signal_blocks.py"))
sb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sb)

COST = 0.001
WARMUP = 600
WINDOWS = (3, 5, 10, 20)
NE = len(sb.EXITS)
NW = len(WINDOWS)
TRAIN = ("2018-07-01", "2023-01-01")
VALID = ("2023-01-01", "2025-01-01")
HOLD_START = "2025-01-01"
MIN_PC, MIN_ADV, VOL_LEN, VOL_Q = 5.0, 25e6, 60, 2.0 / 3.0
STOP_MULT = 2.0
TOP_N, MIN_TRAIN, MIN_VALID, MIN_T = 20, 300, 100, 2.0
MAX_FINALISTS = 3
REF_PER = 10
SHUFFLE_LO, SHUFFLE_HI = 60, 250
AGAINST = -0.15

# --------------------------------------------------------------------------
# The grid (spec 6.2 to 6.4)
# --------------------------------------------------------------------------


def entry_sets():
    """Every (event set S, count K): 2 to 4 events, at least one Stretch and
    one Turn, K from 2 to the size of S."""
    out = []
    for size in (2, 3, 4):
        for s in itertools.combinations(range(len(sb.EVENTS)), size):
            if not (set(s) & set(sb.STRETCH) and set(s) & set(sb.TURN)):
                continue
            for k in range(2, size + 1):
                out.append((s, k))
    return out


SK = entry_sets()
NSK = len(SK)
N_RULES = NSK * NW * NE * 2
POP = np.array([bin(m).count("1") for m in range(128)], np.int8)
# TABLE[m, r]: with the events in bit mask m seen inside the window, is entry set r satisfied
TABLE = np.array([[bin(m & sum(1 << e for e in s)).count("1") >= k for (s, k) in SK] for m in range(128)], bool)


def rule_id(sk, wi, e, stop):
    return ((sk * NW + wi) * NE + e) * 2 + stop


def rule_parts(rid):
    stop = rid % 2; rid //= 2
    e = rid % NE; rid //= NE
    wi = rid % NW; sk = rid // NW
    return sk, wi, e, stop


EVENT_NAMES = list(sb.EVENTS)
COLS = None                        # Analysis B: the entry sets searched (None: all of them)
DEEP_LEVEL = 1.5


def deep_cols():
    """Analysis B: entry sets with event 0 (there mr_dot_deep) and no other Stretch event."""
    return [k for k, (s, _) in enumerate(SK) if 0 in s and 1 not in s and 2 not in s]


def n_rules():
    return N_RULES if COLS is None else len(COLS) * NW * NE * 2


def rule_name(rid):
    sk, wi, e, stop = rule_parts(int(rid))
    s, k = SK[sk]
    return f"{'+'.join(EVENT_NAMES[i] for i in s)} | {k} of {len(s)} in {WINDOWS[wi]} | exit {sb.EXITS[e]} | stop {'on' if stop else 'off'}"


def short_name(text):
    """The mirror image names for the short report."""
    return text.replace("_up", "_down").replace("env_breach", "env_breach_up")


# --------------------------------------------------------------------------
# Events store
# --------------------------------------------------------------------------


def first_beyond(c, rows, level, side):
    """For each signal bar in rows: first bar j >= row + 1 whose close is
    beyond level (below for longs, above for shorts). len(c) when none."""
    n = len(c)
    out = np.full(len(rows), n, np.int32)
    col = np.arange(n)
    for a in range(0, len(rows), 512):
        r = rows[a:a + 512]
        hit = (c[None, :] < level[a:a + 512, None]) if side == 1 else (c[None, :] > level[a:a + 512, None])
        hit &= col[None, :] > r[:, None]
        j = hit.argmax(axis=1)
        out[a:a + 512] = np.where(hit[np.arange(len(r)), j], j, n)
    return out


def next_flip(flip_col, side):
    """For each bar i: first bar j > i where the indicator flips against the
    trade. n when none."""
    n = len(flip_col)
    idx = np.flatnonzero(flip_col == -side)
    k = np.searchsorted(idx, np.arange(n), side="right")
    return np.where(k < len(idx), idx[np.minimum(k, len(idx) - 1)] if len(idx) else n, n).astype(np.int32)


def make_name(sym, t, o, h, l, c, liq, vol, st, so, sc, etb=False, ts=None):
    """One name's stored record: bars, events, exit bars and eligibility.
    st, so, sc: SPY dates, opens and closes. 4 hour bars: ts is the start
    time of every bar (t its session date) and st the SPY bar start times."""
    t = np.asarray(t).astype("datetime64[D]")
    n = len(c)
    b = sb.blocks(h, l, c, four_hour=ts is not None)
    rows = np.flatnonzero(liq[:n - 1])
    w = b["w"]
    j, run = {}, {}
    for side in (1, -1):
        sbar = np.full(n, n, np.int32)
        if len(rows):
            sbar[rows] = first_beyond(c, rows, o[rows + 1] - side * STOP_MULT * w[rows], side)
        j0 = np.stack([next_flip(b["flip"][:, e], side) for e in range(NE)])
        j[side] = np.stack([j0, np.minimum(j0, sbar[None, :])])       # [stop, exit, bar]
        run[side] = np.cumsum(b["flip"] == -side, axis=0).T.astype(np.int32)
    key = t if ts is None else np.asarray(ts).astype("datetime64[m]")
    si = np.minimum(np.searchsorted(st, key), len(st) - 1)
    sj = np.maximum(np.searchsorted(st, key, side="right") - 1, 0)
    rec = {} if ts is None else {"ts": key}
    return {**rec, "sym": sym, "etb": etb, "n": n, "t": t, "o": o, "h": h, "l": l, "c": c, "spo": so[si], "spc": sc[sj],
            "liq": np.asarray(liq, bool), "vol": np.asarray(vol, bool), "ev": {1: b["long"], -1: b["short"]},
            "state": b["state"], "j": j, "run": run, "w": w}


def daily_flags(daily_path, warm_days):
    """The universe tests of spec 7 per name and day, from daily bars."""
    df = pd.read_pickle(daily_path).sort_values(["sym", "d"]).reset_index(drop=True)
    g = df.groupby("sym", sort=False)
    df["pc"] = g["c"].shift(1)
    df["dv"] = df["c"] * df["v"]
    df["adv20"] = g["dv"].transform(lambda s: s.shift(1).rolling(20).mean())
    df["r1"] = df["c"] / df["pc"] - 1.0
    df["vol60"] = g["r1"].transform(lambda s: s.shift(1).rolling(VOL_LEN).std())
    df["k"] = g.cumcount()
    df["liq"] = (df.pc >= MIN_PC) & (df.adv20 >= MIN_ADV) & df.vol60.notna() & (df.k >= warm_days) & (df.sym != "SPY")
    thr = df[df.liq].groupby("d")["vol60"].quantile(VOL_Q)
    df["vol"] = df.liq & (df.vol60 >= df.d.map(thr))
    return df


def build_store(daily_path, assets_path, out_path):
    df = daily_flags(daily_path, WARMUP)
    etb = {s: bool(v.get("easy_to_borrow")) for s, v in json.load(open(assets_path)).items()}
    spy = df[df.sym == "SPY"]
    st, so, sc = spy.d.values.astype("datetime64[D]"), spy.o.values, spy.c.values
    print(f"daily bars: {len(df):,} rows, {df.sym.nunique()} names, {df.d.min().date()} to {df.d.max().date()}", flush=True)
    names = []
    t0 = time.time()
    for sym, x in df.groupby("sym", sort=False):
        if sym == "SPY" or not x.liq.values.any():
            continue
        names.append(make_name(sym, x.d.values, *(x[k].values.astype(float) for k in "ohlc"), x.liq.values,
                               x.vol.values, st, so, sc, etb.get(sym, False)))
        if len(names) % 250 == 0:
            print(len(names), f"{time.time() - t0:.0f}s", flush=True)
    pickle.dump(names, open(out_path, "wb"), protocol=4)
    days = df[df.liq].groupby("d").size()
    print(f"store: {len(names)} names with at least one liquid day; liquid names per day median {days.median():.0f}, "
          f"volatile third {df[df.vol].groupby('d').size().median():.0f}", flush=True)


FOUR_HOUR = {"tf": "4h", "windows": [6, 10, 20, 40], "shuffle": [120, 500]}


def early_close(day):
    """NYSE 13:00 ET closes: 3 July (Monday to Thursday), the Friday after
    Thanksgiving, 24 December (Monday to Thursday; on a Friday the market is shut)."""
    d = pd.DatetimeIndex(day)
    return np.asarray(((d.month == 7) & (d.day == 3) & (d.dayofweek <= 3))
                      | ((d.month == 12) & (d.day == 24) & (d.dayofweek <= 3))
                      | ((d.month == 11) & (d.dayofweek == 4) & (d.day >= 23) & (d.day <= 29)))


def four_hour_bars(g):
    """30 minute bars (UTC) to 4 hour session bars. On an early close day the
    prints after 13:00 ET are after hours and are dropped, so that day has one
    bar, as on the vendor's chart."""
    et = pd.DatetimeIndex(g.t.values, tz="UTC").tz_convert("America/New_York").tz_localize(None)
    keep = ~(early_close(et.normalize()) & (et.hour >= 13))
    g = g[keep]
    return sb.at.session_bars(g.t.values, g.o.values, g.h.values, g.l.values, g.c.values, 240)


def build_store_4h(daily_path, assets_path, m30_dir, out_path):
    df = daily_flags(daily_path, WARMUP // 2)
    etb = {s: bool(v.get("easy_to_borrow")) for s, v in json.load(open(assets_path)).items()}
    m30 = lambda sym: os.path.join(m30_dir, f"m30_{sym}.pkl")
    bars4 = four_hour_bars
    st, _, so, _, _, sc = bars4(pd.read_pickle(m30("SPY")))
    st = st.astype("datetime64[m]")
    print(f"SPY 4 hour bars: {len(st):,}, {st[0]} to {st[-1]} (ET)", flush=True)
    names, missing, short, mismatch, nbars = [], [], 0, [], 0
    t0 = time.time()
    for sym, x in df.groupby("sym", sort=False):
        if sym == "SPY" or not x.liq.values.any():
            continue
        if not os.path.exists(m30(sym)):
            missing.append(sym); continue
        start, day, o, h, l, c = bars4(pd.read_pickle(m30(sym)))
        f = x.set_index("d")[["liq", "vol", "c"]].reindex(pd.DatetimeIndex(day))
        warm = np.arange(len(c)) >= WARMUP
        liq = f.liq.values.astype(float) == 1.0
        vol = (f.vol.values.astype(float) == 1.0) & warm
        liq &= warm
        if not liq.any():
            short += 1; continue
        last = np.r_[day[1:] != day[:-1], True]
        ratio = c[last] / f.c.values[last]
        if np.nanmean(np.abs(ratio - 1.0) > 0.2) > 0.02:       # a split between the two fetches would show here
            mismatch.append(sym)
        names.append(make_name(sym, day, o, h, l, c, liq, vol, st, so, sc, etb.get(sym, False), ts=start))
        nbars += len(c)
        if len(names) % 250 == 0:
            print(len(names), f"{time.time() - t0:.0f}s", flush=True)
    pickle.dump(names, open(out_path + ".tmp", "wb"), protocol=4)
    os.replace(out_path + ".tmp", out_path)
    # the periods: sessions from the first eligible bar to the end of 2024, two thirds and one third
    first = min(nm["t"][nm["vol"]][0] for nm in names if nm["vol"].any())
    sess = np.unique(st.astype("datetime64[D]"))
    sess = sess[(sess >= first) & (sess < np.datetime64(HOLD_START))]
    split = sess[-(-2 * len(sess) // 3)]
    meta = dict(FOUR_HOUR, train=[str(first), str(split)], valid=[str(split), HOLD_START],
                sessions_before_holdout=int(len(sess)))
    json.dump(meta, open(out_path + ".meta.json", "w"), indent=1)
    perbar = np.concatenate([nm["ts"][nm["liq"]] for nm in names])
    volbar = np.concatenate([nm["ts"][nm["vol"]] for nm in names])
    print(f"store: {len(names)} names with at least one liquid 4 hour bar, {nbars:,} bars; "
          f"liquid names per bar median {np.median(np.unique(perbar, return_counts=True)[1]):.0f}, "
          f"volatile third {np.median(np.unique(volbar, return_counts=True)[1]):.0f}")
    print(f"no 30 minute file: {len(missing)} {missing[:40]}; liquid on daily bars but never after the 4 hour warm up: {short}")
    print(f"daily close and last 4 hour close disagree by more than 20 percent on more than 2 percent of days: "
          f"{len(mismatch)} {mismatch[:40]}")
    print(f"periods: {json.dumps(meta)}", flush=True)


def build_store_deep(src_path, out_path):
    names = pickle.load(open(src_path, "rb"))
    meta = json.load(open(src_path + ".meta.json"))
    assert meta["tf"] == "4h" and "analysis" not in meta
    count = {1: [0, 0], -1: [0, 0]}
    for nm in names:
        line = sb.mr_line(nm["c"], norm=sb.MR_NORM_4H)
        for side in (1, -1):
            ev = nm["ev"][side].copy()
            deep = sb.deep_dots(line, -side, DEEP_LEVEL)
            assert not (deep & ~ev[:, 0]).any()             # a deep dot is one of the stored neutral dots
            count[side][0] += int(ev[:, 0].sum()); count[side][1] += int(deep.sum())
            ev[:, 0] = deep
            ev[:, 1:3] = False
            nm["ev"][side] = ev
    pickle.dump(names, open(out_path + ".tmp", "wb"), protocol=4)
    os.replace(out_path + ".tmp", out_path)
    meta.update(analysis="B", deep=DEEP_LEVEL, min_train=150, min_valid=50)
    json.dump(meta, open(out_path + ".meta.json", "w"), indent=1)
    print(f"analysis B store: {len(names)} names; neutral buy dots {count[1][0]:,}, of them deep {count[1][1]:,}; "
          f"neutral sell dots {count[-1][0]:,}, of them deep {count[-1][1]:,}; rules {len(deep_cols()) * NW * NE * 2}")


def use_store(store_path):
    """A 4 hour store has STORE.pkl.meta.json beside it: windows, shuffle
    offsets and periods come from there. A daily store has none."""
    global WINDOWS, TRAIN, VALID, SHUFFLE_LO, SHUFFLE_HI, COLS, MIN_TRAIN, MIN_VALID
    p = store_path + ".meta.json"
    if os.path.exists(p):
        m = json.load(open(p))
        WINDOWS, TRAIN, VALID = tuple(m["windows"]), tuple(m["train"]), tuple(m["valid"])
        SHUFFLE_LO, SHUFFLE_HI = m["shuffle"]
        assert VALID[1] == HOLD_START and len(WINDOWS) == NW
        if m.get("analysis") == "B":
            COLS, MIN_TRAIN, MIN_VALID = deep_cols(), m["min_train"], m["min_valid"]
            EVENT_NAMES[0] = "mr_dot_deep"


def bar_key(nm):
    """What identifies a signal bar across names: the date, or the bar start on 4 hour bars."""
    return nm["ts"] if "ts" in nm else nm["t"]


# --------------------------------------------------------------------------
# Engine: every trade of the given rules in one name
# --------------------------------------------------------------------------
BITS = (1 << np.arange(len(sb.EVENTS))).astype(np.int64)


def name_trades(nm, side, elig, before=None, after=None, offset=0, cols=None):
    """Trades of every rule in one name. Returns arrays (rid, i, x, ret, ex)
    where i is the signal bar, x the exit bar (entry is the open of i + 1).

    before: only signals whose ENTRY date is before this date are seen at
    all (the search passes HOLD_START, so the holdout is never computed).
    offset: shuffle test, move every entry event this many bars later.
    cols: restrict to these entry set indices (the holdout run).
    """
    n = nm["n"]
    ev = nm["ev"][side]
    if offset:
        sh = np.zeros_like(ev)
        if offset < n:
            sh[offset:] = ev[:n - offset]
        ev = sh
    ok = elig.copy()
    ok[n - 1] = False
    if before is not None:
        ok[:n - 1] &= nm["t"][1:] < np.datetime64(before)
    rows = np.flatnonzero(ok)
    empty = (np.zeros(0, np.int64),) * 3 + (np.zeros(0), np.zeros(0))
    if not len(rows):
        return empty
    table = TABLE if cols is None else TABLE[:, cols]
    colid = np.arange(NSK) if cols is None else np.asarray(cols)
    cs = np.zeros((n + 1, ev.shape[1]), np.int32)
    np.cumsum(ev, axis=0, out=cs[1:])
    state = nm["state"]
    ar = np.arange(n)
    I, B, E = [], [], []
    for wi, W in enumerate(WINDOWS):
        m = ((cs[1:] - cs[np.maximum(ar + 1 - W, 0)]) > 0) @ BITS
        rr = rows[POP[m[rows]] >= 2]
        if not len(rr):
            continue
        now_all, prev_all = table[m[rr]], table[m[rr - 1]]
        for e in range(NE):
            up = state[:, e] == side
            sel = up[rr]
            if not sel.any():
                continue
            r2 = rr[sel]
            first = now_all[sel] & ~(prev_all[sel] & up[r2 - 1][:, None])
            ii, kk = np.nonzero(first)
            if len(ii):
                I.append(r2[ii]); B.append((colid[kk] * NW + wi) * NE + e); E.append(np.full(len(ii), e))
    if not I:
        return empty
    i = np.concatenate(I); base = np.concatenate(B); e = np.concatenate(E)
    run = nm["run"][side][e, i]
    order = np.argsort((base.astype(np.int64) * (int(run.max()) + 1) + run) * n + i, kind="stable")
    i, base, e, run = i[order], base[order], e[order], run[order]
    grp = base.astype(np.int64) * (int(run.max()) + 1) + run
    R, Iout, J = [], [], []
    for stop in (0, 1):
        j = nm["j"][side][stop][e, i]
        alive = np.arange(len(i))
        while len(alive):
            ga = grp[alive]
            head = np.r_[True, ga[1:] != ga[:-1]]
            kept = alive[head]
            R.append(base[kept] * 2 + stop); Iout.append(i[kept]); J.append(j[kept])
            if stop == 0:
                break                       # without the stop a trade lasts to the end of its run
            block = j[kept][np.cumsum(head) - 1]
            alive = alive[(~head) & (i[alive] >= block)]
    rid = np.concatenate(R); i = np.concatenate(Iout); j = np.concatenate(J)
    o, c = nm["o"], nm["c"]
    done = j + 1 < n
    x = np.where(done, j + 1, n - 1)
    px_out = np.where(done, o[x], c[n - 1])
    spy_out = np.where(done, nm["spo"][x], nm["spc"][n - 1])
    raw = px_out / o[i + 1] - 1.0
    sret = spy_out / nm["spo"][i + 1] - 1.0
    ret, ex = side * raw - COST, side * (raw - sret) - COST
    if after is not None:
        keep = nm["t"][i + 1] >= np.datetime64(after)
        rid, i, x, ret, ex = rid[keep], i[keep], x[keep], ret[keep], ex[keep]
    return rid, i, x, ret, ex


# --------------------------------------------------------------------------
# Statistics
# --------------------------------------------------------------------------


def group_stats(rid, val, month, nrules=N_RULES):
    """Per rule: n, mean, median, t with one vote per entry month."""
    n = np.bincount(rid, minlength=nrules)
    with np.errstate(invalid="ignore", divide="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        mean = np.bincount(rid, val, minlength=nrules) / n
        order = np.lexsort((val, rid))
        sv = val[order]
        start = np.cumsum(n) - n
        has = n > 0
        med = np.full(nrules, np.nan)
        med[has] = 0.5 * (sv[(start + (n - 1) // 2)[has]] + sv[(start + n // 2)[has]])
        nm = int(month.max()) + 1 if len(month) else 1
        key = rid.astype(np.int64) * nm + month
        cnt = np.bincount(key, minlength=nrules * nm).reshape(nrules, nm)
        mm = np.bincount(key, val, minlength=nrules * nm).reshape(nrules, nm) / cnt
        k = (cnt > 0).sum(axis=1)
        mu = np.nanmean(np.where(cnt > 0, mm, np.nan), axis=1)
        sd = np.nanstd(np.where(cnt > 0, mm, np.nan), axis=1, ddof=1)
        t = np.where((k >= 12) & (sd > 0), mu / (sd / np.sqrt(k)), np.nan)
    return n, mean, med, t


def month_of(d):
    d = d.astype("datetime64[M]").astype(int)
    return d - (np.datetime64(TRAIN[0], "M").astype(int) - 12)


def train_pick(tr_n, tr_mean, tr_med, tr_t):
    """Spec 9.3: the top 20 rule ids on train, best median first."""
    ok = (tr_n >= MIN_TRAIN) & (tr_mean > 0) & (tr_t >= MIN_T)
    ids = np.flatnonzero(ok)
    return ids[np.argsort(-tr_med[ids], kind="stable")][:TOP_N], int(ok.sum())


# --------------------------------------------------------------------------
# Search (train and validation only)
# --------------------------------------------------------------------------
STORE = None


def use(nm, side):
    return side == 1 or nm["etb"]


def one_run(args):
    side, k, out_dir = args
    rng = np.random.default_rng(1000 + k)
    R, X, M, P, extra = [], [], [], [], []
    t_tr, t_va = np.datetime64(TRAIN[0]), np.datetime64(VALID[0])
    for ni, nm in enumerate(STORE):
        off = int(rng.integers(SHUFFLE_LO, SHUFFLE_HI + 1)) if k else 0
        if not (k == 0 or use(nm, side)):
            continue
        rid, i, x, ret, ex = name_trades(nm, side, nm["vol"], before=HOLD_START, offset=off, cols=COLS)
        if not len(rid):
            continue
        d = nm["t"][i + 1]
        keep = d >= t_tr
        if not keep.any():
            continue
        rid, i, x, ret, ex, d = rid[keep], i[keep], x[keep], ret[keep], ex[keep], d[keep]
        if k == 0:
            extra.append((np.full(len(rid), ni, np.int16), i.astype(np.int16), x.astype(np.int16),
                          ret.astype(np.float32), ex.astype(np.float32), rid.astype(np.uint16)))
            if not use(nm, side):
                continue
        R.append(rid); X.append(ex); M.append(month_of(d)); P.append(d >= t_va)
    rid = np.concatenate(R); ex = np.concatenate(X); mon = np.concatenate(M); val = np.concatenate(P)
    tr = group_stats(rid[~val], ex[~val], mon[~val])
    va = group_stats(rid[val], ex[val], mon[val])
    top, n_pass = train_pick(*tr)
    vmed = np.where(va[0] >= MIN_VALID, va[2], np.nan)
    best_top = float(np.nanmax(vmed[top])) if len(top) and np.isfinite(vmed[top]).any() else float("nan")
    best_all = float(np.nanmax(vmed)) if np.isfinite(vmed).any() else float("nan")
    res = {"k": k, "trades": int(len(rid)), "train_pass": n_pass, "best_valid_median_top20": best_top,
           "best_valid_median_any_rule": best_all}
    if k == 0:
        cols = [np.concatenate(z) for z in zip(*extra)]
        save_npz(os.path.join(out_dir, "trades.npz"), name=cols[0], i=cols[1], x=cols[2], ret=cols[3], ex=cols[4],
                 rid=cols[5])
        save_npz(os.path.join(out_dir, "stats.npz"), tr_n=tr[0], tr_mean=tr[1], tr_med=tr[2], tr_t=tr[3],
                 va_n=va[0], va_mean=va[1], va_med=va[2], va_t=va[3])
    path = run_file(out_dir, k)                 # written last: its presence means the run is complete
    json.dump(res, open(path + ".tmp", "w"))
    os.replace(path + ".tmp", path)
    log(out_dir, f"run {k:3d} done ({'real data' if k == 0 else 'shuffled'}), {len(rid):,} trades")
    return res


def save_npz(path, **arrays):
    tmp = path[:-4] + ".tmp.npz"
    np.savez(tmp, **arrays)
    os.replace(tmp, path)


def run_file(out_dir, k):
    return os.path.join(out_dir, "runs", f"run_{k:03d}.json")


def log(out_dir, text):
    with open(os.path.join(out_dir, "progress.log"), "a") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")


def saved_runs(out_dir, shuffles):
    return [json.load(open(run_file(out_dir, k))) for k in range(shuffles + 1) if os.path.exists(run_file(out_dir, k))]


def run_search(store_path, out_dir, side, shuffles=200, jobs=8):
    global STORE
    os.makedirs(os.path.join(out_dir, "runs"), exist_ok=True)
    lock = open(os.path.join(out_dir, "search.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit("another search is already running in " + out_dir)
    meta_path = os.path.join(out_dir, "search_meta.json")
    meta = {"side": side, "store": os.path.abspath(store_path), "store_size": os.path.getsize(store_path),
            "store_mtime": int(os.path.getmtime(store_path)), "rules": N_RULES}
    if WINDOWS != (3, 5, 10, 20):
        meta.update(windows=list(WINDOWS), train=list(TRAIN), valid=list(VALID), shuffle=[SHUFFLE_LO, SHUFFLE_HI])
    if COLS is not None:
        meta.update(analysis="B", rules=n_rules(), min_train=MIN_TRAIN, min_valid=MIN_VALID)
    if os.path.exists(meta_path):
        if json.load(open(meta_path)) != meta:
            sys.exit(f"{out_dir} holds runs from a different side, store or grid; use a new folder")
    else:
        json.dump(meta, open(meta_path, "w"))
    todo = [k for k in range(shuffles + 1) if not os.path.exists(run_file(out_dir, k))]
    if not todo:
        log(out_dir, "nothing to do, every run is already saved")
    else:
        os.nice(19)
        STORE = pickle.load(open(store_path, "rb"))
        log(out_dir, f"start: {n_rules()} rules, {len(STORE)} names, 1 real run + {shuffles} shuffled runs, "
                     f"{len(todo)} still to do, {jobs} at a time")
        with Pool(jobs) as pool:
            for _ in pool.imap_unordered(one_run, [(side, k, out_dir) for k in todo]):
                pass
    done = saved_runs(out_dir, shuffles)
    json.dump(done, open(os.path.join(out_dir, "runs.json.tmp"), "w"))
    os.replace(os.path.join(out_dir, "runs.json.tmp"), os.path.join(out_dir, "runs.json"))
    log(out_dir, f"ALL DONE ({len(done)} of {shuffles + 1} runs saved)")


# --------------------------------------------------------------------------
# Reporting on chosen rules
# --------------------------------------------------------------------------


def date_index(store, key):
    """date -> (name index, bar index) of every name eligible that day."""
    ni = np.concatenate([np.full(int(nm[key][:nm["n"] - 1].sum()), k, np.int32) for k, nm in enumerate(store)])
    bi = np.concatenate([np.flatnonzero(nm[key][:nm["n"] - 1]).astype(np.int32) for nm in store])
    d = np.concatenate([bar_key(nm)[:nm["n"] - 1][nm[key][:nm["n"] - 1]] for nm in store])
    order = np.argsort(d, kind="stable")
    d, ni, bi = d[order], ni[order], bi[order]
    days, start = np.unique(d, return_index=True)
    return days, np.r_[start, len(d)], ni, bi


def reference(store, index, side, sig_dates, holds, seed, etb_only=False):
    """Spec 9.2: random eligible names on the same signal dates, held the same
    number of bars. Returns (ret, ex) arrays."""
    days, start, ni, bi = index
    rng = np.random.default_rng(seed)
    ret, ex = [], []
    pos = np.searchsorted(days, sig_dates)
    for p, hold in zip(pos, holds):
        a, b = start[p], start[p + 1]
        for q in rng.integers(a, b, REF_PER):
            nm = store[ni[q]]
            if etb_only and not nm["etb"]:
                continue
            i, n = int(bi[q]), nm["n"]
            x = i + 1 + int(hold)
            if x < n:
                px, sp = nm["o"][x], nm["spo"][x]
            else:
                px, sp = nm["c"][n - 1], nm["spc"][n - 1]
            raw = px / nm["o"][i + 1] - 1.0
            sret = sp / nm["spo"][i + 1] - 1.0
            ret.append(side * raw - COST); ex.append(side * (raw - sret) - COST)
    return np.array(ret), np.array(ex)


def tstat(x, key):
    dm = pd.Series(x).groupby(np.asarray(key)).mean()
    if len(dm) < 12:
        return float("nan")
    sd = dm.std(ddof=1)
    return float(dm.mean() / (sd / np.sqrt(len(dm)))) if sd > 0 else float("nan")


def describe(store, side, tr):
    """Spec 9.1 for one rule in one period. tr: DataFrame name, i, x, ret, ex."""
    if not len(tr):
        return {"n": 0}
    worst = np.empty(len(tr))
    for k, (ni, i, x) in enumerate(zip(tr.name.values, tr.i.values, tr.x.values)):
        nm = store[ni]
        seg = np.r_[nm["l"][i + 1:x] if side == 1 else nm["h"][i + 1:x], nm["o"][x]]
        worst[k] = side * ((seg.min() if side == 1 else seg.max()) / nm["o"][i + 1] - 1.0)
    d = np.array([store[ni]["t"][i + 1] for ni, i in zip(tr.name.values, tr.i.values)])
    return {"n": int(len(tr)), "ret_mean": float(tr.ret.mean()), "ret_med": float(tr.ret.median()),
            "ex_mean": float(tr.ex.mean()), "ex_med": float(tr.ex.median()), "win": float((tr.ret > 0).mean()),
            "t_month": tstat(tr.ex.values, d.astype("datetime64[M]")), "hold": float((tr.x - tr.i - 1).mean()),
            "worst": float(tr.ret.min()), "against15": float((worst <= AGAINST).mean())}


def with_reference(store, index, side, tr, seed, etb_only=False):
    d = describe(store, side, tr)
    if d["n"]:
        sig = np.array([bar_key(store[ni])[i] for ni, i in zip(tr.name.values, tr.i.values)])
        r, e = reference(store, index, side, sig, (tr.x - tr.i - 1).values, seed, etb_only)
        d.update(ref_n=int(len(e)), ref_ret_mean=float(r.mean()), ref_ret_med=float(np.median(r)),
                 ref_ex_mean=float(e.mean()), ref_ex_med=float(np.median(e)))
    return d


def fmt(d):
    if not d.get("n"):
        return "n 0"
    s = (f"n {d['n']:,} | ret mean {100 * d['ret_mean']:+.2f} med {100 * d['ret_med']:+.2f} | "
         f"vs SPY mean {100 * d['ex_mean']:+.2f} med {100 * d['ex_med']:+.2f} | win {100 * d['win']:.0f}% | "
         f"t {d['t_month']:+.1f} | hold {d['hold']:.0f} | worst {100 * d['worst']:+.0f} | "
         f">15% against {100 * d['against15']:.0f}%")
    if "ref_n" in d:
        s += f" | random ref vs SPY mean {100 * d['ref_ex_mean']:+.2f} med {100 * d['ref_ex_med']:+.2f}"
    return s


def load_trades(out_dir, store):
    z = np.load(os.path.join(out_dir, "trades.npz"))
    tr = pd.DataFrame({k: z[k] for k in ("rid", "name", "i", "x", "ret", "ex")})
    for k in ("name", "i", "x"):
        tr[k] = tr[k].astype(np.int64)
    ent = np.empty(len(tr), "datetime64[D]")
    for ni, idx in tr.groupby("name").indices.items():
        ent[idx] = store[ni]["t"][tr.i.values[idx] + 1]
    tr["valid"] = ent >= np.datetime64(VALID[0])
    tr["etb"] = np.array([nm["etb"] for nm in store])[tr.name.values]
    return tr


def spread_ok(rid, chosen):
    """Prefer a wide spread: skip a rule whose event set overlaps a chosen one
    by more than half (Jaccard) when it also uses the same exit indicator."""
    sk, _, e, _ = rule_parts(int(rid))
    s = set(SK[sk][0])
    for other in chosen:
        sk2, _, e2, _ = rule_parts(int(other))
        s2 = set(SK[sk2][0])
        if s == s2 or (e == e2 and len(s & s2) / len(s | s2) > 0.5):
            return False
    return True


def run_select(store_path, out_dir, side, finalists_path):
    store = pickle.load(open(store_path, "rb"))
    st = np.load(os.path.join(out_dir, "stats.npz"))
    runs = json.load(open(os.path.join(out_dir, "runs.json")))
    label = (lambda r: rule_name(r)) if side == 1 else (lambda r: short_name(rule_name(r)))
    top, n_pass = train_pick(st["tr_n"], st["tr_mean"], st["tr_med"], st["tr_t"])
    tr = load_trades(out_dir, store)
    index = date_index(store, "vol")
    sh = [r for r in runs if r["k"] > 0]
    dist = {}
    for key in ("best_valid_median_top20", "best_valid_median_any_rule"):
        v = np.array([r[key] for r in sh], float)
        dist[key] = v
    p95 = float(np.nanpercentile(dist["best_valid_median_top20"], 95)) if len(sh) else float("nan")
    p95_any = float(np.nanpercentile(dist["best_valid_median_any_rule"], 95)) if len(sh) else float("nan")
    print(f"rules searched: {n_rules()}; rules with any train trade: {int((st['tr_n'] > 0).sum())}; "
          f"rules passing the train filter (9.3): {n_pass}")
    print(f"real run: best validation median among the train top 20 "
          f"{100 * runs[0]['best_valid_median_top20']:+.2f}, among all rules {100 * runs[0]['best_valid_median_any_rule']:+.2f}")
    if len(sh):
        for key, v in dist.items():
            q = np.nanpercentile(v, [5, 25, 50, 75, 95, 100])
            print(f"shuffled runs ({len(sh)}; {int(np.isnan(v).sum())} with no qualifying rule) {key}: "
                  + " ".join(f"p{p} {100 * x:+.2f}" for p, x in zip((5, 25, 50, 75, 95, 100), q)))
    survivors = []
    rows = []
    for rank, rid in enumerate(top, 1):
        t = tr[tr.rid == rid]
        if side == -1:
            t_sel, t_other = t[t.etb], t[~t.etb]
        else:
            t_sel, t_other = t, None
        a = with_reference(store, index, side, t_sel[~t_sel.valid], 7000 + int(rid), side == -1)
        b = with_reference(store, index, side, t_sel[t_sel.valid], 8000 + int(rid), side == -1)
        ok = (b["n"] >= MIN_VALID and b["ex_mean"] > 0 and b["ex_med"] > 0
              and b["ex_mean"] > b["ref_ex_mean"] and b["ex_med"] > b["ref_ex_med"])
        beats = bool(ok and b["ex_med"] > p95)
        print(f"\n#{rank} rule {rid}: {label(rid)}\n  train: {fmt(a)}\n  valid: {fmt(b)}")
        if t_other is not None:
            print(f"  not easy to borrow, train: {fmt(describe(store, side, t_other[~t_other.valid]))}")
            print(f"  not easy to borrow, valid: {fmt(describe(store, side, t_other[t_other.valid]))}")
        print(f"  validation (9.4): {'SURVIVES' if ok else 'fails'}"
              + (f"; shuffle guard (9.5, p95 {100 * p95:+.2f}): {'beats' if beats else 'does not beat'}" if ok else ""))
        rows.append({"rank": rank, "rid": int(rid), "rule": label(rid), "train": a, "valid": b, "survives": bool(ok),
                     "beats_shuffle_p95": beats})
        if ok:
            survivors.append((len(SK[rule_parts(int(rid))[0]][0]), -b["ex_med"], int(rid)))
    chosen = []
    for _, _, rid in sorted(survivors):
        if len(chosen) < MAX_FINALISTS and spread_ok(rid, chosen):
            chosen.append(rid)
    print(f"\nsurvivors of validation: {len(survivors)}; finalists: {len(chosen)}")
    beat = {r["rid"]: r["beats_shuffle_p95"] for r in rows}
    liq_rows = []
    if chosen:
        index_l = date_index(store, "liq")
        cols = sorted({rule_parts(r)[0] for r in chosen})
        parts = []
        for ni, nm in enumerate(store):
            rid_, i, x, ret, ex = name_trades(nm, side, nm["liq"], before=HOLD_START, cols=cols)
            keep = np.isin(rid_, chosen) & (nm["t"][i + 1] >= np.datetime64(TRAIN[0])) & (side == 1 or nm["etb"])
            if keep.any():
                parts.append(pd.DataFrame({"rid": rid_[keep], "name": ni, "i": i[keep], "x": x[keep], "ret": ret[keep],
                                           "ex": ex[keep], "valid": nm["t"][i[keep] + 1] >= np.datetime64(VALID[0])}))
        tl = pd.concat(parts)
    for rid in chosen:
        print(f"  FINALIST rule {rid}: {label(rid)}; shuffle guard (9.5): {'beats' if beat[rid] else 'DOES NOT BEAT'} p95")
        t = tl[tl.rid == rid]
        a = with_reference(store, index_l, side, t[~t.valid], 7500 + rid, side == -1)
        b = with_reference(store, index_l, side, t[t.valid], 8500 + rid, side == -1)
        print(f"    full liquid universe, train: {fmt(a)}\n    full liquid universe, valid: {fmt(b)}")
        liq_rows.append({"rid": rid, "train": a, "valid": b})
    json.dump({"side": "long" if side == 1 else "short", "rules_searched": n_rules(), "train_pass": n_pass,
               "shuffle_p95_top20": p95, "shuffle_p95_any_rule": p95_any, "shuffles": len(sh),
               "finalists": [{"rid": r, "rule": label(r), "beats_shuffle_p95": beat[r]} for r in chosen]},
              open(finalists_path, "w"), indent=1)
    json.dump({"top": rows, "finalists_full_liquid": liq_rows, "p95": p95, "p95_any": p95_any,
               "dist": {k: [None if np.isnan(x) else float(x) for x in v] for k, v in dist.items()}},
              open(os.path.join(out_dir, "select.json"), "w"), indent=1)


def run_near(store_path, out_dir, side):
    store = pickle.load(open(store_path, "rb"))
    st = np.load(os.path.join(out_dir, "stats.npz"))
    n, mean, med, t = st["tr_n"], st["tr_mean"], st["tr_med"], st["tr_t"]
    vn, vmean, vmed, vt = st["va_n"], st["va_mean"], st["va_med"], st["va_t"]
    label = (lambda r: rule_name(r)) if side == 1 else (lambda r: short_name(rule_name(r)))
    q = lambda a: " ".join(f"{x:+.2f}" for x in np.nanpercentile(a, [0, 5, 25, 50, 75, 95, 100]))
    big, vb = n >= MIN_TRAIN, vn >= MIN_VALID
    print(f"rules {n_rules()}; with {MIN_TRAIN} train trades {int(big.sum())}; of those train mean excess above zero "
          f"{int((big & (mean > 0)).sum())}, monthly t of {MIN_T:g} or more {int((big & (t >= MIN_T)).sum())}, both "
          f"{int((big & (mean > 0) & (t >= MIN_T)).sum())}")
    print(f"across rules with {MIN_TRAIN} train trades, lowest, 5th, 25th, 50th, 75th, 95th percentile, highest:")
    print(f"  train mean excess percent   {q(100 * mean[big])}")
    print(f"  train median excess percent {q(100 * med[big])}")
    print(f"  train monthly t             {q(t[big])}")
    print(f"rules with {MIN_VALID} validation trades {int(vb.sum())}; mean excess above zero {int((vb & (vmean > 0)).sum())}, "
          f"median excess above zero {int((vb & (vmed > 0)).sum())}, both {int((vb & (vmean > 0) & (vmed > 0)).sum())}")
    print(f"  valid mean excess percent   {q(100 * vmean[vb])}")
    print(f"  valid median excess percent {q(100 * vmed[vb])}")
    print(f"  valid monthly t             {q(vt[vb])}")
    ids = np.flatnonzero(big & (mean > 0))
    ids = ids[np.argsort(-med[ids], kind="stable")][:TOP_N]
    tr = load_trades(out_dir, store)
    index = date_index(store, "vol")
    rows = []
    for rank, rid in enumerate(ids, 1):
        x = tr[tr.rid == rid]
        other = None
        if side == -1:                      # ranking and figures on easy to borrow names, the others beside them
            x, other = x[x.etb], x[~x.etb]
        a = with_reference(store, index, side, x[~x.valid], 7000 + int(rid), side == -1)
        b = with_reference(store, index, side, x[x.valid], 8000 + int(rid), side == -1)
        print(f"\n#{rank} rule {rid}: {label(rid)}\n  train: {fmt(a)}\n  valid: {fmt(b)}")
        row = {"rank": rank, "rid": int(rid), "rule": label(rid), "train": a, "valid": b}
        if other is not None:
            row["train_not_etb"] = describe(store, side, other[~other.valid])
            row["valid_not_etb"] = describe(store, side, other[other.valid])
            print(f"  not easy to borrow, train: {fmt(row['train_not_etb'])}\n"
                  f"  not easy to borrow, valid: {fmt(row['valid_not_etb'])}")
        rows.append(row)
    json.dump(rows, open(os.path.join(out_dir, "near.json"), "w"), indent=1)


def atr_dot_trades(nm, deep, elig, before=None, after=None, lookback=20):
    """Reference rule, one name: displayed ATR Buy signal (wait 20) on bar i
    with a buy dot on one of the bars i - lookback + 1 .. i; entry at the open
    of i + 1; exit at the open after the next displayed Sell signal (the last
    close when none). Returns (i, x, ret, ex)."""
    n, o, c = nm["n"], nm["o"], nm["c"]
    acc = sb.at.accept(sb.at.indicator(nm["h"], nm["l"], c)["flip"], sb.at.WAIT["medium"])
    line = sb.mr_line(c, norm=sb.MR_NORM_4H if "ts" in nm else sb.MR_NORM)
    dot = sb.deep_dots(line, -1, DEEP_LEVEL) if deep else sb.mr_dots(line, sb.MR_THRESHOLD["neutral"], 30, -1)
    cs_ = np.r_[0, np.cumsum(dot)]
    ar = np.arange(n)
    seen = (cs_[ar + 1] - cs_[np.maximum(ar + 1 - lookback, 0)]) > 0
    ok = (acc == 1) & seen & elig
    ok[n - 1] = False
    if before is not None:
        ok[:n - 1] &= nm["t"][1:] < np.datetime64(before)
    if after is not None:
        ok[:n - 1] &= nm["t"][1:] >= np.datetime64(after)
    i = np.flatnonzero(ok)
    j = next_flip(acc, 1)[i]
    done = j + 1 < n
    x = np.where(done, j + 1, n - 1)
    raw = np.where(done, o[x], c[n - 1]) / o[i + 1] - 1.0
    sret = np.where(done, nm["spo"][x], nm["spc"][n - 1]) / nm["spo"][i + 1] - 1.0
    return i, x, raw - COST, raw - sret - COST


def run_atr_dot(store_path, symbol=None):
    store = pickle.load(open(store_path, "rb"))
    index = date_index(store, "vol")
    print("reference only, selects nothing: displayed ATR Buy (wait 20) with a neutral buy dot in the prior 20 bars, "
          "exit at the next displayed Sell; entries before " + HOLD_START)
    for deep, tag in ((False, "A standard dot"), (True, "B deep dot")):
        parts = []
        for ni, nm in enumerate(store):
            if symbol and nm["sym"] != symbol:
                continue
            i, x, ret, ex = atr_dot_trades(nm, deep, nm["vol"], before=HOLD_START)
            keep = nm["t"][i + 1] >= np.datetime64(TRAIN[0])
            if keep.any():
                parts.append(pd.DataFrame({"name": ni, "i": i[keep], "x": x[keep], "ret": ret[keep], "ex": ex[keep],
                                           "valid": nm["t"][i[keep] + 1] >= np.datetime64(VALID[0])}))
        tr = pd.concat(parts) if parts else pd.DataFrame(columns=["name", "i", "x", "ret", "ex", "valid"])
        for label, t in (("train", tr[~tr.valid.astype(bool)]), ("valid", tr[tr.valid.astype(bool)])):
            print(f"{tag}, {symbol or 'volatile universe'}, {label}: {fmt(with_reference(store, index, 1, t, 6000 + deep))}")


def run_holdout(store_path, out_dir, side, finalists_path):
    mark = os.path.join(out_dir, "holdout.json")
    if os.path.exists(mark):
        sys.exit("the holdout has already been run once: " + mark)
    finalists_path = os.path.abspath(finalists_path)
    repo = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=os.path.dirname(os.path.abspath(finalists_path)),
                          capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--", finalists_path], cwd=repo, capture_output=True, text=True).stdout
    commit = subprocess.run(["git", "log", "-1", "--format=%H", "--", finalists_path], cwd=repo, capture_output=True, text=True).stdout.strip()
    if dirty.strip() or not commit:
        sys.exit("finalists file is not committed or has changed since the commit; freeze it first")
    fin = json.load(open(finalists_path))
    assert fin["side"] == ("long" if side == 1 else "short")
    rids = [f["rid"] for f in fin["finalists"]]
    if not rids:
        json.dump({"commit": commit, "finalists": []}, open(mark, "w"))
        print(f"freeze commit {commit}: no finalists, nothing to run"); return
    lines = []
    store = pickle.load(open(store_path, "rb"))
    label = (lambda r: rule_name(r)) if side == 1 else (lambda r: short_name(rule_name(r)))
    cols = sorted({rule_parts(r)[0] for r in rids})
    out = {"commit": commit, "finalists": []}
    lines.append(f"freeze commit {commit}")
    for uni in ("vol", "liq"):
        index = date_index(store, uni)
        parts = []
        for ni, nm in enumerate(store):
            rid, i, x, ret, ex = name_trades(nm, side, nm[uni], after=HOLD_START, cols=cols)
            keep = np.isin(rid, rids)
            if keep.any():
                parts.append(pd.DataFrame({"rid": rid[keep], "name": ni, "i": i[keep], "x": x[keep], "ret": ret[keep],
                                           "ex": ex[keep], "etb": nm["etb"]}))
        tr = pd.concat(parts) if parts else pd.DataFrame(columns=["rid", "name", "i", "x", "ret", "ex", "etb"])
        for rid in rids:
            t = tr[tr.rid == rid]
            groups = [("all", t)] if side == 1 else [("easy to borrow", t[t.etb.astype(bool)]), ("not easy to borrow", t[~t.etb.astype(bool)])]
            for gname, tg in groups:
                d = with_reference(store, index, side, tg, 9000 + rid, gname == "easy to borrow")
                verdict = None
                if uni == "vol" and gname in ("all", "easy to borrow"):
                    verdict = bool(d["n"] and d["ex_mean"] > 0 and d["ex_med"] > 0 and d["t_month"] >= MIN_T
                                   and d["ex_mean"] > d["ref_ex_mean"] and d["ex_med"] > d["ref_ex_med"])
                lines.append(f"\nrule {rid}: {label(rid)}\n  holdout, {'volatile third' if uni == 'vol' else 'full liquid universe'}, "
                      f"{gname}: {fmt(d)}" + ("" if verdict is None else f"\n  9.6: {'PASS' if verdict else 'FAIL'}"))
                out["finalists"].append({"rid": rid, "rule": label(rid), "universe": uni, "group": gname, "stats": d,
                                         "pass_9_6": verdict})
    json.dump(out, open(mark + ".tmp", "w"), indent=1)
    os.replace(mark + ".tmp", mark)             # from here on the holdout cannot be run again
    open(os.path.join(out_dir, "holdout.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    side = {"long": 1, "short": -1}.get(sys.argv[4]) if len(sys.argv) > 4 else None
    if mode in ("search", "select", "near", "holdout", "atrdot"):
        use_store(sys.argv[2])
    if mode == "count":
        by = {n: sum(1 for s, k in SK if len(s) == n) for n in (2, 3, 4)}
        print(f"entry sets with a count: {NSK} ({by[2]} of two events, {by[3]} of three, {by[4]} of four)")
        print(f"windows {NW} x exits {NE} x stop on or off 2 = {NW * NE * 2} variations each")
        print(f"RULES {N_RULES}")
    elif mode == "events":
        build_store(sys.argv[2], sys.argv[3], sys.argv[4])
    elif mode == "events4h":
        build_store_4h(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
    elif mode == "deep4h":
        build_store_deep(sys.argv[2], sys.argv[3])
    elif mode == "atrdot":
        run_atr_dot(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    elif mode == "search":
        run_search(sys.argv[2], sys.argv[3], side, int(sys.argv[5]) if len(sys.argv) > 5 else 200,
                   int(sys.argv[6]) if len(sys.argv) > 6 else 8)
    elif mode == "select":
        run_select(sys.argv[2], sys.argv[3], side, sys.argv[5])
    elif mode == "near":
        run_near(sys.argv[2], sys.argv[3], side)
    elif mode == "holdout":
        run_holdout(sys.argv[2], sys.argv[3], side, sys.argv[5])
    else:
        sys.exit(__doc__)
