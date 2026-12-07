"""Combination search on 4 hour bars (follow on task of 2026-12-07): the 4 hour
blocks against the vendor's 4 hour export, the bar builder, and the same fast
engine against the slow bar by bar simulation with the 4 hour windows."""
import importlib.util
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "signal_blocks"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# own copies of the modules, so that switching to the 4 hour windows here cannot touch the daily tests
cs = _load("combo_search_4h", ROOT / "ops" / "tools" / "research" / "combo_search.py")
daily_tests = _load("daily_engine_tests", ROOT / "tests" / "unit" / "test_combo_search.py")
daily_tests.cs = cs
sb = cs.sb
COLS = ["t", "o", "h", "l", "c", "tm_fast", "tm_slow", "env_up", "env_lo", "unc_buy", "unc_sell",
        "conf_buy", "conf_sell", "ad_fast", "ad_slow", "mr", "mr_sell", "mr_buy"]


@pytest.fixture(scope="module")
def tsla():
    d = pd.read_csv(FIX / "TSLA_4H_default.csv")
    d.columns = COLS
    d["ts"] = pd.to_datetime(d.t.str[:19]) + pd.Timedelta(hours=1)        # the export is in Chicago time
    d["day"] = d.ts.dt.normalize()
    return d


@pytest.fixture(scope="module")
def four_hour(tsla, tmp_path_factory):
    """Switch this module's copy of the search to a 4 hour store and build two names on the fixture bars."""
    store = tmp_path_factory.mktemp("s") / "store.pkl"
    pickle.dump([], open(store, "wb"))
    json.dump(dict(cs.FOUR_HOUR, train=["2020-07-01", "2023-06-01"], valid=["2023-06-01", cs.HOLD_START]),
              open(str(store) + ".meta.json", "w"))
    cs.use_store(str(store))
    d = tsla
    rng = np.random.default_rng(3)
    st = d.ts.values.astype("datetime64[m]")
    so = 100 * np.exp(np.cumsum(rng.normal(0, 0.004, len(d))))
    sc = so * np.exp(rng.normal(0, 0.003, len(d)))
    out = {}
    for k, cut in (("A", 0), ("B", 700)):                 # B starts later, so its bars sit at other row numbers than SPY's
        x = d.iloc[cut:].reset_index(drop=True)
        liq = np.arange(len(x)) >= cs.WARMUP
        vol = liq & (rng.random(len(x)) < 0.7)
        out[k] = cs.make_name(k, x.day.values, x.o.values, x.h.values, x.l.values, x.c.values, liq, vol, st, so, sc,
                              ts=x.ts.values)
    return out, st, so


def test_the_export_has_two_bars_a_session_at_0930_and_1330_et(tsla):
    assert set(tsla.ts.dt.strftime("%H:%M")) == {"09:30", "13:30"}
    assert tsla.groupby("day").size().max() == 2


def test_session_bars_build_the_two_bars_and_one_on_an_early_close():
    # 30 minute bars in UTC for a normal winter day (13 bars from 14:30 UTC) and an early close (7 bars)
    t = [np.datetime64("2024-01-08T14:30") + np.timedelta64(30 * k, "m") for k in range(13)]
    t += [np.datetime64("2024-01-09T14:30") + np.timedelta64(30 * k, "m") for k in range(7)]
    t = np.array(t, "datetime64[ns]")
    o = np.arange(len(t), dtype=float) + 10
    start, day, bo, bh, bl, bc = sb.at.session_bars(t, o, o + 0.5, o - 0.5, o + 0.2, 240)
    assert [str(x)[:16] for x in start] == ["2024-01-08T09:30", "2024-01-08T13:30", "2024-01-09T09:30"]
    assert list(bo) == [10, 18, 23] and np.allclose(bc, [17.2, 22.2, 29.2])
    assert np.allclose(bh, [17.5, 22.5, 29.5]) and np.allclose(bl, [9.5, 17.5, 22.5])


def test_an_early_close_day_has_one_bar_without_the_after_hours_prints():
    days = pd.to_datetime(["2018-07-03", "2019-07-03", "2020-07-02", "2020-11-27", "2021-12-23", "2021-12-24",
                           "2024-12-24", "2025-11-28", "2025-11-27", "2022-07-01"])
    assert list(cs.early_close(days)) == [True, True, False, True, False, False, True, True, False, False]
    # Friday 28 November 2025 (winter time): 13 half hour bars from 14:30 UTC, the last six are after the close
    t = np.array([np.datetime64("2025-11-28T14:30") + np.timedelta64(30 * k, "m") for k in range(13)]
                 + [np.datetime64("2025-12-01T14:30") + np.timedelta64(30 * k, "m") for k in range(13)], "datetime64[ns]")
    o = np.arange(len(t), dtype=float) + 10
    g = pd.DataFrame({"t": t, "o": o, "h": o + 0.5, "l": o - 0.5, "c": o + 0.2})
    start, day, bo, bh, bl, bc = cs.four_hour_bars(g)
    assert [str(x)[:16] for x in start] == ["2025-11-28T09:30", "2025-12-01T09:30", "2025-12-01T13:30"]
    assert np.allclose(bc, [16.2, 30.2, 35.2]) and np.allclose(bo, [10, 23, 31])


