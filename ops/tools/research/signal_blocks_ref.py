"""Signal blocks: reference decode of four private TradingView indicators.
READ ONLY, offline, no network, no database. Written by the design chat on
2026-12-04 from "Export chart data" files; see
docs/design_signal-combination-search-spec-2026-12-04.md.

Usage:
    python ops/tools/research/signal_blocks_ref.py tests/fixtures/signal_blocks

Each export holds, in this column order: time, open, high, low, close, then
  trend model fast and slow line,
  envelope upper and lower line, four shape columns (unconfirmed buy,
    unconfirmed sell, confirmed buy, confirmed sell),
  adaptive trend fast and slow line,
  mean reversion line, sell dots, buy dots.
The script rebuilds what is decoded exactly from the OHLC columns alone and
reports the largest error and any missed or extra dots.

Settings per fixture file (the last word of the file name):
  default: trend "tight", mean reversion style "neutral", suppression 30
  A: trend "very tight", style "neutral",      suppression 0
  B: trend "loose",      style "aggressive",   suppression 30
  C: trend "very loose", style "conservative", suppression 30
"""
import glob
import os
import sys

import numpy as np
import pandas as pd

COLS = ["t", "o", "h", "l", "c", "tm_fast", "tm_slow", "env_up", "env_lo",
        "unc_buy", "unc_sell", "conf_buy", "conf_sell", "ad_fast", "ad_slow",
        "mr", "mr_sell", "mr_buy"]
TREND_LENGTHS = {"very tight": (2, 9), "tight": (4, 16), "loose": (6, 28), "very loose": (13, 35)}
# aggressive and neutral are exact; conservative is near 0.30 (2 extra dots in 75)
MR_THRESHOLD = {"aggressive": 0.20, "neutral": 0.25, "conservative": 0.30}
SETTINGS = {"default": ("tight", "neutral", 30), "A": ("very tight", "neutral", 0),
            "B": ("loose", "aggressive", 30), "C": ("very loose", "conservative", 30)}


def adaptive_lengths(c):
    """APPROXIMATION of the adaptive trend lengths (not exact). Fast length
    follows a one year Sharpe style ratio; slow length is an exact linear
    function of the fast one. Daily bars. Use the result per bar as the EMA
    length for that bar: alpha = 2 / (length + 1)."""
    ret = c / c.shift(252) - 1.0
    vol = (c / c.shift(1) - 1.0).rolling(252).std() * np.sqrt(252.0)
    fast = (7.83964 + 4.84157 * ret / vol - 0.19929 / vol).clip(2.0, 15.0)
    slow = (1.16042 * fast + 5.94875).clip(9.0, 35.0)
    return fast, slow


def ema_from(c, length, seed, start):
    """Exponential average, alpha 2 / (length + 1), started from a known value."""
    a = 2.0 / (length + 1.0)
    out = np.full(len(c), np.nan)
    out[start] = seed
    for i in range(start + 1, len(c)):
        out[i] = out[i - 1] + a * (c[i] - out[i - 1])
    return out


def envelope(c, length=100, mult=2.0):
    """Bollinger band: simple average plus and minus mult population deviations."""
    mid = c.rolling(length).mean()
    sd = c.rolling(length).std(ddof=0)
    return mid + mult * sd, mid - mult * sd


def mean_reversion_line(c, fast=5, slow=50, norm=250):
    """(SMA fast minus SMA slow) of the close, over the population standard
    deviation of the close across norm bars."""
    return (c.rolling(fast).mean() - c.rolling(slow).mean()) / c.rolling(norm).std(ddof=0)


def mean_reversion_dots(line, threshold, suppress, side):
    """side +1 gives sell dots (line high), side -1 gives buy dots (line low).
    A dot prints on bar i when bar i-1 was a local extreme beyond the
    threshold: v[i-1] > threshold, v[i] < v[i-1] and v[i-1] >= v[i-2].
    It is hidden if a dot of the same side that was shown in the previous
    `suppress` bars had a value at its own bar at least as extreme as this
    bar's value. Looks backwards only."""
    v = side * np.asarray(line, float)
    out = np.zeros(len(v), bool)
    shown = []
    for i in range(2, len(v)):
        if not (v[i - 1] > threshold and v[i] < v[i - 1] and v[i - 1] >= v[i - 2]):
            continue
        if all(v[i] > v[j] for j in shown if 0 < i - j <= suppress):
            out[i] = True
            shown.append(i)
    return out


def check(path):
    name = os.path.basename(path)[:-4]
    trend, style, suppress = SETTINGS[name.split("_")[-1]]
    d = pd.read_csv(path)
    d.columns = COLS
    c = d.c
    lf, ls = TREND_LENGTHS[trend]
    f = ema_from(c.values, lf, d.tm_fast.iloc[0], 0)
    s = ema_from(c.values, ls, d.tm_slow.iloc[0], 0)
    e_tm = max(np.nanmax(np.abs(f - d.tm_fast) / c), np.nanmax(np.abs(s - d.tm_slow) / c))
    up, lo = envelope(c)
    e_env = max(((up - d.env_up).abs() / c).max(), ((lo - d.env_lo).abs() / c).max())
    # the normalising window is 250 bars on daily charts and 100 on 4 hour charts
    line = mean_reversion_line(c, norm=100 if "_4H_" in name else 250)
    e_mr = (line - d.mr).abs().max()
    thr = MR_THRESHOLD[style]
    res = []
    for col, side in (("mr_sell", 1), ("mr_buy", -1)):
        # dots are checked on the exported line so a missing first 250 bars of
        # price history does not hide dots the vendor could compute
        mine = mean_reversion_dots(d.mr.values, thr, suppress, side)
        act = d[col].notna().values
        res.append((int(act.sum()), int((act & ~mine).sum()), int((mine & ~act).sum())))
    unc_ok = int(((d.unc_buy.notna()) & (c < d.env_lo)).sum()), int(d.unc_buy.notna().sum()), \
        int(((d.unc_sell.notna()) & (c > d.env_up)).sum()), int(d.unc_sell.notna().sum())
    print(f"{name:16s} trend lines {e_tm:.1e} | envelope {e_env:.1e} | mr line {e_mr:.1e} | "
          f"sell dots {res[0][0]} missed {res[0][1]} extra {res[0][2]} | "
          f"buy dots {res[1][0]} missed {res[1][1]} extra {res[1][2]} | "
          f"unconfirmed buys below band {unc_ok[0]}/{unc_ok[1]}, sells above band {unc_ok[2]}/{unc_ok[3]}")
    return res


if __name__ == "__main__":
    tot = [0, 0, 0]
    for p in sorted(glob.glob(os.path.join(sys.argv[1], "*.csv"))):
        for r in check(p):
            tot = [a + b for a, b in zip(tot, r)]
    print(f"TOTAL dots {tot[0]} missed {tot[1]} extra {tot[2]}")
