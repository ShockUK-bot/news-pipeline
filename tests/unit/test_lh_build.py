"""Long horizon research, part 1: reported figures as first reported, quarters, ticker pieces, signals, the lock."""
import os
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ops" / "tools" / "research"))
import lh_build as B  # noqa: E402
import lh_fetch as F  # noqa: E402

CT = ZoneInfo("America/Chicago")
o = B.ordn


def fact(start, end, val, filed, form="10-Q"):
    return dict(start=start, end=end, val=val, filed=filed, form=form, accn="x")


def doc(sales=(), op=(), eps=(), tag="Revenues"):
    return {"facts": {"us-gaap": {
        tag: {"units": {"USD": list(sales)}},
        "OperatingIncomeLoss": {"units": {"USD": list(op)}},
        "EarningsPerShareDiluted": {"units": {"USD/shares": list(eps)}}}}}


# ---------------------------------------------------------------- download rules

def test_download_window_is_16_to_04_central():
    at = lambda h: datetime(2026, 12, 8, h, 30, tzinfo=CT)
    assert F.allowed_now(at(16)) and F.allowed_now(at(23)) and F.allowed_now(at(0)) and F.allowed_now(at(3))
    assert not F.allowed_now(at(4)) and not F.allowed_now(at(9)) and not F.allowed_now(at(15))


def test_bar_request_never_reaches_past_2024_and_a_later_bar_is_not_kept():
    assert F.BAR_END == "2024-12-31" and F.BAR_START == "2015-01-01"
    assert F.keep_bar({"t": "2024-12-31T05:00:00Z"})
    assert not F.keep_bar({"t": "2025-01-02T05:00:00Z"})
    assert F.QUARTERS[0] == "2014q1" and F.QUARTERS[-1] == "2024q4" and len(F.QUARTERS) == 44
    assert F.ALPACA_GAP >= 0.6 and F.SEC_GAP >= 1.0


def test_candidate_ticker_is_the_most_frequent_leading_letters():
    assert F.candidate(["twtr-20220930.htm", "twtr-20211231_htm.xml", "d123456d10q.htm"]) == "TWTR"
    assert F.candidate(["0001-10q.xml", ""]) is None
    assert F.candidate(["b-1.xml", "a-1.xml"]) == "A"            # a tie does not depend on row order
    assert F.alpaca_symbol("BRK-B") == "BRK.B"


def test_company_ticker_prefers_the_current_file():
    fil = [dict(cik=1, form="10-K", filed="2020-02-01", instance="zzz-2019.xml"),
           dict(cik=2, form="10-Q", filed="2016-05-01", instance="old-2016.xml"),
           dict(cik=3, form="10-Q", filed="2016-05-01", instance="0000950123.xml")]
    c = F.company_tickers(fil, {1: "AAA"})
    assert c[1]["ticker"] == "AAA" and c[1]["source"] == "current"
    assert c[2]["ticker"] == "OLD" and c[2]["source"] == "candidate"
    assert c[3]["ticker"] is None and c[3]["source"] == "none"


# ---------------------------------------------------------------- the quarter builder

def test_plain_quarter():
    d = doc(sales=[fact("2022-01-01", "2022-03-31", 100e6, "2022-05-02")])
    t = B.quarter_table(d)
    assert t["ends"] == [o("2022-03-31")] and t["sales"] == [(100e6, o("2022-05-02"))] and t["op"] == [None]


def test_fourth_quarter_is_annual_minus_nine_months_public_on_the_annual_filing():
    d = doc(sales=[fact("2022-01-01", "2022-09-30", 300e6, "2022-11-01"),
                   fact("2022-07-01", "2022-09-30", 110e6, "2022-11-01"),
                   fact("2022-01-01", "2022-12-31", 420e6, "2023-02-20", "10-K")])
    t = B.quarter_table(d)
    assert t["ends"] == [o("2022-09-30"), o("2022-12-31")]
    assert t["sales"][1] == (120e6, o("2023-02-20"))


