"""Combination search engine (spec sections 6 to 9): the fast engine is checked
against a slow bar by bar simulation of single rules on the fixture bars."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "signal_blocks"
_spec = importlib.util.spec_from_file_location("combo_search", ROOT / "ops" / "tools" / "research" / "combo_search.py")
cs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cs)
sb = cs.sb


def bars(name):
    d = pd.read_csv(FIX / f"{name}.csv").iloc[:, :5]
    d.columns = ["t", "o", "h", "l", "c"]
    d["t"] = pd.to_datetime(d.t.astype(str).str[:10])
    return d


@pytest.fixture(scope="module")
def names():
    spy = bars("SPY_1D_default")
    st, so, sc = spy.t.values.astype("datetime64[D]"), spy.o.values, spy.c.values
    out = {}
    rng = np.random.default_rng(5)
    for f in ("TSLA_1D_default", "NVDA_1D_default", "AAPL_1D_default"):
        d = bars(f)
        liq = np.arange(len(d)) >= cs.WARMUP
        vol = liq & (rng.random(len(d)) < 0.7)          # holes in eligibility on purpose
        out[f[:4]] = cs.make_name(f[:4], d.t.values, d.o.values, d.h.values, d.l.values, d.c.values, liq, vol, st, so, sc)
    return out


def slow(nm, side, elig, rid, before=None):
    """One rule, one bar at a time, straight from the words of spec 6.2 and 6.3."""
    sk, wi, e, stop = cs.rule_parts(rid)
    S, K = cs.SK[sk]
    W = cs.WINDOWS[wi]
    n, o, c, ev, state = nm["n"], nm["o"], nm["c"], nm["ev"][side], nm["state"][:, e]
    armed = np.zeros(n, bool)
    for i in range(n):
        seen = sum(bool(ev[max(i - W + 1, 0):i + 1, k].any()) for k in S)
        armed[i] = seen >= K and state[i] == side
    out, free_from = [], -1
    for i in range(1, n - 1):
        if not (armed[i] and not armed[i - 1] and elig[i] and i >= free_from):
            continue
        if before is not None and nm["t"][i + 1] >= np.datetime64(before):
            continue
        level = o[i + 1] - side * cs.STOP_MULT * nm["w"][i]
        j = n
        for q in range(i + 1, n):
            turned = state[q] == -side and state[q - 1] == side
            stopped = stop and (c[q] < level if side == 1 else c[q] > level)
            if turned or stopped:
                j = q
                break
        free_from = j
        if j + 1 < n:
            x, px, sp = j + 1, o[j + 1], nm["spo"][j + 1]
        else:
            x, px, sp = n - 1, c[n - 1], nm["spc"][n - 1]
        raw = px / o[i + 1] - 1
        sret = sp / nm["spo"][i + 1] - 1
        out.append((i, x, side * raw - cs.COST, side * (raw - sret) - cs.COST))
    return out


def test_the_grid_has_5568_rules():
    assert cs.NSK == 174 and cs.N_RULES == 5568
    assert len({cs.rule_name(r) for r in range(cs.N_RULES)}) == 5568
    for s, k in cs.SK:
        assert set(s) & set(sb.STRETCH) and set(s) & set(sb.TURN) and 2 <= k <= len(s) <= 4
    assert all(cs.rule_id(*cs.rule_parts(r)) == r for r in range(cs.N_RULES))


@pytest.mark.parametrize("side", [1, -1])
def test_fast_engine_matches_the_slow_simulation(names, side):
    rng = np.random.default_rng(11)
    total = 0
    for nm in names.values():
        rid, i, x, ret, ex = cs.name_trades(nm, side, nm["vol"])
        assert len(rid) > 1000
        busy = np.unique(rid)
        for r in np.r_[rng.choice(busy, 40, replace=False), rng.integers(0, cs.N_RULES, 10)]:
            want = slow(nm, side, nm["vol"], int(r))
            k = np.flatnonzero(rid == r)
            k = k[np.argsort(i[k])]
            assert [(int(a), int(b)) for a, b in zip(i[k], x[k])] == [(a, b) for a, b, _, _ in want], cs.rule_name(r)
            assert np.allclose(ret[k], [w[2] for w in want]) and np.allclose(ex[k], [w[3] for w in want])
            total += len(want)
    assert total > 300


def test_stop_on_and_off_differ_only_through_the_stop(names):
    nm = names["TSLA"]
    rid, i, x, ret, ex = cs.name_trades(nm, 1, nm["vol"])
    off, on = rid % 2 == 0, rid % 2 == 1
    assert off.sum() and on.sum() >= off.sum()          # a stopped trade frees the name for another entry
    assert (x >= i + 1).all()
    with_stop = {(int(a), int(b)) for a, b in zip(rid[on] - 1, i[on])}
    assert {(int(a), int(b)) for a, b in zip(rid[off], i[off])} <= with_stop      # every stop off entry is also a stop on entry


def test_search_window_never_sees_an_entry_on_or_after_the_holdout_start(names):
    for nm in names.values():
        for side in (1, -1):
            rid, i, x, ret, ex = cs.name_trades(nm, side, nm["vol"], before=cs.HOLD_START)
            assert len(i) and (nm["t"][i + 1] < np.datetime64(cs.HOLD_START)).all()
            full = cs.name_trades(nm, side, nm["vol"])
            early = nm["t"][full[1] + 1] < np.datetime64(cs.HOLD_START)
            a = sorted(zip(rid.tolist(), i.tolist(), x.tolist()))
            b = sorted(zip(full[0][early].tolist(), full[1][early].tolist(), full[2][early].tolist()))
            assert a == b                                # cutting the data off changes no earlier trade


def test_holdout_columns_give_the_same_trades_as_the_full_grid(names):
    nm = names["NVDA"]
    rid, i, x, ret, ex = cs.name_trades(nm, 1, nm["vol"], after=cs.HOLD_START)
    target = int(np.bincount(rid).argmax())
    r2, i2, x2, _, _ = cs.name_trades(nm, 1, nm["vol"], after=cs.HOLD_START, cols=[cs.rule_parts(target)[0]])
    assert sorted(zip(i[rid == target], x[rid == target])) == sorted(zip(i2[r2 == target], x2[r2 == target]))
    assert (nm["t"][i + 1] >= np.datetime64(cs.HOLD_START)).all()


def test_shuffle_moves_the_events_and_nothing_else(names):
    nm = names["AAPL"]
    a = cs.name_trades(nm, 1, nm["vol"])
    b = cs.name_trades(nm, 1, nm["vol"], offset=100)
    assert len(b[0]) and not np.array_equal(a[1], b[1])
    moved = dict(nm)
    ev = np.zeros_like(nm["ev"][1]); ev[100:] = nm["ev"][1][:-100]
    moved["ev"] = {1: ev, -1: nm["ev"][-1]}
    c = cs.name_trades(moved, 1, nm["vol"])
    assert all(np.array_equal(p, q) for p, q in zip(b, c))


def test_group_stats_match_pandas():
    rng = np.random.default_rng(3)
    rid = rng.integers(0, 50, 20000); val = rng.normal(0.01, 0.1, 20000); month = rng.integers(0, 30, 20000)
    n, mean, med, t = cs.group_stats(rid, val, month, nrules=60)
    d = pd.DataFrame({"r": rid, "v": val, "m": month})
    g = d.groupby("r").v
    assert np.allclose(n[:50], g.size()) and np.allclose(mean[:50], g.mean()) and np.allclose(med[:50], g.median())
    for r in (0, 7, 49):
        x = d[d.r == r]
        assert t[r] == pytest.approx(cs.tstat(x.v.values, x.m.values))
    assert n[55] == 0 and np.isnan(med[55]) and np.isnan(t[55])


def test_train_pick_applies_the_three_conditions_and_ranks_by_median():
    n = np.array([500, 500, 100, 500, 500]); mean = np.array([0.01, 0.02, 0.05, -0.01, 0.01])
    med = np.array([0.001, 0.004, 0.09, 0.05, 0.03]); t = np.array([2.5, 3.0, 4.0, 3.0, 1.9])
    top, passed = cs.train_pick(n, mean, med, t)
    assert list(top) == [1, 0] and passed == 2


def test_first_beyond_and_next_flip():
    c = np.array([10.0, 9, 8, 9, 7, 6, 9])
    assert list(cs.first_beyond(c, np.array([0, 2, 4]), np.array([8.5, 7.5, 1.0]), 1)) == [2, 4, 7]
    assert list(cs.first_beyond(c, np.array([0, 4]), np.array([8.5, 8.5]), -1)) == [1, 6]
    flip = np.array([0, -1, 0, 1, 0, -1, 0], np.int8)
    assert list(cs.next_flip(flip, 1)) == [1, 5, 5, 5, 5, 7, 7]
    assert list(cs.next_flip(flip, -1)) == [3, 3, 3, 7, 7, 7, 7]
