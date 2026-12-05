# Signal combination search review 2026-12-05

Requested by the design chat spec `docs/design_signal-combination-search-spec-2026-12-04.md`. Research only: nothing in `src/`, no lane, no shadow journal, no config change, no migration, no service restart, no orders.

## Verdict against spec 9.6

* **Long side: FAIL.** No finalist exists. Not one of the 5,568 rules passes the train filter of spec 9.3, so nothing went to validation and the holdout was not computed.
* **Short side: FAIL.** No finalist exists. Not one of the 5,568 rules passes the train filter on easy to borrow names, so nothing went to validation and the holdout was not computed.

The family joins the tested and failed list. Agreement between these blocks does not select better trades than chance on volatile liquid stocks.

## 1. Acceptance tests

* `signal_blocks_ref.py tests/fixtures/signal_blocks` ends with `TOTAL dots 950 missed 1 extra 4`, as spec section 3 says. Largest line error on any file 4.6e-13.
* `signal_blocks.py` (our own implementation, ATR block reused from `atr_trend.py`): 50 tests against the eight fixture files pass. Trend model lines about 1e-16, envelope about 1e-14, mean reversion line about 1e-13, dots 950 with 1 missed and 4 extra, in the same places as the reference.
* Unconfirmed triangles: the spec says 204 of 204. The eight files hold 337 and all 337 sit outside the band (buys below, sells above). The claim holds; only the count in the spec differs.
* Adaptive trend (approximate, our own block): state agrees with the vendor on 96.8 to 99.6 percent of days.
* `combo_search.py`: 10 tests pass, including the fast engine against a slow bar by bar simulation of single rules, long and short, with and without the stop.
* Whole unit suite: 1059 pass.

## 2. Data and universe

* Alpaca daily bars, split adjusted only, 2016-01-04 to 2026-12-04, 4,561 active common stocks plus SPY, 9,235,629 bars. Fetched on 2026-12-04 after the close.
* 600 bars of warm up per name. 2,616 names have at least one liquid day (previous close 5 or more, ADV20 25 million dollars or more). A typical day has 1,153 liquid names and 385 in the volatile third. Eligibility uses data up to the previous close only.
* Train entries 2018-07-01 to 2022-12-31, validation 2023-01-01 to 2024-12-31. No entry on or after 2025-01-01 was computed, printed or plotted for any rule, on either side.

## 3. Rules searched

5,568 per side: 174 entry sets with a count (12 of two events, 60 of three, 102 of four) times 4 windows times 4 exits times stop on or off. Fixed before any result. No rule was added afterwards and no constant was tuned.

Readings of the spec fixed before any result (reported to Ian on 2026-12-04 before the search ran):

* Signal bar: the first bar of a run of armed bars. Entry at the next open if the name is eligible on the signal bar. Exit at the open after the exit indicator flips; with the stop on, at the open after the first close beyond entry price minus (plus for shorts) twice the band half width.
* Random reference: for each trade, 10 random eligible names on the same signal date held the same number of bars.
* Shuffle: all seven entry events of a name moved later by one offset of 60 to 250 bars; prices, exit indicators and eligibility unchanged.
* Short side: selection on easy to borrow names only, the others reported beside them.
* Costs 0.10 percent round trip. Excess is over SPY from the same entry open to the same exit open. Monthly t gives one vote per entry month.

## 4. Long side

### 4.1 Train filter (spec 9.3)

| | Rules |
|---|---|
| Searched | 5,568 |
| At least 300 train trades | 4,888 |
| of those, mean excess above zero | 388 |
| of those, monthly t of 2 or more | 0 |
| Passing 9.3 (all three) | **0** |

Across the 4,888 rules with 300 train trades (percent, excess over SPY after costs):

| | Lowest | 5th | 25th | Middle | 75th | 95th | Highest |
|---|---|---|---|---|---|---|---|
| Train mean excess | -3.20 | -0.95 | -0.55 | -0.40 | -0.22 | +0.13 | +0.72 |
| Train median excess | -4.15 | -3.75 | -3.44 | -3.05 | -2.69 | -2.36 | -1.89 |
| Train monthly t | -2.60 | -1.38 | -0.82 | -0.31 | +0.13 | +0.88 | +1.68 |

Validation, 5,092 rules with 100 trades: 1,451 have a mean excess above zero, **none has a median excess above zero** (best -1.60, middle -3.26). Monthly t from -3.17 to +0.94.

