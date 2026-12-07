"""Signal blocks for the combination search. READ ONLY, offline: pure
functions of a bar series, no network, no database, no orders.

Spec: docs/design_signal-combination-search-spec-2026-12-04.md section 2.
Every function looks backwards only: the value on bar i uses bars 0..i.

Blocks
    2.1 ATR trend          atr_trend.indicator (reused, not copied)
    2.2 trend model        trend_model(c, setting)
    2.3 envelope           envelope(c)
    2.4 mean reversion     mr_line(c)
    2.5 mean rev. dots     mr_dots(line, threshold, suppress, side)
    2.6 adaptive trend     adaptive_trend(c)   (APPROXIMATE, our own block)

blocks(h, l, c) returns every event and state the search needs for one name.

4 hour bars (follow on task of 2026-12-07): blocks(h, l, c, four_hour=True).
One thing changes: the mean reversion line is normalised over 100 bars (spec
2.4). Every other constant is unchanged and counts 4 hour bars, INCLUDING the
adaptive trend: the task asked for lengths computed from daily bars and
applied from the day's last bar onward, but the vendor's own 4 hour export
(tests/fixtures/signal_blocks/TSLA_4H_default.csv) does not behave that way.
Its lengths change on every bar and follow the spec 2.6 formula on the 4 hour
closes themselves (state agreement 98.2 percent, 164 of 201 flips on the same
bar; the daily reading gives 91.2 percent and 38 of 201). So the formula is
applied to the 4 hour bars. adaptive_lengths_from_daily keeps the daily
reading for the test that records this comparison; the search does not use it.
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location("atr_trend", Path(__file__).with_name("atr_trend.py"))
at = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(at)

TREND_LENGTHS = {"very tight": (2, 9), "tight": (4, 16), "loose": (6, 28), "very loose": (13, 35)}
MR_THRESHOLD = {"aggressive": 0.20, "neutral": 0.25, "conservative": 0.30}
ENV_LEN, ENV_MULT = 100, 2.0
MR_FAST, MR_SLOW, MR_NORM = 5, 50, 250
MR_NORM_4H = 100
AD_YEAR = 252

# spec 6.1, in this order everywhere (bit k of an event mask is EVENTS[k])
EVENTS = ("mr_dot_n30", "mr_dot_a0", "env_breach", "atr_up", "tm_tight_up", "tm_loose_up", "ad_up")
STRETCH = (0, 1, 2)
TURN = (3, 4, 5, 6)
# spec 6.3, in this order everywhere
EXITS = ("atr", "tm_tight", "tm_loose", "ad")


def ema(c, length, seed=None, start=0):
    """Exponential average, alpha = 2 / (length + 1). length may be one number
    or one number per bar (the adaptive trend). Starts at bar `start` from
    `seed` (default: the close of that bar)."""
    c = np.asarray(c, float)
    n = len(c)
    out = np.full(n, np.nan)
    if start >= n:
        return out
    a = np.broadcast_to(2.0 / (np.asarray(length, float) + 1.0), (n,)).tolist()
    cl = c.tolist()
    p = float(cl[start] if seed is None else seed)
    out[start] = p
    for i in range(start + 1, n):
        p = p + a[i] * (cl[i] - p)
        out[i] = p
    return out


def cross(fast, slow):
    """state +1 when fast is above slow, -1 when not, 0 where either is missing.
    flip +1 on the bar the state turns up, -1 on the bar it turns down."""
    ok = ~(np.isnan(fast) | np.isnan(slow))
    state = np.where(ok, np.where(fast > slow, 1, -1), 0).astype(np.int8)
    flip = np.zeros(len(state), np.int8)
    ch = (state[1:] != state[:-1]) & (state[1:] != 0) & (state[:-1] != 0)
    flip[1:][ch] = state[1:][ch]
    return state, flip


def trend_model(c, setting="tight", seed=None):
    """Spec 2.2. Returns fast line, slow line, state, flip. seed (fast0, slow0)
    starts the lines from known values (acceptance tests)."""
    lf, ls = TREND_LENGTHS[setting]
    f = ema(c, lf, None if seed is None else seed[0])
    s = ema(c, ls, None if seed is None else seed[1])
    return (f, s) + cross(f, s)


def envelope(c, length=ENV_LEN, mult=ENV_MULT):
    """Spec 2.3. Simple average plus and minus mult population deviations."""
    c = pd.Series(np.asarray(c, float))
    mid = c.rolling(length).mean()
    sd = c.rolling(length).std(ddof=0)
    return (mid + mult * sd).values, (mid - mult * sd).values


def mr_line(c, fast=MR_FAST, slow=MR_SLOW, norm=MR_NORM):
    """Spec 2.4. norm is 250 on daily bars, 100 on 4 hour bars."""
    c = pd.Series(np.asarray(c, float))
    return ((c.rolling(fast).mean() - c.rolling(slow).mean()) / c.rolling(norm).std(ddof=0)).values


def mr_dots(line, threshold, suppress, side):
    """Spec 2.5. side +1 gives sell dots, side -1 gives buy dots."""
    v = (side * np.asarray(line, float)).tolist()
    out = np.zeros(len(v), bool)
    shown = []
    for i in range(2, len(v)):
        if not (v[i - 1] > threshold and v[i] < v[i - 1] and v[i - 1] >= v[i - 2]):
            continue
        k = len(shown) - 1
        ok = True
        while k >= 0 and i - shown[k] <= suppress:
            if v[shown[k]] >= v[i]:
                ok = False
                break
            k -= 1
        if ok:
            out[i] = True
            shown.append(i)
    return out


def deep_dots(line, side, level=1.5, threshold=MR_THRESHOLD["neutral"], suppress=30):
    """Analysis B of the 4 hour search: a neutral dot (suppression 30) whose
    line value on the dot bar is at or beyond level. side -1: buy dots at or
    below minus level. side +1: sell dots at or above plus level."""
    line = np.asarray(line, float)
    with np.errstate(invalid="ignore"):
        return mr_dots(line, threshold, suppress, side) & (side * line >= level)


def adaptive_lengths(c):
    """Spec 2.6 (APPROXIMATE). Fast and slow length per bar, daily bars."""
    c = pd.Series(np.asarray(c, float))
    ret = c / c.shift(AD_YEAR) - 1.0
    vol = (c / c.shift(1) - 1.0).rolling(AD_YEAR).std() * np.sqrt(float(AD_YEAR))
    fast = (7.83964 + 4.84157 * ret / vol - 0.19929 / vol).clip(2.0, 15.0)
    slow = (1.16042 * fast + 5.94875).clip(9.0, 35.0)
    return fast.values, slow.values


def adaptive_lengths_from_daily(c, day):
    """4 hour bars, NOT USED by the search (see the top of the file). The lengths of spec 2.6 from daily closes (the close of
    each day's last bar), applied from that day's last bar onward: the last
    bar of day D and every earlier bar of day D + 1 use the lengths of day D.
    Looks backwards only."""
    c = np.asarray(c, float)
    day = np.asarray(day)
    last = np.r_[day[1:] != day[:-1], True]
    lf_d, ls_d = adaptive_lengths(c[last])
    idx = np.cumsum(np.r_[True, day[1:] != day[:-1]]) - 1 - (~last)
    ok = idx >= 0
    lf = np.where(ok, lf_d[np.maximum(idx, 0)], np.nan)
    ls = np.where(ok, ls_d[np.maximum(idx, 0)], np.nan)
    return lf, ls


def adaptive_trend(c, seed=None, lengths=None):
    """Spec 2.6 (APPROXIMATE). Two exponential averages whose length changes
    each bar. Starts at the first bar where the lengths exist (one year in).
    seed (start, fast0, slow0) starts the lines from known values. lengths
    (fast, slow) per bar replace the daily formula (4 hour bars)."""
    lf, ls = adaptive_lengths(c) if lengths is None else lengths
    n = len(lf)
    ok = np.flatnonzero(~(np.isnan(lf) | np.isnan(ls)))
    if not len(ok):
        e = np.full(n, np.nan)
        return (e, e.copy()) + cross(e, e)
    start, f0, s0 = (int(ok[0]), None, None) if seed is None else seed
    start = max(start, int(ok[0]))
    lf = np.where(np.isnan(lf), 2.0, lf)       # holes (halted, flat year) fall back to the clip floor
    ls = np.where(np.isnan(ls), 9.0, ls)
    f = ema(c, lf, f0, start)
    s = ema(c, ls, s0, start)
    return (f, s) + cross(f, s)


def blocks(h, l, c, four_hour=False):
    """Everything the search needs for one name, from daily bars alone, or
    from 4 hour bars with four_hour=True (see the top of the file).

    Returns dict:
      long   bool array (n, 7): the events of spec 6.1 in EVENTS order
      short  bool array (n, 7): their mirror images (spec 6.5)
      state  int8 array (n, 4): +1 up, -1 down, 0 unknown, in EXITS order
      flip   int8 array (n, 4): +1 on the bar the state turns up, -1 down
      w      band half width of the ATR trend (1.26 times ATR 85)
    """
    c = np.asarray(c, float)
    n = len(c)
    ind = at.indicator(h, l, c)
    line = mr_line(c, norm=MR_NORM_4H if four_hour else MR_NORM)
    up, lo = envelope(c)
    _, _, st_t, fl_t = trend_model(c, "tight")
    _, _, st_l, fl_l = trend_model(c, "loose")
    _, _, st_a, fl_a = adaptive_trend(c)
    state = np.stack([ind["trend"], st_t, st_l, st_a], axis=1).astype(np.int8)
    flip = np.stack([ind["flip"], fl_t, fl_l, fl_a], axis=1).astype(np.int8)
    long = np.zeros((n, 7), bool)
    short = np.zeros((n, 7), bool)
    for ev, side in ((long, -1), (short, 1)):
        ev[:, 0] = mr_dots(line, MR_THRESHOLD["neutral"], 30, side)
        ev[:, 1] = mr_dots(line, MR_THRESHOLD["aggressive"], 0, side)
    long[:, 2] = c < lo
    short[:, 2] = c > up
    long[:, 3:] = flip == 1
    short[:, 3:] = flip == -1
    return {"long": long, "short": short, "state": state, "flip": flip, "w": ind["w"]}
