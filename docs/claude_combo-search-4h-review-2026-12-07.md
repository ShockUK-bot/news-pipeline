# Signal combination search on 4 hour bars: review 2026-12-07

Follow on to `docs/claude_combo-search-review-2026-12-05.md`, requested by Ian on 2026-12-07. The search of `docs/design_signal-combination-search-spec-2026-12-04.md` sections 6 to 9, run on 4 hour bars. Research only: nothing in `src/`, no lane, no shadow journal, no config change, no migration, no service restart, no orders. Ian allowed the fetch and the search to run during the market session of 2026-12-07; no rate limit error appeared in the live services.

## Verdict against spec 9.6

* **Long side: FAIL.** No finalist exists. Not one of the 5,568 rules passes the train filter of spec 9.3, so nothing went to validation and the holdout was not computed.
* **Short side: FAIL.** No finalist exists. Eight rules pass the train filter on easy to borrow names; all eight fail validation (spec 9.4) with a typical trade 1.7 to 2.0 percent behind SPY. The holdout was not computed.

The 4 hour chart gives the same answer as the daily chart. Agreement between these blocks does not select better trades than chance on volatile liquid stocks.

## 1. What changed against the daily search

| Item | Daily search | This search |
|---|---|---|
| Bars | Daily | 4 hour, regular session, anchored at 09:30 ET: 09:30 to 13:30 and 13:30 to 16:00, built from Alpaca 30 minute bars. One bar on a 13:00 early close |
| Mean reversion line | Last window 250 | Last window 100 (spec 2.4) |
| Windows | 3, 5, 10, 20 bars | 6, 10, 20, 40 bars |
| Shuffle offset | 60 to 250 bars | 120 to 500 bars (the same 60 to 250 sessions) |
| History | 2016-01-04 on | 2016-01-04 on (the earliest 30 minute bar Alpaca returns) |
| Train | 2018-07-01 to 2022-12-31 | 2017-03-14 to 2022-05-24 (first two thirds of 1,964 sessions) |
| Validation | 2023 to 2024 | 2022-05-25 to 2024-12-31 (last third) |
| Minimum trades | 300 train, 100 validation | The same. Not halved: the history is longer than the daily one |
| Holdout | From 2025-01-01, locked | The same, still locked |

