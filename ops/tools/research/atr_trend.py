"""ATR trend flip study (origin tag atr_trend). READ ONLY, offline: no network,
no database, no orders. Spec: docs/design_atr-trend-lane-spec-2026-12-04.md.

The indicator (spec section 2) is a pure function of a bar series. The study
(spec 7.2 to 7.4) measures trades that fill at the OPEN OF THE BAR AFTER the
signal bar, after a 0.10 percent round trip cost, plain and in excess of SPY
over the identical holding window.

Usage:
    atr_trend.py daily    DAILY.pkl ASSETS.json [TRADES_OUT.pkl]
    atr_trend.py intraday M30_DIR DAILY.pkl ASSETS.json [TRADES_OUT.pkl]
    atr_trend.py compare  DAILY.pkl M30_DIR FIXTURE_DIR

DAILY.pkl, ASSETS.json and M30_DIR come from atr_trend_fetch.py.

Conventions fixed before any result was seen:
  * Constants 85, 1.26 and waits 0, 10, 20, 40 are the spec's. Nothing tuned.
  * A signal needs 600 bars of history in that name (warm up).
  * Universe point in time at the signal bar: previous daily close >= 5 and
    ADV20 (dollars, prior 20 sessions) >= 25 million.
  * Each buy signal is one trade, closed at the next accepted sell signal
    (spec 7.3, read literally). With the wait filter two buys can follow each
    other; both then close on the same sell. "first entry only" leaves out
    a trade opened while an earlier one on the same side is still open.
  * A trade still open at the end of the data is marked at the last close and
    counted as "open at end".
  * t statistics: one vote per entry day (as in event_an.py), and a second,
    stricter one with one vote per entry month, because trades held for weeks
    overlap.
"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

ATR_LEN = 85
ATR_MULT = 1.26
SMOOTH = 2.0 / 11.0
WAIT = {"none": 0, "low": 10, "medium": 20, "high": 40}
WARMUP = 600
COST = 0.001                       # round trip
WIN_START = "2023-12-01"           # test window, three yearly folds
FOLD_EDGES = ("2024-12-01", "2025-12-01")
TIERS = ((25e6, 100e6, "ADV 25-100M"), (100e6, 1e9, "ADV 100M-1B"), (1e9, np.inf, "ADV >1B"))


# --------------------------------------------------------------------------
# Indicator: pure functions of a bar series (spec section 2)
# --------------------------------------------------------------------------
def true_range(h, l, c):
    pc = np.r_[np.nan, c[:-1]]
    return np.fmax(h - l, np.fmax(np.abs(h - pc), np.abs(l - pc)))


def indicator(h, l, c, init=None):
    """Spec 2.1 to 2.3. Returns dict of arrays: w, upper, lower, trend (+1 up,
    -1 down, 0 before the start) and flip (+1 up flip, -1 down flip).

    init None: the band width is seeded with the simple average of the first
    85 true ranges (the TradingView convention, spec 4.2), bands start centred
    on that close, trend starts up. Use 600 bars of warm up before trusting it.
    init (start, w0, upper0, lower0, trend0): start from a known state (used
    by the acceptance tests, where the export carries no earlier history).
    """
    h = np.asarray(h, float); l = np.asarray(l, float); c = np.asarray(c, float)
    n = len(c)
    w = np.full(n, np.nan); upper = np.full(n, np.nan); lower = np.full(n, np.nan)
    trend = np.zeros(n, np.int8); flip = np.zeros(n, np.int8)
    out = {"w": w, "upper": upper, "lower": lower, "trend": trend, "flip": flip}
    tr = true_range(h, l, c)
    if init is None:
        if n < ATR_LEN + 1:
            return out
        s = ATR_LEN - 1
        w0 = ATR_MULT * float(tr[:ATR_LEN].mean())
        u0, l0, t0 = c[s] + w0, c[s] - w0, 1
    else:
        s, w0, u0, l0, t0 = init
    cl, trl = c.tolist(), (ATR_MULT * tr).tolist()
    wp, up, lp, tp = float(w0), float(u0), float(l0), int(t0)
    w[s], upper[s], lower[s], trend[s] = wp, up, lp, tp
    for i in range(s + 1, n):
        ci, cp = cl[i], cl[i - 1]
        wi = wp + (trl[i] - wp) / ATR_LEN
        u, lo = ci + wi, ci - wi
        ui = u if (u < up or cp > up) else up
        li = lo if (lo > lp or cp < lp) else lp
        if tp == 1:
            ti = -1 if ci < lp else 1
        else:
            ti = 1 if ci > up else -1
        if ti != tp:
            flip[i] = ti
        w[i], upper[i], lower[i], trend[i] = wi, ui, li, ti
        wp, up, lp, tp = wi, ui, li, ti
    return out


def accept(flip, wait, seed=None):
    """Spec 2.4: a flip is accepted only if more than `wait` bars have passed
    since the last accepted flip of either direction. seed is the index of the
    last accepted flip before the series (None: the first flip is accepted)."""
    acc = np.zeros(len(flip), np.int8)
    last = -(wait + 1) - 1 if seed is None else seed
    for i in np.flatnonzero(flip):
        if i - last > wait:
            last = i
            acc[i] = flip[i]
    return acc


def displayed(acc, dates, start_date, held=False):
    """Spec 2.4, display rules of the vendor chart: signals are shown from the
    back test start date, and a sell before any shown buy is not shown."""
    out = np.zeros(len(acc), np.int8)
    for i in np.flatnonzero(acc):
        if str(dates[i])[:10] >= start_date:
            if acc[i] > 0:
                held = True
                out[i] = 1
            elif held:
                out[i] = -1
    return out


def cloud(upper, lower, start, hi0, lo0):
    """Spec 2.5: 10 bar exponential averages of the bands (display only)."""
    su, sl = np.full(len(upper), np.nan), np.full(len(upper), np.nan)
    su[start], sl[start] = hi0, lo0
    for i in range(start + 1, len(upper)):
        su[i] = su[i - 1] + (upper[i] - su[i - 1]) * SMOOTH
        sl[i] = sl[i - 1] + (lower[i] - sl[i - 1]) * SMOOTH
    return su, sl


# --------------------------------------------------------------------------
# Session bars from 30 minute bars (spec 2.7)
# --------------------------------------------------------------------------
def session_bars(t_utc, o, h, l, c, minutes):
    """Regular session bars anchored at 09:30 ET from 30 minute bars.
    t_utc: datetime64[ns] UTC bar starts. minutes: 60 or 240. Returns arrays
    (start_et as naive datetime64, date, o, h, l, c)."""
    et = pd.DatetimeIndex(t_utc, tz="UTC").tz_convert("America/New_York").tz_localize(None)
    mins = et.hour * 60 + et.minute - 570
    keep = (mins >= 0) & (mins < 390)
    et, mins = et[keep], np.asarray(mins[keep])
    d = pd.DataFrame({"day": et.normalize(), "slot": mins // minutes, "t": et,
                      "o": np.asarray(o)[keep], "h": np.asarray(h)[keep],
                      "l": np.asarray(l)[keep], "c": np.asarray(c)[keep]})
    g = d.groupby(["day", "slot"], sort=True)
    r = g.agg(t=("t", "first"), o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last")).reset_index()
    start = r["day"].values + (570 + r["slot"].values * minutes).astype("timedelta64[m]")
    return start, r["day"].values, r.o.values, r.h.values, r.l.values, r.c.values


# --------------------------------------------------------------------------
# Trades
# --------------------------------------------------------------------------
TRADE_COLS = ["sym", "tag", "side", "sig_t", "in_t", "out_t", "px_in", "px_out", "hold",
              "ret", "spy", "ex", "mae", "open_end", "adv20", "stacked"]


class Spy:
    def __init__(self, t, o, c):
        self.t = np.asarray(t, "datetime64[ns]"); self.o = np.asarray(o, float); self.c = np.asarray(c, float)

    def open_at(self, t):
        i = min(int(np.searchsorted(self.t, np.datetime64(t, "ns"))), len(self.t) - 1)
        return self.o[i]

    def close_at(self, t):
        i = max(int(np.searchsorted(self.t, np.datetime64(t, "ns"), side="right")) - 1, 0)
        return self.c[i]


def trades_for(sym, tag, t, o, h, l, c, acc, elig, adv, spy, sides=(1, -1)):
    """Entry at the open of the bar after an accepted flip, exit at the open
    of the bar after the next accepted opposite flip."""
    n = len(c)
    rows = []
    for side in sides:
        ent = np.flatnonzero(acc == side)
        ext = np.flatnonzero(acc == -side)
        last_k = -1
        for i in ent:
            if not elig[i] or i + 1 >= n:
                continue
            e = i + 1
            k = int(np.searchsorted(ext, i, side="right"))
            j = int(ext[k]) if k < len(ext) else -1
            stacked, last_k = (k == last_k), k      # an earlier trade on this side is still open
            if j >= 0 and j + 1 < n:
                x, px_out, open_end = j + 1, o[j + 1], False
                spy_out = spy.open_at(t[x])
                worst = (l[e:x].min() if side > 0 else h[e:x].max()) if x > e else o[e]
            else:
                x, px_out, open_end = n - 1, c[n - 1], True
                spy_out = spy.close_at(t[x])
                worst = l[e:x + 1].min() if side > 0 else h[e:x + 1].max()
            px_in = o[e]
            raw = px_out / px_in - 1
            sret = spy_out / spy.open_at(t[e]) - 1
            worst = min(worst, px_out) if side > 0 else max(worst, px_out)
            rows.append((sym, tag, side, t[i], t[e], t[x], px_in, px_out, x - e,
                         side * raw - COST, sret, side * (raw - sret) - COST,
                         side * (worst / px_in - 1), open_end, adv[i], stacked))
    return rows


def fixed_holds(sym, t, o, acc, elig, adv, spy, holds=(5, 10, 20)):
    n = len(o)
    rows = []
    for i in np.flatnonzero(acc == 1):
        if not elig[i]:
            continue
        e = i + 1
        for k in holds:
            if e + k < n:
                raw = o[e + k] / o[e] - 1
                sret = spy.open_at(t[e + k]) / spy.open_at(t[e]) - 1
                rows.append((sym, k, t[e], raw - COST, raw - sret - COST, adv[i]))
    return rows


# --------------------------------------------------------------------------
# Reporting
# --------------------------------------------------------------------------
def tstat(x, key):
    dm = x.groupby(key).mean().dropna()
    if len(dm) < 12:
        return float("nan")
    sd = dm.std(ddof=1)
    return float(dm.mean() / (sd / np.sqrt(len(dm)))) if sd > 0 else float("nan")


def line(label, d, bars_per_day=1.0):
    if len(d) == 0:
        return f"  {label:<26s} n=0"
    day = d.in_t.dt.normalize()
    month = d.in_t.dt.to_period("M")
    return (f"  {label:<26s} n={len(d):>6,d} | ret mean {d.ret.mean()*100:+6.2f} med {d.ret.median()*100:+6.2f} "
            f"win {(d.ret > 0).mean()*100:4.1f}% | excess mean {d.ex.mean()*100:+6.2f} med {d.ex.median()*100:+6.2f} "
            f"win {(d.ex > 0).mean()*100:4.1f}% t(day) {tstat(d.ex, day):+5.1f} t(month) {tstat(d.ex, month):+5.1f} "
            f"| hold sessions mean {d.hold.mean()/bars_per_day:5.1f} med {d.hold.median()/bars_per_day:5.1f} "
            f"| open at end {d.open_end.mean()*100:4.1f}%")


def add_groups(tr):
    tr = tr.copy()
    tr["in_t"] = pd.to_datetime(tr["in_t"]); tr["sig_t"] = pd.to_datetime(tr["sig_t"]); tr["out_t"] = pd.to_datetime(tr["out_t"])
    tr["fold"] = np.select([tr.in_t < FOLD_EDGES[0], tr.in_t < FOLD_EDGES[1]], ["Y1", "Y2"], "Y3")
    tr["tier"] = ""
    for lo, hi, name in TIERS:
        tr.loc[(tr.adv20 >= lo) & (tr.adv20 < hi), "tier"] = name
    return tr


def report_row(title, d, etb, bars_per_day=1.0, short=False):
    print(f"\n== {title}")
    print(line("ALL", d, bars_per_day))
    if len(d):
        lo, hi = d.ex.quantile(0.01), d.ex.quantile(0.99)
        print(f"  {'':<26s} excess mean with the top and bottom 1% of trades clipped: {d.ex.clip(lo, hi).mean()*100:+.2f}")
    print(line("first entry only", d[~d.stacked], bars_per_day))
    for f in ("Y1", "Y2", "Y3"):
        print(line(f"fold {f}", d[d.fold == f], bars_per_day))
    for _, _, name in TIERS:
        print(line(name, d[d.tier == name], bars_per_day))
    if short:
        e = d.sym.map(etb).fillna(False).astype(bool)
        print(line("easy to borrow today", d[e], bars_per_day))
        for f in ("Y1", "Y2", "Y3"):
            print(line(f"  ETB fold {f}", d[e & (d.fold == f)], bars_per_day))
        for _, _, name in TIERS:
            print(line(f"  ETB {name}", d[e & (d.tier == name)], bars_per_day))
        print(line("NOT easy to borrow today", d[~e], bars_per_day))
    if len(d):
        print(f"  moved against the position by more than 15%: {(d.mae < -0.15).mean()*100:.1f}% of trades, "
              f"more than 30%: {(d.mae < -0.30).mean()*100:.1f}%")
        w = d.nsmallest(5, "ret")
        print("  worst trades: " + "; ".join(f"{r.sym} {r.in_t:%Y-%m-%d} {r.ret*100:+.0f}%" for r in w.itertuples()))
        b = d.nlargest(5, "ret")
        print("  best trades:  " + "; ".join(f"{r.sym} {r.in_t:%Y-%m-%d} {r.ret*100:+.0f}%" for r in b.itertuples()))


def verdict(d):
    """Spec 7.5 for the primary."""
    day = d.in_t.dt.normalize()
    t = tstat(d.ex, day)
    c1 = d.ex.mean() > 0 and t >= 3
    c2 = d.ex.median() > 0
    folds = {f: d[d.fold == f].ex.mean() for f in ("Y1", "Y2", "Y3")}
    c3 = all(v > 0 for v in folds.values())
    tiers = {name: d[d.tier == name].ex.mean() for _, _, name in TIERS}
    c4 = tiers[TIERS[1][2]] > 0 and tiers[TIERS[2][2]] > 0
    print("\n== VERDICT against spec 7.5, primary atr_trend_d1_m long")
    print(f"  1. mean excess over SPY after costs above zero with t >= 3: {'yes' if c1 else 'NO'} "
          f"(mean {d.ex.mean()*100:+.2f}%, t by entry day {t:+.1f}, t by entry month {tstat(d.ex, d.in_t.dt.to_period('M')):+.1f})")
    print(f"  2. median excess above zero: {'yes' if c2 else 'NO'} ({d.ex.median()*100:+.2f}%)")
    print(f"  3. positive in each yearly fold: {'yes' if c3 else 'NO'} (" + ", ".join(f"{k} {v*100:+.2f}%" for k, v in folds.items()) + ")")
    print(f"  4. not carried by the lowest liquidity tier alone: {'yes' if c4 else 'NO'} (" + ", ".join(f"{k} {v*100:+.2f}%" for k, v in tiers.items()) + ")")
    print(f"  PRIMARY: {'PASS' if (c1 and c2 and c3 and c4) else 'FAIL'}")


def load_daily(path):
    df = pd.read_pickle(path).sort_values(["sym", "d"]).reset_index(drop=True)
    g = df.groupby("sym", sort=False)
    df["pc"] = g["c"].shift(1)
    df["dv"] = df["c"] * df["v"]
    df["adv20"] = g["dv"].transform(lambda s: s.shift(1).rolling(20).mean())
    df["elig"] = (df.pc >= 5) & (df.adv20 >= 25e6) & (df.d >= WIN_START)
    return df


def load_etb(path):
    a = json.load(open(path))
    return {s: bool(v.get("easy_to_borrow")) for s, v in a.items()}


def run_daily(daily_path, assets_path, out_path=None):
    df = load_daily(daily_path)
    etb = load_etb(assets_path)
    s = df[df.sym == "SPY"]
    spy = Spy(s.d.values, s.o.values, s.c.values)
    print(f"daily bars: {len(df):,} rows, {df.sym.nunique()} names, {df.d.min().date()} to {df.d.max().date()}")
    rows, fh = [], []
    n_names = n_short_hist = 0
    for sym, g in df.groupby("sym", sort=False):
        if sym == "SPY":
            continue
        n = len(g)
        if n <= WARMUP or not g.elig.values.any():
            n_short_hist += int(n <= WARMUP and g.elig.values.any())
            continue
        n_names += 1
        t, o, h, l, c = g.d.values, g.o.values, g.h.values, g.l.values, g.c.values
        elig = g.elig.values.copy(); elig[:WARMUP] = False
        adv = g.adv20.values
        ind = indicator(h, l, c)
        acc_m = accept(ind["flip"], WAIT["medium"])
        acc_r = accept(ind["flip"], WAIT["none"])
        rows += trades_for(sym, "d1_m", t, o, h, l, c, acc_m, elig, adv, spy)
        rows += trades_for(sym, "d1_raw", t, o, h, l, c, acc_r, elig, adv, spy)
        fh += fixed_holds(sym, t, o, acc_m, elig, adv, spy)
    tr = add_groups(pd.DataFrame(rows, columns=TRADE_COLS))
    if out_path:
        tr.to_pickle(out_path)
    print(f"names with at least one eligible day and more than {WARMUP} bars: {n_names}; "
          f"eligible names dropped for short history: {n_short_hist}")
    print(f"test window: signals from {WIN_START} to {df.d.max().date()}; folds by entry date, "
          f"Y1 to {FOLD_EDGES[0]}, Y2 to {FOLD_EDGES[1]}, Y3 after")
    print("returns are per trade after 0.10% round trip cost; excess = same minus SPY over the identical window")

    def sel(tag, side):
        return tr[(tr.tag == tag) & (tr.side == side)]

    report_row("atr_trend_d1_m (PRIMARY): daily, wait 20, LONG, buy signal to next sell signal", sel("d1_m", 1), etb)
    report_row("atr_trend_d1_m_short: daily, wait 20, SHORT, sell signal to next buy signal", sel("d1_m", -1), etb, short=True)
    report_row("atr_trend_d1_raw LONG: daily, wait 0, up flip to down flip", sel("d1_raw", 1), etb)
    report_row("atr_trend_d1_raw SHORT: daily, wait 0, down flip to up flip", sel("d1_raw", -1), etb, short=True)

    f = pd.DataFrame(fh, columns=["sym", "k", "in_t", "ret", "ex", "adv20"])
    f["in_t"] = pd.to_datetime(f.in_t)
    print("\n== primary, fixed holds from entry (open to open, after costs)")
    for k in (5, 10, 20):
        x = f[f.k == k]
        print(f"  {k:>2d} sessions n={len(x):,d} | ret mean {x.ret.mean()*100:+.2f} med {x.ret.median()*100:+.2f} | "
              f"excess mean {x.ex.mean()*100:+.2f} med {x.ex.median()*100:+.2f} win {(x.ex > 0).mean()*100:.1f}% "
              f"t(day) {tstat(x.ex, x.in_t.dt.normalize()):+.1f} t(month) {tstat(x.ex, x.in_t.dt.to_period('M')):+.1f}")

    # reference only: every eligible stock day, open of the next bar to the open k sessions later, no cost
    g = df.groupby("sym", sort=False)
    df["idx"] = g.cumcount()
    o1 = g["o"].shift(-1)
    so = pd.Series(spy.o, index=pd.DatetimeIndex(spy.t))
    print("\n== reference only: all eligible stock days in the universe (no cost), next open to open k sessions later")
    base = df[df.elig & (df.idx >= WARMUP) & (df.sym != "SPY")]
    for k in (5, 10, 20):
        r = (g["o"].shift(-1 - k) / o1 - 1)[base.index]
        sr = (so.shift(-1 - k) / so.shift(-1) - 1).reindex(base.d).values
        x = (r - sr).dropna()
        print(f"  {k:>2d} sessions n={len(x):,d} | raw mean {r.mean()*100:+.2f} med {r.median()*100:+.2f} | "
              f"excess mean {x.mean()*100:+.2f} med {x.median()*100:+.2f}")
    verdict(sel("d1_m", 1))
    return tr


def load_m30(folder):
    parts = [pd.read_pickle(p) for p in sorted(glob.glob(os.path.join(folder, "m30_*.pkl")))]
    return pd.concat(parts, ignore_index=True)


def run_intraday(m30_dir, daily_path, assets_path, out_path=None):
    daily = load_daily(daily_path)
    etb = load_etb(assets_path)
    m = load_m30(m30_dir)
    print(f"30 minute bars: {len(m):,} rows, {m.sym.nunique()} names, {m.t.min()} to {m.t.max()} (UTC)")
    dkey = daily.set_index(["sym", "d"])[["elig", "adv20"]]
    rows = []
    for minutes, tag, per_day in ((240, "h4_m", 2.0), (60, "h1_m", 7.0)):
        s = m[m.sym == "SPY"]
        st, _, so, _, _, sc = session_bars(s.t.values, s.o.values, s.h.values, s.l.values, s.c.values, minutes)
        spy = Spy(st, so, sc)
        for sym, g in m.groupby("sym", sort=False):
            if sym == "SPY":
                continue
            t, day, o, h, l, c = session_bars(g.t.values, g.o.values, g.h.values, g.l.values, g.c.values, minutes)
            if len(c) <= WARMUP:
                continue
            try:
                dk = dkey.loc[sym].reindex(pd.DatetimeIndex(day))
            except KeyError:
                continue
            elig = dk.elig.fillna(False).values.astype(bool); elig[:WARMUP] = False
            adv = dk.adv20.values
            acc = accept(indicator(h, l, c)["flip"], WAIT["medium"])
            rows += trades_for(sym, tag, t, o, h, l, c, acc, elig, adv, spy)
    tr = add_groups(pd.DataFrame(rows, columns=TRADE_COLS))
    if out_path:
        tr.to_pickle(out_path)
    for tag, per_day, name in (("h4_m", 2.0, "4 hour"), ("h1_m", 7.0, "1 hour")):
        for side, sname in ((1, "LONG"), (-1, "SHORT")):
            report_row(f"atr_trend_{tag} {sname}: {name} bars, wait 20, signal to opposite signal",
                       tr[(tr.tag == tag) & (tr.side == side)], etb, per_day, short=side < 0)
    return tr


def run_compare(daily_path, m30_dir, fixtures):
    """Spec 4.4 and 4.5: do Alpaca bars and signals agree with the TradingView exports?"""
    cols = ["t", "o", "h", "l", "c", "p1", "p2", "buy", "sell", "L6", "L5", "L4", "L3", "L2", "L1", "L0"]
    daily = pd.read_pickle(daily_path)
    m = load_m30(m30_dir) if m30_dir and os.path.isdir(m30_dir) else None
    print("== Alpaca bars against the TradingView exports (overlapping bars)")
    for p in sorted(glob.glob(os.path.join(fixtures, "*.csv"))):
        name = os.path.basename(p)[:-4]
        sym, tf, lvl = name.split("_")
        if lvl != "medium":
            continue
        f = pd.read_csv(p); f.columns = cols
        if tf == "1D":
            a = daily[daily.sym == sym].sort_values("d")
            t, o, h, l, c = a.d.values, a.o.values, a.h.values, a.l.values, a.c.values
            ft = pd.to_datetime(f.t).values
        else:
            if m is None or sym not in set(m.sym.unique()):
                print(f"  {name}: no 30 minute bars for {sym}"); continue
            g = m[m.sym == sym]
            t, _, o, h, l, c = session_bars(g.t.values, g.o.values, g.h.values, g.l.values, g.c.values, 60 if tf == "1H" else 240)
            ft = pd.to_datetime(f.t, utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None).values
        a = pd.DataFrame({"t": t, "o": o, "h": h, "l": l, "c": c}).set_index("t")
        acc = accept(indicator(a.h.values, a.l.values, a.c.values)["flip"], WAIT["medium"])
        a["sig"] = acc
        f = f.assign(t=ft).set_index("t")
        j = f.join(a, how="inner", rsuffix="_a")
        j = j[j.index >= a.index[min(WARMUP, len(a) - 1)]]
        if len(j) == 0:
            print(f"  {name}: no overlap after warm up"); continue
        dc = (j.c_a / j.c - 1).abs()
        do = (j.o_a / j.o - 1).abs()
        tv = (j.buy - j.sell)
        tv_n = int((tv != 0).sum()); same = int(((tv != 0) & (tv == j.sig)).sum()); al_n = int((j.sig != 0).sum())
        near = 0
        idx = np.flatnonzero(tv.values)
        sig = j.sig.values
        for i in idx:
            lo_, hi_ = max(0, i - 2), min(len(sig), i + 3)
            near += int((sig[lo_:hi_] == tv.values[i]).any())
        print(f"  {name:16s} bars {len(j):5d} ({j.index[0]} to {j.index[-1]}) | close differs by more than 0.1%: "
              f"{(dc > 0.001).mean()*100:4.1f}% of bars, open: {(do > 0.001).mean()*100:4.1f}% | "
              f"TradingView signals {tv_n}, Alpaca signals {al_n}, same bar and direction {same}, within 2 bars {near}")


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "daily":
        run_daily(*sys.argv[2:])
    elif mode == "intraday":
        run_intraday(*sys.argv[2:])
    elif mode == "compare":
        run_compare(*sys.argv[2:])
    else:
        sys.exit(__doc__)
