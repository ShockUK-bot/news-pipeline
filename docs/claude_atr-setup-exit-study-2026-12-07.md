# ATR signal setup, exit study: review 2026-12-07

Follow on to `docs/claude_atr-signal-setup-review-2026-12-07.md`, requested by Ian on 2026-12-07. Research only: nothing in `src/`, no lane, no shadow journal, no config change, no migration, no service restart, no orders. No fetch; the 4 hour store, `atr_setup.py` and its tests were reused and extended. The holdout from 2025-01-01 was not touched.

## Is it the exit?

No. The entry itself carries nothing to keep. Measured at fixed distances of 10 to 120 bars after entry, with no exit rule at all, the setup's entries lag SPY on the mean and on the median in train and in validation, and they do no better than random entries in the same stocks on the same bars. The current exit does look wasteful on a chart: the typical trade is up about 8 percent at its best close and ends with about 1 percent. But that best close is only known afterwards, and a typical trade is also down about 7 percent at its worst close. Seven different exits rearrange the same result without improving it. Selling on the first sell dot wins more often (63 percent winners, typical trade about 1 percent ahead of SPY) and pays for it with larger losers, so its average is still behind SPY. A 10 percent stop removes the deep drawdowns and makes the typical trade worse. Holding a fixed 40 or 120 bars gives what random entries give. No exit has a mean excess above zero in either period, and none passes the pass mark.

## Verdict per exit

| Exit | What it is | Verdict | Conditions not met |
|---|---|---|---|
| `E1` | next displayed ATR sell signal (baseline) | **FAIL** at stage 1 | 7 of 11: train mean above zero, train median above zero, train t of 2, train beats random mean, valid mean above zero, valid median above zero, valid beats random mean |
| `E2` | adaptive trend down | **FAIL** at stage 1 | 9 of 11: train mean above zero, train median above zero, train t of 2, train beats random mean, train beats random median, valid mean above zero, valid median above zero, valid beats random mean, valid beats random median |
| `E3` | ATR sell signal and adaptive trend down | **FAIL** at stage 1 | 8 of 11: train mean above zero, train median above zero, train t of 2, train beats random mean, train beats random median, valid mean above zero, valid median above zero, valid beats random mean |
| `E4` | first sell dot | **FAIL** at stage 1 | 5 of 11: train mean above zero, train t of 2, train beats random mean, valid mean above zero, valid beats random mean |
| `E5` | 40 bars | **FAIL** at stage 1 | 6 of 11: train mean above zero, train median above zero, train t of 2, valid mean above zero, valid median above zero, valid beats random median |
| `E6` | 120 bars | **FAIL** at stage 1 | 7 of 11: train mean above zero, train median above zero, train t of 2, train beats random mean, train beats random median, valid mean above zero, valid median above zero |
| `E7` | E1 or a close 10 percent below entry | **FAIL** at stage 1 | 9 of 11: train mean above zero, train median above zero, train t of 2, train beats random mean, train beats random median, valid mean above zero, valid median above zero, valid beats random mean, valid beats random median |

Exits that passed stage 1: none. Frozen in commit `d25a6815bd14f4a9095768b2d4991538da7cd43f` (`ops/tools/research/atr_setup_exits_passed.json`, empty list). The holdout stays locked: nothing was computed, with or without TSLA.

## What was fixed before any result

* Entry: `S1` of the setup spec, long side, same universe (2,768 names, point in time), train 2017-03-14 to 2022-05-24, validation 2022-05-25 to 2024-12-31, 0.10 percent round trip, SPY over the identical window, trades closed at the last bar of 2024 if their exit comes later.
* Exit conditions are looked at from the entry bar on and fill at the open of the next bar. One open trade per name per exit, so the faster exits take more trades and the slower ones fewer.
* `E2` read literally: the first bar after entry with the adaptive fast line below the slow line. `S1` does not require the adaptive trend to be up at entry, so many trades leave at once (see part 3).
* Part 1 uses the entries of the trades as tested in the setup review (`S0` and `S1` with the baseline exit).
* Part 2 figures are before the cost, so that best, worst and captured can be compared.
* Pass mark: stage 1 of the setup spec without the shuffle condition (11 conditions).
* Tests: every exit equals a slow bar by bar simulation written from the words of the task, before and after 2025; `E1` is identical to the rule as tested; no entry on or after 2025-01-01 is formed. Whole unit suite: 1,117 pass.

