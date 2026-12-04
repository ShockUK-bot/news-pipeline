# ATR trend flip review 2026-12-04

Requested by the design chat spec `docs/design_atr-trend-lane-spec-2026-12-04.md`. Research only: no lane, no config change, no migration, no restart, no orders. Nothing in `src/` was touched.

## Verdict

**Primary `atr_trend_d1_m`, long: FAIL against spec 7.5.** All four conditions fail. No secondary row passes either. The idea joins the tested and failed list.

| Condition (spec 7.5) | Result |
|---|---|
| Mean excess over SPY after costs above zero with t of 3 or more | No. Mean -1.04 percent, t -3.4 by entry day, -3.0 by entry month |
| Median excess above zero | No. -0.92 percent |
| Positive in each of the three yearly folds | No. -2.64, -1.22, +0.29 percent |
| Not carried by the lowest liquidity tier alone | No. All three tiers are negative: -1.29, -0.81, -0.81 percent |

## What was built

* `ops/tools/research/atr_trend.py`: the indicator of spec section 2 as pure functions of a bar series (`indicator`, `accept`, `displayed`, `cloud`, `session_bars`), and the study (`daily`, `intraday` and `compare` modes).
* `ops/tools/research/atr_trend_fetch.py`: daily bars, 30 minute bars and today's borrow flags from Alpaca. Read only.
* `tests/unit/test_atr_trend.py`: the acceptance tests.
* The constants are the spec's (85, 1.26, waits 0, 10, 20, 40). Nothing was tuned and no variant was added after seeing results.

## Acceptance tests

| Test | Result |
|---|---|
| Design chat reference, `atr_trend_ref.py` on the eight exports | TOTAL signals 551, missed 0, extra 0. TSLA table with fill at the signal bar open: buys 26, sells 23, win 69.57, cash 95,823 |
| Own indicator, every Buy and Sell flag in the eight exports (spec 7.1, test 1) | 551 of 551, missed 0, extra 0 |
| Own indicator, both plotted lines | Reproduced. At most 3 bars per file differ by more than 1e-9, the early 2020 crossing noted in spec section 3 |
| Own signals, vendor table with the look ahead fill (spec 7.1, test 2) | 26 buys, 23 sells, 69.57 percent, cash within 5 dollars of 95,823 |
| Default seed after 600 bars of warm up against the state seeded from the vendor's lines | Trend state agrees on at least 99 percent of bars on TSLA, NVDA and AAPL daily |
| Fill rule | A unit test pins entry and exit at the open of the bar after the signal bar |
| Session bars | A unit test pins seven 1 hour bars and two 4 hour bars a day, anchored at 09:30 ET |

Full unit suite: 999 passed, 1 skipped.

## Do Alpaca bars agree with TradingView? (spec 4.4 and 4.5)

Yes, closely. The indicator was run on Alpaca bars with its own seed and compared with the Medium exports over the bars both have, after warm up.

| Export | Bars compared | Closes differing by more than 0.1 percent | TradingView signals | Alpaca signals | Same bar and direction | Within 2 bars |
|---|---|---|---|---|---|---|
| AAPL 1D | 805 | 0.0 percent | 28 | 28 | 28 | 28 |
| NVDA 1D | 805 | 0.0 percent | 28 | 28 | 26 | 26 |
| TSLA 1D | 805 | 0.0 percent | 31 | 31 | 31 | 31 |
| TSLA 1H | 1,737 | 0.3 percent | 59 | 59 | 57 | 59 |
| TSLA 4H | 1,528 | 0.5 percent | 52 | 53 | 48 | 49 |

So the study measures the same signals Ian sees on his charts, within the phase differences the spec expected. The 1 hour and 4 hour bars built from Alpaca 30 minute bars match the TradingView session bars.

## Data and method