def test_four_hour_blocks_use_the_100_bar_mean_reversion_line(tsla):
    d = tsla
    b = sb.blocks(d.h.values, d.l.values, d.c.values, four_hour=True)
    line = sb.mr_line(d.c.values, norm=100)
    assert np.allclose(line[100:], d.mr.values[100:], rtol=1e-9)
    for col, side in ((0, -1),):
        assert (b["long"][:, col] == sb.mr_dots(line, 0.25, 30, side)).all()
    assert (b["short"][:, 0] == sb.mr_dots(line, 0.25, 30, 1)).all()
    # the vendor's neutral dots after the warm up: at most the spec's one missed and two extra in the whole file
    W = 600
    for ours, theirs in ((b["long"][:, 0], d.mr_buy.notna().values), (b["short"][:, 0], d.mr_sell.notna().values)):
        assert (ours[W:] & ~theirs[W:]).sum() <= 1 and (theirs[W:] & ~ours[W:]).sum() <= 1
    daily = sb.blocks(d.h.values, d.l.values, d.c.values)
    assert (daily["flip"] == b["flip"]).all() and not (daily["long"][:, 0] == b["long"][:, 0]).all()


def test_adaptive_trend_on_four_hour_bars_follows_the_four_hour_closes_not_daily_lengths(tsla):
    """The task asked for daily lengths applied from the day's last bar. The vendor's export does not do that:
    its lengths change on every bar and fit the spec 2.6 formula on the 4 hour closes. Recorded here."""
    d = tsla
    c, W = d.c.values, 600
    vendor = np.where(d.ad_fast > d.ad_slow, 1, -1)
    implied = 2.0 / ((d.ad_fast.values[1:] - d.ad_fast.values[:-1]) / (c[1:] - d.ad_fast.values[:-1])) - 1.0
    last = np.r_[d.day.values[1:] != d.day.values[:-1], True]
    changes = np.abs(np.diff(implied[W:])) > 1e-4
    assert (changes & ~last[W + 2:]).sum() > 1000                  # the vendor's length also changes on first bars
    _, _, native, nflip = sb.adaptive_trend(c)
    _, _, daily, _ = sb.adaptive_trend(c, lengths=sb.adaptive_lengths_from_daily(c, d.day.values))
    assert (native[W:] == vendor[W:]).mean() >= 0.975
    assert (daily[W:] == vendor[W:]).mean() <= 0.93
    lf, _ = sb.adaptive_lengths(c)
    assert np.nanmedian(np.abs(lf[1200:] - np.r_[np.nan, implied][1200:])) < 0.25
    assert (sb.blocks(d.h.values, d.l.values, c, four_hour=True)["flip"][:, 3] == nflip).all()


def test_daily_lengths_reading_looks_backwards_only(tsla):
    d = tsla.iloc[:1500]
    lf, _ = sb.adaptive_lengths_from_daily(d.c.values, d.day.values)
    c2 = d.c.values.copy()
    c2[1000:] *= 1.5
    lf2, _ = sb.adaptive_lengths_from_daily(c2, d.day.values)
    assert np.allclose(lf[:1000], lf2[:1000], equal_nan=True)


def test_use_store_switches_windows_periods_and_shuffle(four_hour):
    assert cs.WINDOWS == (6, 10, 20, 40) and (cs.SHUFFLE_LO, cs.SHUFFLE_HI) == (120, 500)
    assert cs.TRAIN == ("2020-07-01", "2023-06-01") and cs.VALID == ("2023-06-01", "2025-01-01")
    assert cs.N_RULES == 5568 and "in 40" in cs.rule_name(cs.rule_id(0, 3, 0, 0))


def test_spy_is_matched_on_the_bar_start_time(four_hour):
    names, st, so = four_hour
    for nm in names.values():
        assert nm["ts"].dtype == np.dtype("datetime64[m]") and nm["t"].dtype == np.dtype("datetime64[D]")
        k = np.searchsorted(st, nm["ts"])
        assert (st[k] == nm["ts"]).all() and (nm["spo"] == so[k]).all()
    assert names["B"]["ts"][0] == st[700]