## Part 1: does the entry have any edge, ignoring the exit

Excess over SPY after costs, percent, from the entry open to the open the stated number of bars later. Two bars are one session.

| Entries | Horizon, bars | Period | Trades | Excess mean | Excess median | Winners | Monthly t | Random excess mean, median | Truncated |
|---|---|---|---|---|---|---|---|---|---|
| `S0` | 10 | train | 8,793 | -0.11 | -0.31 | 51 | +0.2 | -0.16, -0.34 | 0 |
| `S0` | 10 | validation | 5,006 | -0.32 | -0.58 | 49 | -1.1 | -0.23, -0.43 | 52 |
| `S0` | 20 | train | 8,793 | -0.04 | -0.39 | 52 | +0.2 | -0.09, -0.46 | 0 |
| `S0` | 20 | validation | 5,006 | -0.53 | -1.05 | 48 | -1.2 | -0.47, -0.91 | 97 |
| `S0` | 40 | train | 8,793 | -0.10 | -0.75 | 51 | +0.1 | -0.12, -0.85 | 0 |
| `S0` | 40 | validation | 5,006 | -0.53 | -1.61 | 48 | -0.7 | -0.57, -1.52 | 135 |
| `S0` | 80 | train | 8,793 | -0.08 | -1.60 | 51 | -0.0 | -0.09, -1.60 | 1 |
| `S0` | 80 | validation | 5,006 | -1.36 | -2.77 | 48 | -1.2 | -0.98, -2.26 | 379 |
| `S0` | 120 | train | 8,793 | +0.22 | -2.61 | 50 | -0.0 | +0.58, -1.99 | 1 |
| `S0` | 120 | validation | 5,006 | -2.05 | -3.67 | 48 | -1.6 | -1.57, -3.35 | 528 |
| `S1` | 10 | train | 5,993 | -0.42 | -0.38 | 50 | +0.1 | -0.21, -0.33 | 0 |
| `S1` | 10 | validation | 3,512 | -0.50 | -0.72 | 48 | -1.4 | -0.16, -0.37 | 45 |
| `S1` | 20 | train | 5,993 | -0.15 | -0.41 | 52 | +0.7 | -0.14, -0.42 | 0 |
| `S1` | 20 | validation | 3,512 | -0.66 | -1.18 | 48 | -1.2 | -0.43, -0.86 | 71 |
| `S1` | 40 | train | 5,993 | -0.18 | -0.67 | 52 | +0.9 | -0.30, -0.84 | 0 |
| `S1` | 40 | validation | 3,512 | -0.31 | -1.37 | 50 | -0.3 | -0.21, -1.16 | 85 |
| `S1` | 80 | train | 5,993 | -0.44 | -1.67 | 51 | +0.3 | -0.36, -1.84 | 0 |
| `S1` | 80 | validation | 3,512 | -1.14 | -2.71 | 50 | -0.5 | -0.82, -2.09 | 212 |
| `S1` | 120 | train | 5,993 | -0.03 | -2.61 | 50 | +0.1 | +0.43, -2.13 | 0 |
| `S1` | 120 | validation | 3,512 | -1.62 | -3.16 | 50 | -0.8 | -1.49, -3.28 | 299 |

* Not one cell has a mean and a median above zero. The only positive mean (`S0`, 120 bars, train, +0.22) is below the random reference (+0.58).
* `S1` entries are not better than random entries: across the ten rows the mean is worse than random in nine and the median is worse in six. The buy dot does not improve the entry at any horizon.
* Monthly t is between -1.6 and +0.9 everywhere.
* The medians fall as the horizon grows (to about -2.6 to -3.7 percent at 120 bars) for the entries and for random entries alike. That is what holding a volatile stock against SPY looks like: most lag, a few run.

## Part 2: how much of each move the current exit keeps

`S1` with the baseline exit. Percent of the entry price, closes between entry and exit, before costs.