def test_fourth_quarter_from_three_quarters_when_no_nine_month_figure():
    q = [fact("2022-01-01", "2022-03-31", 100e6, "2022-05-01"), fact("2022-04-01", "2022-06-30", 101e6, "2022-08-01"),
         fact("2022-07-01", "2022-09-30", 102e6, "2022-11-01")]
    t = B.quarter_table(doc(sales=q + [fact("2022-01-01", "2022-12-31", 410e6, "2023-02-20", "10-K")]))
    assert t["sales"][-1] == (107e6, o("2023-02-20"))
    t = B.quarter_table(doc(sales=q[:2] + [fact("2022-01-01", "2022-12-31", 410e6, "2023-02-20", "10-K")]))
    assert t["ends"][-1] == o("2022-06-30")                      # two quarters only: no fourth quarter is made up


def test_restated_figure_is_ignored():
    d = doc(sales=[fact("2022-01-01", "2022-03-31", 100e6, "2022-05-02"),
                   fact("2022-01-01", "2022-03-31", 90e6, "2023-05-02"),           # restated a year later
                   fact("2022-01-01", "2022-03-31", 95e6, "2022-08-15", "10-Q/A")])
    assert B.quarter_table(d)["sales"] == [(100e6, o("2022-05-02"))]


def test_figure_filed_in_2025_is_dropped_at_loading():
    d = doc(sales=[fact("2024-07-01", "2024-09-30", 100e6, "2024-11-01"),
                   fact("2024-10-01", "2024-12-31", 105e6, "2025-02-01"),
                   fact("2024-01-01", "2024-12-31", 400e6, "2025-02-01", "10-K"),
                   fact("2023-07-01", "2023-09-30", 77e6, "2025-01-01")])           # first filed on the lock day itself
    ex = B.extract(d)
    assert [r[3] for r in ex["sales"]] == ["2024-11-01"]
    t = B.quarter_table(d)
    assert t["ends"] == [o("2024-09-30")]
    assert all(x[1] < B.LOCK_ORD for m in B.METRICS for x in t[m] if x)


def test_other_forms_and_units_are_not_used():
    d = doc(sales=[fact("2022-01-01", "2022-03-31", 100e6, "2022-04-20", "8-K")])
    assert B.quarter_table(d)["ends"] == []
    d = {"facts": {"us-gaap": {"Revenues": {"units": {"EUR": [fact("2022-01-01", "2022-03-31", 1e8, "2022-05-02")]}}}}}
    assert B.quarter_table(d)["ends"] == []