Everything else is the daily search: 5,568 rules per side, fill at the open of the bar after the signal bar, 0.10 percent round trip, excess over SPY across the identical window (SPY's own 4 hour bars), random entry reference, 200 shuffled runs, universe point in time from daily data up to the previous close.

**One departure from the task, agreed with Ian before any result.** The task asked for adaptive trend lengths computed from daily bars and applied from the day's last bar. The vendor's own 4 hour export does not behave that way: its lengths change on every bar and follow the spec 2.6 formula on the 4 hour closes. The formula on 4 hour closes agrees with the vendor's state on 98.2 percent of bars with 164 of 201 flips on the same bar; the daily reading gives 91.2 percent and 38 of 201. Ian chose the formula on the 4 hour closes. A unit test records the comparison.

Readings fixed before any result: a signal on the day's last bar fills at the next day's open and a signal on the first bar fills at 13:30 ET; both bars of a day share the day's eligibility; warm up 600 four hour bars; the random reference draws names eligible on the same signal bar.

## 2. Acceptance tests

* **Bars against `tests/fixtures/signal_blocks/TSLA_4H_default.csv`** (4,396 bars, 2018-02-27 to 2026-12-04): every exported bar exists in ours. Close: median difference 0.012 percent, 2.9 percent of bars differ by more than 0.1 percent, none by more than 0.67 percent.
* **Bars against `tests/fixtures/atr_trend/TSLA_4H_medium.csv`** (1,712 bars, 2023-07-05 on): every exported bar exists in ours. Close: median difference 0.006 percent, 0.5 percent of bars differ by more than 0.1 percent, none by more than 0.67 percent.
* Early close days: the first build made a second bar from after hours prints on 13:00 closes, which the export does not have. Those prints are now dropped (calendar rule, unit test).
* 4 hour blocks on the export: mean reversion line with window 100 reproduced to 1e-9; neutral dots after the warm up differ by at most one per side; ATR, trend model and envelope are the daily code, already accepted.
* Engine: the fast engine equals the slow bar by bar simulation on 4 hour bars with the 4 hour windows, long and short, stop on and off. The search never returns an entry on or after 2025-01-01 (test).
* Whole unit suite: 1,071 pass.

## 3. Data and universe

* 30 minute bars, split adjusted, regular session, 2016-01-04 to 2026-12-04, for all 2,959 names that have at least one liquid day in the daily file, plus SPY. No name failed. The list is not chosen by later liquidity; eligibility is decided point in time by the search.
* Store: 2,768 names with at least one liquid bar after the warm up, 12,740,858 four hour bars. A typical bar has 1,169 liquid names and 389 in the volatile third. 2,341 of the names are easy to borrow today.
* Data check: for four names (OGEN, OPNW, SITM, VIVS) the daily close and the last 4 hour close disagree on more than 2 percent of days, which points to a split adjustment difference between the two fetches. They were kept; only their 5 dollar price test is affected.
* No entry on or after 2025-01-01 was computed, printed or plotted for any rule, on either side.

## 4. Long side

Real run: 137.8 million rule and trade pairs.

### 4.1 Train filter (spec 9.3)

| | Rules |
|---|---|
| Searched | 5,568 |
| At least 300 train trades | 5,430 |
| of those, mean excess above zero | 380 |
| of those, monthly t of 2 or more | 0 |
| Passing 9.3 (all three) | **0** |

Across the 5,430 rules with 300 train trades (percent, excess over SPY after costs):

| | Lowest | 5th | 25th | Middle | 75th | 95th | Highest |
|---|---|---|---|---|---|---|---|
| Train mean excess | -2.49 | -0.73 | -0.33 | -0.22 | -0.13 | +0.02 | +0.37 |
| Train median excess | -3.35 | -2.63 | -2.48 | -2.01 | -1.83 | -1.61 | -1.53 |
| Train monthly t | -3.04 | -0.83 | -0.36 | -0.14 | +0.17 | +0.63 | +1.55 |

Validation, 5,510 rules with 100 trades: 20 have a mean excess above zero, **none has a median excess above zero** (best -1.48, middle -2.21). Monthly t from -2.97 to +1.07.

### 4.2 The 20 rules nearest to passing (context only, none is a finalist)

9.3 without the t condition: at least 300 train trades, train mean excess above zero, ranked by train median excess. Percent excess over SPY after costs. "Random" is the reference of spec 9.2. Windows are in 4 hour bars.

| # | Rule | Train n | Train mean | Train median | Train t | Train random mean, median | Valid n | Valid mean | Valid median | Valid t | Valid random mean, median |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `env_breach+atr_up; 2 of 2 in 20; exit atr; stop on` | 10,151 | +0.00 | -1.54 | +1.0 | +0.09, -0.41 | 4,523 | -0.30 | -1.98 | -0.5 | -0.20, -0.60 |
| 2 | `mr_dot_n30+mr_dot_a0+env_breach+tm_loose_up; 3 of 4 in 6; exit atr; stop off` | 7,707 | +0.03 | -1.54 | +1.4 | -0.13, -0.50 | 3,977 | -0.19 | -1.79 | -0.7 | -0.28, -0.56 |
| 3 | `mr_dot_n30+mr_dot_a0+env_breach+tm_loose_up; 3 of 4 in 6; exit atr; stop on` | 7,707 | +0.03 | -1.54 | +1.4 | -0.13, -0.48 | 3,977 | -0.19 | -1.79 | -0.7 | -0.20, -0.55 |
| 4 | `mr_dot_n30+env_breach+atr_up+tm_loose_up; 3 of 4 in 6; exit atr; stop off` | 7,465 | +0.02 | -1.55 | +1.3 | -0.08, -0.49 | 3,840 | -0.20 | -1.81 | -0.8 | -0.31, -0.59 |
| 5 | `mr_dot_n30+env_breach+atr_up+tm_loose_up; 3 of 4 in 6; exit atr; stop on` | 7,465 | +0.02 | -1.55 | +1.3 | -0.08, -0.47 | 3,840 | -0.19 | -1.81 | -0.8 | -0.21, -0.53 |
| 6 | `mr_dot_n30+env_breach+tm_loose_up; 2 of 3 in 6; exit atr; stop off` | 7,751 | +0.03 | -1.55 | +1.4 | -0.18, -0.50 | 4,010 | -0.20 | -1.80 | -0.8 | -0.35, -0.61 |
| 7 | `mr_dot_n30+env_breach+tm_loose_up; 2 of 3 in 6; exit atr; stop on` | 7,751 | +0.03 | -1.55 | +1.4 | -0.14, -0.50 | 4,010 | -0.20 | -1.80 | -0.8 | -0.29, -0.58 |
| 8 | `mr_dot_a0+atr_up+tm_tight_up+ad_up; 2 of 4 in 40; exit atr; stop off` | 42,876 | +0.03 | -1.57 | +0.2 | -0.07, -0.46 | 24,449 | -0.23 | -1.81 | -1.3 | -0.20, -0.57 |
| 9 | `mr_dot_n30+atr_up+tm_tight_up+tm_loose_up; 2 of 4 in 40; exit atr; stop off` | 42,827 | +0.03 | -1.57 | +0.3 | -0.09, -0.47 | 24,412 | -0.23 | -1.81 | -1.3 | -0.19, -0.57 |
| 10 | `mr_dot_a0+atr_up+tm_tight_up+tm_loose_up; 2 of 4 in 40; exit atr; stop off` | 42,855 | +0.03 | -1.57 | +0.3 | -0.06, -0.46 | 24,430 | -0.23 | -1.81 | -1.3 | -0.21, -0.56 |
| 11 | `env_breach+atr_up+tm_tight_up+tm_loose_up; 2 of 4 in 40; exit atr; stop off` | 42,038 | +0.04 | -1.57 | +0.3 | -0.06, -0.45 | 24,047 | -0.25 | -1.82 | -1.4 | -0.18, -0.56 |
| 12 | `mr_dot_a0+atr_up+tm_tight_up; 2 of 3 in 40; exit atr; stop off` | 42,696 | +0.04 | -1.57 | +0.3 | -0.07, -0.46 | 24,328 | -0.23 | -1.81 | -1.2 | -0.21, -0.56 |
| 13 | `mr_dot_n30+mr_dot_a0+atr_up+tm_tight_up; 2 of 4 in 40; exit atr; stop off` | 42,696 | +0.04 | -1.57 | +0.3 | -0.07, -0.46 | 24,328 | -0.23 | -1.81 | -1.2 | -0.21, -0.56 |
| 14 | `mr_dot_a0+env_breach+atr_up+tm_tight_up; 2 of 4 in 40; exit atr; stop off` | 42,708 | +0.04 | -1.57 | +0.3 | -0.05, -0.45 | 24,334 | -0.23 | -1.81 | -1.3 | -0.22, -0.58 |
| 15 | `mr_dot_a0+atr_up+tm_tight_up+ad_up; 2 of 4 in 40; exit atr; stop on` | 42,876 | +0.03 | -1.57 | +0.2 | -0.08, -0.46 | 24,449 | -0.23 | -1.81 | -1.3 | -0.19, -0.58 |
| 16 | `mr_dot_n30+atr_up+tm_tight_up+ad_up; 2 of 4 in 40; exit atr; stop off` | 42,839 | +0.03 | -1.57 | +0.2 | -0.07, -0.47 | 24,425 | -0.23 | -1.81 | -1.3 | -0.21, -0.57 |
| 17 | `mr_dot_n30+atr_up+tm_tight_up+tm_loose_up; 2 of 4 in 40; exit atr; stop on` | 42,827 | +0.03 | -1.57 | +0.3 | -0.04, -0.46 | 24,412 | -0.23 | -1.82 | -1.3 | -0.20, -0.56 |
| 18 | `mr_dot_a0+atr_up+tm_tight_up+tm_loose_up; 2 of 4 in 40; exit atr; stop on` | 42,855 | +0.03 | -1.57 | +0.3 | -0.08, -0.46 | 24,430 | -0.23 | -1.81 | -1.2 | -0.19, -0.56 |
| 19 | `env_breach+atr_up+tm_tight_up+tm_loose_up; 2 of 4 in 40; exit atr; stop on` | 42,038 | +0.04 | -1.57 | +0.2 | -0.07, -0.46 | 24,047 | -0.24 | -1.82 | -1.4 | -0.23, -0.59 |
| 20 | `mr_dot_a0+atr_up+tm_tight_up; 2 of 3 in 40; exit atr; stop on` | 42,696 | +0.04 | -1.57 | +0.3 | -0.08, -0.46 | 24,328 | -0.23 | -1.81 | -1.2 | -0.20, -0.58 |

Row 1 in full. Train: return mean +0.41 median -1.76, winners 39 percent, mean hold 11 bars (five and a half sessions), worst trade -95, more than 15 percent against 2 percent. Validation: return mean +0.33 median -1.65, winners 39 percent, mean hold 12 bars, worst -62, more than 15 percent against 1 percent.

Reading the table:

* The shape is the daily result again: 37 to 39 percent winners, a typical trade 1.5 to 2 percent behind SPY, a mean near zero carried by a few large winners.
* Every rule is worse than random entries on the median (random about -0.5), in both periods. On the mean no row is distinguishable from random.
* The trades are short: the ATR flip exit closes them after about 11 bars.

### 4.3 The rule from the TSLA example

The task quoted TSLA alone: an ATR buy with a mean reversion buy dot in the prior 20 bars, sold at the next ATR sell, 16 trades with a median of +9.0 percent. The nearest rules in the grid, on the whole universe:

| Rule | Train n | Train mean | Train median | Train t | Valid n | Valid mean | Valid median | Valid t |
|---|---|---|---|---|---|---|---|---|
| `mr_dot_n30+atr_up; 2 of 2 in 20; exit atr; stop off` | 22,093 | -0.16 | -1.67 | +0.4 | 12,162 | -0.27 | -1.88 | -0.7 |
| `mr_dot_a0+atr_up; 2 of 2 in 20; exit atr; stop off` | 27,535 | -0.09 | -1.65 | +0.6 | 15,320 | -0.30 | -1.89 | -1.0 |
| `mr_dot_n30+atr_up; 2 of 2 in 40; exit atr; stop off` | 30,497 | -0.06 | -1.60 | +0.6 | 17,255 | -0.25 | -1.84 | -0.9 |

**These are not the same trades as the TSLA example, and this matters.** The grid of spec 6.1 uses the raw ATR flip with no wait. On TSLA alone before 2025 the first rule gives 96 trades with a median return of -1.5 percent. The example has 16 trades in three and a half years, so it most likely uses the indicator's displayed Buy and Sell signals (the wait of 20 bars between signals), which hold for weeks. That variant is not in the grid and I did not add it, because no rule may be added after results are seen. The ATR signal with the wait, on 4 hour bars, without the dot condition, was tested in `claude_atr-trend-review-2026-12-04.md` on 300 names picked with hindsight (+0.61 percent mean excess, equal to those names at random). If Ian wants the example itself tested, it is one rule and should be specified by the design chat with its pass mark before it is run; the bars for 2,959 names are now on disk and the 2025 holdout is untouched.

### 4.4 Shuffled data (spec 9.5), 200 runs

* 198 of 200 shuffled runs had no rule passing the train filter; 2 had rules passing (at most 4). The real run had none.
* Best validation median over all rules: shuffled 5th percentile -1.51, 25th -1.39, middle -1.28, 75th -1.13, 95th -0.89, highest -0.48. Real run -1.48: 185 of the 200 shuffled runs did better. The real timing of the events is no better than the same events moved 60 to 250 sessions later.

### 4.5 Finalists and holdout

* Finalists: none. Frozen in commit `3c4c24ec4ad6d97efb129b8b648b98a3a5f9b65b` (`ops/tools/research/combo4h_finalists_long.json`, empty list).
* Holdout: not computed. **Verdict against 9.6: FAIL (no finalist).**

## 5. Short side

Mirror image events. Selection on easy to borrow names, today's flag. Real run: 136.3 million rule and trade pairs.

### 5.1 Train filter (spec 9.3)

| | Rules |
|---|---|
| Searched | 5,568 |
| At least 300 train trades | 5,510 |
| of those, mean excess above zero | 1,879 |
| of those, monthly t of 2 or more | 8 |
| Passing 9.3 (all three) | **8** |

Across the 5,510 rules with 300 train trades (percent, easy to borrow):

| | Lowest | 5th | 25th | Middle | 75th | 95th | Highest |
|---|---|---|---|---|---|---|---|
| Train mean excess | -0.36 | -0.20 | -0.13 | -0.05 | +0.05 | +0.61 | +1.93 |
| Train median excess | -2.28 | -2.04 | -1.79 | -1.52 | -1.36 | -1.23 | -0.51 |
| Train monthly t | -2.00 | -1.41 | -1.13 | -0.82 | -0.30 | +0.66 | +2.56 |

Validation, 5,542 rules with 100 trades: 624 have a mean excess above zero, **none has a median excess above zero** (best -0.17, middle -1.71). Monthly t from -2.19 to +2.07.

### 5.2 The eight rules that pass the train filter, on validation (spec 9.4)

They are four sets of trades, each with the stop on and off: a close above the upper envelope with the adaptive trend turning down inside 6 bars (three sessions), covered at the next ATR up flip.

| # | Rule | Train n | Train mean | Train median | Train t | Train random mean, median | Valid n | Valid mean | Valid median | Valid t | Valid random mean, median | 9.4 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `env_breach_up+tm_tight_down+ad_down; 3 of 3 in 6; exit atr; stop off` | 1,099 | +0.74 | -1.20 | +2.3 | -0.23, -0.25 | 742 | +0.02 | -1.99 | +0.5 | -0.28, -0.29 | fails |
| 2 | `env_breach_up+tm_tight_down+ad_down; 3 of 3 in 6; exit atr; stop on` | 1,099 | +0.74 | -1.20 | +2.3 | -0.18, -0.27 | 742 | +0.04 | -1.99 | +0.5 | -0.34, -0.31 | fails |
| 3 | `env_breach_up+atr_down+tm_tight_down+ad_down; 4 of 4 in 6; exit atr; stop off` | 1,012 | +0.72 | -1.21 | +2.6 | -0.40, -0.32 | 668 | -0.02 | -2.02 | +0.5 | -0.11, -0.15 | fails |
| 4 | `env_breach_up+atr_down+tm_tight_down+ad_down; 4 of 4 in 6; exit atr; stop on` | 1,012 | +0.72 | -1.21 | +2.6 | -0.17, -0.26 | 668 | +0.00 | -2.04 | +0.5 | -0.35, -0.22 | fails |
| 5 | `env_breach_up+ad_down; 2 of 2 in 6; exit atr; stop off` | 1,248 | +0.50 | -1.27 | +2.2 | -0.28, -0.36 | 859 | +0.16 | -1.77 | +0.8 | -0.29, -0.21 | fails |
| 6 | `env_breach_up+ad_down; 2 of 2 in 6; exit atr; stop on` | 1,248 | +0.50 | -1.27 | +2.2 | -0.23, -0.27 | 859 | +0.17 | -1.83 | +0.8 | -0.39, -0.27 | fails |
| 7 | `env_breach_up+atr_down+ad_down; 3 of 3 in 6; exit atr; stop off` | 1,157 | +0.50 | -1.29 | +2.4 | -0.26, -0.24 | 787 | +0.23 | -1.67 | +0.9 | -0.10, -0.14 | fails |
| 8 | `env_breach_up+atr_down+ad_down; 3 of 3 in 6; exit atr; stop on` | 1,157 | +0.50 | -1.29 | +2.4 | -0.38, -0.29 | 787 | +0.24 | -1.68 | +0.9 | -0.43, -0.31 | fails |

* All eight fail 9.4. The mean excess in validation is about zero (-0.02 to +0.24 percent, t below 1) and the median is -1.7 to -2.0 percent, far below the random short of the same length (about -0.2 to -0.3).
* In names that are not easy to borrow the same rules lose in validation (41 to 72 trades, mean -3 to -5 percent), so there is nothing hidden behind the borrow wall here either.
* Row 1 in full. Train: return mean +0.64 median -1.28, winners 42 percent, mean hold 11 bars, worst trade -135, more than 15 percent against 1 percent. Validation: return mean -0.30 median -2.37, winners 35 percent, mean hold 12 bars, worst -31, more than 15 percent against 3 percent.

### 5.3 The 20 rules with the best train median (context only)

9.3 without the t condition, easy to borrow.

| # | Rule | Train n | Train mean | Train median | Train t | Train random mean, median | Valid n | Valid mean | Valid median | Valid t | Valid random mean, median |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `env_breach_up+tm_loose_down; 2 of 2 in 6; exit ad; stop off` | 421 | +1.49 | -0.51 | +0.5 | +0.57, +0.34 | 272 | +0.21 | -1.69 | +0.7 | -0.38, -0.21 |
| 2 | `env_breach_up+tm_loose_down+ad_down; 3 of 3 in 6; exit ad; stop off` | 417 | +1.51 | -0.51 | +0.6 | +0.27, +0.35 | 271 | +0.21 | -1.74 | +0.7 | -0.46, -0.16 |
| 3 | `env_breach_up+tm_tight_down+tm_loose_down+ad_down; 4 of 4 in 6; exit ad; stop off` | 415 | +1.49 | -0.53 | +0.6 | +0.39, +0.34 | 269 | +0.20 | -1.87 | +0.6 | -0.83, -0.39 |
| 4 | `env_breach_up+tm_tight_down+tm_loose_down; 3 of 3 in 6; exit ad; stop off` | 416 | +1.48 | -0.53 | +0.5 | +0.68, +0.31 | 270 | +0.19 | -1.80 | +0.7 | -0.80, -0.31 |
| 5 | `env_breach_up+tm_loose_down+ad_down; 3 of 3 in 6; exit tm_tight; stop off` | 414 | +1.52 | -0.55 | +0.8 | +0.45, +0.31 | 266 | +0.21 | -2.15 | +0.7 | -0.45, -0.03 |
| 6 | `env_breach_up+tm_tight_down+tm_loose_down+ad_down; 4 of 4 in 6; exit tm_tight; stop off` | 414 | +1.52 | -0.55 | +0.8 | +0.41, +0.30 | 266 | +0.21 | -2.15 | +0.7 | -0.39, -0.20 |
| 7 | `env_breach_up+atr_down+tm_loose_down+ad_down; 4 of 4 in 6; exit ad; stop off` | 382 | +1.42 | -0.59 | +0.9 | +0.19, +0.21 | 244 | -0.05 | -2.14 | +0.5 | -0.66, -0.25 |
| 8 | `env_breach_up+atr_down+tm_tight_down+tm_loose_down; 4 of 4 in 6; exit ad; stop off` | 383 | +1.41 | -0.60 | +0.8 | +0.03, +0.00 | 245 | -0.05 | -2.11 | +0.6 | -0.73, -0.51 |
| 9 | `env_breach_up+atr_down+tm_loose_down; 3 of 3 in 6; exit ad; stop off` | 384 | +1.39 | -0.60 | +0.8 | +0.61, +0.43 | 245 | -0.05 | -2.11 | +0.6 | -0.44, -0.19 |
| 10 | `env_breach_up+atr_down+tm_loose_down+ad_down; 4 of 4 in 6; exit tm_tight; stop off` | 382 | +1.57 | -0.60 | +1.2 | +0.27, +0.18 | 243 | -0.20 | -2.41 | +0.4 | -0.43, -0.14 |
| 11 | `env_breach_up+tm_loose_down+ad_down; 3 of 3 in 6; exit tm_tight; stop on` | 414 | +1.45 | -0.62 | +1.2 | +0.35, +0.15 | 266 | +0.39 | -2.15 | +0.9 | -0.65, -0.25 |
| 12 | `env_breach_up+atr_down+tm_loose_down+ad_down; 4 of 4 in 6; exit tm_tight; stop on` | 382 | +1.48 | -0.62 | +1.4 | +0.49, +0.31 | 243 | -0.07 | -2.41 | +0.6 | -0.37, -0.24 |
| 13 | `env_breach_up+tm_tight_down+tm_loose_down+ad_down; 4 of 4 in 6; exit tm_tight; stop on` | 414 | +1.45 | -0.62 | +1.2 | +0.36, +0.32 | 266 | +0.39 | -2.15 | +0.9 | -0.23, +0.12 |
| 14 | `env_breach_up+tm_loose_down; 2 of 2 in 6; exit ad; stop on` | 421 | +1.36 | -0.72 | +0.7 | +0.64, +0.20 | 274 | +0.29 | -1.95 | +0.9 | -0.74, -0.30 |
| 15 | `env_breach_up+tm_loose_down+ad_down; 3 of 3 in 6; exit ad; stop on` | 417 | +1.38 | -0.72 | +0.8 | +0.08, +0.18 | 273 | +0.30 | -2.04 | +0.8 | -0.40, -0.05 |
| 16 | `env_breach_up+tm_tight_down+tm_loose_down+ad_down; 4 of 4 in 6; exit ad; stop on` | 415 | +1.36 | -0.75 | +0.8 | +0.28, +0.32 | 270 | +0.28 | -2.14 | +0.8 | -0.45, -0.21 |
| 17 | `env_breach_up+tm_tight_down+tm_loose_down; 3 of 3 in 6; exit ad; stop on` | 416 | +1.35 | -0.76 | +0.7 | +0.73, +0.26 | 271 | +0.28 | -2.11 | +0.8 | -0.26, -0.15 |
| 18 | `env_breach_up+atr_down+tm_loose_down+ad_down; 4 of 4 in 6; exit ad; stop on` | 382 | +1.32 | -0.76 | +1.1 | +0.35, +0.27 | 244 | -0.04 | -2.42 | +0.6 | -0.60, -0.27 |
| 19 | `env_breach_up+atr_down+tm_tight_down+tm_loose_down; 4 of 4 in 6; exit ad; stop on` | 383 | +1.31 | -0.78 | +1.0 | +0.34, +0.30 | 245 | -0.04 | -2.40 | +0.6 | -0.66, -0.42 |
| 20 | `mr_dot_a0+env_breach_up+tm_loose_down+ad_down; 4 of 4 in 6; exit tm_tight; stop off` | 318 | +1.39 | -0.84 | +0.8 | +0.05, +0.03 | 211 | +0.25 | -1.94 | +1.3 | -0.28, -0.13 |

These are small sets (about 400 train trades) with a train mean of about +1.4 percent and a monthly t below 1; in validation the mean falls to about +0.2 and the median to about -2.

### 5.4 Shuffled data (spec 9.5), 200 runs

* 194 of 200 shuffled runs had no rule passing the train filter; 6 had rules passing (at most 16). The real run had 8. Passing the train filter is something shuffled data also does.
* Best validation median among the train top 20: real run -1.67; the six shuffled runs that have one range from -1.89 to -0.95. The real run does not beat them.
* Best validation median over all rules: shuffled 5th percentile -1.31, middle -1.05, 95th -0.64, highest -0.05. Real run -0.17, above the 95th percentile (3 of 200 shuffled runs did better). That figure belongs to one rule with exactly 100 validation trades (`mr_dot_n30+env_breach_up+atr_down; 3 of 3 in 6; exit tm_loose; stop off`), whose train median is -1.64 with a train t of -0.1 on 212 trades. It was not selected by train, its median is still below zero, and it sits at the minimum count. It is not a lead.

### 5.5 Borrow split, all rules pooled

| | Train trades | Train mean | Train median | Valid trades | Valid mean | Valid median |
|---|---|---|---|---|---|---|
| Easy to borrow | 84.6 million | -0.06 | -1.52 | 51.6 million | -0.22 | -1.67 |
| Not easy to borrow | 4.4 million | +2.32 | -1.17 | 2.2 million | +2.59 | -1.42 |

The usual picture: a positive mean only in names that cannot be borrowed, and even there a negative median.

### 5.6 Finalists and holdout

* Finalists: none. Frozen in commit `392f7d63c56b0672f67cf172270c3e9f3c15ab11` (`ops/tools/research/combo4h_finalists_short.json`, empty list).
* Holdout: not computed. **Verdict against 9.6: FAIL (no finalist).**

## 6. Known limits

* Names listed today only: no delisted names. No dividends, no borrow fees. The borrow flag is today's.
* 4 hour bars from Alpaca 30 minute bars; the last bar closes on the last print before 16:00 ET, not on the closing auction. The comparison with the exports shows the effect is small.
* The adaptive trend block is approximate (spec 2.6). The vendor's confirmed triangles and the ATR Deviation mode are not decoded and not used. The ATR wait filter (the displayed Buy and Sell signals) is not part of this grid; see 4.3.
* The train and validation periods overlap those of the daily search and the blocks are the same, so this is a second look at one family, not independent evidence. It agrees with the first.
* The holdout from 2025-01-01 is untouched and remains available. It must not be used to look at these rules.

## 7. How it was run

* 2026-12-07, CT: fetch 09:42 to 11:58 (2,960 files, 3.9 GB), store 12:00, long search 12:01 to 12:24, short search 12:24 to 12:48, 201 runs each, detached at lowest priority.
* Commits on `main`: 57cc87d (fetch mode, 4 hour blocks and store, tests), f8f8e3c (early close days, status note), 3c4c24e (long freeze), 392f7d6 (short freeze).
* Results outside the repo: `/home/trader/research/combo4h/` (`m30/`, `store.pkl`, `long/`, `short/`). How to reproduce: `docs/claude_combo-search-4h-status.md`.
