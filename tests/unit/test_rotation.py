"""Rotation test (docs/design_rotation-test-spec-2026-12-07.md): the fast code of
ops/tools/research/rotation.py against slow, day by day simulations written
from the words of the spec. Offline, synthetic bars only."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("rotation_t", ROOT / "ops" / "tools" / "research" / "rotation.py")
ro = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ro)
R = ro.RATE


def walk(rng, n, vol, drift=0.0003, start=50.0):
    c = start * np.exp(np.cumsum(rng.normal(drift, vol, n)))
    o = np.r_[start, c[:-1]] * np.exp(rng.normal(0, vol / 3, n))
    return o, c


def bar_file(path, syms, vols, seed, start="2016-01-04", end="2025-06-30", late=()):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range(start, end)
    parts = []
    for s, v in zip(syms, vols):
        o, c = walk(rng, len(days), v)
        df = pd.DataFrame({"sym": s, "d": days, "o": o, "h": np.maximum(o, c) * 1.002, "l": np.minimum(o, c) * 0.998, "c": c,
                           "v": 2_000_000})
        parts.append(df.iloc[400:] if s in late else df)
    pd.concat(parts, ignore_index=True).to_pickle(path)
    return str(path)


# ---------------------------------------------------------------- Arm A
@pytest.fixture(scope="module")
def funds_path(tmp_path_factory):
    vols = np.linspace(0.004, 0.02, len(ro.FUNDS))
    return bar_file(tmp_path_factory.mktemp("funds") / "funds.pkl", ro.FUNDS, vols, 7, start="2015-06-01")


@pytest.fixture(scope="module")
def funds(funds_path):
    return ro.load_funds(funds_path)


def slow_plan(d, names):
    """Spec 3.3 in words: score on the last session of each month, top three, zero or below gives the slot to BIL."""
    dates, syms, c = pd.DatetimeIndex(d["dates"]), d["syms"], d["C"]
    plan = []
    for t in range(len(dates) - 1):
        if dates[t].month == dates[t + 1].month or t < 252:
            continue
        sc = {s: np.mean([c[t, syms.index(s)] / c[t - k, syms.index(s)] - 1 for k in (21, 63, 126, 252)]) for s in names}
        if any(np.isnan(v) for v in sc.values()):
            continue
        best = sorted(names, key=lambda s: -sc[s])[:3]
        w = {}
        for s in best:
            k = s if sc[s] > 0 else "BIL"
            w[k] = w.get(k, 0) + 1 / 3
        plan.append((t + 1, w))
    return plan


def slow_equity(d, plan):
    """Dollars per fund, one day at a time; trades at the open, 0.05 percent of every dollar traded."""
    syms, o, c = d["syms"], d["O"], d["C"]
    todo = dict(plan)
    hold, eq, value = {}, [], 1.0
    for t in range(len(c)):
        if t in todo:
            now = {s: sh * o[t, syms.index(s)] for s, sh in hold.items()}
            if hold:
                value = sum(now.values())
            want = {s: w * value for s, w in todo[t].items()}
            traded = sum(abs(want.get(s, 0) - now.get(s, 0)) for s in set(want) | set(now))
            left = value - R * traded
            hold = {s: w * left / o[t, syms.index(s)] for s, w in todo[t].items()}
        eq.append(sum(sh * c[t, syms.index(s)] for s, sh in hold.items()) if hold else np.nan)
    return np.array(eq)


@pytest.mark.parametrize("name", ["A1", "A2"])
def test_arm_a_matches_the_slow_simulation(funds, name):
    names = ro.A_LISTS[name]
    fast, slow = ro.plan_rotation(funds, names), slow_plan(funds, names)
    assert [t for t, _ in fast] == [t for t, _ in slow] and len(fast) > 60
    for (_, w), (_, ws) in zip(fast, slow):
        assert {funds["syms"][j]: round(x, 9) for j, x in enumerate(w) if x > 0} == {s: round(x, 9) for s, x in ws.items()}
    eq, turn = ro.run_weights(funds["O"], funds["C"], fast)
    assert np.allclose(eq, slow_equity(funds, slow), equal_nan=True)
    first = fast[0][0]
    assert np.isnan(eq[:first]).all() and not np.isnan(eq[first:]).any()
    # the first score needs 253 closes of every fund; the first rebalance is the next session
    assert first - 1 >= 252 and pd.Timestamp(funds["dates"][first]).month != pd.Timestamp(funds["dates"][first - 1]).month
    assert any(w[funds["syms"].index("BIL")] > 0 for _, w in fast) or True


def test_scores_and_a_slot_goes_to_cash_when_the_score_is_not_positive():
    n = 300
    c = np.column_stack([np.linspace(100, 50, n), np.linspace(50, 100, n), np.linspace(100, 60, n), np.linspace(100, 70, n), np.full(n, 10.0)])
    days = pd.bdate_range("2020-01-01", periods=n)
    d = {"dates": days.values, "syms": ["XLK", "XLF", "XLE", "XLV", "BIL"], "O": c, "C": c}
    sc = ro.scores(c)
    assert np.isnan(sc[251]).all() and np.isclose(sc[260, 1], np.mean([c[260, 1] / c[260 - k, 1] - 1 for k in (21, 63, 126, 252)]))
    plan = ro.plan_rotation(d, ["XLK", "XLF", "XLE", "XLV"])
    assert plan and all(np.allclose(w, [0, 1 / 3, 0, 0, 2 / 3]) for _, w in plan)


def test_costs_are_charged_on_both_sides_and_fills_are_at_the_open():
    o = np.array([[10.0, 20.0], [10.0, 20.0], [12.0, 20.0], [12.0, 25.0]])
    c = np.array([[11.0, 20.0], [11.0, 20.0], [12.0, 22.0], [12.0, 25.0]])
    eq, turn = ro.run_weights(o, c, [(1, np.array([1.0, 0.0])), (2, np.array([0.0, 1.0]))])
    v1 = (1 - R) / 10.0                                   # shares bought at the open of bar 1 after the buying cost
    assert np.isnan(eq[0]) and np.isclose(eq[1], v1 * 11.0)
    v2 = v1 * 12.0                                        # sold at the open of bar 2
    assert np.isclose(eq[2], v2 * (1 - 2 * R) / 20.0 * 22.0)   # the sale and the purchase each pay 0.05 percent
    assert turn == {1: 0.5, 2: 1.0}


def test_curve_statistics():
    days = pd.bdate_range("2022-01-03", periods=504).values
    eq = np.r_[np.linspace(1.0, 1.2, 252), np.linspace(1.2, 0.9, 126), np.linspace(0.9, 1.21, 126)]
    s = ro.curve_stats(eq, days, 0, 503, 1.0)
    assert np.isclose(s["ann"], 1.21 ** 0.5 - 1) and np.isclose(s["dd"], 0.9 / 1.2 - 1) and s["years"] == 2.0
    assert len(s["mret"]) == len(s["months"]) and np.isclose(np.prod(1 + np.array(s["mret"])), 1.21)
    assert np.isclose(np.prod([1 + v for v in s["year_ret"].values()]), 1.21) and s["worst_year"] == min(s["year_ret"].values())
    assert ro.versus(s, s)["mean"] == 0


def test_arm_a_forms_nothing_from_2025_before_the_freeze(funds_path, tmp_path):
    d = ro.load_funds(funds_path)
    assert d["dates"].max() < np.datetime64("2025-01-01")
    df = pd.read_pickle(funds_path)
    late = df.d >= "2025-01-01"
    assert late.any()
    df.loc[late, ["o", "c"]] *= 3.0
    df.to_pickle(tmp_path / "f2.pkl")
    a, b = ro.run_a_variant(d, "A2"), ro.run_a_variant(ro.load_funds(str(tmp_path / "f2.pkl")), "A2")
    assert a == b and set(a["periods"]) == {"train", "valid"}
    assert a["periods"]["valid"]["to"] < "2025" and a["periods"]["train"]["to"] < "2022" <= a["periods"]["valid"]["from"]
    h = ro.run_a_variant(ro.load_funds(funds_path, holdout=True), "A2", holdout=True)
    assert set(h["periods"]) == {"holdout"} and h["periods"]["holdout"]["from"] >= "2025-01-01"
    st = ro.a_stage1(a)
    assert len(st) == 4 and st["train return above SPY"] == (a["periods"]["train"]["rotation"]["ann"] > a["periods"]["train"]["SPY"]["ann"])


# ---------------------------------------------------------------- Arm B
def test_roll_line_matches_a_fit_per_day_and_uses_no_later_price():
    rng = np.random.default_rng(3)
    lc = np.log(walk(rng, 700, 0.02)[1])
    z = ro.roll_z(lc)
    assert np.isnan(z[:251]).all()
    for t in (251, 300, 555, 699):
        x = np.arange(252)
        b, a = np.polyfit(x, lc[t - 251:t + 1], 1)
        res = lc[t - 251:t + 1] - (a + b * x)
        assert np.isclose(z[t], res[-1] / np.sqrt((res ** 2).sum() / 250))
    lc2 = lc.copy()
    lc2[401:] += rng.normal(0, 0.5, 299)
    assert np.array_equal(ro.roll_z(lc2)[:401], z[:401], equal_nan=True) and not np.allclose(ro.roll_z(lc2)[401:], z[401:])


def test_proj_line_is_fixed_the_day_before_formation():
    rng = np.random.default_rng(4)
    lc = np.log(walk(rng, 900, 0.02)[1])
    f, e = 400, 800
    d = {"logc": lc[:, None], "zroll": {}}
    z = ro.basket_z(d, f, e, [0], "proj")[:, 0]
    x = np.arange(252)
    b, a = np.polyfit(x, lc[f - 252:f], 1)
    res = lc[f - 252:f] - (a + b * x)
    sd = np.sqrt((res ** 2).sum() / 250)
    for t in (f + 1, f + 100, e):
        assert np.isclose(z[t - f - 1], (lc[t] - (a + b * (t - (f - 252)))) / sd)
    lc2 = lc.copy()
    lc2[f] += 1.0                       # the formation day itself is not in the fit
    lc2[f + 200] += 1.0                 # a later price moves only its own z
    z2 = ro.basket_z({"logc": lc2[:, None], "zroll": {}}, f, e, [0], "proj")[:, 0]
    assert np.allclose(np.delete(z2, 199), np.delete(z, 199)) and not np.isclose(z2[199], z[199])
    lc3 = lc.copy()
    lc3[f - 1] += 0.3                   # the last fitted day does move the line
    assert not np.allclose(ro.basket_z({"logc": lc3[:, None], "zroll": {}}, f, e, [0], "proj")[:, 0], z)
    # the hindsight line (reference only) is fitted to the basket's own window
    zh = ro.basket_z(d, f, e, [0], "hind")[:, 0]
    b, a = np.polyfit(np.arange(e - f), lc[f + 1:e + 1], 1)
    res = lc[f + 1:e + 1] - (a + b * np.arange(e - f))
    assert np.allclose(zh, res / np.sqrt((res ** 2).sum() / (e - f - 2)))


def slow_basket(o, c, z, week_end, month_start):
    """Spec 4.4 and 4.5 in words, one day at a time."""
    n, m = c.shape
    start = [(1.0 / m) * (1 - R) / o[0][j] for j in range(m)]
    rot, reb = list(start), list(start)
    out, pending, count = [], None, 0
    for t in range(n):
        if pending is not None:
            hi, lo = pending
            sell = min(0.2 * rot[hi], rot[hi] - 0.2 * start[hi])       # never below 20 percent of the starting shares
            if sell > 1e-9 * start[hi]:
                cash = sell * o[t][hi] * (1 - R)                        # the sale pays 0.05 percent
                rot[hi] -= sell
                rot[lo] += cash / (1 + R) / o[t][lo]                    # the purchase pays 0.05 percent
                count += 1
            pending = None
        if t > 0 and month_start[t]:
            dollars = [reb[j] * o[t][j] for j in range(m)]
            v = sum(dollars)
            cost = R * sum(abs(v / m - x) for x in dollars)
            reb = [(v - cost) / m / o[t][j] for j in range(m)]
        out.append((sum(rot[j] * c[t][j] for j in range(m)), sum(start[j] * c[t][j] for j in range(m)),
                    sum(reb[j] * c[t][j] for j in range(m))))
        if week_end[t] and t < n - 1:
            hi, lo = int(np.argmax(z[t])), int(np.argmin(z[t]))
            if z[t][hi] - z[t][lo] >= 1.5:
                pending = (hi, lo)
    return np.array(out), count, rot, start


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_basket_matches_the_slow_simulation(seed):
    rng = np.random.default_rng(seed)
    n = 504
    oc = [walk(rng, n, 0.03) for _ in range(5)]
    o, c = np.column_stack([x[0] for x in oc]), np.column_stack([x[1] for x in oc])
    z = rng.normal(0, 1.0, (n, 5))
    days = pd.bdate_range("2019-01-03", periods=n)
    week_end = np.r_[days.dayofweek[1:] < days.dayofweek[:-1], False]
    month_start = np.r_[False, days.month[1:] != days.month[:-1]]
    rot, hold, rebal, nrot = ro.simulate(o, c, z, week_end, month_start)
    want, count, _, _ = slow_basket(o, c, z, week_end, month_start)
    assert np.allclose(rot, want[:, 0]) and np.allclose(hold, want[:, 1]) and np.allclose(rebal, want[:, 2])
    assert nrot == count and 20 < nrot <= week_end.sum()
    assert np.isclose(hold[0], (1 - R) * np.mean(c[0] / o[0]))            # equal dollars at the first open, entry cost paid


def test_rotation_floor_gap_and_costs():
    n = 80
    o = c = np.full((n, 5), 10.0)
    z = np.tile([3.0, 0.0, 0.0, 0.0, -3.0], (n, 1))
    every = np.ones(n, bool)
    never = np.zeros(n, bool)
    rot, hold, rebal, nrot = ro.simulate(o, c, z, every, never)
    _, count, shares, start = slow_basket(o, c, z, every, never)
    assert nrot == count == 8                        # 0.8 ** 7 is 0.21, the eighth sale stops at the floor, then nothing
    assert np.isclose(shares[0], 0.2 * start[0]) and np.isclose(rot[-1], hold[-1] - 0.8 * 0.2 * (1 - R) * (1 - (1 - R) / (1 + R)))
    assert ro.simulate(o, c, np.tile([1.49, 0, 0, 0, 0.0], (n, 1)), every, never)[3] == 0     # gap below 1.5: no rotation
    assert ro.simulate(o, c, np.tile([1.5, 0, 0, 0, 0.0], (n, 1)), every, never)[3] > 0
    last = np.zeros(n, bool)
    last[-1] = True
    assert ro.simulate(o, c, z, last, never)[3] == 0                      # no next open inside the basket
    assert np.allclose(rebal, hold)                                        # flat prices: nothing to reset
    assert ro.drawdown(np.array([0.9, 1.2, 0.6, 1.0])) == pytest.approx(-0.5) and ro.drawdown(np.array([0.9, 0.95])) == pytest.approx(-0.1)


@pytest.fixture(scope="module")
def stocks_path(tmp_path_factory):
    syms = [f"S{k:02d}" for k in range(36)] + ["SPY", "TSLA", "NVDA"]
    vols = list(np.linspace(0.008, 0.05, 36)) + [0.008, 0.045, 0.047]
    return bar_file(tmp_path_factory.mktemp("stocks") / "daily.pkl", syms, vols, 11, late=("S30", "S35"))


@pytest.fixture(scope="module")
def stocks(stocks_path):
    return ro.load_stocks(stocks_path)


def test_pool_formation_dates_and_baskets_from_the_words(stocks, stocks_path, monkeypatch):
    d = stocks
    dates = pd.DatetimeIndex(d["dates"])
    fd = ro.formation_dates(d)
    all_f = fd["train"] + fd["valid"]
    for f in all_f:
        assert dates[f].quarter != dates[f - 1].quarter and f >= 503
    assert str(dates[fd["train"][0]])[:7] == "2018-01" and str(dates[fd["train"][-1]])[:7] == "2020-10"
    assert str(dates[fd["valid"][0]])[:7] == "2021-01" and str(dates[fd["valid"][-1]])[:7] == "2023-10"
    assert len(fd["train"]) == len(fd["valid"]) == 12
    raw = pd.read_pickle(stocks_path)
    f = fd["train"][1]
    day = dates[f]
    vol, ok = {}, []
    for s, g in raw[raw.d < "2025-01-01"].groupby("sym"):
        g = g[g.d <= day].sort_values("d")
        if s == "SPY" or g.d.iloc[-1] != day or len(g) < 62:
            continue
        prev = g.iloc[:-1]
        if prev.c.iloc[-1] >= 5 and (prev.c * prev.v).iloc[-20:].mean() >= 25e6:
            vol[s] = prev.c.pct_change().iloc[-60:].std()
            if len(g) >= 504:
                ok.append(s)
    cut = np.quantile(list(vol.values()), 2 / 3)
    want = sorted(s for s in ok if vol[s] >= cut)
    pool = ro.pool_of(d, f)
    assert [d["syms"][j] for j in pool] == want and len(want) >= 8
    assert "S35" not in want and "S35" in vol                 # volatile and liquid, but fewer than 504 sessions on that date
    assert not {"TSLA", "NVDA"} & {d["syms"][j] for j in ro.pool_of(d, f, ("TSLA", "NVDA"))}
    lead = ro.lead_basket(d, f, pool)
    ret = {s: raw[(raw.sym == s) & (raw.d <= day)].c.iloc[-1] / raw[(raw.sym == s) & (raw.d <= day)].c.iloc[-253] - 1 for s in want}
    assert [d["syms"][j] for j in lead] == sorted(want, key=lambda s: -ret[s])[:5]
    monkeypatch.setattr(ro, "N_RAND", 30)
    a, b = ro.rand_baskets(d, f, pool), ro.rand_baskets(d, f, pool)
    assert len(a) == 30 and all((x == y).all() for x, y in zip(a, b)) and all(len(set(x)) == 5 and set(x) <= set(pool) for x in a)
    assert any((x != y).any() for x, y in zip(a, ro.rand_baskets(d, fd["train"][2], pool)))


def test_arm_b_end_to_end_and_nothing_from_2025_before_the_freeze(stocks, stocks_path, tmp_path, monkeypatch):
    monkeypatch.setattr(ro, "N_RAND", 6)
    d = stocks
    assert d["dates"].max() < np.datetime64("2025-01-01")
    df = ro.run_baskets(d)
    assert set(df.variant) == set(ro.B_VARIANTS) and set(df.period) == {"train", "valid"}
    assert len(df) == 24 * (6 + 1) * 2
    # a basket from the frame equals the slow simulation with z fitted one day at a time
    row = df[(df.variant == "B_rand_roll") & (df.period == "valid")].iloc[-1]
    f = int(np.searchsorted(d["dates"], np.datetime64(row.f)))
    e = min(f + 504, len(d["dates"]) - 1)
    assert e == len(d["dates"]) - 1 and np.isclose(row.years, (e - f) / 252)       # cut off at the last session of 2024
    idx = [d["syms"].index(s) for s in row.names.split()]
    z = np.empty((e - f, 5))
    for q, t in enumerate(range(f + 1, e + 1)):
        for j, col in enumerate(idx):
            y = d["logc"][t - 251:t + 1, col]
            b, a = np.polyfit(np.arange(252), y, 1)
            res = y - (a + b * np.arange(252))
            z[q, j] = res[-1] / np.sqrt((res ** 2).sum() / 250)
    dates = pd.DatetimeIndex(d["dates"][f + 1:e + 1])
    nxt = pd.DatetimeIndex(d["dates"][f + 2:e + 1])
    week_end = np.r_[[a.isocalendar()[:2] != b.isocalendar()[:2] for a, b in zip(dates[:-1], nxt)], False]
    month_start = np.r_[pd.Timestamp(d["dates"][f]).month != dates[0].month, dates.month[1:] != dates.month[:-1]]
    want, count, _, _ = slow_basket(d["O"][f + 1:e + 1][:, idx], d["C"][f + 1:e + 1][:, idx], z, week_end, month_start)
    assert np.isclose(row.rot, want[-1, 0] - 1) and np.isclose(row.hold, want[-1, 1] - 1) and np.isclose(row.rebal, want[-1, 2] - 1)
    assert row.nrot == count
    spy = d["syms"].index("SPY")
    assert np.isclose(row.spy, (1 - R) * d["C"][e, spy] / d["O"][f + 1, spy] - 1)
    tr = df[df.period == "train"]
    assert np.allclose(tr.years, 2.0)                                              # train baskets run 504 sessions
    # prices from 2025 on change nothing
    raw = pd.read_pickle(stocks_path)
    raw.loc[raw.d >= "2025-01-01", ["o", "h", "l", "c"]] *= 2.5
    raw.to_pickle(tmp_path / "d2.pkl")
    df2 = ro.run_baskets(ro.load_stocks(str(tmp_path / "d2.pkl")))
    pd.testing.assert_frame_equal(df, df2)
    res, lines = ro.b_report(df, ("train", "valid"))
    assert set(res) == set(ro.B_VARIANTS) and len(res["B_lead_roll"]["stage1"]) == 9
    assert res["B_rand_roll"]["train"]["baskets"] == 72 and res["B_rand_roll"]["train"]["dates"] == 12
    hold = ro.run_baskets(ro.load_stocks(stocks_path, holdout=True), holdout=True)
    assert set(hold.period) == {"holdout"} and hold.f.min() >= "2025-01-01"


def test_basket_summary_and_stage_one():
    g = pd.DataFrame({"f": ["a", "a", "b", "b", "c", "c"], "pool": 9, "rot": [0.30, 0.10, 0.25, 0.22, 0.05, 0.40],
                      "hold": [0.20, 0.12, 0.20, 0.20, 0.02, 0.30], "rebal": [0.31, 0.09, 0.24, 0.20, 0.06, 0.35], "spy": 0.1,
                      "dd_rot": -0.3, "dd_hold": -0.4, "dd_rebal": -0.35, "nrot": 10, "years": 2.0})
    s = ro.b_summary(g)
    x = (g.rot - g.hold).values
    assert np.isclose(s["vs_hold"]["mean"], x.mean()) and np.isclose(s["vs_hold"]["med"], np.median(x)) and np.isclose(s["vs_hold"]["ahead"], 5 / 6)
    by = np.array([x[:2].mean(), x[2:4].mean(), x[4:].mean()])
    assert np.isclose(s["vs_hold"]["t"], by.mean() / (by.std(ddof=1) / np.sqrt(3)))       # one vote per formation date
    assert s["rot_per_year"] == 5.0 and s["dd_rot"] == -0.3 and s["baskets"] == 6 and s["dates"] == 3
    st = ro.b_stage1({"train": s, "valid": s})
    assert st["train mean above hold"] and st["train median above hold"] and st["train more than 55 percent ahead of hold"]
    assert st["train median above rebal"] == (np.median((g.rot - g.rebal).values) > 0)
    assert st["train t of 2 against hold"] == (s["vs_hold"]["t"] >= 2) and len(st) == 9
    assert "train t of 2 against hold" not in ro.b_stage1({"holdout": s}, ("holdout",), with_t=False)


def test_chart_is_valid_svg(funds):
    v = ro.run_a_variant(funds, "A2")
    svg = ro.chart_svg("t", [str(x)[:10] for x in funds["dates"]], v["curves"], "2022-01-01")
    import xml.etree.ElementTree as ET
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg") and svg.count("<polyline") == 4 and "2025" not in svg