def test_between_sales_tags_the_first_filed_wins_and_preference_breaks_a_tie():
    early = fact("2017-07-01", "2017-09-30", 50e6, "2017-11-01")
    late = fact("2017-07-01", "2017-09-30", 48e6, "2018-11-01")                     # shown again under the newer tag
    d = {"facts": {"us-gaap": {"SalesRevenueNet": {"units": {"USD": [early]}},
                               "RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [late]}}}}}
    assert B.quarter_table(d)["sales"] == [(50e6, o("2017-11-01"))]
    same = fact("2017-07-01", "2017-09-30", 49e6, "2017-11-01")
    d = {"facts": {"us-gaap": {"SalesRevenueNet": {"units": {"USD": [early]}}, "Revenues": {"units": {"USD": [same]}}}}}
    assert B.quarter_table(d)["sales"] == [(49e6, o("2017-11-01"))]


# ---------------------------------------------------------------- ticker pieces

def test_pieces_split_at_a_gap_of_more_than_ten_sessions():
    assert B.split_pieces([0, 1, 2, 13, 14]) == [(0, 4)]          # 10 sessions missing: one piece
    assert B.split_pieces([0, 1, 2, 14, 15]) == [(0, 2), (3, 4)]  # 11 missing: two pieces
    assert B.split_pieces([]) == []


def _bars(days, px=10.0):
    return [(d, px, px, px, px, 1_000_000) for d in days]


def _sessions(a, z):
    return [d.strftime("%Y-%m-%d") for d in pd.bdate_range(a, z)]


def test_reused_ticker_goes_to_two_companies_and_unclaimed_or_doubly_claimed_pieces_are_dropped():
    ses = _sessions("2015-01-02", "2024-12-31")
    old, new = [d for d in ses if d <= "2018-06-07"], [d for d in ses if "2021-03-01" <= d <= "2022-12-23"]
    split = {"SPY": _bars(ses), "MON": _bars(old + new), "HALT": _bars([d for d in ses if not "2019-03-01" <= d <= "2019-06-28"]),
             "GONE": _bars([d for d in ses if d <= "2020-04-02"]), "ORPH": _bars(ses[:300]), "DUP": _bars(ses)}
    comp = {"1": dict(ticker="MON", filed=["2015-10-29", "2018-04-05"]),                # the first company
            "2": dict(ticker="MON", filed=["2021-11-12", "2022-08-10"]),                # a later user of the ticker
            "3": dict(ticker="HALT", filed=["2016-03-01", "2023-03-01"]),               # a long halt: two pieces, one company
            "4": dict(ticker="GONE", filed=["2019-11-01"]),                             # stops trading
            "5": dict(ticker="ORPH", filed=["2023-03-01"]),                             # no filing near the piece
            "6": dict(ticker="DUP", filed=["2016-03-01"]), "7": dict(ticker="DUP", filed=["2020-03-01"]),
            "8": dict(ticker="NOBARS", filed=["2016-03-01"])}
    df, rec = B.assemble(split, split, comp)
    end = df.groupby("cik").d.max()
    assert end[1] == "2018-06-07" and df[df.cik == 2].d.min() == "2021-03-01" and end[2] == "2022-12-23"
    assert df[df.cik == 3].d.min() == ses[0] and end[3] == ses[-1] and len(df[df.cik == 3]) == len(split["HALT"])
    assert end[4] == "2020-04-02"
    assert 5 not in end.index and [x[0] for x in rec["unclaimed"]] == ["ORPH"]
    assert 6 not in end.index and 7 not in end.index and rec["two_claims"][0][0] == "DUP" and rec["two_claims"][0][3] == [6, 7]
    assert rec["no_bars"] == ["NOBARS"] and rec["given"] == 5
    assert set(df[df.cik == 0].sym) == {"SPY"}


def test_company_in_the_current_ticker_file_wins_over_candidates():
    ses = _sessions("2016-01-04", "2024-12-31")
    split = {"SPY": _bars(ses), "F": _bars(ses)}
    comp = {"1": dict(ticker="F", source="current", filed=["2016-02-01", "2024-10-01"]),
            "2": dict(ticker="F", source="candidate", filed=["2017-05-01", "2019-05-01"]),     # an agent's file names
            "3": dict(ticker="F", source="candidate", filed=["2021-05-01"])}
    df, rec = B.assemble(split, split, comp)
    assert set(df.cik) == {0, 1} and rec["two_claims"] == [] and rec["merged"] == {} and len(rec["current_wins"]) == 1


def test_earlier_sec_number_of_the_same_company_is_merged_and_others_are_not():
    info = {1: dict(source="current", filed=[o("2019-05-08"), o("2024-11-01")]),
            2: dict(source="candidate", filed=[o("2016-02-01"), o("2019-02-05")]),              # the old registrant
            3: dict(source="candidate", filed=[o("2016-02-01"), o("2021-02-05")]),              # overlaps: not a predecessor
            4: dict(source="candidate", filed=[o("2014-02-01"), o("2016-01-20")]),              # before 2, and close to it
            5: dict(source="candidate", filed=[o("2014-02-01"), o("2015-01-20")])}              # more than 200 days before 2
    assert B.resolve([1, 2, 3], info) == (1, [2], "current")
    assert B.resolve([1, 2, 4], info) == (1, [2, 4], "current")
    assert B.resolve([1, 2, 5], info) == (1, [2], "current")
    assert B.resolve([1, 3], info) == (1, [], "current")
    assert B.resolve([4, 2], info) == (2, [4], "chain")                                          # no current company: one after the other
    assert B.resolve([2, 3], info) is None and B.resolve([5, 2], info) is None                   # overlap, or too far apart: dropped
    two = dict(info); two[3] = dict(source="current", filed=info[3]["filed"])
    assert B.resolve([1, 3], two) is None


def test_figures_of_an_earlier_sec_number_are_pooled_as_first_reported():
    old = doc(sales=[fact("2018-10-01", "2018-12-31", 90e6, "2019-02-05")])
    new = doc(sales=[fact("2018-10-01", "2018-12-31", 88e6, "2020-02-05"),                       # shown again a year later, restated
                     fact("2019-10-01", "2019-12-31", 120e6, "2020-02-05")])
    t = B.quarter_table(new, old)
    assert t["sales"] == [(90e6, o("2019-02-05")), (120e6, o("2020-02-05"))]
    assert B.quarter_table(new)["sales"][0] == (88e6, o("2020-02-05"))


def test_claim_reaches_200_days_before_and_after_the_piece():
    a, z = o("2020-01-02"), o("2020-12-31")
    assert B.claimants(a, z, {1: [a - 200], 2: [z + 200], 3: [a - 201], 4: [z + 201], 5: [a + 30]}) == [1, 2, 5]


def test_store_holds_no_bar_after_2024():
    ses = _sessions("2024-06-03", "2025-03-31")                    # a feed that wrongly returns 2025 bars
    split = {"SPY": _bars(ses), "AAA": _bars(ses)}
    df, _ = B.assemble(split, split, {"1": dict(ticker="AAA", filed=["2024-08-01"])})
    assert df.d.max() == "2024-12-31" and len(df[df.cik == 1]) == len([d for d in ses if d < "2025-01-01"])
    assert B.lock_filter(pd.DataFrame(dict(d=["2024-12-31", "2025-01-02"]))).d.tolist() == ["2024-12-31"]


def test_real_store_and_quarters_hold_nothing_from_2025():
    if not os.path.exists(B.STORE) or not os.path.exists(B.QUARTERS_PKL):
        pytest.skip("the long horizon store is not built on this machine")
    assert pd.read_pickle(B.STORE).d.max() <= "2024-12-31"
    q = pd.read_pickle(B.QUARTERS_PKL)
    assert max(x[1] for t in q.values() for m in B.METRICS for x in t[m] if x) < B.LOCK_ORD


# ---------------------------------------------------------------- formation days and the liquid rule

def test_formation_days_are_month_ends_from_2016_03_to_2024_11():
    days = B.formation_days(_sessions("2015-01-02", "2024-12-31"))
    assert days[0] == "2016-03-31" and days[-1] == "2024-11-29" and len(days) == 105


def test_liquid_rule():
    ses = _sessions("2020-01-02", "2020-03-31")
    def fr(cik, px, vol):
        return pd.DataFrame(dict(cik=cik, sym=f"S{cik}", d=ses, o=px, h=px, l=px, c=px, v=vol, ao=px, ac=px))
    df = pd.concat([fr(1, 10.0, 3_000_000), fr(2, 4.99, 9_000_000), fr(3, 10.0, 2_000_000), fr(0, 300.0, 1e8),
                    fr(4, 10.0, 3_000_000).iloc[-19:]])
    liq = B.liquid_on(df, ["2020-03-31"])
    assert liq["2020-03-31"] == {1}                                # 2: price; 3: volume; 4: only 19 sessions; 0 is SPY


# ---------------------------------------------------------------- signals

def table(n=14, sales=None, op=None, eps=None, last_end="2022-03-31", lag_days=35):
    """n quarters ending at last_end, each public lag_days after its end. Lists run oldest to newest."""
    ends = [(pd.Timestamp(last_end) - pd.DateOffset(months=3 * k) + pd.offsets.MonthEnd(0)).date().toordinal()
            for k in range(n - 1, -1, -1)]
    col = lambda vals: [None if vals is None or vals[i] is None else (vals[i], ends[i] + lag_days) for i in range(n)]
    return dict(ends=ends, sales=col(sales), op=col(op), eps=col(eps))


def test_sales_signals():
    sales = [100e6] * 8 + [100e6, 110e6, 120e6, 130e6, 132e6, 165e6]
    # q0=165 vs q4=110: growth 0.5; q1=132 vs q5=100: growth 0.32
    s = B.signals_at(table(sales=sales), o("2022-05-31"))
    assert s["S2"] == pytest.approx(0.5) and s["S1"] == pytest.approx(0.5 - 0.32) and "S3" not in s and "S4" not in s


def test_sales_growth_needs_ten_million_a_year_earlier():
    sales = [100e6] * 9 + [9.9e6, 120e6, 130e6, 132e6, 165e6]
    assert "S2" not in B.signals_at(table(sales=sales), o("2022-05-31"))


def test_margin_signal():
    sales = [100e6] * 13 + [200e6]
    op = [10e6] * 13 + [30e6]
    assert B.signals_at(table(sales=sales, op=op), o("2022-05-31"))["S3"] == pytest.approx(0.15 - 0.10)


def test_profit_signal_uses_the_last_eight_yearly_changes_and_needs_six():
    eps = [1.0, 1.0, 1.0, 1.0, 1.1, 1.3, 1.2, 1.5, 1.3, 1.2, 1.6, 1.4, 1.9, 2.2]
    ch = [eps[i] - eps[i - 4] for i in range(6, 14)]               # the eight changes ending at q0
    import statistics
    s = B.signals_at(table(eps=eps), o("2022-05-31"))
    assert s["S4"] == pytest.approx(ch[-1] / statistics.stdev(ch))
    assert "S4" not in B.signals_at(table(n=9, eps=eps[-9:]), o("2022-05-31"))   # five changes only


def test_stale_quarter_gives_no_signal_and_a_figure_not_yet_public_is_not_used():
    sales = [100e6] * 8 + [100e6, 110e6, 120e6, 130e6, 132e6, 165e6]
    t = table(sales=sales)                                          # q0 public 2022-05-05
    pub = t["sales"][-1][1]
    assert "S2" in B.signals_at(t, pub + 135) and B.signals_at(t, pub + 136) == {}
    before = B.signals_at(t, pub)                                   # public ON the formation day is not "before" it
    assert before["S2"] == pytest.approx(132 / 100 - 1)             # the quarter before is q0 then


def test_signals_refuse_a_formation_day_in_the_locked_period():
    with pytest.raises(AssertionError):
        B.signals_at(table(sales=[100e6] * 14), date(2025, 1, 31).toordinal())


def test_s5_is_the_average_rank_among_companies_with_all_three():
    rows = {1: dict(S1=0.1, S3=0.1, S4=1.0), 2: dict(S1=0.2, S3=0.3, S4=3.0), 3: dict(S1=0.3, S3=0.2, S4=2.0),
            4: dict(S1=9.0, S3=9.0)}
    B.add_s5(rows)
    assert "S5" not in rows[4]
    assert rows[1]["S5"] == pytest.approx(1 / 3) and rows[2]["S5"] == pytest.approx((2 / 3 + 1 + 1) / 3)
    assert rows[3]["S5"] == pytest.approx((1 + 2 / 3 + 2 / 3) / 3)


def test_gate_rule():
    ses = _sessions("2015-01-02", "2024-12-31")
    def fr(cik, sym, last):
        d = [x for x in ses if x <= last]
        return pd.DataFrame(dict(cik=cik, sym=sym, d=d, o=1.0, h=1.0, l=1.0, c=1.0, v=1, ao=1.0, ac=1.0))
    df = pd.concat([fr(1, "TWTR", "2022-10-20"), fr(2, "ATVI", "2023-10-03"), fr(3, "MON", "2018-06-07"),
                    fr(4, "MON", "2022-12-23"), fr(0, "SPY", "2024-12-31")])
    g = {s: ok for s, _, _, ok in B.gate(df, ses)}
    assert g["TWTR"] and not g["ATVI"] and g["MON"] and not g["SIVB"] and len(g) == 20
