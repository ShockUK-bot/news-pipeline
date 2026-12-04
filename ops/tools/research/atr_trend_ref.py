"""ATR trend flip: reference decode of a private TradingView indicator.
READ ONLY, offline, no network, no database. Written by the design chat on
2026-12-04 from eight "Export chart data" files; see
docs/design_atr-trend-lane-spec-2026-12-04.md.

Usage:
    python ops/tools/research/atr_trend_ref.py tests/fixtures/atr_trend

It (1) rebuilds the two plotted lines and every Buy and Sell flag from the
OHLC columns of each export and reports misses, and (2) reproduces the
indicator's own back test table for TSLA daily Medium, with the fill at the
signal bar's open (as TradingView does, which is look ahead) and at the next
bar's open (honest).

This file is a reference for the rules, not the study. The study in section 7
of the spec is to be built separately on Alpaca bars.
"""
import glob
import os
import sys

import numpy as np
import pandas as pd

ATR_LEN = 85          # Wilder smoothing length
ATR_MULT = 1.26       # band half width in ATRs
SMOOTH = 2.0 / 11.0   # 10 bar EMA on the plotted lines (display only)
WAIT = {"none": 0, "low": 10, "medium": 20, "high": 40}
START = "2021-01-04"  # back test start date set in the indicator
COLS = ["t", "o", "h", "l", "c", "p1", "p2", "buy", "sell",
        "L6", "L5", "L4", "L3", "L2", "L1", "L0"]


def true_range(h, l, c):
    pc = np.r_[np.nan, c[:-1]]
    return np.fmax(h - l, np.fmax(np.abs(h - pc), np.abs(l - pc)))


def bands_and_trend(c, w, upper0, lower0, trend0, start):
    """Spec 2.2 and 2.3. w is the band half width per bar."""
    n = len(c)
    upper = np.full(n, np.nan)
    lower = np.full(n, np.nan)
    trend = np.zeros(n, int)
    upper[start], lower[start], trend[start] = upper0, lower0, trend0
    for i in range(start + 1, n):
        u, lo = c[i] + w[i], c[i] - w[i]
        upper[i] = u if (u < upper[i - 1] or c[i - 1] > upper[i - 1]) else upper[i - 1]
        lower[i] = lo if (lo > lower[i - 1] or c[i - 1] < lower[i - 1]) else lower[i - 1]
        if trend[i - 1] == 1:
            trend[i] = -1 if c[i] < lower[i - 1] else 1
        else:
            trend[i] = 1 if c[i] > upper[i - 1] else -1
    return upper, lower, trend


def signals(flip, dates, wait, seed, held, start_date=START):
    """Spec 2.4. flip is +1, -1 or 0 per bar. seed is the index of the last
    accepted flip before the data (unknown, fitted)."""
    out = np.zeros(len(flip), int)
    last = seed
    for i in np.flatnonzero(flip):
        if i - last > wait:
            last = i
            if dates[i][:10] >= start_date:
                if flip[i] > 0:
                    held = True
                    out[i] = 1
                elif held:
                    out[i] = -1
    return out


