"""Filings index study (ops/tools/research/h1.py): items parser, entry and
exit dates, both parts against a slow trade by trade simulation, the 2025 lock."""
import importlib.util, pathlib
import numpy as np, pandas as pd, pytest

_p = pathlib.Path(__file__).resolve().parents[2] / "ops" / "tools" / "research" / "h1.py"
_s = importlib.util.spec_from_file_location("h1", _p)
h1 = importlib.util.module_from_spec(_s); _s.loader.exec_module(h1)

HOLIDAY = pd.Timestamp("2024-09-02")


def test_items_parser_and_types():
    assert h1.parse_items("2.02,9.01") == {"2.02", "9.01"}
    assert h1.parse_items("1.01, 2.03 ,9.01") == {"1.01", "2.03", "9.01"}
    assert h1.parse_items("") == set() and h1.parse_items(None) == set()
    assert h1.types_of(h1.parse_items("1.01,2.03,9.01")) == ["A01", "A04"]
    assert h1.types_of(h1.parse_items("5.02")) == ["A10"]
    assert h1.types_of(h1.parse_items("7.01,9.01")) == ["A11"]
    assert h1.types_of(h1.parse_items("7.01,8.01,9.01")) == []          # neither is alone
    assert h1.types_of(h1.parse_items("8.01")) == ["A12"]
    assert h1.types_of(h1.parse_items("5.02,7.01")) == ["A10"]          # 7.01 not alone
    assert h1.types_of(h1.parse_items("2.02,5.02,9.01")) == []          # earnings filing
    assert h1.types_of(h1.parse_items("9.01")) == [] and h1.types_of(set()) == []
    assert h1.types_of(h1.parse_items("4.01,4.02")) == ["A08", "A09"]


def test_entry_and_close_sessions():
    # Friday 08-30, Monday 09-02 is a holiday, then Tuesday 09-03 and Wednesday 09-04
    sess = np.array(["2024-08-29", "2024-08-30", "2024-09-03", "2024-09-04"], "datetime64[D]")
    t = lambda s: np.array([s], "datetime64[s]")
    assert h1.entry_index(t("2024-08-30T09:29:59"), sess)[0] == 1      # before the open: that day
    assert h1.entry_index(t("2024-08-30T09:30:00"), sess)[0] == 2      # at the open: next session
    assert h1.entry_index(t("2024-08-30T12:00:00"), sess)[0] == 2      # in the session
    assert h1.entry_index(t("2024-08-30T17:05:00"), sess)[0] == 2      # after the close
    assert h1.entry_index(t("2024-08-31T10:00:00"), sess)[0] == 2      # weekend
    assert h1.entry_index(t("2024-09-02T06:00:00"), sess)[0] == 2      # holiday, even before 09:30
    assert h1.entry_index(t("2024-09-03T06:00:00"), sess)[0] == 2
    assert h1.entry_index(t("2024-09-04T09:30:00"), sess)[0] == -1     # nothing later in the list
    assert h1.close_index(t("2024-08-30T16:00:00"), sess)[0] == 1
    assert h1.close_index(t("2024-08-30T16:00:01"), sess)[0] == 2
    assert h1.close_index(t("2024-09-01T12:00:00"), sess)[0] == 2
    assert h1.close_index(t("2024-08-29T03:00:00"), sess)[0] == 0


def _daily(seed=1, poison=False):
    rng = np.random.default_rng(seed)
    days = [d for d in pd.bdate_range("2024-01-02", "2025-02-28") if d != HOLIDAY]
    rows = []
    for s in ["SPY"] + [f"N{i}" for i in range(12)]:
        px = 400.0 if s == "SPY" else float(rng.uniform(4, 60))
        vol = 5e7 if s == "SPY" else float(rng.uniform(4e5, 6e6))
        for d in days:
            if s != "SPY" and rng.random() < 0.02:
                continue                                        # a missing bar
            o = px * (1 + rng.normal(0, 0.01)); c = o * (1 + rng.normal(0, 0.012 if s == "SPY" else 0.04))
            if poison and d >= h1.LOCK:
                o, c = 1e9, 1e9
            rows.append(dict(sym=s, d=d, o=o, h=max(o, c), l=min(o, c), c=c, v=vol)); px = c if c < 1e8 else px
    return pd.DataFrame(rows)


def _filings(M, seed=2, n=900):
    rng = np.random.default_rng(seed)
    t0 = pd.Timestamp("2024-02-15").value; t1 = pd.Timestamp("2025-02-20").value
    items = ["1.01,9.01", "5.02", "7.01,9.01", "8.01", "2.02,9.01", "1.01,5.02", "2.02,5.02", "", "8.01,7.01", "2.05,2.06"]
    rows = [dict(sym=f"N{rng.integers(0, 12)}", acc=f"A{i}", form="8-K" if rng.random() < 0.9 else "8-K/A", filed="",
                 accepted=str(pd.Timestamp(int(rng.integers(t0, t1))).floor("s")).replace(" ", "T") + ".000Z",
                 items=items[rng.integers(0, len(items))]) for i in range(n)]
    f = pd.DataFrame(rows); f["raw_t"] = pd.to_datetime(f.accepted.str.slice(0, 19))
    return f