* Daily bars from Alpaca (SIP feed), split adjusted only, 2021-05-03 to 2026-12-03, 4,560 active common stocks plus SPY. Test window: signals from 2023-12-01 to 2026-12-03. Folds by entry date: Y1 to 2024-12-01, Y2 to 2025-12-01, Y3 after.
* A signal needs 600 bars of history in that name. 2,339 names have at least one eligible day and enough history; 168 otherwise eligible names were dropped for short history (recent listings).
* Universe point in time at the signal bar: previous close 5 dollars or more and ADV20 25 million dollars or more.
* Fill: entry and exit at the open of the bar after the signal bar. Never on the signal bar.
* Returns are per trade after 0.10 percent round trip. Excess is the same trade minus SPY from the entry open to the exit open. For shorts, excess is the short's return plus SPY's return over the window.
* Each buy signal is one trade, closed at the next accepted sell signal (spec 7.3 read literally). With the wait of 20 bars, two buys can follow each other without a sell between them, and both then close on the same sell. The "first entry only" line leaves out a trade opened while an earlier one on the same side is still open.
* A trade still open at the end of the data is marked at the last close.
* Two t statistics on the excess: one vote per entry day (the method of the earlier event studies), and one vote per entry month, which is stricter because trades held for weeks overlap.
* Yesterday's event study file could not be reused: it starts 2023-10-02, which leaves no room for 600 bars of warm up. Everything was fetched again after the close.

## Results in plain words

1. **The long signal adds nothing to owning the same stocks at random.** The primary's average trade lasts 54 sessions and lags SPY by 1.04 percent. Every eligible stock day in the universe, held 54 sessions, lags SPY by 1.28 percent. Fixed holds of 5, 10 and 20 sessions after a buy signal give -0.18, -0.07 and -0.50 percent against SPY; the universe gives -0.09, -0.19 and -0.42. The signal selects nothing.
2. **The raw return is positive only because the market rose.** SPY gained about 61 percent over the window. The primary's plain mean of +1.97 percent per trade is less than SPY made over the same holding windows.
3. **Unfiltered flips lose on both sides.** With no wait, 38 percent of long trades and 34 percent of short trades are winners, with negative medians. This is the usual shape of a trailing band system: many small losses and a few large gains that do not cover them here.
4. **The short side loses money in plain terms** (mean -3.73 percent a trade, median -0.52). The median excess over SPY is positive only because SPY rose. The mean is destroyed by the tail: 14.8 percent of short trades moved more than 30 percent against the position and the worst lost 686 percent.
5. **The wait filter can hold a position against the trend for months.** When the opposite flip arrives inside the wait it is skipped, and the trade stays open until a later accepted signal. That is where the worst trades on both sides come from (a long held to -98 percent, a short held through a rise of several hundred percent).
6. **Shorts pay only where they cannot be borrowed.** The 315 short trades in names not easy to borrow today average +16.0 percent against SPY; the 19,300 in names easy to borrow average -0.26 percent. Same wall as the gap up short, the dilution short and the 13D short.
7. **The 1 hour and 4 hour long rows look positive and are not.** See the next section.

## The intraday rows and why their positive numbers are not evidence

The spec allowed the 300 most liquid names if the full universe was too heavy, and it was: Alpaca pages intraday bars by the underlying minute bars (10,000 a page, about 19 days of a liquid name whatever the timeframe), so one name is about 90 requests. The 300 names were chosen by mean daily dollar volume over the whole test window, and that choice uses hindsight: it contains the names that became large during the window (MSTR, SOUN, IONQ, ASTS, RGTI and similar), which rose more than the market.

| | Hold | Excess over SPY, mean | Excess, median |
|---|---|---|---|
| `atr_trend_h4_m` long | 26.5 sessions | +0.61 percent | +0.25 percent |
| The same 300 names, every eligible day, held 26 sessions (no cost) | 26 sessions | +0.64 percent | -0.47 percent |
| `atr_trend_h1_m` long | 8.0 sessions | +0.15 percent | +0.15 percent |
| The same 300 names, every eligible day, held 8 sessions (no cost) | 8 sessions | +0.20 percent | -0.11 percent |
| Daily primary restricted to the same 300 names | 51 sessions | +1.26 percent | +0.34 percent |
| The same 300 names, every eligible day, held 54 sessions (no cost) | 54 sessions | +1.41 percent | -1.01 percent |

The mean excess of the long rows equals what the chosen names made on any day. The 4 hour long row also fails on its own terms: t by entry month is 1.7, and the ADV above 1 billion tier is negative. The 25 to 100 million tier in these rows (52 and 195 trades, +18.85 and +3.37 percent) is exactly the hindsight: names that were small when the signal fired and are in the list because they later grew. The short rows on 1 hour and 4 hour bars lose (-1.02 and -0.29 percent mean excess, plain means -3.01 and -0.86), all in names easy to borrow.

The one honest reading: the medians of the long rows are a little better than the medians of the same names at random (+0.25 against -0.47 at 26 sessions). That is the trailing band cutting the left tail of a skewed set of stocks, in a list picked with hindsight. It is not a lead until it is seen on a list fixed in advance.

## Tables (spec 7.4)