So the best rule in the grid loses to SPY on its typical trade by 1.9 percent in train and 1.6 percent in validation. Real trades are 41.3 million rule and trade pairs.

### 4.2 The 20 rules nearest to passing (context only, none is a finalist)

The top 20 list of spec 9.3 is empty. This table is 9.3 without the t condition: at least 300 train trades, train mean excess above zero, ranked by train median excess. It was added after the search found nothing, for the record only; it selects nothing. All figures are percent excess over SPY after costs. "Random" is the reference of spec 9.2.

| # | Rule | Train n | Train mean | Train median | Train t | Train random mean, median | Valid n | Valid mean | Valid median | Valid t | Valid random mean, median |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `mr_dot_n30+atr_up+tm_loose_up+ad_up; 4 of 4 in 10; exit atr; stop off` | 1,730 | +0.47 | -1.89 | +1.4 | -0.65, -0.81 | 1,097 | +0.21 | -2.43 | -0.3 | -0.22, -0.79 |
| 2 | `mr_dot_n30+atr_up+tm_loose_up+ad_up; 4 of 4 in 10; exit atr; stop on` | 1,730 | +0.47 | -1.89 | +1.4 | -0.40, -0.75 | 1,097 | +0.21 | -2.43 | -0.3 | -0.11, -0.69 |
| 3 | `mr_dot_n30+tm_loose_up+ad_up; 3 of 3 in 10; exit atr; stop off` | 1,800 | +0.41 | -1.92 | +1.4 | -0.29, -0.71 | 1,121 | +0.14 | -2.44 | -0.5 | -0.02, -0.72 |
| 4 | `mr_dot_n30+tm_loose_up+ad_up; 3 of 3 in 10; exit atr; stop on` | 1,800 | +0.41 | -1.92 | +1.4 | -0.60, -0.76 | 1,121 | +0.14 | -2.44 | -0.5 | +0.04, -0.64 |
| 5 | `mr_dot_n30+mr_dot_a0+tm_loose_up+ad_up; 4 of 4 in 10; exit atr; stop off` | 1,800 | +0.41 | -1.92 | +1.4 | -0.36, -0.76 | 1,121 | +0.14 | -2.44 | -0.5 | -0.21, -0.76 |
| 6 | `mr_dot_n30+mr_dot_a0+tm_loose_up+ad_up; 4 of 4 in 10; exit atr; stop on` | 1,800 | +0.41 | -1.92 | +1.4 | -0.31, -0.77 | 1,121 | +0.14 | -2.44 | -0.5 | -0.04, -0.73 |
| 7 | `mr_dot_n30+tm_tight_up+tm_loose_up+ad_up; 4 of 4 in 10; exit atr; stop off` | 1,792 | +0.42 | -1.92 | +1.4 | -0.37, -0.77 | 1,114 | +0.13 | -2.45 | -0.7 | -0.00, -0.67 |
| 8 | `mr_dot_n30+tm_tight_up+tm_loose_up+ad_up; 4 of 4 in 10; exit atr; stop on` | 1,792 | +0.42 | -1.92 | +1.4 | -0.39, -0.78 | 1,114 | +0.13 | -2.45 | -0.7 | -0.21, -0.82 |
| 9 | `mr_dot_n30+atr_up+tm_loose_up; 3 of 3 in 10; exit atr; stop off` | 2,043 | +0.26 | -1.99 | +1.3 | -0.47, -0.83 | 1,215 | +0.12 | -2.51 | -0.4 | -0.01, -0.69 |
| 10 | `mr_dot_n30+atr_up+tm_loose_up; 3 of 3 in 10; exit atr; stop on` | 2,043 | +0.26 | -1.99 | +1.3 | -0.57, -0.88 | 1,215 | +0.12 | -2.51 | -0.4 | -0.17, -0.75 |
| 11 | `mr_dot_n30+mr_dot_a0+atr_up+tm_loose_up; 4 of 4 in 10; exit atr; stop off` | 2,043 | +0.26 | -1.99 | +1.3 | -0.59, -0.86 | 1,215 | +0.12 | -2.51 | -0.4 | -0.09, -0.66 |
| 12 | `mr_dot_n30+mr_dot_a0+atr_up+tm_loose_up; 4 of 4 in 10; exit atr; stop on` | 2,043 | +0.26 | -1.99 | +1.3 | -0.49, -0.86 | 1,215 | +0.12 | -2.51 | -0.4 | -0.20, -0.77 |
| 13 | `mr_dot_n30+atr_up+tm_tight_up+tm_loose_up; 4 of 4 in 10; exit atr; stop off` | 2,005 | +0.27 | -1.99 | +1.2 | -0.61, -0.91 | 1,195 | +0.08 | -2.52 | -0.6 | +0.03, -0.66 |
| 14 | `mr_dot_n30+atr_up+tm_tight_up+tm_loose_up; 4 of 4 in 10; exit atr; stop on` | 2,005 | +0.27 | -1.99 | +1.2 | -0.68, -0.92 | 1,195 | +0.08 | -2.52 | -0.6 | -0.13, -0.68 |
| 15 | `mr_dot_n30+tm_loose_up; 2 of 2 in 10; exit atr; stop off` | 2,108 | +0.20 | -2.01 | +1.3 | -0.49, -0.81 | 1,239 | +0.09 | -2.51 | -0.5 | -0.13, -0.75 |
| 16 | `mr_dot_n30+tm_loose_up; 2 of 2 in 10; exit atr; stop on` | 2,108 | +0.20 | -2.01 | +1.3 | -0.51, -0.83 | 1,239 | +0.09 | -2.51 | -0.5 | -0.18, -0.65 |
| 17 | `mr_dot_n30+mr_dot_a0+tm_loose_up; 3 of 3 in 10; exit atr; stop off` | 2,108 | +0.20 | -2.01 | +1.3 | -0.57, -0.89 | 1,239 | +0.09 | -2.51 | -0.5 | -0.11, -0.77 |
| 18 | `mr_dot_n30+mr_dot_a0+tm_loose_up; 3 of 3 in 10; exit atr; stop on` | 2,108 | +0.20 | -2.01 | +1.3 | -0.50, -0.83 | 1,239 | +0.09 | -2.51 | -0.5 | -0.14, -0.71 |
| 19 | `mr_dot_n30+tm_tight_up+tm_loose_up; 3 of 3 in 10; exit atr; stop off` | 2,070 | +0.21 | -2.01 | +1.2 | -0.57, -0.94 | 1,220 | +0.05 | -2.52 | -0.7 | -0.02, -0.62 |
| 20 | `mr_dot_n30+tm_tight_up+tm_loose_up; 3 of 3 in 10; exit atr; stop on` | 2,070 | +0.21 | -2.01 | +1.2 | -0.49, -0.85 | 1,220 | +0.05 | -2.52 | -0.7 | -0.09, -0.70 |

