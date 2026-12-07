"""Confluence signals: reference decode of a private TradingView indicator.
READ ONLY, offline, no network, no database. Written by the design chat on
2026-12-07 from "Export chart data" files; see
docs/design_confluence-test-spec-2026-12-07.md.

Usage:
    python ops/tools/research/confluence_ref.py tests/fixtures/confluence

Each export holds: time, open, high, low, close, upper band, lower band, then
four shape columns: unconfirmed buy, unconfirmed sell, confirmed buy,
confirmed sell. The script rebuilds all six from the OHLC columns alone and
reports misses and extras. The last word of a file name is the Bias setting.
"""
import glob
import os
import sys

import numpy as np
import pandas as pd

BAND_LEN = 100
RSI_LEN = 14
CONFIRM_WINDOW = 9      # bars after an unconfirmed signal in which a confirmation counts
WARMUP = 300
# Bias: (upper band multiple, lower band multiple, RSI above for sells, RSI below for buys)
BIAS = {"neutral": (2.0, 2.0, 75.0, 25.0),
        "bullish": (2.5, 1.0, 75.0, 30.0),
        "bearish": (1.0, 3.0, 70.0, 25.0)}


def rsi(c, n=RSI_LEN):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1.0 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1.0 / n, adjust=False).mean()
    return 100.0 - 100.0 / (1.0 + up / dn)


def bars_since(sig):
    out = np.full(len(sig), 10 ** 6)
    last = -10 ** 6
    for i, v in enumerate(sig.values):
        if v:
            last = i
        out[i] = i - last
    return pd.Series(out, index=sig.index)


def confluence(c, bias="neutral"):
    """Returns upper, lower, unconfirmed buy, unconfirmed sell, confirmed buy,
    confirmed sell. Every rule looks backwards only."""
    ku, kl, hi, lo_thr = BIAS[bias]
    mid = c.rolling(BAND_LEN).mean()
    sd = c.rolling(BAND_LEN).std(ddof=0)
    upper, lower = mid + ku * sd, mid - kl * sd
    r = rsi(c)
    # a stretched bar that reverses: close outside the band, close moves back
    # against the stretch, and the PREVIOUS bar's RSI was extreme
    sell_bar = (c > upper) & (c < c.shift()) & (r.shift() > hi)
    buy_bar = (c < lower) & (c > c.shift()) & (r.shift() < lo_thr)
    # only the first bar of a run of such bars is marked
    unc_sell = sell_bar & ~sell_bar.shift(fill_value=False)
    unc_buy = buy_bar & ~buy_bar.shift(fill_value=False)
    # confirmation: the MACD (12, 26, 9) histogram crosses zero within
    # CONFIRM_WINDOW bars of an unconfirmed signal (the same bar counts)
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    hist = macd - macd.ewm(span=9, adjust=False).mean()
    cross_up = (hist > 0) & (hist.shift() <= 0)
    cross_dn = (hist < 0) & (hist.shift() >= 0)
    conf_buy = cross_up & (bars_since(unc_buy) <= CONFIRM_WINDOW)
    conf_sell = cross_dn & (bars_since(unc_sell) <= CONFIRM_WINDOW)
    return upper, lower, unc_buy, unc_sell, conf_buy, conf_sell


def check(path):
    name = os.path.basename(path)[:-4]
    d = pd.read_csv(path)
    d.columns = ["t", "o", "h", "l", "c", "up", "lo", "ub", "us", "cb", "cs"]
    up, lo, ub, us, cb, cs = confluence(d.c, name.split("_")[-1])
    band = max(((up - d.up).abs() / d.c).iloc[WARMUP:].max(), ((lo - d.lo).abs() / d.c).iloc[WARMUP:].max())
    res = []
    for mine, col in ((ub, "ub"), (us, "us"), (cb, "cb"), (cs, "cs")):
        act = d[col].notna()
        res.append((int(act[WARMUP:].sum()), int((act & ~mine)[WARMUP:].sum()), int((mine & ~act)[WARMUP:].sum())))
    print(f"{name:16s} bands {band:.1e} | unconfirmed buy {res[0]} sell {res[1]} | CONFIRMED buy {res[2]} sell {res[3]}")
    return res


if __name__ == "__main__":
    tot = np.zeros((4, 3), int)
    for p in sorted(glob.glob(os.path.join(sys.argv[1], "*.csv"))):
        tot += np.array(check(p))
    print("each cell is (signals, missed, extra)")
    print(f"TOTAL unconfirmed buy {tuple(tot[0])} sell {tuple(tot[1])} | confirmed buy {tuple(tot[2])} sell {tuple(tot[3])}")
