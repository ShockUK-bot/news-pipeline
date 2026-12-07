"""ATR signal setup on 4 hour bars (spec design_atr-signal-setup-spec-2026-12-07): the four fixed rules against a
slow bar by bar simulation written from the words of the spec, and the spec's TSLA cross check table."""
import importlib.util
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures"
_spec = importlib.util.spec_from_file_location("atr_setup_t", ROOT / "ops" / "tools" / "research" / "atr_setup.py")
st = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(st)
cs, sb = st.cs, st.sb
COLS = ["t", "o", "h", "l", "c", "tm_fast", "tm_slow", "env_up", "env_lo", "unc_buy", "unc_sell",
        "conf_buy", "conf_sell", "ad_fast", "ad_slow", "mr", "mr_sell", "mr_buy"]


@pytest.fixture(scope="module")
def tsla():
    d = pd.read_csv(FIX / "signal_blocks" / "TSLA_4H_default.csv")
    d.columns = COLS
    d["ts"] = pd.to_datetime(d.t.str[:19]) + pd.Timedelta(hours=1)
    d["day"] = d.ts.dt.normalize()
    return d


@pytest.fixture(scope="module")
def prep(tsla, tmp_path_factory):
    store = tmp_path_factory.mktemp("s") / "store.pkl"
    pickle.dump([], open(store, "wb"))
    json.dump(dict(cs.FOUR_HOUR, train=["2020-07-01", "2023-06-01"], valid=["2023-06-01", cs.HOLD_START]),
              open(str(store) + ".meta.json", "w"))
    cs.use_store(str(store))
    d = tsla
    rng = np.random.default_rng(4)
    t0 = d.ts.values.astype("datetime64[m]")
    so = 100 * np.exp(np.cumsum(rng.normal(0, 0.004, len(d))))
    sc = so * np.exp(rng.normal(0, 0.003, len(d)))
    out = []
    for k, cut in (("A", 0), ("B", 500)):
        x = d.iloc[cut:].reset_index(drop=True)
        liq = np.arange(len(x)) >= cs.WARMUP
        vol = liq & (rng.random(len(x)) < 0.8)
        nm = cs.make_name(k, x.day.values, x.o.values, x.h.values, x.l.values, x.c.values, liq, vol, t0, so, sc, ts=x.ts.values)
        out.append(st.prepare(nm))
    st.PREP = out
    return out


def slow(p, rule, side, off=0, holdout=False):
    """One rule, one bar at a time, from spec sections 2 and 3."""
    n, o, c, t = p["n"], p["o"], p["c"], p["t"]
    hold0 = np.datetime64(cs.HOLD_START)
    flip = sb.at.indicator(p["h"], p["l"], c)["flip"]
    sig, last = np.zeros(n, int), None
    for i in range(cs.WARMUP, n):                      # the chain starts at the first bar after the warm up
        if flip[i] and (last is None or i - last > 20):
            sig[i], last = flip[i], i
    line = sb.mr_line(c, norm=100)
    dot = sb.mr_dots(line, 0.25, 30, -side)
    deep = dot & (side * line <= -1.5 if side == 1 else line >= 1.5)
    if off:
        dot, deep = np.r_[np.zeros(off, bool), dot[:n - off]], np.r_[np.zeros(off, bool), deep[:n - off]]
    cap = n - 1 if holdout else int(np.flatnonzero(t < hold0)[-1])
    out, open_until = [], -1
    for i in range(n - 1):
        if sig[i] != side or not p["elig"][i] or i <= open_until:
            continue
        lo = max(i - 20, 0)
        if rule in ("S1", "S3") and not dot[lo:i + 1].any():
            continue
        if rule == "S2" and not deep[lo:i + 1].any():
            continue
        if rule == "S3" and p["ad"][i] != side:
            continue
        if not holdout and t[i + 1] >= hold0:
            continue
        j = next((q for q in range(i + 1, n) if sig[q] == -side), None)
        open_until = n if j is None else j
        if holdout and t[i + 1] < hold0:
            continue
        if j is None or j + 1 > cap:
            x, px, sp, tc = cap, c[cap], p["spc"][cap], True
        else:
            x, px, sp, tc = j + 1, o[j + 1], p["spo"][j + 1], False
        raw, sret = px / o[i + 1] - 1, sp / p["spo"][i + 1] - 1
        out.append((i, x, side * raw - cs.COST, side * (raw - sret) - cs.COST, tc))
    return out


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("rule", st.RULES)
@pytest.mark.parametrize("holdout", [False, True])
def test_fast_rules_match_the_slow_simulation(prep, rule, side, holdout):
    total = 0
    for p in prep:
        for off in (0, 137):
            want = slow(p, rule, side, off, holdout)
            i, x, ret, ex, tc = st.rule_trades(p, rule, side, off, holdout)
            assert [(int(a), int(b), bool(z)) for a, b, z in zip(i, x, tc)] == [(a, b, z) for a, b, _, _, z in want]
            assert np.allclose(ret, [w[2] for w in want]) and np.allclose(ex, [w[3] for w in want])
            total += len(want)
    assert total > 4