Returns in percent per trade after the 0.10 percent cost. Excess is against SPY over the identical window. Hold is in sessions (for 4 hour bars two bars a session, for 1 hour bars seven).

### `atr_trend_d1_m` (primary): daily, wait 20, long, buy signal to next sell signal

| Slice | Trades | Return mean % | Return median % | Winners % | Excess mean % | Excess median % | t by entry day | t by entry month | Hold mean (sessions) | Hold median (sessions) |
|---|---|---|---|---|---|---|---|---|---|---|
| All | 17,860 | +1.97 | +1.67 | 55.7 | -1.04 | -0.92 | -3.4 | -3.0 | 54.2 | 40.0 |
| First entry only | 9,670 | +1.74 | +1.45 | 55.0 | -1.31 | -1.17 | -2.4 | -2.8 | 54.8 | 41.0 |
| Fold Y1 | 5,052 | +1.65 | +1.84 | 56.8 | -2.64 | -1.56 | -4.1 | -4.2 | 60.0 | 47.0 |
| Fold Y2 | 5,923 | +2.03 | +1.22 | 54.3 | -1.22 | -1.23 | -2.3 | -2.1 | 57.1 | 45.0 |
| Fold Y3 | 6,885 | +2.17 | +1.86 | 56.0 | +0.29 | -0.05 | +0.1 | +0.1 | 47.5 | 33.0 |
| ADV 25-100M | 8,635 | +1.80 | +1.49 | 54.9 | -1.29 | -1.12 | -1.9 | -2.5 | 55.7 | 42.0 |
| ADV 100M-1B | 8,315 | +2.13 | +1.89 | 56.7 | -0.81 | -0.64 | -1.9 | -2.4 | 52.8 | 38.0 |
| ADV >1B | 910 | +2.22 | +1.16 | 54.5 | -0.81 | -1.37 | -1.6 | -1.5 | 52.9 | 37.0 |

* Open at the end of the data (marked at the last close): 11.6 percent of trades.
* Excess mean with the top and bottom 1 percent of trades clipped: -1.27 percent.
* Moved more than 15 percent against the position: 31.8 percent of trades. More than 30 percent: 11.6 percent.
* Worst trades: OPAD 2025-09-22 -98%; NFE 2025-07-01 -97%; DFNS 2026-07-31 -97%; NFE 2025-09-18 -95%; GOVX 2024-08-22 -94%.

### `atr_trend_d1_m_short`: daily, wait 20, short, sell signal to next buy signal

| Slice | Trades | Return mean % | Return median % | Winners % | Excess mean % | Excess median % | t by entry day | t by entry month | Hold mean (sessions) | Hold median (sessions) |
|---|---|---|---|---|---|---|---|---|---|---|
| All | 19,615 | -3.73 | -0.52 | 48.1 | -0.00 | +2.58 | -1.7 | -0.4 | 56.4 | 45.0 |
| First entry only | 10,113 | -3.61 | -0.77 | 47.1 | +0.29 | +2.52 | -0.9 | +0.3 | 55.8 | 44.0 |
| Fold Y1 | 6,030 | -5.14 | -1.65 | 44.0 | -0.07 | +2.58 | -1.5 | -0.1 | 58.1 | 46.0 |
| Fold Y2 | 6,338 | -5.71 | -1.05 | 46.1 | -0.94 | +2.75 | -1.6 | -1.1 | 62.7 | 49.0 |
| Fold Y3 | 7,247 | -0.82 | +1.02 | 53.4 | +0.88 | +2.37 | +1.1 | +0.9 | 49.5 | 39.0 |
| ADV 25-100M | 9,182 | -3.59 | -0.31 | 48.8 | +0.13 | +2.74 | -0.3 | +0.0 | 56.1 | 45.0 |
| ADV 100M-1B | 9,381 | -3.81 | -0.63 | 47.5 | -0.02 | +2.45 | -1.4 | -0.6 | 56.6 | 45.0 |
| ADV >1B | 1,052 | -4.28 | -0.75 | 48.1 | -0.94 | +2.13 | -1.3 | -1.4 | 57.5 | 45.0 |
| Easy to borrow today | 19,300 | -4.00 | -0.59 | 47.8 | -0.26 | +2.48 | -2.4 | -1.0 | 56.4 | 45.0 |
| Easy to borrow, fold Y1 | 5,960 | -5.28 | -1.70 | 43.8 | -0.20 | +2.51 | -1.6 | -0.3 | 58.1 | 46.0 |
| Easy to borrow, fold Y2 | 6,227 | -6.10 | -1.23 | 45.6 | -1.30 | +2.66 | -2.0 | -1.5 | 62.8 | 49.0 |
| Easy to borrow, fold Y3 | 7,113 | -1.09 | +0.95 | 53.1 | +0.59 | +2.24 | +0.3 | +0.5 | 49.4 | 38.0 |
| Easy to borrow, ADV 25-100M | 8,957 | -3.94 | -0.48 | 48.3 | -0.21 | +2.61 | -1.6 | -0.6 | 56.1 | 45.0 |
| Easy to borrow, ADV 100M-1B | 9,292 | -4.02 | -0.67 | 47.3 | -0.24 | +2.37 | -1.6 | -1.0 | 56.6 | 45.0 |
| Easy to borrow, ADV >1B | 1,051 | -4.30 | -0.75 | 48.0 | -0.96 | +2.13 | -1.3 | -1.4 | 57.5 | 45.0 |
| Not easy to borrow today | 315 | +12.96 | +10.89 | 69.5 | +16.03 | +13.57 | +7.1 | +7.2 | 54.2 | 45.0 |

