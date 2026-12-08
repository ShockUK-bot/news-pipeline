"""Study E: label gates, the freeze check, bar picking, and the event study against a slow
trade by trade simulation (spec docs/design_news-labels-spec-2026-12-07.md, section 7)."""
import importlib.util
import json
import pathlib

import numpy as np
import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("newsl", ROOT / "ops/tools/research/newsl.py")
N = importlib.util.module_from_spec(spec)
spec.loader.exec_module(N)

HOL = {"2026-09-07", "2026-11-26"}
SESS = [d.strftime("%Y-%m-%d") for d in pd.bdate_range("2026-08-03", "2026-12-04") if d.strftime("%Y-%m-%d") not in HOL]
SIDX = {d: i for i, d in enumerate(SESS)}
SYMS = ["AAA", "BBB", "CCC", "DDD", "SPY"]


def bars(seed):
    """30 minute bars, UTC naive t, 09:30 to the close plus two bars after hours, for every session."""
    rng = np.random.default_rng(seed)
    rows = []
    for d in SESS:
        close = 13 * 60 if d == "2026-11-27" else 16 * 60
        for hm in list(range(570, close, 30)) + [close, close + 30]:
            t = (pd.Timestamp(d).tz_localize("America/New_York") + pd.Timedelta(minutes=hm)).tz_convert("UTC").tz_localize(None)
            rows.append((t, 50 + 10 * rng.random()))
    x = pd.DataFrame(rows, columns=["t", "o"])
    x["h"] = x.o + 1; x["l"] = x.o - 1; x["c"] = x.o + 0.5
    return x


@pytest.fixture(scope="module")
def world():
    B = {s: bars(k) for k, s in enumerate(SYMS)}
    B["CCC"] = B["CCC"][B["CCC"].t.dt.strftime("%Y-%m-%d") != "2026-08-12"]      # a name with a missing day
    rng = np.random.default_rng(9)
    n, m = len(SYMS), len(SESS)
    E, X = np.zeros((n, m)), np.zeros((n, m))
    for k, s in enumerate(SYMS):
        E[k], X[k] = N.pick_bars(B[s], SIDX)
    P = N.Prices(SESS, SYMS, E, X, np.ones((n, m), bool), 30e6 + 2e9 * rng.random((n, m)), 40 + rng.random((n, m)),
                 [True, False, True, True, True])
    return B, P


def slow_open(B, sym, day, hm):
    t = (pd.Timestamp(day).tz_localize("America/New_York") + pd.Timedelta(minutes=hm)).tz_convert("UTC").tz_localize(None)
    r = B[sym][B[sym].t == t]
    return float(r.o.iloc[0]) if len(r) else None


def slow_trade(B, sym, day, ex):
    """Entry at the 09:30 open of D; exit at the open of the 15:30 bar (last bar on an early close)
    or at the 09:30 open five sessions later."""
    if not (N.DISC[0] <= day <= N.DISC[1] or N.CHECK[0] <= day <= N.CHECK[1]):
        return None
    if ex == "day":
        xd, xhm = day, (12 * 60 + 30 if day == "2026-11-27" else 15 * 60 + 30)
    else:
        k = SESS.index(day) + 5
        if k >= len(SESS):
            return None
        xd, xhm = SESS[k], 570
    v = [slow_open(B, sym, day, 570), slow_open(B, sym, xd, xhm), slow_open(B, "SPY", day, 570), slow_open(B, "SPY", xd, xhm)]
    if any(a is None for a in v):
        return None
    return v[1] / v[0] - 1, v[3] / v[2] - 1


def sig_frame():
    rng = np.random.default_rng(3)
    days = SESS[:82] + ["2026-12-01", "2026-12-02"]            # two sessions after the check period
    rows = {(SYMS[int(rng.integers(0, 4))], days[int(rng.integers(0, len(days)))], N.EVENT_TYPES[int(rng.integers(0, 4))])
            for _ in range(600)}
    rows |= {("CCC", "2026-08-12", "guidance_raise"), ("CCC", "2026-08-05", "guidance_raise"),
             ("AAA", "2026-11-27", "guidance_raise"), ("ZZZ", "2026-08-05", "guidance_raise")}
    return pd.DataFrame(sorted(rows), columns=["sym", "day", "event"])