def test_no_entry_on_or_after_2025_is_formed_before_the_freeze_and_trades_end_in_2024(prep):
    for p in prep:
        for rule in st.RULES:
            i, x, ret, ex, tc = st.rule_trades(p, rule, 1)
            assert (p["t"][i + 1] < np.datetime64("2025-01-01")).all() and (p["t"][x] < np.datetime64("2025-01-01")).all()
            assert (x[tc] == p["cap"]).all() and p["t"][p["cap"]] < np.datetime64("2025-01-01") <= p["t"][p["cap"] + 1]
            h = st.rule_trades(p, rule, 1, holdout=True)
            assert (p["t"][h[0] + 1] >= np.datetime64("2025-01-01")).all()
    assert len(st.rule_trades(prep[0], "S0", 1, holdout=True)[0]) > 5


def test_rules_nest_and_one_trade_is_open_at_a_time(prep):
    p = prep[0]
    for side in (1, -1):
        cond = {r: st.condition(p, r, side) for r in st.RULES}
        assert cond["S0"].all() and not (cond["S2"] & ~cond["S1"]).any() and not (cond["S3"] & ~cond["S1"]).any()
        for r in st.RULES:
            i, x, _, _, tc = st.rule_trades(p, r, side)
            assert (p["acc"][i] == side).all() and (i[1:] >= x[:-1] - 1).all()
            assert (p["acc"][x[~tc] - 1] == -side).all()
    assert not p["acc"][:cs.WARMUP].any()


def test_window_is_bars_i_minus_20_to_i():
    x = np.zeros(60, bool)
    x[10] = True
    s = st.seen(x)
    assert not s[9] and s[10] and s[30] and not s[31]


def test_dot_shuffle_moves_the_dots_and_nothing_else(prep):
    p = prep[0]
    a, b = st.rule_trades(p, "S0", 1), st.rule_trades(p, "S0", 1, off=300)
    assert (a[0] == b[0]).all()
    assert (st.shifted(p["dot"][1], 300)[300:] == p["dot"][1][:-300]).all() and not st.shifted(p["dot"][1], 300)[:300].any()
    assert list(st.rule_trades(p, "S1", 1)[0]) != list(st.rule_trades(p, "S1", 1, off=300)[0])


def test_reference_and_describe(prep):
    store_like = [{"n": p["n"], "t": p["t"], "ts": p["ts"], "vol": p["elig"]} for p in prep]
    index = cs.date_index(store_like, "vol")
    tr = st.all_trades("S0", 1)
    assert len(tr) > 20 and set(tr.columns) >= {"valid", "trunc", "ts", "d"}
    r, e = st.reference(tr, 1, index, 1)
    assert len(r) == len(tr) * cs.REF_PER
    d = st.describe(tr, 1, 10.0, (r, e))
    assert d["n"] == len(tr) and d["per_name_year"] == len(tr) / 10.0 and "ref_ex_med" in d
    adv = st.adverse(tr, 1)
    assert (adv <= np.maximum(tr.ret.values + cs.COST, 0) + 1e-12).all()


def test_stage_one_needs_every_condition():
    good = {"n": 400, "ex_mean": 0.01, "ex_med": 0.005, "t_month": 2.5, "ref_ex_mean": 0.0, "ref_ex_med": -0.01}
    d = {"train": dict(good), "valid": dict(good, n=120)}
    assert all(st.stage1(d, 0.001, "S1").values()) and all(st.stage1(d, None, "S0").values())
    assert not all(st.stage1(d, 0.006, "S1").values())
    assert not all(st.stage1({"train": dict(good, t_month=1.9), "valid": d["valid"]}, 0.001, "S1").values())
    assert not all(st.stage1({"train": dict(good, ex_med=-0.001), "valid": d["valid"]}, 0.001, "S1").values())
    assert not all(st.stage1({"train": dict(good, n=299), "valid": d["valid"]}, 0.001, "S1").values())
    assert all(st.stage1({"train": dict(good, n=150), "valid": dict(good, n=50)}, 0.001, "S2").values())