* Open at the end of the data (marked at the last close): 6.5 percent of trades.
* Excess mean with the top and bottom 1 percent of trades clipped: +0.71 percent.
* Moved more than 15 percent against the position: 35.1 percent of trades. More than 30 percent: 14.8 percent.
* Worst trades: APP 2024-01-22 -686%; LITE 2025-04-14 -607%; WDC 2025-03-31 -603%; SMTC 2025-04-22 -509%; APP 2024-02-21 -505%.

### `atr_trend_d1_raw` long: daily, wait 0, up flip to down flip

| Slice | Trades | Return mean % | Return median % | Winners % | Excess mean % | Excess median % | t by entry day | t by entry month | Hold mean (sessions) | Hold median (sessions) |
|---|---|---|---|---|---|---|---|---|---|---|
| All | 58,209 | +0.16 | -1.62 | 37.9 | -0.36 | -1.82 | -4.0 | -2.0 | 9.3 | 7.0 |
| First entry only | 58,209 | +0.16 | -1.62 | 37.9 | -0.36 | -1.82 | -4.0 | -2.0 | 9.3 | 7.0 |
| Fold Y1 | 17,066 | +0.23 | -1.23 | 39.6 | -0.52 | -1.74 | -2.2 | -2.2 | 9.5 | 7.0 |
| Fold Y2 | 18,805 | -0.06 | -1.98 | 34.9 | -0.49 | -1.93 | -3.5 | -2.2 | 9.9 | 7.0 |
| Fold Y3 | 22,338 | +0.29 | -1.64 | 39.1 | -0.13 | -1.80 | -1.6 | +0.0 | 8.6 | 6.0 |
| ADV 25-100M | 26,953 | +0.16 | -1.75 | 37.6 | -0.40 | -1.98 | -4.0 | -2.0 | 9.5 | 7.0 |
| ADV 100M-1B | 27,848 | +0.14 | -1.52 | 38.0 | -0.35 | -1.70 | -3.4 | -1.8 | 9.2 | 7.0 |
| ADV >1B | 3,408 | +0.32 | -1.46 | 39.4 | -0.10 | -1.47 | -1.9 | +0.1 | 8.3 | 6.0 |

* Open at the end of the data (marked at the last close): 2.1 percent of trades.
* Excess mean with the top and bottom 1 percent of trades clipped: -0.48 percent.
* Moved more than 15 percent against the position: 2.3 percent of trades. More than 30 percent: 0.2 percent.
* Worst trades: FLNA 2024-11-07 -85%; RNA 2025-10-28 -80%; SBET 2025-06-12 -67%; LQDA 2026-09-25 -67%; WOLF 2025-03-25 -60%.

### `atr_trend_d1_raw` short: daily, wait 0, down flip to up flip

