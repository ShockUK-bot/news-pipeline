# Lane specification: ATR trend flip (decoded from IA ATR Model 2.1)

Date: 2026-12-04. Author: design chat, for Claude Code on the trading machine.
Status: research only. Build the indicator and the back test. Nothing goes live from this document.
Origin tag for everything built from it: `atr_trend`.

## 1. What this is

Ian uses a private TradingView indicator, "IA ATR Model [2.1]" (InvestAnswers, invite only, no source). Its rules were reverse engineered from eight "Export chart data" files. This document gives the decoded rules, how well they reproduce the indicator, why the indicator's own back test cannot be trusted, and the test that decides whether the signal is worth a lane.

This is an independent implementation of observed behaviour, written from price data and plotted outputs. Do not name the lane or the code after the vendor.

## 2. Decoded rules (exact)

Inputs: OHLC bars, regular session only, split adjusted, not dividend adjusted. Symbols are per bar unless stated.

**2.1 Band width**

* `TR[i] = max(high[i] - low[i], abs(high[i] - close[i-1]), abs(low[i] - close[i-1]))`
* `ATR[i] = ATR[i-1] + (TR[i] - ATR[i-1]) / 85` (Wilder smoothing, length 85)
* `W[i] = 1.26 * ATR[i]`

**2.2 Raw bands (Supertrend design, centred on the close)**

* `up_raw[i] = close[i] + W[i]`, `lo_raw[i] = close[i] - W[i]`
* `upper[i] = up_raw[i]` if `up_raw[i] < upper[i-1]` or `close[i-1] > upper[i-1]`, else `upper[i-1]`
* `lower[i] = lo_raw[i]` if `lo_raw[i] > lower[i-1]` or `close[i-1] < lower[i-1]`, else `lower[i-1]`

**2.3 Trend state**

* If `trend[i-1]` is up: `trend[i]` is down when `close[i] < lower[i-1]`, otherwise up.
* If `trend[i-1]` is down: `trend[i]` is up when `close[i] > upper[i-1]`, otherwise down.
* A flip is a bar where `trend[i]` differs from `trend[i-1]`. Up flip is a candidate buy, down flip a candidate sell.

**2.4 Signal filter ("Noise Suppression")**

* A flip becomes a signal only if more than N bars have passed since the last accepted flip of either direction. N is 0 for None, 10 for Low, 20 for Medium, 40 for High. (Smallest observed gaps between signals: 1, 11, 21, 41.)
* The chain of accepted flips runs over the whole history. Signals are only displayed from the back test start date.
* A sell that is accepted before any buy has been displayed still resets the wait, but is not displayed.

**2.5 Cloud (display only)**

* The two plotted lines are the 10 bar exponential averages (alpha 2/11) of `upper` and `lower`. Blue or orange is the trend state. The cloud carries no information beyond 2.2 and 2.3.

**2.6 Levels (display only, not used by the lane)**

* Level 6 is the running maximum of `high` since the anchor date. Levels 5 to 1 are 0.764, 0.618, 0.5, 0.382 and 0.236 times Level 6. Level 0 is zero.

**2.7 Other timeframes**

* The same constants (85, 1.26, 10, and N) are used on 1 hour and 4 hour bars.
* Bars are regular session, anchored at 09:30 ET. 1 hour: seven bars a day, the last one is 15:30 to 16:00. 4 hour: two bars a day, 09:30 to 13:30 and 13:30 to 16:00.

## 3. How well the rules reproduce the indicator

| File | Bars | Trend flips | Signals in export | Missed | Extra |
|---|---|---|---|---|---|
| TSLA 1D None | 1,977 | 232 | 171 | 0 | 0 |
| TSLA 1D Low | 1,977 | 232 | 79 | 0 | 0 |
| TSLA 1D Medium | 1,977 | 232 | 51 | 0 | 0 |
| TSLA 1D High | 1,977 | 232 | 31 | 0 | 0 |
| TSLA 4H Medium | 1,712 | 197 | 59 | 0 | 0 |
| TSLA 1H Medium | 1,743 | 140 | 60 | 0 | 0 |
| NVDA 1D Medium | 1,751 | 233 | 50 | 0 | 0 |
| AAPL 1D Medium | 1,890 | 219 | 50 | 0 | 0 |
| Total | | | 551 | 0 | 0 |