def test_spec_section_7_table_from_the_vendor_signals(tsla):
    """The design chat's table: on the vendor's own Buy and Sell signals with the one open trade rule, S1 on TSLA
    before 2025 gives six trades and S2 the first four."""
    a = pd.read_csv(FIX / "atr_trend" / "TSLA_4H_medium.csv")
    d = tsla.iloc[len(tsla) - len(a):].reset_index(drop=True)
    buy, sell, o = a.Buy.values > 0, a.Sell.values > 0, a.open.values
    dot = d.mr_buy.notna().values
    want = [("2023-08-21", 8.4), ("2023-11-01", 9.8), ("2024-01-29", -5.6), ("2024-04-24", 54.3), ("2024-07-29", 9.5),
            ("2024-10-24", 26.6)]
    for cond, expect in ((dot, want), (dot & (d.mr.values <= -1.5), want[:4])):
        got, open_until = [], -1
        for i in np.flatnonzero(buy):
            if i <= open_until or not cond[max(i - 20, 0):i + 1].any() or d.day[i + 1] >= pd.Timestamp("2025-01-01"):
                continue
            j = i + 1 + np.flatnonzero(sell[i + 1:])[0]
            open_until = j
            got.append((str(d.day[i].date()), round(100 * (o[j + 1] / o[i + 1] - 1), 1)))
        assert got == expect


# --------------------------------------------------------------------------
# Exit study (Ian's follow on task of 2026-12-07): S1 entry, seven exits
# --------------------------------------------------------------------------
def slow_exit(p, ex, holdout=False):
    """One exit, one bar at a time, from the words of the task."""
    n, o, c, t = p["n"], p["o"], p["c"], p["t"]
    hold0 = np.datetime64(cs.HOLD_START)
    sig = p["acc"]
    dot = p["dot"][1]
    cap = n - 1 if holdout else int(np.flatnonzero(t < hold0)[-1])
    out, i = [], 0
    while i < n - 1:
        ok = sig[i] == 1 and p["elig"][i] and dot[max(i - 20, 0):i + 1].any() and (holdout or t[i + 1] < hold0)
        if not ok:
            i += 1
            continue
        e, j, sold = i + 1, None, False
        for q in range(e, n):
            sold = sold or sig[q] == -1
            down = p["ad"][q] == -1
            if ((ex == "E1" and sig[q] == -1) or (ex == "E2" and down) or (ex == "E3" and sold and down)
                    or (ex == "E4" and p["dot"][-1][q]) or (ex == "E5" and q == i + 40) or (ex == "E6" and q == i + 120)
                    or (ex == "E7" and (sig[q] == -1 or c[q] <= 0.9 * o[e]))):
                j = q
                break
        if not holdout or t[e] >= hold0:
            if j is None or j + 1 > cap:
                x, px, sp, tc = cap, c[cap], p["spc"][cap], True
            else:
                x, px, sp, tc = j + 1, o[j + 1], p["spo"][j + 1], False
            raw, sret = px / o[e] - 1, sp / p["spo"][e] - 1
            out.append((i, x, raw - cs.COST, raw - sret - cs.COST, tc))
        i = n if j is None else j + 1          # signals up to and including the exit condition bar are ignored
    return out


@pytest.mark.parametrize("ex", st.EXITS)
@pytest.mark.parametrize("holdout", [False, True])
def test_exits_match_the_slow_simulation(prep, ex, holdout):
    total = 0
    for p in prep:
        want = slow_exit(p, ex, holdout)
        i, x, ret, exc, tc = st.exit_trades(p, ex, holdout)
        assert [(int(a), int(b), bool(z)) for a, b, z in zip(i, x, tc)] == [(a, b, z) for a, b, _, _, z in want]
        assert np.allclose(ret, [w[2] for w in want]) and np.allclose(exc, [w[3] for w in want])
        total += len(want)
    assert total > 4


def test_exit_one_is_the_rule_as_tested_and_exits_never_enter_in_2025_before_the_freeze(prep):
    for p in prep:
        a, b = st.exit_trades(p, "E1"), st.rule_trades(p, "S1", 1)
        assert all((u == v).all() for u, v in zip(a, b))
        for ex in st.EXITS:
            i, x, _, _, _ = st.exit_trades(p, ex)
            assert (p["t"][i + 1] < np.datetime64("2025-01-01")).all() and (p["t"][x] < np.datetime64("2025-01-01")).all()
            assert (i[1:] >= x[:-1] - 1).all()
        i, x, _, _, tc = st.exit_trades(p, "E5")
        assert ((x - i - 1)[~tc] == 40).all()
        i7, x7, r7, _, _ = st.exit_trades(p, "E7")
        assert (r7 + cs.COST > -0.5).all()


def test_next_true_horizons_and_path_stats(prep):
    x = np.array([0, 0, 1, 0, 1, 0], bool)
    assert list(st.next_true(x)) == [2, 2, 2, 4, 4, 6, 6]
    tr = st.exit_all("E1")
    h = st.at_horizon(tr, 10)
    p = prep[int(h.name.values[0])]
    i = int(h.i.values[0])
    assert h.x.values[0] == i + 11 and np.isclose(h.ret.values[0], p["o"][i + 11] / p["o"][i + 1] - 1 - cs.COST)
    d = st.path_stats(tr)
    assert d["best_med"] >= d["got_med"] >= d["worst_med"] and 0 <= d["up10_closed_at_loss"] <= d["up10"] <= 1