| Period | Trades | Best gain: median, mean | Worst loss: median, mean | Captured: median, mean | Up 10 percent or more at some close | Up 10 percent and closed at a loss (share of all trades) | Up 10 percent and kept at least half of the best gain |
|---|---|---|---|---|---|---|---|
| Train | 5,993 | +7.91, +12.35 | -6.70, -11.46 | +1.15, +1.10 | 41.5 | 4.7 | 30.4 |
| Validation | 3,512 | +8.97, +12.80 | -7.42, -11.19 | +1.49, +1.62 | 45.9 | 5.9 | 32.2 |

* The typical trade is up about 8 to 9 percent at its best close, down about 7 percent at its worst close, and ends about 1 to 1.5 percent up.
* 42 to 46 percent of trades were up 10 percent or more at some close. About one in eight or nine of those closed at a loss (4.7 and 5.9 percent of all trades); about seven in ten kept at least half of their best gain.
* So the baseline exit does not usually turn large winners into losers. It gives back a good part of the peak, which every trailing exit does by construction, and it also sits through a drawdown of about the same size as the peak.
* The gap between best gain and captured gain is not money left on the table. The best close is chosen with hindsight, once per trade. Part 1 is the fair measure of what was available: at no fixed distance from entry is there a gain over SPY.

## Part 3: seven exits, same entry

Columns as in the side by side table of the setup review. "Against" is the share of trades more than 15 percent against the position before the exit.

| Exit | Period | Trades | Per name and year | Return mean | Return median | Excess mean | Excess median | Winners | Monthly t | Hold, bars | Worst | Against | Truncated | Random excess mean, median |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `E1` | train | 5,993 | 0.68 | +1.00 | +1.05 | -0.34 | -0.13 | 54 | +0.4 | 56 | -92 | 29 | 0 | -0.13, -0.70 |
| `E1` | validation | 3,512 | 0.95 | +1.52 | +1.39 | -0.92 | -0.47 | 54 | -1.0 | 60 | -99 | 31 | 163 | -0.72, -1.41 |
| `E2` | train | 7,908 | 0.90 | -0.11 | -0.55 | -0.29 | -0.51 | 41 | -0.5 | 6 | -76 | 1 | 0 | -0.14, -0.18 |
| `E2` | validation | 4,950 | 1.34 | -0.12 | -0.62 | -0.31 | -0.64 | 40 | -1.9 | 7 | -62 | 1 | 11 | -0.13, -0.25 |
| `E3` | train | 5,993 | 0.68 | +1.23 | +0.07 | -0.25 | -1.25 | 50 | +0.5 | 66 | -92 | 29 | 0 | -0.21, -1.10 |
| `E3` | validation | 3,512 | 0.95 | +1.83 | -0.03 | -0.95 | -1.55 | 50 | -0.9 | 70 | -99 | 31 | 177 | -0.86, -1.70 |
| `E4` | train | 6,311 | 0.72 | +0.87 | +2.50 | -0.36 | +1.18 | 63 | +0.1 | 45 | -95 | 27 | 0 | -0.23, -0.37 |
| `E4` | validation | 3,834 | 1.04 | +0.99 | +2.17 | -0.80 | +0.88 | 61 | -1.3 | 42 | -89 | 27 | 131 | -0.65, -0.72 |
| `E5` | train | 6,853 | 0.78 | +0.91 | +0.41 | -0.17 | -0.70 | 51 | +0.8 | 40 | -82 | 26 | 0 | -0.20, -0.74 |
| `E5` | validation | 4,198 | 1.14 | +1.43 | -0.08 | -0.18 | -1.42 | 50 | +0.0 | 39 | -57 | 27 | 95 | -0.23, -1.16 |
| `E6` | train | 4,849 | 0.55 | +2.71 | -0.02 | -0.19 | -2.58 | 50 | +0.1 | 120 | -90 | 50 | 0 | +0.65, -2.08 |
| `E6` | validation | 2,858 | 0.77 | +2.77 | +0.37 | -1.36 | -3.07 | 51 | -0.3 | 114 | -94 | 46 | 258 | -1.46, -3.38 |
| `E7` | train | 7,189 | 0.81 | +0.53 | -1.69 | -0.33 | -2.46 | 46 | +0.5 | 34 | -74 | 8 | 0 | -0.26, -1.07 |
| `E7` | validation | 4,466 | 1.21 | +0.52 | -2.33 | -0.67 | -3.53 | 44 | -0.9 | 35 | -82 | 7 | 109 | -0.59, -1.27 |