* Band width regression: length 85.000 and multiple 1.2600, residual about 1e-12.
* Both plotted lines rebuilt to about 1e-16 relative error on the NVDA, 4H and 1H files. On TSLA and AAPL daily the values match except that the two plot labels are swapped on 4 bars in early 2020 when the smoothed lines cross. Cosmetic.
* One free parameter per file was fitted: the position of the last accepted flip before the export begins (the history before the file is not visible). It only affects the first signals in each file.

## 4. What could not be determined

1. "Deviation" signal logic. Not decoded, no data requested yet.
2. The ATR seed. TradingView seeds Wilder smoothing with a simple average of the first 85 values; this could not be observed. Use at least 600 bars of warm up so the seed does not matter (its weight is then under 0.3 percent).
3. The meaning of "10" beside "Exit Type: FIFO". It has no visible effect; see 5.2.
4. Whether Alpaca bars equal TradingView bars (venue, adjustments). Expect small differences in price and so occasional differences in flip dates.
5. The wait chain depends on where history starts, so Low, Medium and High signals on Alpaca data can differ in phase from TradingView. Chains realign after any quiet stretch longer than N.

## 5. Why the indicator's own back test is not evidence

**5.1 It fills at the open of the bar whose close creates the signal.** The signal needs `close[i]`, but the built in back test ("Order Trigger: Bar Open") trades at `open[i]`. That is look ahead. On signal bars the move from open to close went the signal's way 85 to 100 percent of the time, by 1.4 to 3.6 percent on average, and the back test collects that for free.

**5.2 The table was reproduced, which confirms 5.1.** TSLA daily, Medium, start 2021-01-04, capital 100,000, each buy spends 30 percent of cash, each sell closes the whole oldest lot, fill at `open[i]`: 26 buys, 23 sells, win rate 69.57 percent, cash 95,823. TradingView shows 26, 23, 69.57 percent and 95,822.

**5.3 Same signals, same sizing, fill moved to the next bar's open** (profit on 100,000 since 2021-01-04):

| File | Fill at signal bar open (as TradingView) | Fill at next bar open | Buy and hold |
|---|---|---|---|
| TSLA 1D Medium | 42,573 | 8,034 | 71,000 |
| TSLA 1D None | 781,934 | 26,177 | 71,000 |
| TSLA 1D Low | 272,366 | 144,165 | 71,000 |
| TSLA 1D High | 80,127 | 39,818 | 71,000 |
| NVDA 1D Medium | 144,602 | 91,986 | 951,000 |
| AAPL 1D Medium | 56,495 | 37,787 | 158,000 |

**5.4 Other weaknesses.** No fees or slippage. The 30 percent in, one lot out sizing accumulates shares, so totals mostly reflect how much stock was held through the 2022 fall and recovery. The 4 hour and 1 hour totals Ian saw (295,062 and 298,164) come from more signals, each collecting the look ahead in 5.1. The vendor's guide advises tuning settings per asset for the best past result. The published community sheet gives win rates only.

**5.5 First look at the signals, honest fill (entry at next open, raw return, not against SPY).** Mean return after 10 sessions, daily Medium since 2021: TSLA buys minus 0.17 percent (26 signals) against 0.87 for any day; NVDA buys 5.13 (19) against 1.98; AAPL buys 1.53 (18) against 0.84. Sells were followed by gains in all three. Three stocks and about 20 signals each decide nothing. This is why section 7 exists.

## 6. Overlap with ideas already tested and rejected

Checked against the list in `claude_current-state-2026-12-03.md`.

* Not the same as any rejected item. It is trend following on single stocks with an ATR trailing band, held for days to weeks.
* Nearest neighbours: "trend day rule" (intraday, different) and "new 252 day highs on volume" (a different trigger, lagged the market). The state document lists "a plain systematic portfolio (trend or momentum)" as not yet tried, on ETFs; this is the single stock cousin.
* The short side must respect the recurring finding: effects on the short side have sat in names that cannot be borrowed.
* It is a standard public design. The prior expectation is no edge. The test below is built to say so plainly if that is the case.

## 7. The test (proves or disproves)

**7.1 Build**