Row 1 in full. Train: return mean +0.72 median -2.32, winners 37 percent, mean hold 11 sessions, worst trade -94, more than 15 percent against 3 percent. Validation: return mean +1.12 median -1.98, winners 38 percent, mean hold 10, worst -35, more than 15 percent against 2 percent.


Reading the table:

* Many rows are the same trades. Adding `mr_dot_a0` to a set that needs `mr_dot_n30` changes nothing (an aggressive dot is always present when a neutral one is), and the stop almost never fires before the ATR exit.
* The shape is the same in every row and in both periods: 37 to 38 percent winners, a typical trade 2 to 2.5 percent behind SPY, a small positive mean carried by a few large winners. That is the first look of spec section 5 again, now on 2,600 names.
* The random reference has a median of about -0.8 percent. Every rule is worse than random on the median, in both periods. On the mean the best rows are 0.2 to 1.1 percent ahead of random, with a monthly t of 1.4 in train and negative in validation: not distinguishable from chance.

### 4.3 Shuffled data (spec 9.5), 200 runs

* In 0 of 200 shuffled runs did any rule pass the train filter, the same as the real run. The statistic of 9.5 (best validation median among each run's train top 20) therefore does not exist for any run.
* Best validation median over all rules, as a substitute: shuffled runs 5th percentile -1.88, 25th -1.70, middle -1.51, 75th -1.31, 95th -1.03, highest -0.59. Real run -1.60.
* The real search sits at the middle of the shuffled distribution. The real timing of the events is no better than the same events moved 60 to 250 bars later.

### 4.4 Finalists and holdout

* Finalists: none. Frozen in commit `d545223d4343331745eeb4e784c182e1fe703ac3` (`ops/tools/research/combo_finalists_long.json`, empty list).
* Holdout: not computed. With no finalist there is nothing to run, and no rule was looked at on 2025 or later data. Full liquid universe reference: nothing to report for the same reason.
* **Verdict against 9.6: FAIL (no finalist).**

## 5. Short side

Mirror image events (sell dots, close above the upper envelope, down flips, exit on up flips). Selection on easy to borrow names, today's flag.

### 5.1 Train filter (spec 9.3)

| | Rules |
|---|---|
| Searched | 5,568 |
| At least 300 train trades | 4,906 |
| of those, mean excess above zero | 2,494 |
| of those, monthly t of 2 or more | 0 |
| Passing 9.3 (all three) | **0** |

Across the 4,906 rules with 300 train trades (percent, easy to borrow):

| | Lowest | 5th | 25th | Middle | 75th | 95th | Highest |
|---|---|---|---|---|---|---|---|
| Train mean excess | -1.87 | -0.47 | -0.25 | +0.02 | +0.26 | +0.70 | +1.84 |
| Train median excess | -3.42 | -2.92 | -2.45 | -2.21 | -1.96 | -1.64 | -0.25 |
| Train monthly t | -2.64 | -1.50 | -1.20 | -0.81 | -0.36 | +0.22 | +1.35 |

Validation, 5,102 rules with 100 trades: 4,264 have a mean excess above zero, **none has a median excess above zero** (best -0.29, middle -1.96). Monthly t from -1.59 to +2.53.

### 5.2 The 20 rules nearest to passing (context only, none is a finalist)

Same construction as 4.2, on easy to borrow names.

| # | Rule | Train n | Train mean | Train median | Train t | Train random mean, median | Valid n | Valid mean | Valid median | Valid t | Valid random mean, median |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `mr_dot_n30+env_breach_up+tm_loose_down+ad_down; 4 of 4 in 10; exit tm_tight; stop off` | 417 | +1.31 | -0.25 | -0.0 | +0.93, +0.54 | 223 | +1.76 | -1.34 | +0.8 | +0.15, +0.86 |
| 2 | `mr_dot_n30+env_breach_up+tm_loose_down; 3 of 3 in 10; exit ad; stop off` | 416 | +1.21 | -0.37 | +0.6 | +0.53, +0.40 | 223 | +1.96 | -1.08 | +0.7 | +0.40, +0.83 |
| 3 | `mr_dot_n30+mr_dot_a0+env_breach_up+tm_loose_down; 4 of 4 in 10; exit ad; stop off` | 416 | +1.21 | -0.37 | +0.6 | +0.90, +0.61 | 223 | +1.96 | -1.08 | +0.7 | +0.37, +0.46 |
| 4 | `mr_dot_n30+env_breach_up+tm_tight_down+tm_loose_down; 4 of 4 in 10; exit ad; stop off` | 416 | +1.21 | -0.37 | +0.6 | +0.54, +0.42 | 223 | +1.96 | -1.08 | +0.7 | +0.94, +1.02 |
| 5 | `mr_dot_n30+env_breach_up+tm_loose_down+ad_down; 4 of 4 in 10; exit ad; stop off` | 416 | +1.21 | -0.37 | +0.6 | +1.26, +0.67 | 223 | +1.96 | -1.08 | +0.7 | +1.09, +1.26 |
| 6 | `mr_dot_n30+env_breach_up+tm_loose_down+ad_down; 4 of 4 in 10; exit tm_tight; stop on` | 417 | +1.44 | -0.42 | +0.0 | +1.10, +0.49 | 223 | +1.87 | -1.34 | +0.9 | +0.82, +0.98 |
| 7 | `mr_dot_n30+env_breach_up+atr_down+tm_loose_down; 4 of 4 in 10; exit ad; stop off` | 404 | +1.48 | -0.42 | +0.7 | +1.00, +0.69 | 217 | +1.91 | -1.08 | +0.7 | +1.37, +1.27 |
| 8 | `mr_dot_a0+env_breach_up+tm_loose_down; 3 of 3 in 10; exit ad; stop off` | 685 | +1.36 | -0.84 | +0.3 | +1.03, +0.48 | 406 | +1.20 | -1.31 | +0.2 | +1.27, +1.25 |
| 9 | `mr_dot_a0+env_breach_up+tm_tight_down+tm_loose_down; 4 of 4 in 10; exit ad; stop off` | 685 | +1.36 | -0.84 | +0.3 | +1.11, +0.57 | 406 | +1.20 | -1.31 | +0.2 | +1.31, +1.23 |
| 10 | `mr_dot_a0+env_breach_up+tm_loose_down+ad_down; 4 of 4 in 10; exit ad; stop off` | 685 | +1.36 | -0.84 | +0.3 | +0.49, +0.35 | 406 | +1.20 | -1.31 | +0.2 | +0.86, +0.96 |
| 11 | `mr_dot_a0+env_breach_up+tm_loose_down+ad_down; 4 of 4 in 10; exit tm_tight; stop off` | 685 | +1.06 | -0.96 | -0.1 | +0.83, +0.40 | 406 | +0.70 | -1.59 | -0.0 | +0.30, +0.70 |
| 12 | `mr_dot_a0+env_breach_up+atr_down+tm_loose_down; 4 of 4 in 10; exit ad; stop off` | 664 | +1.47 | -0.97 | +0.4 | +0.87, +0.50 | 392 | +1.14 | -1.35 | +0.2 | +0.92, +1.18 |
| 13 | `env_breach_up+atr_down+tm_loose_down+ad_down; 4 of 4 in 10; exit tm_tight; stop off` | 748 | +1.44 | -1.04 | +0.1 | +1.07, +0.49 | 442 | +0.57 | -1.61 | -0.0 | +0.31, +0.73 |
| 14 | `mr_dot_n30+env_breach_up+atr_down+tm_loose_down; 4 of 4 in 10; exit atr; stop off` | 590 | +0.27 | -1.10 | +0.0 | +0.67, +0.24 | 294 | +0.71 | -1.59 | +0.8 | +0.63, +0.34 |
| 15 | `mr_dot_n30+env_breach_up+atr_down+tm_loose_down; 4 of 4 in 10; exit atr; stop on` | 590 | +0.27 | -1.10 | +0.0 | +0.22, -0.09 | 294 | +0.71 | -1.59 | +0.8 | +0.39, +0.22 |
| 16 | `mr_dot_n30+env_breach_up+tm_loose_down+ad_down; 4 of 4 in 10; exit atr; stop off` | 444 | +0.66 | -1.10 | +1.0 | +0.74, +0.23 | 231 | +1.01 | -1.40 | +0.9 | +0.47, +0.45 |
| 17 | `mr_dot_n30+env_breach_up+tm_loose_down+ad_down; 4 of 4 in 10; exit atr; stop on` | 444 | +0.66 | -1.10 | +1.0 | +0.27, +0.22 | 231 | +1.01 | -1.40 | +0.9 | +0.12, +0.25 |
| 18 | `mr_dot_n30+env_breach_up+tm_loose_down; 3 of 3 in 10; exit atr; stop off` | 609 | +0.18 | -1.10 | +0.0 | +0.21, -0.15 | 303 | +0.82 | -1.43 | +0.8 | +0.17, +0.24 |
| 19 | `mr_dot_n30+env_breach_up+tm_loose_down; 3 of 3 in 10; exit atr; stop on` | 609 | +0.18 | -1.10 | +0.0 | +0.39, -0.01 | 303 | +0.82 | -1.43 | +0.8 | +0.42, +0.36 |
| 20 | `mr_dot_n30+mr_dot_a0+env_breach_up+tm_loose_down; 4 of 4 in 10; exit atr; stop off` | 609 | +0.18 | -1.10 | +0.0 | -0.03, -0.07 | 303 | +0.82 | -1.43 | +0.8 | +0.24, +0.32 |

Not easy to borrow, same rules:

| # | Train n | Train mean | Train median | Valid n | Valid mean | Valid median |
|---|---|---|---|---|---|---|
| 1 | 35 | +7.30 | +0.53 | 16 | +13.78 | +8.33 |
| 2 | 35 | +12.20 | +0.73 | 16 | +16.22 | +11.51 |
| 3 | 35 | +12.20 | +0.73 | 16 | +16.22 | +11.51 |
| 4 | 35 | +12.20 | +0.73 | 16 | +16.22 | +11.51 |
| 5 | 35 | +12.20 | +0.73 | 16 | +16.22 | +11.51 |
| 6 | 35 | +7.26 | +0.53 | 16 | +13.78 | +8.33 |
| 7 | 29 | +12.33 | +0.53 | 14 | +13.50 | +11.51 |
| 8 | 60 | +10.10 | +2.61 | 26 | +13.13 | +4.79 |
| 9 | 60 | +10.10 | +2.61 | 26 | +13.13 | +4.79 |
| 10 | 60 | +10.10 | +2.61 | 26 | +13.13 | +4.79 |
| 11 | 60 | +6.61 | +1.47 | 26 | +11.62 | +2.59 |
| 12 | 51 | +10.68 | +1.93 | 23 | +10.96 | +3.43 |
| 13 | 63 | +8.62 | +1.67 | 26 | +10.93 | +0.86 |
| 14 | 46 | +4.77 | -1.93 | 16 | +4.58 | -6.22 |
| 15 | 46 | +4.77 | -1.93 | 16 | +4.58 | -6.22 |
| 16 | 37 | +12.03 | +1.60 | 16 | +7.70 | -2.67 |
| 17 | 37 | +12.03 | +1.60 | 16 | +7.70 | -2.67 |
| 18 | 53 | +9.31 | -1.75 | 19 | +5.95 | -4.56 |
| 19 | 53 | +9.31 | -1.75 | 19 | +5.95 | -4.56 |
| 20 | 53 | +9.31 | -1.75 | 19 | +5.95 | -4.56 |

Row 1 in full. Train: return mean +0.95 median -1.57, winners 46 percent, mean hold 21 sessions, worst trade -258, more than 15 percent against 13 percent. Validation: return mean -0.43 median -3.18, winners 37 percent, mean hold 20, worst -38, more than 15 percent against 9 percent.

Reading the table:

* Easy to borrow: the typical trade loses 0.25 to 1.6 percent against SPY, while a random short of an eligible name over the same holding time has a positive median (+0.2 to +1.3). The rules are worse than random on the median in every row and no better on the mean than the noise between reference draws.
* Not easy to borrow: large positive means (+5 to +16 percent) on 14 to 63 trades per period. This is the effect seen in every earlier study: small speculative names fall after spikes and cannot be borrowed. Pooled over all rules, shorts in names that are not easy to borrow average +3.8 percent excess in train and +7.5 in validation, against -0.1 and +0.2 in borrowable names. It is not tradable under the ETB only rule and the flag is today's, not the flag on the day.

### 5.3 Shuffled data (spec 9.5), 200 runs

* 198 of 200 shuffled runs had no rule passing the train filter; 2 runs had rules passing (at most 2 rules). So shuffled data passed the filter more often than the real data did.
* Best validation median among the train top 20, the two runs that have one: -2.91 and -2.72.
* Best validation median over all rules: shuffled 5th percentile -1.17, 25th -0.90, middle -0.64, 75th -0.38, 95th +0.08, highest +0.71. Real run -0.29, which is near the 80th percentile and below the 95th.

### 5.4 Finalists and holdout

* Finalists: none. Frozen in commit `d1332eeedbb8f2a4f9c61ae87c425d346c29c683` (`ops/tools/research/combo_finalists_short.json`, empty list).
* Holdout: not computed, for the same reason as the long side.
* **Verdict against 9.6: FAIL (no finalist).**

## 6. Known limits

* Names listed today only: no delisted names, which flatters long results and hurts short results. It does not rescue either side here.
* No dividends, no borrow fees. The borrow flag is today's.
* Daily bars only. The 4 hour phase of the spec was conditional on a daily finalist passing, so it is not run.
* The adaptive trend block is approximate (spec 2.6). The vendor's confirmed triangles and the ATR Deviation mode are not decoded and not used.
* The holdout from 2025-01-01 is untouched and remains available for a future, different family. It must not be used to look at these rules.

## 7. How it was run

* Both searches ran detached at lowest priority on 2026-12-05 between 00:22 and 00:33 CT (market closed), about four minutes each for 201 runs of 5,568 rules.
* Commits on `main`: 630247c (design branch), c6514bf (blocks and tests), e23cdfb (resumable fetch), 4372f48 (search script), ad24a52 (status note), d545223 (long freeze), d1332ee (short freeze).
* Results outside the repo: `/home/trader/research/combo/long/` and `/home/trader/research/combo/short/` (`progress.log`, `runs/`, `stats.npz`, `trades.npz`, `select.txt`, `near.txt`, `holdout.json`). How to reproduce: `docs/claude_combo-search-status.md`.