@pytest.fixture(scope="module")
def world(monkeypatch_module=None):
    old = h1.FIRST_ENTRY
    h1.FIRST_ENTRY = pd.Timestamp("2024-03-01")
    daily = _daily()
    M = h1.Market(daily, {f"N{i}": {"easy_to_borrow": i % 2 == 0} for i in range(12)})
    raw = _filings(M)
    F = h1.load_filings(M, raw, "ny")
    yield daily, M, raw, F
    h1.FIRST_ENTRY = old


def _slow_market(daily):
    d = daily[daily.d < pd.Timestamp("2025-01-01")]
    sess = sorted(d[d.sym == "SPY"].d)
    bars = {}
    for s, g in d.groupby("sym"):
        g = g.sort_values("d").reset_index(drop=True); b = {}
        for i, r in g.iterrows():
            adv = (g.c[i - 20:i] * g.v[i - 20:i]).mean() if i >= 20 else np.nan
            b[r.d] = dict(o=r.o, c=r.c, pc=g.c[i - 1] if i else np.nan, adv=adv)
        bars[s] = b
    return sess, bars


def _slow_entry(ts, sess):
    for i, d in enumerate(sess):
        if d + pd.Timedelta(hours=9, minutes=30) > ts:
            return i
    return None


def _slow_trade(sess, bars, sym, e, k):
    b = bars[sym]
    x = min(e + k, len(sess) - 1)
    while x < len(sess) and sess[x] not in b:
        x += 1
    if x >= len(sess):
        return None
    entry = b[sess[e]]["o"]; cl = [b[sess[i]]["c"] / entry - 1 for i in range(e, x) if sess[i] in b]
    spy = bars["SPY"]
    return dict(e=e, x=x, ret=b[sess[x]]["o"] / entry - 1, spy=spy[sess[x]]["o"] / spy[sess[e]]["o"] - 1,
                lo=min(cl) if cl else 0.0, hi=max(cl) if cl else 0.0, trunc=e + k > len(sess) - 1)


@pytest.mark.parametrize("typ,k", [("A01", 5), ("A10", 20), ("A11", 5), ("A12", 20), ("A05", 5)])
def test_part_a_matches_slow_simulation(world, typ, k):
    daily, M, raw, F = world
    sess, bars = _slow_market(daily)
    code = dict(h1.TYPES)[typ]
    slow = []
    for sym in sorted(set(raw.sym)):
        busy, prev = -1, -1
        for r in raw[(raw.sym == sym) & (raw.form == "8-K")].sort_values("raw_t").itertuples():
            its = set(x.strip() for x in r.items.split(",") if x.strip()) - {"9.01"}
            if "2.02" in its or (its != {code} if typ in ("A11", "A12") else code not in its):
                continue
            e = _slow_entry(r.raw_t, sess)
            if e is None or sess[e] < h1.FIRST_ENTRY or e < busy or e == prev:
                continue
            b = bars[sym].get(sess[e])
            if b is None or not (b["pc"] >= 5 and b["adv"] >= 25e6):
                continue
            t = _slow_trade(sess, bars, sym, e, k)
            if t is None:
                continue
            busy, prev = t["x"], e; t["sym"] = sym; slow.append(t)
    fast = h1.part_a(M, F, typ, k)
    assert len(fast) == len(slow) and len(slow) >= 5
    fast = fast.assign(sym=[M.names[j] for j in fast.j]).sort_values(["sym", "e"]).reset_index(drop=True)
    slow = pd.DataFrame(slow).sort_values(["sym", "e"]).reset_index(drop=True)
    assert list(fast.sym) == list(slow.sym) and list(fast.e) == list(slow.e) and list(fast.x) == list(slow.x)
    assert list(fast.trunc) == list(slow.trunc)
    for c in ("ret", "spy", "lo", "hi"):
        assert np.allclose(fast[c], slow[c], rtol=1e-10), c
    # no overlapping trades of the same type and hold on one name
    for _, g in fast.groupby("sym"):
        assert (g.e.values[1:] >= g.x.values[:-1]).all()