@pytest.mark.parametrize("side", [1, -1])
def test_fast_engine_matches_the_slow_simulation_on_four_hour_bars(four_hour, side):
    names, _, _ = four_hour
    rng = np.random.default_rng(12)
    total = 0
    for nm in names.values():
        rid, i, x, ret, ex = cs.name_trades(nm, side, nm["vol"])
        busy = np.unique(rid)
        assert len(busy) > 1000
        for r in np.r_[rng.choice(busy, 40, replace=False), rng.integers(0, cs.N_RULES, 10)]:
            want = daily_tests.slow(nm, side, nm["vol"], int(r))
            k = np.flatnonzero(rid == r)
            k = k[np.argsort(i[k])]
            assert [(int(a), int(b)) for a, b in zip(i[k], x[k])] == [(a, b) for a, b, _, _ in want], cs.rule_name(r)
            assert np.allclose(ret[k], [w[2] for w in want]) and np.allclose(ex[k], [w[3] for w in want])
            total += len(want)
    assert total > 300


def test_search_window_never_sees_a_four_hour_entry_on_or_after_the_holdout_start(four_hour):
    names, _, _ = four_hour
    nm = names["A"]
    rid, i, x, ret, ex = cs.name_trades(nm, 1, nm["vol"], before=cs.HOLD_START)
    assert len(i) and (nm["t"][i + 1] < np.datetime64(cs.HOLD_START)).all()
    full = cs.name_trades(nm, 1, nm["vol"])
    assert (nm["t"][full[1] + 1] >= np.datetime64(cs.HOLD_START)).any()