| Slice | Trades | Return mean % | Return median % | Winners % | Excess mean % | Excess median % | t by entry day | t by entry month | Hold mean (sessions) | Hold median (sessions) |
|---|---|---|---|---|---|---|---|---|---|---|
| All | 59,119 | -0.64 | -2.05 | 33.6 | -0.00 | -1.31 | +1.1 | +0.0 | 9.2 | 6.0 |
| First entry only | 59,119 | -0.64 | -2.05 | 33.6 | -0.00 | -1.31 | +1.1 | +0.0 | 9.2 | 6.0 |
| Fold Y1 | 17,276 | -1.13 | -2.04 | 29.5 | +0.06 | -1.02 | +0.4 | +0.3 | 8.8 | 6.0 |
| Fold Y2 | 19,088 | -0.49 | -2.08 | 34.6 | +0.15 | -1.18 | +1.1 | +0.3 | 9.6 | 7.0 |
| Fold Y3 | 22,755 | -0.38 | -2.02 | 35.9 | -0.18 | -1.76 | +0.1 | -0.4 | 9.1 | 6.0 |
| ADV 25-100M | 27,522 | -0.57 | -2.15 | 33.9 | +0.10 | -1.39 | +1.6 | +0.5 | 9.8 | 7.0 |
| ADV 100M-1B | 28,212 | -0.69 | -1.97 | 33.3 | -0.08 | -1.24 | -0.0 | -0.5 | 8.7 | 6.0 |
| ADV >1B | 3,385 | -0.73 | -2.02 | 33.7 | -0.24 | -1.40 | -2.3 | -1.5 | 7.9 | 6.0 |
| Easy to borrow today | 57,835 | -0.76 | -2.06 | 33.3 | -0.14 | -1.32 | -0.9 | -0.8 | 8.9 | 6.0 |
| Easy to borrow, fold Y1 | 17,000 | -1.20 | -2.05 | 29.3 | -0.02 | -1.03 | -0.5 | -0.0 | 8.6 | 6.0 |
| Easy to borrow, fold Y2 | 18,587 | -0.64 | -2.09 | 34.3 | -0.01 | -1.19 | +0.3 | -0.5 | 9.3 | 7.0 |
| Easy to borrow, fold Y3 | 22,248 | -0.53 | -2.03 | 35.7 | -0.34 | -1.78 | -1.2 | -0.9 | 8.9 | 6.0 |
| Easy to borrow, ADV 25-100M | 26,606 | -0.77 | -2.17 | 33.5 | -0.11 | -1.42 | -0.1 | -0.7 | 9.3 | 7.0 |
| Easy to borrow, ADV 100M-1B | 27,850 | -0.76 | -1.97 | 33.1 | -0.15 | -1.25 | -1.1 | -0.9 | 8.6 | 6.0 |
| Easy to borrow, ADV >1B | 3,379 | -0.73 | -2.02 | 33.7 | -0.24 | -1.40 | -2.3 | -1.5 | 7.9 | 6.0 |
| Not easy to borrow today | 1,284 | +4.99 | -0.81 | 46.3 | +6.15 | -0.05 | +6.6 | +6.3 | 20.1 | 7.0 |

* Open at the end of the data (marked at the last close): 0.8 percent of trades.
* Excess mean with the top and bottom 1 percent of trades clipped: -0.06 percent.
* Moved more than 15 percent against the position: 3.2 percent of trades. More than 30 percent: 0.5 percent.
* Worst trades: SBET 2025-05-29 -260%; LGVN 2024-06-25 -213%; DRUG 2024-10-17 -135%; KULR 2024-11-29 -123%; FCUV 2026-08-10 -114%.

### `atr_trend_h4_m` long: 4 hour bars, wait 20, 300 names

| Slice | Trades | Return mean % | Return median % | Winners % | Excess mean % | Excess median % | t by entry day | t by entry month | Hold mean (sessions) | Hold median (sessions) |
|---|---|---|---|---|---|---|---|---|---|---|
| All | 6,942 | +2.14 | +1.53 | 58.3 | +0.61 | +0.25 | +2.9 | +1.7 | 26.5 | 20.0 |
| First entry only | 3,806 | +2.36 | +1.57 | 59.0 | +0.67 | +0.25 | +2.4 | +2.0 | 26.3 | 19.5 |
| Fold Y1 | 2,186 | +3.07 | +2.10 | 62.8 | +0.61 | -0.02 | +2.1 | +1.1 | 27.3 | 21.5 |
| Fold Y2 | 2,251 | +2.41 | +1.49 | 58.6 | +1.20 | +0.50 | +1.7 | +3.0 | 27.5 | 22.5 |
| Fold Y3 | 2,505 | +1.08 | +0.91 | 54.1 | +0.07 | +0.17 | +1.2 | -0.3 | 25.0 | 17.5 |
| ADV 25-100M | 52 | +21.42 | +10.03 | 65.4 | +18.85 | +8.35 | +3.3 | +2.7 | 23.5 | 18.0 |
| ADV 100M-1B | 5,068 | +2.27 | +1.65 | 59.7 | +0.69 | +0.37 | +2.9 | +1.9 | 26.9 | 21.0 |
| ADV >1B | 1,822 | +1.21 | +0.75 | 54.2 | -0.15 | -0.15 | +0.4 | -0.4 | 25.8 | 19.0 |