def test_part_b_matches_slow_simulation(world):
    daily, M, raw, F = world
    sess, bars = _slow_market(daily)
    covered = list(range(len(M.names)))
    sig = h1.part_b_signals(M, F, covered)
    slow = []
    k8 = raw[raw.form == "8-K"]
    for sym in M.names:
        nxt_ok = -1
        for D in range(1, len(sess) - 1):
            b = bars[sym].get(sess[D]); e = bars[sym].get(sess[D + 1])
            if b is None or e is None or np.isnan(b["pc"]) or sess[D] < h1.FIRST_ENTRY or D < nxt_ok:
                continue
            spy = bars["SPY"]
            adj = (b["c"] / b["pc"] - 1) - (spy[sess[D]]["c"] / spy[sess[D - 1]]["c"] - 1)
            if abs(adj) < 0.05 or not (e["pc"] >= 5 and e["adv"] >= 25e6):
                continue
            nxt_ok = D + 10
            lo, hi = sess[D - 1] + pd.Timedelta(hours=16), sess[D] + pd.Timedelta(hours=16)
            f = k8[(k8.sym == sym) & (k8.raw_t > lo) & (k8.raw_t <= hi)]
            grp = "X" if not len(f) else ("E" if f["items"].str.contains("2.02", regex=False).any() else "F")
            slow.append((sym, D, 1 if adj > 0 else -1, grp))
    fast = sorted((M.names[r.j], r.D, r.dirn, r.group) for r in sig.itertuples())
    assert fast == sorted(slow) and len(slow) >= 30 and {g for *_, g in slow} == {"F", "E", "X"}
    T = h1.part_b_trades(M, sig, 10)
    for r in T.head(40).itertuples():
        t = _slow_trade(sess, bars, M.names[r.j], r.e, 10)
        assert r.x == t["x"] and r.ret == pytest.approx(t["ret"]) and r.spy == pytest.approx(t["spy"])
    # one signal per name per 10 sessions
    for _, g in sig.groupby("j"):
        assert (np.diff(g.D.values) >= 10).all()


def test_nothing_from_2025_is_used(world):
    daily, M, raw, F = world
    assert pd.Timestamp(M.sess[-1]) == pd.Timestamp("2024-12-31") and F.acc.max() < h1.LOCK
    assert (raw.raw_t >= h1.LOCK).sum() > 20                         # the index does hold later filings
    Mp = h1.Market(_daily(poison=True), {f"N{i}": {"easy_to_borrow": i % 2 == 0} for i in range(12)})
    Fp = h1.load_filings(Mp, raw, "ny")
    for typ, k in (("A01", 20), ("A10", 5)):
        a, b = h1.part_a(M, F, typ, k), h1.part_a(Mp, Fp, typ, k)
        assert len(a) == len(b) and np.array_equal(a.ret.values, b.ret.values) and a.ret.abs().max() < 10
        assert a.x.max() <= M.last and a.e.max() <= M.last and a.trunc.any()
        assert (pd.to_datetime(M.sess[a.x.values]) < h1.LOCK).all()
    s1, s2 = h1.part_b_signals(M, F, range(12)), h1.part_b_signals(Mp, Fp, range(12))
    assert s1.equals(s2) and s1.e.max() <= M.last
    g = h1.sided(M, h1.part_a(M, F, "A10", 20), 1)
    ref = h1.reference(M, g, 1, False, 5); refp = h1.reference(Mp, g, 1, False, 5)
    assert np.array_equal(ref, refp) and np.abs(ref).max() < 10 and len(ref) > 5 * len(g)
    # a filing accepted after the last 2024 open has no entry
    late = np.array(["2024-12-31T09:30:00", "2025-01-02T08:00:00"], "datetime64[s]")
    assert list(h1.entry_index(late, M.sess)) == [-1, -1]


def test_sides_reference_and_pass_lines(world):
    daily, M, raw, F = world
    T = h1.part_a(M, F, "A10", 5)
    lg, sh = h1.sided(M, T, 1), h1.sided(M, T, -1, True)
    assert np.allclose(lg.excess, lg.ret - h1.COST - lg.spy) and np.allclose(sh.excess, -sh.ret - h1.COST + sh.spy)
    assert M.etb[sh.j.values].all() and len(sh) < len(lg)
    assert not M.etb[h1.sided(M, T, -1, False).j.values].any()
    ref = h1.reference(M, sh, -1, True, 7)
    assert len(ref) <= 10 * len(sh) and len(ref) > 0
    st = dict(n=600, months=60, mean=.01, median=.005, t=3.5, rmean=0, rmedian=0, wmedian=.002)
    sv = dict(n=300, months=30, mean=.01, median=.005, t=1, rmean=0, rmedian=0, wmedian=.002)
    assert h1.pass_lines(st, sv) == [True] * 8
    assert h1.pass_lines(dict(st, t=2.9), sv)[2] is False
    assert h1.pass_lines(dict(st, n=499), sv)[0] is False and h1.pass_lines(st, dict(sv, months=23))[0] is False
    assert h1.pass_lines(st, dict(sv, median=-.001))[5] is False
    assert h1.pass_lines(st, sv, 2.1, .005) == [True] * 9 and h1.pass_lines(st, sv, 1.9, .005)[8] is False
    assert h1.pass_lines(st, sv, 2.5, .02)[8] is False


def test_download_window():
    from datetime import datetime
    ok = lambda h: h1.allowed_now(datetime(2026, 12, 7, h, 30, tzinfo=h1.CT))
    assert ok(21) and ok(23) and ok(0) and ok(3)
    assert not ok(4) and not ok(12) and not ok(20)