def decode(path):
    d = pd.read_csv(path)
    d.columns = COLS
    c = d.c.values
    tr = true_range(d.h.values, d.l.values, c)
    # The export does not carry history before its first bar, so the ATR and
    # band state are seeded from the plotted lines at bar 1 and 2, then run
    # forward from price alone.
    hi = d[["p1", "p2"]].max(axis=1).values
    lo = d[["p1", "p2"]].min(axis=1).values
    raw_u = np.r_[np.nan, (hi[1:] - (1 - SMOOTH) * hi[:-1]) / SMOOTH]
    raw_l = np.r_[np.nan, (lo[1:] - (1 - SMOOTH) * lo[:-1]) / SMOOTH]
    s = next(i for i in range(2, len(d))
             if abs(raw_l[i] - raw_l[i - 1]) > 1e-6 * c[i] and c[i] > raw_l[i]
             or abs(raw_u[i] - raw_u[i - 1]) > 1e-6 * c[i] and raw_u[i] > c[i])
    w = np.full(len(d), np.nan)
    moved_l = abs(raw_l[s] - raw_l[s - 1]) > 1e-6 * c[s]
    w[s] = (c[s] - raw_l[s]) if moved_l else (raw_u[s] - c[s])
    for i in range(s + 1, len(d)):
        w[i] = w[i - 1] + (ATR_MULT * tr[i] - w[i - 1]) / ATR_LEN
    trend0 = 1 if d.p2.iloc[s] > d.p1.iloc[s] else -1
    upper, lower, trend = bands_and_trend(c, w, raw_u[s], raw_l[s], trend0, s)
    su, sl = np.full(len(d), np.nan), np.full(len(d), np.nan)
    su[s], sl[s] = hi[s], lo[s]
    for i in range(s + 1, len(d)):
        su[i] = su[i - 1] + (upper[i] - su[i - 1]) * SMOOTH
        sl[i] = sl[i - 1] + (lower[i] - sl[i - 1]) * SMOOTH
    line_err = np.fmax(np.abs(su - hi), np.abs(sl - lo))[s + 1:] / c[s + 1:]
    flip = np.r_[0, np.sign(np.diff(trend))].astype(int)
    flip[:s + 1] = 0
    return d, s, flip, line_err


def check(path):
    name = os.path.basename(path)[:-4]
    wait = WAIT[name.split("_")[-1]]
    d, s, flip, line_err = decode(path)
    dates = d.t.astype(str).values
    actual = (d.buy - d.sell).values
    intraday = "T" in dates[0]
    best = None
    for seed in range(-wait - 1, s + 1):
        pred = signals(flip, dates, wait, seed, held=intraday)
        if intraday and actual[0] != 0:
            # a signal on the very first exported bar cannot be rebuilt
            pred = signals(flip, dates, wait, 0, held=True)
            pred[0] = actual[0]
        miss = int(((actual != 0) & (pred != actual)).sum())
        extra = int(((pred != 0) & (pred != actual)).sum())
        if best is None or miss + extra < best[0] + best[1]:
            best = (miss, extra)
    print(f"{name:16s} bars {len(d):5d} flips {int((flip != 0).sum()):4d} "
          f"signals {int((actual != 0).sum()):4d} missed {best[0]} extra {best[1]} "
          f"| line bars off by more than 1e-9: {int((line_err > 1e-9).sum())}")
    return int((actual != 0).sum()), best[0], best[1]


def vendor_backtest(d, fill):
    """Each buy spends 30 percent of cash, each sell closes the oldest lot."""
    d = d[d.t.astype(str) >= START].reset_index(drop=True)
    act = (d.buy - d.sell).values
    o, c = d.o.values, d.c.values
    cash, lots, nb, ns, wins = 100000.0, [], 0, 0, 0
    for i in np.flatnonzero(act):
        if fill == "next_open":
            if i + 1 >= len(d):
                continue
            px = o[i + 1]
        else:
            px = o[i]
        if act[i] == 1:
            q = 0.30 * cash / px
            cash -= q * px
            lots.append((q, px))
            nb += 1
        elif lots:
            q, cost = lots.pop(0)
            cash += q * px
            ns += 1
            wins += px > cost
    shares = sum(q for q, _ in lots)
    return nb, ns, round(100.0 * wins / max(ns, 1), 2), round(cash), round(cash + shares * c[-1] - 100000)


if __name__ == "__main__":
    folder = sys.argv[1]
    tot = [0, 0, 0]
    for p in sorted(glob.glob(os.path.join(folder, "*.csv"))):
        r = check(p)
        tot = [a + b for a, b in zip(tot, r)]
    print(f"TOTAL signals {tot[0]} missed {tot[1]} extra {tot[2]}  (expected 551, 0, 0)")
    d = pd.read_csv(os.path.join(folder, "TSLA_1D_medium.csv"))
    d.columns = COLS
    print("vendor table TSLA 1D Medium: buys 26, sells 23, win 69.57, cash 95,822")
    for fill in ("signal_bar_open", "next_open"):
        nb, ns, win, cash, profit = vendor_backtest(d, fill)
        print(f"  fill {fill:16s} buys {nb} sells {ns} win {win} cash {cash} profit {profit}")