@pytest.mark.parametrize("ex", ["day", "5d"])
def test_trades_match_slow_simulation(world, ex):
    B, P = world
    sig = sig_frame()
    T = N.trades(sig, P, ex)
    want = {}
    for r in sig.itertuples():
        if r.sym in B:
            v = slow_trade(B, r.sym, r.day, ex)
            if v is not None:
                want[(r.sym, r.day, r.event)] = v
    got = {(r.sym, r.day, r.event): (r.ret, r.spy) for r in T.itertuples()}
    assert set(got) == set(want) and len(got) > 300
    for k in want:
        assert got[k] == pytest.approx(want[k], abs=1e-12)
    assert set(T.period) <= {"D", "C"}
    assert not (T.day > "2026-11-27").any()                          # no trade outside discovery and check
    assert ("CCC", "2026-08-12", "guidance_raise") not in got        # no entry bar
    assert (("CCC", "2026-08-05", "guidance_raise") in got) == (ex == "day")   # its 5 session exit day is missing
    assert ("AAA", "2026-11-27", "guidance_raise") in got            # early close day; 5 sessions later is 12-04
    g = N.sided(T, "short")
    assert np.allclose(g.plain, -T.ret - 0.001) and np.allclose(g.excess, -(T.ret - T.spy) - 0.001)
    g = N.sided(T, "long")
    assert np.allclose(g.excess, T.ret - T.spy - 0.001)
    assert np.allclose(T.gap, [P.E[P.yidx[r.sym], P.sidx[r.day]] / P.pc[P.yidx[r.sym], P.sidx[r.day]] - 1
                               for r in T.itertuples()])


def test_no_other_bar_is_read():
    """Poison every bar that is not a 09:30 open or the open of the day exit bar, and every high, low and close."""
    x = bars(1)
    e0, x0 = N.pick_bars(x, SIDX)
    et = x.t.dt.tz_localize("UTC").dt.tz_convert("America/New_York")
    day = et.dt.strftime("%Y-%m-%d"); hm = et.dt.hour * 60 + et.dt.minute
    used = (hm == 570) | ((hm == 930) & (day != "2026-11-27") & (day <= "2026-11-27")) | ((hm == 750) & (day == "2026-11-27"))
    y = x.copy()
    y.loc[~used, "o"] = 1e9
    y[["h", "l", "c"]] = -1e9
    e1, x1 = N.pick_bars(y, SIDX)
    assert np.array_equal(e0, e1) and np.array_equal(x0[np.isfinite(x0)], x1[np.isfinite(x1)])
    assert np.isfinite(e0).all()
    assert np.isnan(x0[SIDX["2026-11-30"]:]).all() and np.isfinite(x0[:SIDX["2026-11-30"]]).all()
    # the early close day exits at the open of the 12:30 bar
    assert x0[SIDX["2026-11-27"]] == float(x[(day == "2026-11-27") & (hm == 750)].o.iloc[0])


def test_reference_and_cells(world):
    _, P = world
    T = pd.concat([N.trades(sig_frame(), P, ex) for ex in N.EXITS], ignore_index=True)
    ev = N.EVENT_TYPES[0]
    g, ref = N.cell_frames(T, P, ev, "long", "day")
    assert len(ref) == 10 * len(g) and set(ref.day) == set(g.day)
    g2, ref2 = N.cell_frames(T, P, ev, "long", "day")
    assert ref.excess.tolist() == ref2.excess.tolist()               # seeded
    gs, refs = N.cell_frames(T, P, ev, "short", "day", "yes")
    assert gs.etb.all() and "BBB" not in set(gs.sym)
    gn, _ = N.cell_frames(T, P, ev, "short", "day", "no")
    assert set(gn.sym) == {"BBB"}
    # short reference on easy to borrow names only: BBB's returns never appear
    j = int(gs.j.iloc[0])
    e, x, se, sx = P.span(np.arange(len(SYMS)), np.full(len(SYMS), j), "day")
    bbb = -((x[1] / e[1] - 1) - (sx[0] / se[0] - 1)) - 0.001
    day0 = gs.day.iloc[0]
    assert not np.isclose(refs[refs.day == day0].excess.values, bbb).any()
    spy_like = -(0.0) - 0.001                                        # SPY itself is never drawn
    assert not np.isclose(refs.excess.values, spy_like).any()


def summ(n, sessions, mean, median, t, rmean=0.0, rmedian=0.0, rest_median=0.01):
    return dict(n=n, sessions=sessions, mean=mean, median=median, t=t, rmean=rmean, rmedian=rmedian, rest_median=rest_median)


def test_pass_lines():
    good_d, good_c = summ(150, 30, .01, .01, 3.0), summ(50, 10, .01, .01, 0.5)
    assert N.pass_lines(good_d, good_c) == [True] * 6
    assert N.pass_lines(summ(149, 30, .01, .01, 3.0), good_c)[0] is False
    assert N.pass_lines(good_d, summ(50, 9, .01, .01, 0.5))[0] is False
    assert N.pass_lines(summ(150, 30, .01, -.01, 3.0), good_c)[1] is False
    assert N.pass_lines(summ(150, 30, .01, .01, 2.99), good_c)[2] is False
    assert N.pass_lines(summ(150, 30, .01, .01, 3.0, rmedian=.02), good_c)[3] is False
    assert N.pass_lines(summ(150, 30, .01, .01, 3.0, rest_median=-.001), good_c)[4] is False
    assert N.pass_lines(good_d, summ(50, 10, .01, .01, 0.5, rmean=.02))[5] is False
    assert N.pass_lines(good_d, summ(50, 10, -.01, .01, 0.5))[5] is False
    assert N.pass_lines(dict(n=0, names=0, sessions=0), dict(n=0, names=0, sessions=0)) == [False] * 6
    assert len(N.CELLS) == 20 and len(N.EVENT_TYPES) == 22


