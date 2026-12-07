"""Confluence confirmed buy (docs/design_confluence-test-spec-2026-12-07.md): the port against the design chat's
reference decode and the vendor's markers, the rules against a slow bar by bar simulation, the spec's TSLA table."""
import importlib.util
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "confluence"


def _load(name):
    spec = importlib.util.spec_from_file_location(name + "_t", ROOT / "ops" / "tools" / "research" / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


co, ref = _load("confluence"), _load("confluence_ref")
st, cs = co.st, co.cs
COST = cs.COST


def fixture(name):
    d = pd.read_csv(FIX / name)
    d.columns = ["t", "o", "h", "l", "c", "up", "lo", "ub", "us", "cb", "cs"]
    d["ts"] = pd.to_datetime(d.t.str[:19]) + pd.Timedelta(hours=1)          # Chicago to New York
    d["day"] = d.ts.dt.normalize()
    return d


def test_port_equals_the_reference_and_the_match_table(capsys):
    for path in sorted(FIX.glob("*.csv")):
        d = fixture(path.name)
        bias = path.stem.split("_")[-1]
        mine, theirs = co.confluence(d.c.values, bias), ref.confluence(d.c, bias)
        for a, b in zip(mine[:2], theirs[:2]):
            assert np.allclose(a, b.values, equal_nan=True)
        for a, b in zip(mine[2:], theirs[2:]):
            assert (a == b.values).all()
    tot = co.run_fixtures(str(FIX))
    assert tot.tolist() == [[200, 0, 0], [484, 0, 2], [93, 0, 1], [202, 0, 4]]          # spec section 2, exactly


def test_signals_use_no_later_close():
    c = fixture("AMD_4H_neutral.csv").c.values
    full = co.confluence(c)
    c2 = c.copy()
    c2[2000:] *= 1.3
    cut = co.confluence(c2)
    for a, b in zip(full, cut):
        assert np.array_equal(a[:2000], b[:2000], equal_nan=True)


@pytest.fixture(scope="module")
def prep(tmp_path_factory):
    store = tmp_path_factory.mktemp("c") / "store.pkl"
    pickle.dump([], open(store, "wb"))
    json.dump(dict(cs.FOUR_HOUR, train=["2020-07-01", "2023-06-01"], valid=["2023-06-01", cs.HOLD_START]),
              open(str(store) + ".meta.json", "w"))
    cs.use_store(str(store))
    rng = np.random.default_rng(5)
    out = []
    for k, (name, cut) in enumerate((("TSLA_4H_neutral.csv", 0), ("NVDA_4H_neutral.csv", 0), ("AMD_4H_neutral.csv", 400))):
        x = fixture(name).iloc[cut:].reset_index(drop=True)
        so = 100 * np.exp(np.cumsum(rng.normal(0, 0.004, len(x))))
        sc = so * np.exp(rng.normal(0, 0.003, len(x)))
        liq = np.arange(len(x)) >= 300
        vol = liq & (rng.random(len(x)) < 0.85)
        nm = cs.make_name("ABC"[k], x.day.values, x.o.values, x.h.values, x.l.values, x.c.values, liq, vol,
                          x.ts.values.astype("datetime64[m]"), so, sc, etb=k != 1, ts=x.ts.values)
        out.append(co.attach(st.prepare(nm)))
    st.PREP = out
    return out


def slow(p, rule, holdout=False):
    """One rule, one bar at a time, from spec section 4."""
    key, hold, side = co.RULES[rule]
    n, o, c, t = p["n"], p["o"], p["c"], p["t"]
    hold0 = np.datetime64(cs.HOLD_START)
    _, _, ub, us, cb, csell = ref.confluence(pd.Series(c))
    sig = {"cb": cb, "ub": ub, "cs": csell}[key].values
    cap = n - 1 if holdout else int(np.flatnonzero(t < hold0)[-1])
    out, i = [], 300                                             # 300 bars of warm up
    while i < n - 1:
        if not (sig[i] and p["elig"][i] and (holdout or t[i + 1] < hold0)):
            i += 1
            continue
        if hold:
            x = i + 1 + hold
        else:                                                    # the bar after the next confirmed sell, or after 240 bars
            x = i + 1 + 240
            for q in range(i + 1, min(i + 241, n)):
                if csell.values[q]:
                    x = q + 1
                    break
        if not holdout or t[i + 1] >= hold0:
            if x > cap:
                px, sp, xx, tc = c[cap], p["spc"][cap], cap, True
            else:
                px, sp, xx, tc = o[x], p["spo"][x], x, False
            raw, sret = px / o[i + 1] - 1, sp / p["spo"][i + 1] - 1
            out.append((i, xx, side * raw - COST, side * (raw - sret) - COST, tc))
        i = x                                                    # signals before the exit bar are ignored
    return out


@pytest.mark.parametrize("rule", list(co.RULES))
@pytest.mark.parametrize("holdout", [False, True])
def test_rules_match_the_slow_simulation(prep, rule, holdout):
    total = 0
    for p in prep:
        want = slow(p, rule, holdout)
        i, x, ret, ex, tc = co.trades(p, rule, holdout)
        assert [(int(a), int(b), bool(z)) for a, b, z in zip(i, x, tc)] == [(a, b, z) for a, b, _, _, z in want]
        assert np.allclose(ret, [w[2] for w in want]) and np.allclose(ex, [w[3] for w in want])
        total += len(want)
    assert total >= (2 if holdout else 8)


def test_no_entry_from_2025_before_the_freeze_and_one_open_trade(prep):
    hold0 = np.datetime64("2025-01-01")
    for p in prep:
        assert not p["cb"][:300].any() and not p["ub"][:300].any()
        for rule in co.RULES:
            i, x, _, _, tc = co.trades(p, rule)
            assert (p["t"][i + 1] < hold0).all() and (p["t"][x] < hold0).all()
            assert (i[1:] >= x[:-1]).all()                       # the next signal is on the exit bar or later
            h = co.RULES[rule][1]
            if h:
                assert ((x - i - 1)[~tc] == h).all()
            else:
                assert ((x - i - 1) <= 240).all()
            j, _, _, _, _ = co.trades(p, rule, holdout=True)
            assert (p["t"][j + 1] >= hold0).all()
    tr = co.all_trades("C1-40")
    assert set(tr.columns) >= {"valid", "sym", "ex"} and (tr.d < hold0).all() and (tr.d >= np.datetime64(cs.TRAIN[0])).all()


def test_tsla_table_of_the_spec_from_the_vendor_file():
    """Spec section 8, on the vendor's own TSLA 4 hour prices, every bar eligible, entries before 2025."""
    d = fixture("TSLA_4H_neutral.csv")
    n = len(d)
    p = {"n": n, "o": d.o.values, "c": d.c.values, "t": d.day.values, "spo": np.ones(n), "spc": np.ones(n),
         "elig": np.ones(n, bool), "cap": int(np.searchsorted(d.day.values, np.datetime64("2025-01-01"))) - 1}
    _, _, ub, us, cb, csell = co.confluence(p["c"])
    p.update(cb=cb, ub=ub, cs=csell, ncs=st.next_true(csell))        # the design chat's table uses no warm up
    i, x, ret, _, tc = co.trades(p, "C1-40")
    got = [(str(d.ts[a])[:16], round(p["o"][a + 1], 1), str(d.day[b])[:10], round(p["o"][b], 1), round(100 * (r + COST), 1))
           for a, b, r in zip(i, x, ret)]
    want = [("2019-05-02 13:30", 16.3, "2019-06-03", 12.4, -23.9), ("2020-03-23 09:30", 28.8, "2020-04-21", 47.2, 64.0),
            ("2021-05-20 09:30", 193.1, "2021-06-18", 208.3, 7.9), ("2022-10-13 13:30", 223.9, "2022-11-11", 185.9, -17.0),
            ("2022-12-29 13:30", 120.0, "2023-01-31", 164.6, 37.2), ("2023-04-28 13:30", 163.2, "2023-05-30", 200.1, 22.6),
            ("2023-08-21 13:30", 240.3, "2023-09-20", 267.0, 11.1), ("2023-11-01 09:30", 201.1, "2023-12-01", 233.1, 15.9),
            ("2024-01-30 13:30", 187.0, "2024-02-29", 204.2, 9.2), ("2024-04-24 09:30", 160.8, "2024-05-22", 179.7, 11.7)]
    assert len(got) == len(want) and not tc.any()
    for g, w in zip(got, want):
        assert g[0] == w[0] and g[2] == w[2] and abs(g[1] - w[1]) <= 0.11 and abs(g[3] - w[3]) <= 0.11 and abs(g[4] - w[4]) <= 0.15
    skipped = [str(d.ts[a])[:10] for a in np.flatnonzero(cb[:p["cap"] + 1]) if a not in set(i.tolist())]
    assert skipped == ["2019-05-30", "2022-10-17"]


def test_ten_busiest_weeks_and_stage_one():
    days = (["2022-03-07"] * 5 + ["2022-03-09"] * 2 + ["2022-03-14"] * 6 + ["2022-06-01"] * 1 + ["2022-06-13"] * 3)
    tr = pd.DataFrame({"d": pd.to_datetime(days), "ex": np.arange(len(days)) / 100.0})
    share, calm, weeks = co.busiest(tr, 2)
    assert weeks == [("2022-03-07", 7), ("2022-03-14", 6)] and np.isclose(share, 13 / 17) and len(calm) == 4
    assert co.busiest(tr, 10)[0] == 1.0 and len(co.busiest(tr, 10)[1]) == 0
    assert str(co.week_of(pd.to_datetime(["2022-03-13", "2022-03-14"]))[0])[:10] == "2022-03-07"       # Sunday belongs to the week before
    good = {"n": 400, "ex_mean": 0.02, "ex_med": 0.01, "t_month": 2.5, "ref_ex_mean": 0.0, "ref_ex_med": 0.0}
    d = {"train": good, "valid": dict(good, n=150), "train_calm": {"n": 300, "ex_med": 0.004}, "valid_calm": {"n": 90, "ex_med": 0.002}}
    s = co.stage1(d)
    assert len(s) == 13 and all(s.values())
    assert not co.stage1(dict(d, valid_calm={"n": 90, "ex_med": -0.001}))["valid median above zero without the ten busiest weeks"]
    assert not co.stage1(dict(d, train=dict(good, t_month=1.9)))["train t of 2"]
    assert not co.stage1(dict(d, valid=dict(good, n=99)))["valid trades"]
    assert set(co.TESTED) == {"C1-20", "C1-40", "C1-80"}
