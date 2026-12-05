"""Signal blocks: acceptance tests (combination search spec sections 3 and 10)
against the eight TradingView "Export chart data" files in
tests/fixtures/signal_blocks. Everything is rebuilt from the OHLC columns.

The exports carry no history before their first bar, so the trend model lines
are started from the first plotted value, and the dots are also checked on the
exported line (the vendor could compute dots in the first 250 bars, we cannot).
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "signal_blocks"
_spec = importlib.util.spec_from_file_location("signal_blocks", ROOT / "ops" / "tools" / "research" / "signal_blocks.py")
sb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sb)

COLS = ["t", "o", "h", "l", "c", "tm_fast", "tm_slow", "env_up", "env_lo", "unc_buy", "unc_sell",
        "conf_buy", "conf_sell", "ad_fast", "ad_slow", "mr", "mr_sell", "mr_buy"]
SETTINGS = {"default": ("tight", "neutral", 30), "A": ("very tight", "neutral", 0),
            "B": ("loose", "aggressive", 30), "C": ("very loose", "conservative", 30)}
FILES = ["AAPL_1D_default", "NVDA_1D_default", "SPY_1D_default", "TSLA_1D_A", "TSLA_1D_B", "TSLA_1D_C",
         "TSLA_1D_default", "TSLA_4H_default"]
DAILY = [f for f in FILES if "_1D_" in f]
# (sell dots, missed, extra), (buy dots, missed, extra): spec section 3
DOTS = {"AAPL_1D_default": ((64, 0, 0), (36, 0, 0)), "NVDA_1D_default": ((58, 0, 0), (33, 0, 0)),
        "SPY_1D_default": ((72, 0, 0), (34, 0, 0)), "TSLA_1D_A": ((103, 0, 0), (79, 0, 0)),
        "TSLA_1D_B": ((53, 0, 0), (35, 0, 0)), "TSLA_1D_C": ((42, 0, 0), (33, 0, 2)),
        "TSLA_1D_default": ((51, 0, 0), (36, 0, 0)), "TSLA_4H_default": ((113, 1, 1), (108, 0, 1))}
WARM = 600


def load(name):
    d = pd.read_csv(FIX / f"{name}.csv")
    d.columns = COLS
    return d


@pytest.mark.parametrize("name", FILES)
def test_trend_model_lines(name):
    d = load(name)
    f, s, state, _ = sb.trend_model(d.c.values, SETTINGS[name.split("_")[-1]][0],
                                    seed=(d.tm_fast.iloc[0], d.tm_slow.iloc[0]))
    assert np.max(np.abs(f - d.tm_fast.values) / d.c.values) < 1e-12
    assert np.max(np.abs(s - d.tm_slow.values) / d.c.values) < 1e-12
    assert (state == np.where(d.tm_fast > d.tm_slow, 1, -1)).all()


@pytest.mark.parametrize("name", FILES)
def test_envelope(name):
    d = load(name)
    up, lo = sb.envelope(d.c.values)
    assert np.nanmax(np.abs(up - d.env_up.values) / d.c.values) < 1e-11
    assert np.nanmax(np.abs(lo - d.env_lo.values) / d.c.values) < 1e-11
    assert not np.isnan(up[sb.ENV_LEN - 1:]).any()


@pytest.mark.parametrize("name", FILES)
def test_mean_reversion_line(name):
    d = load(name)
    norm = 100 if "_4H_" in name else 250
    line = sb.mr_line(d.c.values, norm=norm)
    assert np.nanmax(np.abs(line - d.mr.values)) < 1e-11
    assert not np.isnan(line[norm - 1:]).any()


@pytest.mark.parametrize("name", FILES)
def test_mean_reversion_dots_on_the_exported_line(name):
    d = load(name)
    _, style, suppress = SETTINGS[name.split("_")[-1]]
    got = []
    for col, side in (("mr_sell", 1), ("mr_buy", -1)):
        mine = sb.mr_dots(d.mr.values, sb.MR_THRESHOLD[style], suppress, side)
        act = d[col].notna().values
        got.append((int(act.sum()), int((act & ~mine).sum()), int((mine & ~act).sum())))
    assert tuple(got) == DOTS[name]


def test_dot_totals_are_950_with_1_missed_and_4_extra():
    tot = np.sum([list(a) for pair in DOTS.values() for a in pair], axis=0)
    assert list(tot) == [950, 1, 4]


@pytest.mark.parametrize("name", [f for f in DAILY if not f.endswith("_C")])
def test_dots_from_ohlc_alone_match_after_the_warm_up(name):
    """The study's case: no exported line, only prices. After the warm up the dots are the vendor's.
    (Suppression looks back 30 bars, so the comparison starts 30 bars after the line exists.)"""
    d = load(name)
    _, style, suppress = SETTINGS[name.split("_")[-1]]
    line = sb.mr_line(d.c.values)
    for col, side in (("mr_sell", 1), ("mr_buy", -1)):
        mine = sb.mr_dots(line, sb.MR_THRESHOLD[style], suppress, side)
        assert (mine[WARM:] == d[col].notna().values[WARM:]).all()


def test_unconfirmed_triangles_sit_only_outside_the_band():
    total = 0
    for name in FILES:
        d = load(name)
        up, lo = sb.envelope(d.c.values)
        # the first 99 bars have no band of our own: use the exported one there
        up = np.where(np.isnan(up), d.env_up.values, up); lo = np.where(np.isnan(lo), d.env_lo.values, lo)
        b, s = d.unc_buy.notna().values, d.unc_sell.notna().values
        assert (d.c.values[b] < lo[b]).all() and (d.c.values[s] > up[s]).all()
        total += int(b.sum() + s.sum())
    assert total == 337            # every triangle in the eight files


@pytest.mark.parametrize("name", DAILY)
def test_adaptive_trend_is_a_close_approximation(name):
    """Spec 2.6: not vendor exact. State agrees on 96 to 99 percent of days after the warm up."""
    d = load(name)
    f, s, state, _ = sb.adaptive_trend(d.c.values)
    vendor = np.where(d.ad_fast > d.ad_slow, 1, -1)
    assert (state[WARM:] == vendor[WARM:]).mean() >= 0.96
    lf, ls = sb.adaptive_lengths(d.c.values)
    ok = ~np.isnan(lf)
    assert lf[ok].min() >= 2 and lf[ok].max() <= 15 and ls[ok].min() >= 9 and ls[ok].max() <= 35


def test_ema_and_cross():
    c = np.array([10.0, 11, 12, 11, 9, 8, 9, 12, 14])
    e = sb.ema(c, 3)
    assert e[0] == 10 and e[1] == pytest.approx(10.5) and e[2] == pytest.approx(11.25)
    var = sb.ema(c, np.full(len(c), 3.0))
    assert np.allclose(e, var)
    state, flip = sb.cross(sb.ema(c, 1), sb.ema(c, 3))
    assert list(state[1:4]) == [1, 1, -1] and flip[3] == -1 and flip[2] == 0 and flip[7] == 1


def test_mr_dots_rule_and_suppression():
    line = np.zeros(80)
    line[[10, 20, 50]] = [-0.40, -0.30, -0.28]        # three troughs beyond the neutral threshold
    assert list(np.flatnonzero(sb.mr_dots(line, 0.25, 0, -1))) == [11, 21, 51]
    # with suppression 30 a dot is hidden when a shown dot in the last 30 bars was at least as extreme
    line2 = line.copy(); line2[11], line2[21], line2[51] = -0.20, -0.22, -0.23
    assert list(np.flatnonzero(sb.mr_dots(line2, 0.25, 30, -1))) == [11, 21, 51]
    line3 = line.copy(); line3[11], line3[21] = -0.24, -0.10
    assert list(np.flatnonzero(sb.mr_dots(line3, 0.25, 30, -1))) == [11, 51]
    assert not sb.mr_dots(line, 0.25, 0, 1).any()


def test_blocks_events_look_backwards_only():
    """Cutting the series short must not change any event or state on the bars that remain."""
    d = load("TSLA_1D_default")
    h, l, c = d.h.values, d.l.values, d.c.values
    full = sb.blocks(h, l, c)
    cut = sb.blocks(h[:1500], l[:1500], c[:1500])
    for k in ("long", "short", "state", "flip"):
        assert (full[k][:1500] == cut[k]).all(), k
    assert full["long"].shape == (len(c), 7) and full["state"].shape == (len(c), 4)
    assert (full["long"][:, 2] == (c < sb.envelope(c)[1])).all()
    assert not (full["long"][:, 3:] & full["short"][:, 3:]).any()