* Open at the end of the data (marked at the last close): 4.1 percent of trades.
* Excess mean with the top and bottom 1 percent of trades clipped: +0.36 percent.
* Moved more than 15 percent against the position: 17.7 percent of trades. More than 30 percent: 4.1 percent.
* Worst trades: MRNA 2024-07-11 -65%; SOUN 2024-12-26 -64%; SOUN 2026-05-29 -64%; SOUN 2026-05-08 -62%; SOUN 2026-06-15 -57%.

### `atr_trend_h4_m` short: 4 hour bars, wait 20, 300 names

| Slice | Trades | Return mean % | Return median % | Winners % | Excess mean % | Excess median % | t by entry day | t by entry month | Hold mean (sessions) | Hold median (sessions) |
|---|---|---|---|---|---|---|---|---|---|---|
| All | 8,060 | -3.01 | -0.50 | 47.3 | -1.02 | +0.99 | -2.1 | -3.0 | 30.2 | 23.5 |
| First entry only | 3,881 | -2.96 | -0.44 | 47.6 | -0.95 | +1.08 | -1.1 | -2.4 | 29.9 | 23.0 |
| Fold Y1 | 2,694 | -3.62 | -1.10 | 43.2 | -0.92 | +0.67 | -1.3 | -1.8 | 31.2 | 24.0 |
| Fold Y2 | 2,689 | -4.48 | -0.49 | 47.3 | -1.97 | +1.45 | -2.5 | -3.6 | 34.4 | 25.0 |
| Fold Y3 | 2,677 | -0.92 | +0.34 | 51.5 | -0.16 | +0.75 | +0.3 | -0.2 | 24.9 | 19.5 |
| ADV 25-100M | 61 | -9.18 | -5.19 | 42.6 | -6.46 | -2.72 | -2.2 | -1.2 | 27.1 | 25.5 |
| ADV 100M-1B | 5,955 | -3.15 | -0.69 | 46.6 | -1.08 | +0.95 | -2.3 | -2.6 | 31.1 | 24.0 |
| ADV >1B | 2,044 | -2.41 | -0.05 | 49.6 | -0.67 | +1.13 | +0.1 | -1.5 | 27.8 | 21.5 |
| Easy to borrow today | 8,060 | -3.01 | -0.50 | 47.3 | -1.02 | +0.99 | -2.1 | -3.0 | 30.2 | 23.5 |
| Easy to borrow, fold Y1 | 2,694 | -3.62 | -1.10 | 43.2 | -0.92 | +0.67 | -1.3 | -1.8 | 31.2 | 24.0 |
| Easy to borrow, fold Y2 | 2,689 | -4.48 | -0.49 | 47.3 | -1.97 | +1.45 | -2.5 | -3.6 | 34.4 | 25.0 |
| Easy to borrow, fold Y3 | 2,677 | -0.92 | +0.34 | 51.5 | -0.16 | +0.75 | +0.3 | -0.2 | 24.9 | 19.5 |
| Easy to borrow, ADV 25-100M | 61 | -9.18 | -5.19 | 42.6 | -6.46 | -2.72 | -2.2 | -1.2 | 27.1 | 25.5 |
| Easy to borrow, ADV 100M-1B | 5,955 | -3.15 | -0.69 | 46.6 | -1.08 | +0.95 | -2.3 | -2.6 | 31.1 | 24.0 |
| Easy to borrow, ADV >1B | 2,044 | -2.41 | -0.05 | 49.6 | -0.67 | +1.13 | +0.1 | -1.5 | 27.8 | 21.5 |
| Not easy to borrow today | 0 | | | | | | | | | |

* Open at the end of the data (marked at the last close): 3.1 percent of trades.
* Excess mean with the top and bottom 1 percent of trades clipped: -0.70 percent.
* Moved more than 15 percent against the position: 25.1 percent of trades. More than 30 percent: 9.2 percent.
* Worst trades: ALAB 2026-03-20 -267%; APP 2024-09-04 -236%; GLW 2025-04-10 -219%; RGTI 2025-09-02 -218%; CLS 2025-04-28 -190%.

### `atr_trend_h1_m` long: 1 hour bars, wait 20, 300 names

