"""Long horizon research, study A: marks, cohorts, overlapping portfolios, pass marks, the lock."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ops" / "tools" / "research"))
import lh_a as A  # noqa: E402
import lh_build as B  # noqa: E402


def store(seed=1, n=30, gone=(3, 7), late=(5,)):
    """SPY plus n companies on business days 2016-03-01 to 2024-12-31; some stop trading, some start late."""
    rng = np.random.default_rng(seed)
    ses = [d.strftime("%Y-%m-%d") for d in pd.bdate_range("2016-03-01", "2024-12-31")]
    frames = []
    for c in range(0, n + 1):
        px = 50 * np.exp(np.cumsum(rng.normal(0.0003, 0.02, len(ses))))
        op = px * np.exp(rng.normal(0, 0.003, len(ses)))
        f = pd.DataFrame(dict(cik=c, sym="SPY" if c == 0 else f"S{c}", d=ses, o=op, h=px, l=px, c=px, v=2_000_000, ao=op * 0.9, ac=px * 0.9))
        if c in gone:
            f = f[f.d <= "2019-08-14"]
        if c in late:
            f = f[f.d >= "2018-02-07"]
        frames.append(f)
    return pd.concat(frames, ignore_index=True), ses


def test_month_firsts_and_marks_stop_before_2025():
    df, ses = store()
    firsts = A.month_firsts(ses)
    assert firsts[0] == "2016-04-01" and firsts[-1] == "2024-12-02" and len(firsts) == 105
    months, marks, ok = A.build_marks(df, "close")
    assert months[0] == "2016-04" and months[-1] == "2024-12" and len(marks) == len(months) + 1
    assert marks.index[-1] == "2024-12-31 close" and all(str(i) < "2025" for i in marks.index)
    months, marks, ok = A.build_marks(df, "drop")
    assert months[-1] == "2024-11" and marks.index[-1] == "2024-12-02" and len(marks) == len(months) + 1


def test_the_study_refuses_to_run_while_december_2024_is_undecided():
    df, _ = store()
    with pytest.raises(SystemExit):
        A.build_marks(df, None)


def test_marks_refuse_a_store_with_locked_bars():
    df, _ = store()
    bad = pd.concat([df, df.iloc[[-1]].assign(d="2025-01-02")])
    with pytest.raises(AssertionError):
        A.build_marks(bad, "close")


def test_gone_company_stays_at_its_last_adjusted_close():
    df, _ = store()
    months, marks, ok = A.build_marks(df, "close")
    last = df[(df.cik == 3)].iloc[-1]
    assert last.d == "2019-08-14"
    after = marks.loc[marks.index > "2019-08-14", 3]
    assert np.allclose(after, last.ac) and not ok.loc["2019-09-02", 3] and ok.loc["2019-08-01", 3]
    assert marks.loc["2019-08-01", 3] == df[(df.cik == 3) & (df.d == "2019-08-01")].ao.iloc[0]   # an open while it trades
    assert np.isnan(marks.loc["2018-02-01", 5]) and not ok.loc["2018-02-01", 5]                  # not listed yet


def slow_cell(cohorts, hold, marks, n_months):
    """Position by position: one dollar in each name at entry, values followed month by month."""
    rets = {m: [] for m in range(n_months)}
    for j, members in cohorts.items():
        if not members:
            continue
        value = {c: 1.0 for c in members}
        for k in range(1, hold + 1):
            if j + k >= len(marks):
                break
            start = sum(value.values())
            for c in members:
                value[c] = marks.iloc[j + k][c] / marks.iloc[j][c]
            r = sum(value.values()) / start - 1
            if k == 1:
                r -= 0.001
            rets[j + k - 1].append(r)
    return np.array([sum(v) / len(v) if v else np.nan for v in rets.values()])


@pytest.mark.parametrize("hold", [3, 6, 12])
def test_portfolio_returns_match_the_slow_simulation(hold):
    df, _ = store(seed=hold)
    months, marks, ok = A.build_marks(df, "close")
    rng = np.random.default_rng(7)
    cohorts = {}
    for j in range(len(months)):
        pool = [c for c in range(1, 31) if ok.iloc[j][c]]
        cohorts[j] = sorted(rng.choice(pool, size=6, replace=False).tolist())
    col = {c: i for i, c in enumerate(marks.columns)}
    fast, count, repl = A.cell_series(cohorts, hold, marks.to_numpy(), col, len(months))
    slow = slow_cell(cohorts, hold, marks, len(months))
    assert np.allclose(fast, slow, equal_nan=True) and not np.isnan(fast).any()
    assert count[0] == 6 and count[hold:].min() >= 6 and count.max() <= 6 * hold
    assert 0 <= np.nanmin(repl) and np.nanmax(repl) <= 1


def test_cost_is_charged_once_in_the_first_month():
    M = np.array([[10.0], [11.0], [12.1], [12.1]])
    r = A.cohort_returns([5], 0, 3, M, {5: 0})
    assert r[0] == (0, pytest.approx(0.10 - 0.001)) and r[1] == (1, pytest.approx(0.10)) and r[2] == (2, pytest.approx(0.0))
    assert A.cohort_returns([5], 2, 12, M, {5: 0}) == [(2, pytest.approx(-0.001))]     # the marks end: no month is invented


def test_top_tenth():
    vals = {c: float(c) for c in range(1, 101)}
    assert A.top_tenth(vals) == list(range(100, 90, -1)) and A.top_tenth(vals, bottom=True) == list(range(1, 11))
    assert len(A.top_tenth({c: 1.0 for c in range(44)})) == 4 and A.top_tenth({1: 1.0, 2: 1.0, 3: 1.0, 4: 1.0, 5: 1.0}) == [1]


def test_momentum_is_the_return_from_twelve_months_to_one_month_before():
    df, ses = store()
    days = B.formation_days(ses)
    assert days[0] == "2016-03-31"
    mom = A.momentum_values(df, days, ses)
    assert mom["2016-03-31"] == {}                                   # this built store starts in 2016-03: no history yet
    d = "2019-06-28"
    a = df[(df.cik == 9) & (df.d == "2018-06-29")].ac.iloc[0]; z = df[(df.cik == 9) & (df.d == "2019-05-31")].ac.iloc[0]
    assert mom[d][9] == pytest.approx(z / a - 1)


def test_statistics():
    r = np.array([0.10, -0.50, 0.20, np.nan])
    s = A.stats(r)
    assert s["n"] == 3 and s["worst"] == -0.5 and s["fall"] == pytest.approx(-0.5) and s["median"] == pytest.approx(0.10)
    assert s["yearly"] == pytest.approx((1.1 * 0.5 * 1.2) ** 4 - 1)
    v = A.versus(np.array([0.02, 0.03, 0.01, 0.02]), np.array([0.01, 0.01, 0.01, 0.03]))
    d = np.array([0.01, 0.02, 0.0, -0.01])
    assert v["mean"] == pytest.approx(d.mean()) and v["t"] == pytest.approx(d.mean() / (d.std(ddof=1) / 2)) and v["share"] == 0.5


def _months():
    return [f"{y}-{m:02d}" for y in range(2016, 2025) for m in range(1, 13) if (y, m) >= (2016, 4)]


def test_pass_lines():
    months = _months()
    n = len(months)
    rng = np.random.default_rng(3)
    uni = rng.normal(0.008, 0.03, n); spy = uni - 0.001
    good = uni + 0.004 + rng.normal(0, 0.002, n)
    count = np.full(n, 80)
    assert all(v for _, v in A.pass_lines(months, good, count, good, spy, uni))
    few = np.where(A.span(months, *A.VALID), 40, 80)
    assert [v for _, v in A.pass_lines(months, good, few, good, spy, uni)][0] is False
    noisy = uni + rng.normal(0.0005, 0.03, n)
    assert not A.pass_lines(months, noisy, count, good, spy, uni)[2][1]              # t below 2.0
    bad_val = np.where(A.span(months, *A.VALID), uni - 0.004, good)
    res = dict(A.pass_lines(months, bad_val, count, good, spy, uni))
    assert not res["5 validation: mean above SPY and above the universe"] and res["2 train: mean above SPY and above the universe"]
    assert not A.pass_lines(months, good, count, uni - 0.002, spy, uni)[6][1]        # momentum in disguise
    assert A.TRAIN == ("2016-04", "2021-12") and A.VALID == ("2022-01", "2024-12") and A.HOLDS == (3, 6, 12) and A.COST == 0.001
