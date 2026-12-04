"""ATR trend flip research study: acceptance tests (spec 7.1) against the eight
TradingView "Export chart data" files in tests/fixtures/atr_trend.

The exports carry no history before their first bar, so the band state is
seeded from the plotted lines at the first bar where it can be read, and the
position of the last accepted flip before the file is fitted (spec section 3).
Everything after that comes from the OHLC columns alone.
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "atr_trend"
_spec = importlib.util.spec_from_file_location("atr_trend", ROOT / "ops" / "tools" / "research" / "atr_trend.py")
at = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(at)

COLS = ["t", "o", "h", "l", "c", "p1", "p2", "buy", "sell", "L6", "L5", "L4", "L3", "L2", "L1", "L0"]
START = "2021-01-04"
EXPECTED = {"TSLA_1D_none": 171, "TSLA_1D_low": 79, "TSLA_1D_medium": 51, "TSLA_1D_high": 31,
            "TSLA_4H_medium": 59, "TSLA_1H_medium": 60, "NVDA_1D_medium": 50, "AAPL_1D_medium": 50}


def load(name):
    d = pd.read_csv(FIX / f"{name}.csv")
    d.columns = COLS
    return d


def seeded(d):
    """Initial state read from the plotted lines (spec section 3)."""
    c = d.c.values
    hi = d[["p1", "p2"]].max(axis=1).values
    lo = d[["p1", "p2"]].min(axis=1).values
    raw_u = np.r_[np.nan, (hi[1:] - (1 - at.SMOOTH) * hi[:-1]) / at.SMOOTH]
    raw_l = np.r_[np.nan, (lo[1:] - (1 - at.SMOOTH) * lo[:-1]) / at.SMOOTH]
    s = next(i for i in range(2, len(d))
             if abs(raw_l[i] - raw_l[i - 1]) > 1e-6 * c[i] and c[i] > raw_l[i]
             or abs(raw_u[i] - raw_u[i - 1]) > 1e-6 * c[i] and raw_u[i] > c[i])
    moved_l = abs(raw_l[s] - raw_l[s - 1]) > 1e-6 * c[s]
    w0 = (c[s] - raw_l[s]) if moved_l else (raw_u[s] - c[s])
    trend0 = 1 if d.p2.iloc[s] > d.p1.iloc[s] else -1
    ind = at.indicator(d.h.values, d.l.values, c, init=(s, w0, raw_u[s], raw_l[s], trend0))
    return s, hi, lo, ind


def best_fit(d, s, flip, wait):
    dates = d.t.astype(str).values
    actual = (d.buy - d.sell).values
    intraday = "T" in dates[0]
    best = None
    for seed in range(-wait - 1, s + 1):
        pred = at.displayed(at.accept(flip, wait, seed), dates, START, held=intraday)
        if intraday and actual[0] != 0:          # a signal on the first exported bar cannot be rebuilt
            pred = at.displayed(at.accept(flip, wait, 0), dates, START, held=True)
            pred[0] = actual[0]
        miss = int(((actual != 0) & (pred != actual)).sum())
        extra = int(((pred != 0) & (pred != actual)).sum())
        if best is None or miss + extra < best[0] + best[1]:
            best = (miss, extra, pred)
    return actual, best


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_every_buy_and_sell_flag_is_reproduced(name):
    d = load(name)
    s, _, _, ind = seeded(d)
    actual, (miss, extra, _) = best_fit(d, s, ind["flip"], at.WAIT[name.split("_")[-1]])
    assert int((actual != 0).sum()) == EXPECTED[name]
    assert (miss, extra) == (0, 0)


def test_total_is_551_signals():
    assert sum(EXPECTED.values()) == 551


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_plotted_lines_are_reproduced(name):
    d = load(name)
    s, hi, lo, ind = seeded(d)
    su, sl = at.cloud(ind["upper"], ind["lower"], s, hi[s], lo[s])
    err = np.fmax(np.abs(su - hi), np.abs(sl - lo))[s + 1:] / d.c.values[s + 1:]
    # TSLA and AAPL daily: a few bars in early 2020 where the smoothed lines cross (spec section 3)
    assert int((err > 1e-9).sum()) <= 3


def test_vendor_table_is_reproduced_from_our_signals_with_the_look_ahead_fill():
    """Spec 5.2 and acceptance test 2: TSLA daily Medium, 30 percent of cash per buy, each sell closes
    the oldest lot, fill at the OPEN OF THE SIGNAL BAR (the vendor's look ahead)."""
    d = load("TSLA_1D_medium")
    s, _, _, ind = seeded(d)
    _, (_, _, pred) = best_fit(d, s, ind["flip"], 20)
    keep = (d.t.astype(str) >= START).values
    act, o = pred[keep], d.o.values[keep]
    cash, lots, nb, ns, wins = 100000.0, [], 0, 0, 0
    for i in np.flatnonzero(act):
        if act[i] == 1:
            q = 0.30 * cash / o[i]
            cash -= q * o[i]; lots.append((q, o[i])); nb += 1
        elif lots:
            q, cost = lots.pop(0)
            cash += q * o[i]; ns += 1; wins += o[i] > cost
    assert (nb, ns) == (26, 23)
    assert round(100.0 * wins / ns, 2) == 69.57
    assert abs(cash - 95823) <= 5


def test_default_seed_washes_out_after_the_warm_up():
    """With no plotted lines to seed from (the study's case), the trend state after 600 bars of warm up
    matches the state seeded from the vendor's own lines (spec 4.2)."""
    for name in ("TSLA_1D_medium", "NVDA_1D_medium", "AAPL_1D_medium"):
        d = load(name)
        _, _, _, ref = seeded(d)
        own = at.indicator(d.h.values, d.l.values, d.c.values)
        agree = (own["trend"][at.WARMUP:] == ref["trend"][at.WARMUP:]).mean()
        assert agree >= 0.99, (name, agree)


def test_accept_needs_more_than_wait_bars_between_signals():
    flip = np.zeros(100, np.int8)
    flip[[5, 15, 25, 26, 47, 60]] = [1, -1, 1, -1, 1, -1]
    assert list(np.flatnonzero(at.accept(flip, 0))) == [5, 15, 25, 26, 47, 60]
    assert list(np.flatnonzero(at.accept(flip, 20))) == [5, 26, 47]
    assert list(np.flatnonzero(at.accept(flip, 20, seed=0))) == [25, 47]


def test_trades_fill_at_the_open_after_the_signal_bar_never_on_it():
    n = 12
    t = pd.date_range("2026-01-05", periods=n, freq="B").values
    o = np.arange(100.0, 100.0 + n); c = o + 0.5; h = c + 1; l = o - 1
    acc = np.zeros(n, np.int8); acc[3] = 1; acc[7] = -1
    spy = at.Spy(t, np.full(n, 400.0), np.full(n, 400.0))
    rows = at.trades_for("X", "t", t, o, h, l, c, acc, np.ones(n, bool), np.full(n, 5e7), spy, sides=(1,))
    assert len(rows) == 1
    r = dict(zip(at.TRADE_COLS, rows[0]))
    assert r["px_in"] == o[4] and r["px_out"] == o[8] and r["hold"] == 4
    assert r["ret"] == pytest.approx(o[8] / o[4] - 1 - at.COST) and r["ex"] == pytest.approx(r["ret"])


def test_session_bars_are_anchored_at_0930_et():
    day = pd.Timestamp("2026-06-01 13:30", tz="UTC")              # 09:30 ET
    t = pd.date_range(day - pd.Timedelta(hours=1), periods=17, freq="30min").tz_localize(None).values
    px = np.arange(17.0) + 10
    st, _, o, h, l, c = at.session_bars(t, px, px + 1, px - 1, px + 0.5, 60)
    assert len(o) == 7 and str(st[0])[11:16] == "09:30" and str(st[-1])[11:16] == "15:30"
    assert o[0] == px[2] and c[0] == px[3] + 0.5 and c[-1] == px[14] + 0.5
    st4, _, o4, _, _, c4 = at.session_bars(t, px, px + 1, px - 1, px + 0.5, 240)
    assert [str(x)[11:16] for x in st4] == ["09:30", "13:30"] and c4[0] == px[9] + 0.5 and o4[1] == px[10]