Reading the table:

* **`E1` baseline.** As in the setup review: -0.34 and -0.92 mean excess, -0.13 and -0.47 median.
* **`E2` adaptive trend down.** 65 percent of train trades and 59 percent of validation trades are held one bar or less, because the adaptive trend is already down when the ATR buy signal arrives. As a result it is a different, very short trade (6 to 7 bars on average), and it loses to SPY and to random on both measures.
* **`E3` both down.** Waiting for the adaptive trend as well as the ATR sell holds 10 bars longer and gives about the same mean with a worse median (-1.25 and -1.55).
* **`E4` first sell dot.** The one exit that changes the shape: 63 and 61 percent winners, median excess +1.18 and +0.88, well above random (-0.37 and -0.72). The mean excess is -0.36 and -0.80 and worse than random in both periods, and monthly t is +0.1 and -1.3. Selling into strength banks many small gains and leaves the losers to run until a sell dot appears, which in a falling stock can take a long time (worst trades -95 and -89, 27 percent of trades more than 15 percent against the position). It fails five of the eleven conditions, all of them on the mean or t. A positive median with a negative mean is not an edge; it is a different distribution of the same total.
* **`E5`, `E6` fixed holds.** `E5` is within a few tenths of the random reference on both measures; `E6` is worse than random in train (-0.19 against +0.65 on the mean) and about equal in validation. This is part 1 again with the one open trade rule.
* **`E7` baseline with a 10 percent stop.** The stop does its job on risk (trades more than 15 percent against the position fall from about 30 percent to 8 percent) and frees names for more trades. The mean excess is unchanged (-0.33 and -0.67) and the median falls to -2.46 and -3.53: many stopped trades were ones that would have recovered.
* Across all seven exits the mean excess is between -0.17 and -0.36 in train and between -0.18 and -1.36 in validation. No exit moves it above zero in either period, so no pass rests on one period: there is no pass.

With TSLA removed (excess over SPY: trades, mean, median) nothing changes:

| Exit | Train: trades, mean, median | Validation: trades, mean, median |
|---|---|---|
| `E1` | 5,978, -0.36, -0.14 | 3,501, -0.97, -0.49 |
| `E2` | 7,887, -0.29, -0.51 | 4,937, -0.33, -0.64 |
| `E3` | 5,978, -0.27, -1.25 | 3,501, -1.01, -1.58 |
| `E4` | 6,293, -0.37, +1.18 | 3,824, -0.80, +0.88 |
| `E5` | 6,835, -0.18, -0.70 | 4,186, -0.21, -1.42 |
| `E6` | 4,838, -0.20, -2.58 | 2,851, -1.41, -3.14 |
| `E7` | 7,174, -0.34, -2.47 | 4,454, -0.70, -3.54 |

## Known limits

* As in the setup review: names listed today only, no dividends, no borrow fees, approximate adaptive trend, bars closing on the last print before 16:00 ET.
* Trades and horizons that run past 2024 are closed at the last bar of 2024 (the truncated columns). At 120 bars this is 299 of 3,512 `S1` validation entries.
* Seven exits on one entry is a small search. With no exit passing, the multiple comparison question does not arise.
* This is the fifth look at these indicators on overlapping years. The holdout from 2025-01-01 is still untouched.

## How it was run

* 2026-12-07 CT, a few minutes, offline, lowest priority.
* Commits on `main`: 18bb3fc (exit study code and tests), d25a681 (list of passed exits frozen: none).
* Results outside the repo: `/home/trader/research/atrsetup/exits/` (`exits.txt`, `exits.json`, `holdout.json`).
* To reproduce: `atr_setup.py exits STORE DAILY OUT_DIR PASSED.json`, then `atr_setup.py exits_holdout ...`, with `STORE` = `/home/trader/research/combo4h/store.pkl` and `DAILY` = `/home/trader/research/combo/daily.pkl`.