| Slice | Trades | Return mean % | Return median % | Winners % | Excess mean % | Excess median % | t by entry day | t by entry month | Hold mean (sessions) | Hold median (sessions) |
|---|---|---|---|---|---|---|---|---|---|---|
| All | 24,525 | +0.69 | +0.61 | 56.2 | +0.15 | +0.15 | +1.6 | +1.3 | 8.0 | 6.3 |
| First entry only | 13,032 | +0.73 | +0.60 | 56.3 | +0.21 | +0.18 | +1.8 | +1.7 | 8.0 | 6.3 |
| Fold Y1 | 7,675 | +1.10 | +0.73 | 58.4 | +0.15 | -0.01 | +1.1 | +0.8 | 8.1 | 6.3 |
| Fold Y2 | 8,261 | +0.48 | +0.46 | 54.7 | +0.10 | +0.06 | +0.7 | +0.7 | 7.8 | 6.1 |
| Fold Y3 | 8,589 | +0.54 | +0.62 | 55.6 | +0.21 | +0.41 | +1.0 | +0.8 | 8.1 | 6.3 |
| ADV 25-100M | 195 | +4.36 | +3.05 | 61.0 | +3.37 | +2.35 | +3.0 | +1.4 | 7.8 | 6.6 |
| ADV 100M-1B | 18,098 | +0.71 | +0.62 | 56.8 | +0.14 | +0.12 | +1.8 | +1.1 | 8.0 | 6.3 |
| ADV >1B | 6,232 | +0.55 | +0.53 | 54.2 | +0.09 | +0.21 | -0.2 | +0.5 | 8.1 | 6.3 |

* Open at the end of the data (marked at the last close): 0.6 percent of trades.
* Excess mean with the top and bottom 1 percent of trades clipped: +0.12 percent.
* Moved more than 15 percent against the position: 6.5 percent of trades. More than 30 percent: 1.1 percent.
* Worst trades: TTD 2025-02-12 -55%; TTD 2025-01-31 -55%; TTD 2025-02-06 -53%; IONQ 2026-06-03 -53%; INTC 2026-09-30 -52%.

### `atr_trend_h1_m` short: 1 hour bars, wait 20, 300 names

| Slice | Trades | Return mean % | Return median % | Winners % | Excess mean % | Excess median % | t by entry day | t by entry month | Hold mean (sessions) | Hold median (sessions) |
|---|---|---|---|---|---|---|---|---|---|---|
| All | 27,782 | -0.86 | -0.04 | 49.6 | -0.29 | +0.39 | -3.5 | -2.4 | 8.9 | 6.9 |
| First entry only | 13,136 | -0.90 | -0.06 | 49.3 | -0.28 | +0.41 | -2.5 | -2.3 | 8.8 | 6.7 |
| Fold Y1 | 9,210 | -1.23 | -0.32 | 46.0 | -0.33 | +0.34 | -2.4 | -1.5 | 9.3 | 7.0 |
| Fold Y2 | 9,192 | -0.98 | -0.06 | 49.3 | -0.40 | +0.34 | -3.2 | -2.0 | 8.9 | 6.9 |
| Fold Y3 | 9,380 | -0.37 | +0.40 | 53.4 | -0.14 | +0.49 | -0.7 | -0.8 | 8.4 | 6.6 |
| ADV 25-100M | 204 | -5.87 | -1.95 | 38.2 | -4.38 | -1.55 | -3.1 | -0.8 | 10.4 | 7.1 |
| ADV 100M-1B | 20,392 | -0.90 | -0.10 | 48.9 | -0.30 | +0.37 | -3.3 | -1.8 | 8.8 | 6.9 |
| ADV >1B | 7,186 | -0.59 | +0.21 | 51.7 | -0.13 | +0.47 | -0.9 | -1.2 | 9.1 | 7.0 |
| Easy to borrow today | 27,782 | -0.86 | -0.04 | 49.6 | -0.29 | +0.39 | -3.5 | -2.4 | 8.9 | 6.9 |
| Easy to borrow, fold Y1 | 9,210 | -1.23 | -0.32 | 46.0 | -0.33 | +0.34 | -2.4 | -1.5 | 9.3 | 7.0 |
| Easy to borrow, fold Y2 | 9,192 | -0.98 | -0.06 | 49.3 | -0.40 | +0.34 | -3.2 | -2.0 | 8.9 | 6.9 |
| Easy to borrow, fold Y3 | 9,380 | -0.37 | +0.40 | 53.4 | -0.14 | +0.49 | -0.7 | -0.8 | 8.4 | 6.6 |
| Easy to borrow, ADV 25-100M | 204 | -5.87 | -1.95 | 38.2 | -4.38 | -1.55 | -3.1 | -0.8 | 10.4 | 7.1 |
| Easy to borrow, ADV 100M-1B | 20,392 | -0.90 | -0.10 | 48.9 | -0.30 | +0.37 | -3.3 | -1.8 | 8.8 | 6.9 |
| Easy to borrow, ADV >1B | 7,186 | -0.59 | +0.21 | 51.7 | -0.13 | +0.47 | -0.9 | -1.2 | 9.1 | 7.0 |
| Not easy to borrow today | 0 | | | | | | | | | |