* `ops/tools/research/atr_trend.py`: the indicator in section 2 as a pure function of a bar series, plus the study.
* Acceptance test 1: on the eight TradingView export files (Ian will supply them; put them in `tests/fixtures/atr_trend/`), using the OHLC columns in the files, reproduce both `Plot` columns and every `Buy` and `Sell` flag. Allow the one seed parameter in section 3. Expected: 551 of 551.
* Acceptance test 2: reproduce 5.2 (26 buys, 23 sells, 69.57 percent, cash 95,823 within 5 dollars).

**7.2 Data**

* Universe: point in time, previous close 5 dollars or more and ADV20 25 million dollars or more (the event study universe, about 2,500 names).
* Daily bars: three years of test window plus 600 bars of warm up before it. Split adjusted only.
* 1 hour and 4 hour bars: built from Alpaca minute bars, regular session, as in 2.7, with 600 bars of warm up.
* SPY over the same dates. The broker's `easy_to_borrow` and `shortable` flags as of the run date.

**7.3 Trades to measure**

Entry and exit fill at the open of the bar after the signal bar. Never at the signal bar's open or close.

| Tag | Bars | Filter N | Side | Entry | Exit |
|---|---|---|---|---|---|
| `atr_trend_d1_m` (primary) | 1D | 20 | Long | Buy signal | Next sell signal |
| `atr_trend_d1_m_short` | 1D | 20 | Short | Sell signal | Next buy signal |
| `atr_trend_d1_raw` | 1D | 0 | Long and short, reported separately | Up flip, down flip | Opposite flip |
| `atr_trend_h4_m` | 4H | 20 | Long and short, reported separately | Signal | Opposite signal |
| `atr_trend_h1_m` | 1H | 20 | Long and short, reported separately | Signal | Opposite signal |

The primary is fixed in advance: `atr_trend_d1_m`, long. The others are reported in full beside it. No variant is promoted for being the best of the set, and no constants are tuned.

Also report, for the primary only, fixed holds of 5, 10 and 20 sessions from entry, to compare with the earlier event studies.

**7.4 What to report, for every row in 7.3**

* Number of trades, mean and median return per trade after costs, the same in excess of SPY over the identical holding window, share of winners, t statistic on the excess, average and median holding time.
* Costs: 0.10 percent round trip, as in the event study. Shorts: no borrow fee modelled, stated as a known omission.
* Three yearly folds.
* By liquidity tier: ADV20 25 to 100 million, 100 million to 1 billion, above 1 billion.
* Every short row split by `easy_to_borrow` today, with the caveat that today's flag is not point in time.
* Worst single trades and the share of trades that moved more than 15 percent and 30 percent against the position.
* For reference only (not the headline): the mean return of all stock days in the universe over 5, 10 and 20 sessions against SPY.
* Missing delisted names: state it.

**7.5 Pass and fail, fixed in advance**

The primary passes only if all hold: mean excess over SPY after costs above zero with t of 3 or more; median excess above zero; positive in each of the three yearly folds; not carried by the lowest liquidity tier alone. A short row passes only if the same holds within names that are easy to borrow.

If the primary fails, the idea joins the tested and failed list and nothing is built. A secondary row that looks good while the primary fails is a lead for a new, separately specified test, not a lane.

## 8. If it passes: lane outline (not to be built yet)

* First step is a shadow journal, as with `journal.gap_shadow`: record each signal with borrow flags at that moment and complete the outcome later.
* Signals are final only at the close. Evaluate after 16:00 ET on official bars; orders go in for the next open as limit orders. No order is placed on a provisional signal during the session.
* Universe: the liquid universe in 7.2.
* Sizing proposal: risk 0.5 percent of equity between entry and a catastrophe stop at entry minus 2 W for longs (plus 2 W for shorts), capped at 10 percent of equity per position and 10 open positions. Claude Code to align this with the A3 risk conventions.
* Exits: the opposite signal, the catastrophe stop, and existing kill switches.
* Trading hours: entries and exits at the regular open only.
* Prerequisite: this lane holds overnight for days or weeks. The catastrophe stop must protect outside regular hours first (open item in the 2026-12-03 state document). Shorts need the gross short cap reviewed.

## 9. What to hand back

A dated review document in `docs/` with the tables in 7.4, the two acceptance test results, and a one line verdict against 7.5.