def test_random_reference_draws_names_eligible_on_the_same_bar(four_hour):
    names, _, _ = four_hour
    store = list(names.values())
    days, start, ni, bi = cs.date_index(store, "vol")
    assert days.dtype == np.dtype("datetime64[m]")
    for p in (5, len(days) // 2, len(days) - 2):
        for q in range(start[p], start[p + 1]):
            nm = store[ni[q]]
            assert nm["ts"][bi[q]] == days[p] and nm["vol"][bi[q]]
    sig = np.array([store[0]["ts"][np.flatnonzero(store[0]["vol"])[10]]])
    r, e = cs.reference(store, (days, start, ni, bi), 1, sig, [8], 1)
    assert len(r) == cs.REF_PER


# --------------------------------------------------------------------------
# Analysis B (deep pullback) and the reference rule
# --------------------------------------------------------------------------
csb = _load("combo_search_4h_b", ROOT / "ops" / "tools" / "research" / "combo_search.py")
b_tests = _load("b_engine_tests", ROOT / "tests" / "unit" / "test_combo_search.py")
b_tests.cs = csb


@pytest.fixture(scope="module")
def analysis_b(four_hour, tmp_path_factory):
    names, _, _ = four_hour
    d = tmp_path_factory.mktemp("b")
    src, out = str(d / "a.pkl"), str(d / "b.pkl")
    pickle.dump(list(names.values()), open(src, "wb"))
    json.dump(dict(cs.FOUR_HOUR, train=["2020-07-01", "2023-06-01"], valid=["2023-06-01", cs.HOLD_START]),
              open(src + ".meta.json", "w"))
    csb.build_store_deep(src, out)
    csb.use_store(out)
    return pickle.load(open(out, "rb")), list(names.values())


def test_deep_dot_is_a_neutral_dot_at_or_beyond_one_and_a_half(tsla):
    line = sb.mr_line(tsla.c.values, norm=100)
    for side in (-1, 1):
        dots = sb.mr_dots(line, 0.25, 30, side)
        deep = sb.deep_dots(line, side)
        assert deep.sum() > 5 and not (deep & ~dots).any()
        assert (side * line[deep] >= 1.5).all() and (side * line[dots & ~deep] < 1.5).all()
    # the vendor's own plotted buy dots at or below minus 1.5, after the warm up
    theirs = tsla.mr_buy.notna().values & (tsla.mr.values <= -1.5)
    assert (sb.deep_dots(line, -1)[600:] == theirs[600:]).mean() > 0.999


def test_analysis_b_has_896_rules_with_only_the_deep_dot_as_stretch(analysis_b):
    assert len(csb.COLS) == 28 and csb.n_rules() == 896 and (csb.MIN_TRAIN, csb.MIN_VALID) == (150, 50)
    for k in csb.COLS:
        s, kk = csb.SK[k]
        assert 0 in s and not {1, 2} & set(s) and set(s) & set(sb.TURN) and 2 <= kk <= len(s)
    assert csb.rule_name(csb.rule_id(csb.COLS[0], 0, 0, 0)).startswith("mr_dot_deep+")
    assert cs.COLS is None and cs.MIN_TRAIN == 300 and cs.EVENT_NAMES[0] == "mr_dot_n30"     # analysis A untouched


def test_analysis_b_store_changes_the_stretch_events_and_nothing_else(analysis_b):
    b, a = analysis_b
    for nb, na in zip(b, a):
        line = sb.mr_line(na["c"], norm=100)
        for side in (1, -1):
            assert (nb["ev"][side][:, 0] == (na["ev"][side][:, 0] & (line <= -1.5 if side == 1 else line >= 1.5))).all()
            assert not nb["ev"][side][:, 1:3].any() and (nb["ev"][side][:, 3:] == na["ev"][side][:, 3:]).all()
        assert (nb["state"] == na["state"]).all() and (nb["vol"] == na["vol"]).all() and (nb["o"] == na["o"]).all()


@pytest.mark.parametrize("side", [1, -1])
def test_analysis_b_engine_matches_the_slow_simulation(analysis_b, side):
    b, _ = analysis_b
    rng = np.random.default_rng(13)
    total = 0
    for nm in b:
        rid, i, x, ret, ex = csb.name_trades(nm, side, nm["vol"], cols=csb.COLS)
        assert set(csb.rule_parts(int(r))[0] for r in np.unique(rid)) <= set(csb.COLS)
        ids = [csb.rule_id(k, wi, e, st) for k in csb.COLS for wi in range(4) for e in range(4) for st in (0, 1)]
        for r in rng.choice(ids, 60, replace=False):
            want = b_tests.slow(nm, side, nm["vol"], int(r))
            k = np.flatnonzero(rid == r)
            k = k[np.argsort(i[k])]
            assert [(int(p), int(q)) for p, q in zip(i[k], x[k])] == [(p, q) for p, q, _, _ in want], csb.rule_name(r)
            assert np.allclose(ret[k], [w[2] for w in want])
            total += len(want)
    assert total > 20


def test_reference_rule_reproduces_the_design_chat_figures_on_the_vendor_signals(tsla):
    """Displayed Buy (wait 20) with a buy dot on bars i - 19 .. i, entry next open, exit at the open after the
    next displayed Sell, closed trades, July 2023 on: A 16 trades median +9.0 percent, B 7 trades median +8.6."""
    a = pd.read_csv(ROOT / "tests" / "fixtures" / "atr_trend" / "TSLA_4H_medium.csv")
    d = tsla.iloc[len(tsla) - len(a):].reset_index(drop=True)
    assert (d.t.values == a.time.values).all()
    buy, sell, o = a.Buy.values > 0, a.Sell.values > 0, a.open.values
    for dot, n_want, med_want in ((d.mr_buy.notna().values, 16, 9.0), (d.mr_buy.notna().values & (d.mr.values <= -1.5), 7, 8.6)):
        r = []
        for i in np.flatnonzero(buy):
            js = np.flatnonzero(sell[i + 1:])
            if dot[max(i - 19, 0):i + 1].any() and len(js) and i + js[0] + 2 < len(a):
                r.append(o[i + js[0] + 2] / o[i + 1] - 1)
        assert len(r) == n_want and abs(100 * np.median(r) - med_want) < 0.06


def test_reference_rule_engine_fills_at_the_next_open_and_exits_after_the_next_sell(four_hour):
    names, _, _ = four_hour
    nm = names["A"]
    i, x, ret, ex = cs.atr_dot_trades(nm, False, nm["liq"])
    acc = sb.at.accept(sb.at.indicator(nm["h"], nm["l"], nm["c"])["flip"], 20)
    dot = sb.mr_dots(sb.mr_line(nm["c"], norm=100), 0.25, 30, -1)
    assert len(i) > 10
    for a_, b_, r in zip(i, x, ret):
        assert acc[a_] == 1 and dot[a_ - 19:a_ + 1].any() and nm["liq"][a_]
        sells = np.flatnonzero(acc[a_ + 1:] == -1)
        if len(sells) and a_ + sells[0] + 2 < nm["n"]:
            assert b_ == a_ + sells[0] + 2 and np.isclose(r, nm["o"][b_] / nm["o"][a_ + 1] - 1 - cs.COST)
    deep = cs.atr_dot_trades(nm, True, nm["liq"])[0]
    assert 0 < len(deep) < len(i) and set(deep) <= set(i)
    assert (nm["t"][cs.atr_dot_trades(nm, False, nm["liq"], before=cs.HOLD_START)[0] + 1] < np.datetime64(cs.HOLD_START)).all()