* Open at the end of the data (marked at the last close): 1.2 percent of trades.
* Excess mean with the top and bottom 1 percent of trades clipped: -0.14 percent.
* Moved more than 15 percent against the position: 8.7 percent of trades. More than 30 percent: 2.1 percent.
* Worst trades: AAOI 2026-01-08 -182%; SMCI 2024-01-16 -165%; SMCI 2024-01-10 -164%; AAOI 2026-01-15 -159%; MRNA 2026-08-13 -156%.

## Primary, fixed holds from entry (open to open, after costs)

| Hold | Trades | Return mean % | Return median % | Excess mean % | Excess median % | Excess winners % | t by entry day | t by entry month |
|---|---|---|---|---|---|---|---|---|
| 5 sessions | 17,610 | +0.19 | +0.25 | -0.18 | -0.22 | 47.6 | -2.5 | -1.6 |
| 10 sessions | 17,426 | +0.52 | +0.37 | -0.07 | -0.33 | 47.7 | -1.4 | -0.8 |
| 20 sessions | 17,195 | +0.62 | +0.43 | -0.50 | -1.03 | 45.3 | -2.0 | -1.6 |

## Reference only: every eligible stock day in the universe (no cost, next open to the open k sessions later)

| Hold | Stock days | Raw mean % | Raw median % | Excess mean % | Excess median % |
|---|---|---|---|---|---|
| 5 sessions | 1,073,020 | +0.23 | +0.17 | -0.09 | -0.21 |
| 10 sessions | 1,064,767 | +0.41 | +0.26 | -0.19 | -0.43 |
| 20 sessions | 1,048,229 | +0.83 | +0.46 | -0.42 | -0.97 |
| 54 sessions | 992,695 | +2.40 | | -1.28 | -2.71 |

## Known limits

* No delisted names: the universe is the stocks listed today. This flatters longs and penalises shorts in names that later failed.
* The borrow flag is today's, not point in time. Names that collapsed since are more likely hard to borrow now, so the split overstates the gap. The direction matches every earlier short study.
* No borrow fees and no dividends on either side. SPY is also without dividends.
* Split adjusted only. Spin offs and similar corporate actions are not adjusted and appear as price jumps (for example CTVA among the best short trades). Medians and the clipped means are not affected.
* The yearly fold Y3 has 29.6 percent of primary trades still open at the end of the data, marked at the last close.
* The 1 hour and 4 hour rows use 300 names chosen with hindsight, as set out above. 30 minute bars from 2022-09-01, regular session only.
* The wait chain depends on where history starts (spec 4.5), so individual signal dates can differ from TradingView in phase. The comparison table above shows the effect is small.
* t statistics treat entry days (or months) as independent. Trades in one market phase are correlated, so even the monthly figure overstates certainty. With every headline figure negative this does not change the verdict.

## Verdict against spec 7.5

**FAIL for the primary.** Mean excess -1.04 percent with t -3.4, median -0.92 percent, two of three folds negative, every liquidity tier negative. No short row passes within names that are easy to borrow. Per the spec, nothing is built, and the positive looking 1 hour and 4 hour long rows are not a lane.

## Files

* `docs/claude_atr-trend-review-2026-12-04.md` (this file)
* `ops/tools/research/atr_trend.py`, `ops/tools/research/atr_trend_fetch.py`, `tests/unit/test_atr_trend.py`
* To rerun: `atr_trend_fetch.py daily DAILY.pkl ASSETS.json`, `atr_trend_fetch.py m30 DAILY.pkl M30_DIR 300`, then `atr_trend.py daily ...`, `atr_trend.py intraday ...`, `atr_trend.py compare ...` (usage in the file headers). Fetch outside market hours.