def test_summary_t_is_on_daily_means_and_ten_busiest_sessions_removed():
    days = [f"2026-08-{d:02d}" for d in range(3, 15)]
    rows = []
    for k, d in enumerate(days):
        for q in range(12 - k):                                      # the first ten days are the busiest
            rows.append(dict(sym=f"S{q}", day=d, plain=0.01, excess=0.02 if k < 10 else -0.03, gap=0.0))
    g = pd.DataFrame(rows)
    s = N.summary(g)
    assert s["sessions"] == 12 and s["rest_median"] == pytest.approx(-0.03)
    assert s["t"] == pytest.approx(N.tstat([0.02] * 10 + [-0.03] * 2))


def test_signals_need_both_fields_true():
    items = [dict(item_id=str(i), ticker="AAA", session="2026-08-05") for i in range(5)]
    labels = [dict(item_id="0", event_type="contract_win", about_company=True, new_information=True),
              dict(item_id="1", event_type="contract_win", about_company=True, new_information=True),   # same cell twice
              dict(item_id="2", event_type="guidance_cut", about_company=False, new_information=True),
              dict(item_id="3", event_type="guidance_raise", about_company=True, new_information=False),
              dict(item_id="4", event_type="invalid", about_company=None, new_information=None)]
    s = N.signals(items, labels)
    assert s.values.tolist() == [["AAA", "2026-08-05", "contract_win"]]


def test_gates():
    items, labels = [], []
    for i in range(40):
        items.append(dict(item_id=f"u{i}", supplier="benzinga", headline=f"Bank Upgrades Acme{i} to Buy"))
        labels.append(dict(item_id=f"u{i}", event_type="analyst_upgrade" if i < 36 else "commentary"))
    for i in range(40):
        items.append(dict(item_id=f"f{i}", supplier="fiscal.ai", headline="Bank Downgrades Acme"))   # not Benzinga
        labels.append(dict(item_id=f"f{i}", event_type="other"))
    for i in range(10):
        items.append(dict(item_id=f"o{i}", supplier="benzinga", headline="Acme Prices Public Offering"))
        labels.append(dict(item_id=f"o{i}", event_type="other"))
    for i in range(30):
        items.append(dict(item_id=f"g{i}", supplier="benzinga", headline="Acme Raises FY2026 EPS Guidance"))
        labels.append(dict(item_id=f"g{i}", event_type="guidance_raise" if i < 25 else "earnings_results"))
    g = {x["want"]: x for x in N.gate_results(items, labels)}
    assert g["analyst_upgrade"]["n"] == 40 and g["analyst_upgrade"]["passed"]            # 90 percent exactly
    assert g["analyst_downgrade"]["n"] == 0 and g["analyst_downgrade"]["passed"]
    assert g["offering_or_dilution"]["n"] == 10 and g["offering_or_dilution"]["passed"]   # under 30: not counted
    assert g["guidance_raise"]["n"] == 30 and not g["guidance_raise"]["passed"]           # 83 percent of 30
    labels[39]["event_type"] = "analyst_upgrade"; labels[0]["event_type"] = "other"; labels[1]["event_type"] = "other"
    assert not {x["want"]: x for x in N.gate_results(items, labels)}["analyst_upgrade"]["passed"]


def test_study_refuses_when_hash_differs(tmp_path):
    lab, fr = tmp_path / "labels.jsonl", tmp_path / "frozen.json"
    lab.write_text('{"item_id": "1"}\n')
    with pytest.raises(SystemExit, match="REFUSED"):
        N.verify_frozen(str(lab), str(fr))                           # no frozen file
    fr.write_text(json.dumps(dict(sha256=N.sha256(str(lab)), items=1)))
    assert N.verify_frozen(str(lab), str(fr))["items"] == 1
    lab.write_text('{"item_id": "1"}\n{"item_id": "2"}\n')
    with pytest.raises(SystemExit, match="REFUSED"):
        N.verify_frozen(str(lab), str(fr))
    with pytest.raises(SystemExit, match="not committed"):
        N.verify_committed(str(ROOT / "ops/tools/research/__no_such_frozen__.json"))
