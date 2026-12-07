# Signal combination search on 4 hour bars, analyses A and B: review 2026-12-07

Follow on to `docs/claude_combo-search-review-2026-12-05.md`, requested by Ian on 2026-12-07. The search of `docs/design_signal-combination-search-spec-2026-12-04.md` sections 6 to 9, run on 4 hour bars. Research only: nothing in `src/`, no lane, no shadow journal, no config change, no migration, no service restart, no orders. Ian allowed the fetch and the search to run during the market session of 2026-12-07; no rate limit error appeared in the live services.

## Verdict against spec 9.6

Two analyses were run, each with its own train filter, its own 200 shuffled runs, its own finalists file and its own freeze commit.

| | Analysis A (standard) | Analysis B (deep pullback) |
|---|---|---|
| Long side | **FAIL**, no finalist | **FAIL**, no finalist |
| Short side, easy to borrow | **FAIL**, no finalist | **FAIL**, no finalist |

No finalist exists in either analysis on either side, so the holdout from 2025-01-01 was not computed for any rule and is still untouched.

The 4 hour chart gives the same answer as the daily chart, and asking for a deeper pullback does not change it: the typical trade is 1.5 to 2 percent behind SPY in both analyses, and the trades that remain after the deeper filter are no better than the ones it removes.

## Summary, A beside B

Analysis A is the seven events of spec 6.1. Analysis B replaces the Stretch group with one event, `mr_dot_deep`: a neutral mean reversion dot (suppression 30) whose line value on the dot bar is at or below -1.5 (short side: a sell dot at or above +1.5). The value 1.5 was fixed in the task and no other value was tried. Of 311,635 neutral buy dots in the store 78,182 are deep (25 percent); of 326,613 sell dots 91,602 (28 percent).

**Order of events, stated plainly:** Analysis A was run, frozen and reported first. The definition of Analysis B reached me after that. B was fixed in full by the task text before any B result existed, and nothing in B was adjusted afterwards, but it was not fixed before A's results were known.

Excess over SPY after costs, percent. Short side figures are for easy to borrow names.

| | A long | B long | A short | B short |
|---|---|---|---|---|
| Rules searched | 5,568 | 896 | 5,568 | 896 |
| Minimum trades, train and validation | 300, 100 | 150, 50 | 300, 100 | 150, 50 |
| Rules with the minimum train trades | 5,430 | 880 | 5,510 | 880 |
| of those, train mean excess above zero | 380 | 42 | 1,879 | 423 |
| of those, train monthly t of 2 or more | 0 | 0 | 8 | 0 |
| **Passing the train filter (9.3)** | **0** | **0** | **8** | **0** |
| Highest train monthly t | +1.55 | +1.41 | +2.56 | +1.34 |
| Train median excess, best and middle rule | -1.53, -2.01 | -1.56, -2.07 | -0.51, -1.52 | -1.10, -1.51 |
| Train mean excess, best and middle rule | +0.37, -0.22 | +0.87, -0.23 | +1.93, -0.05 | +1.47, -0.02 |
| Rules with the minimum validation trades | 5,510 | 896 | 5,542 | 896 |
| of those, validation mean above zero | 20 | 146 | 624 | 250 |
| of those, validation median above zero | 0 | 0 | 0 | 0 |
| Validation median excess, best and middle rule | -1.48, -2.21 | -0.31, -2.21 | -0.17, -1.71 | -0.14, -1.72 |
| Surviving validation (9.4) | none to test | none to test | 0 of 8 | none to test |
| Shuffled runs (of 200) with a rule passing the train filter | 2 | 1 | 6 | 2 |
| Best validation median over all rules, shuffled runs: 5th, middle, 95th, highest | -1.51, -1.28, -0.89, -0.48 | -1.57, -1.24, -0.58, +0.29 | -1.31, -1.05, -0.64, -0.05 | -1.35, -1.05, -0.27, +0.46 |
| The same figure, real run | -1.48 | -0.31 | -0.17 | -0.14 |
| Shuffled runs that did as well or better | 185 | 4 | 3 | 5 |
| Finalists | none | none | none | none |
| Freeze commit | `3c4c24e` | `b40de96` | `392f7d6` | `b40de96` |
| Holdout | not computed | not computed | not computed | not computed |
| **Verdict against 9.6** | **FAIL** | **FAIL** | **FAIL** | **FAIL** |

How to read the last block. Spec 9.5 compares the best validation median among each run's train top 20. With no rule passing the train filter that figure does not exist, so the table shows the best validation median over all rules as a substitute. In B long, A short and B short the real run sits in the top 3 percent of the shuffled runs on that substitute. This is not a pass and not a lead: in every case the figure is still below zero, it belongs to one rule at or near the minimum trade count that train did not select (train median -1.6 to -2.4 percent, train t below 0.5), and with 896 or 5,568 rules the best of them is expected to look good by chance on a few dozen trades. Details in sections 5.4 and 8.

Sections 1 to 7 describe the common set up and Analysis A in full. Section 8 is Analysis B, section 9 the comparison of A and B on the same rule shapes, section 10 the reference rule from the TSLA example.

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

## 4. Analysis A, long side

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

### 4.3 The rule from the TSLA example is not in this grid

The task quoted TSLA alone: an ATR buy with a mean reversion buy dot in the prior 20 bars, sold at the next ATR sell, 16 trades with a median of +9.0 percent. The nearest rule in the grid is `mr_dot_n30+atr_up; 2 of 2 in 20; exit atr; stop off`: 22,093 train trades with a median excess of -1.67 percent and 12,162 validation trades with -1.88. Those are not the same trades. The grid of spec 6.1 uses the raw ATR flip with no wait, which trades often and exits after about 11 bars; the example uses the indicator's displayed Buy and Sell signals (a wait of 20 bars between signals), which hold for weeks. The example itself is reported in section 10, for reference only.

### 4.4 Shuffled data (spec 9.5), 200 runs

* 198 of 200 shuffled runs had no rule passing the train filter; 2 had rules passing (at most 4). The real run had none.
* Best validation median over all rules: shuffled 5th percentile -1.51, 25th -1.39, middle -1.28, 75th -1.13, 95th -0.89, highest -0.48. Real run -1.48: 185 of the 200 shuffled runs did better. The real timing of the events is no better than the same events moved 60 to 250 sessions later.

### 4.5 Finalists and holdout

* Finalists: none. Frozen in commit `3c4c24ec4ad6d97efb129b8b648b98a3a5f9b65b` (`ops/tools/research/combo4h_finalists_long.json`, empty list).
* Holdout: not computed. **Verdict against 9.6: FAIL (no finalist).**

## 5. Analysis A, short side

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
* The adaptive trend block is approximate (spec 2.6). The vendor's confirmed triangles and the ATR Deviation mode are not decoded and not used. The ATR wait filter (the displayed Buy and Sell signals) is not part of either grid; it appears only in the reference rule of section 10.
* The train and validation periods overlap those of the daily search and the blocks are the same, so this is a further look at one family, not independent evidence. Analysis B was defined after Analysis A's results were known.
* The holdout from 2025-01-01 is untouched and remains available. It must not be used to look at these rules. The one exception in this document is TSLA alone in section 10, where the design chat had already computed the same figures to December 2026.

## 7. How it was run

* 2026-12-07, CT: fetch 09:42 to 11:58 (2,960 files, 3.9 GB), store 12:00, A long search 12:01 to 12:24, A short search 12:24 to 12:48, B store 12:53, B long search 12:54 to 12:57, B short search 12:55 to 12:58; 201 runs each, detached at lowest priority.
* Commits on `main`: 57cc87d (fetch mode, 4 hour blocks and store, tests), f8f8e3c (early close days, status note), 3c4c24e (A long freeze), 392f7d6 (A short freeze), 9d02ca5 (Analysis B and the reference rule, tests), b40de96 (B long and short freeze).
* Results outside the repo: `/home/trader/research/combo4h/` (`m30/`, `store.pkl`, `long/`, `short/` for A; `store_b.pkl`, `b_long/`, `b_short/` for B; `atrdot.txt`). How to reproduce: `docs/claude_combo-search-4h-status.md`.
* Whole unit suite after Analysis B: 1,078 pass.

## 8. Analysis B (deep pullback)

896 rules per side: `mr_dot_deep` with one, two or three of the four Turn events (28 entry sets with a count), 4 windows, 4 exits, stop on or off. Minimum counts 150 train and 50 validation trades, as the task set them; no halving for short history was needed. Real runs: 18.3 million rule and trade pairs long, 18.0 million short.

### 8.1 Long side

Train filter: 880 rules have 150 train trades, 42 of them a mean excess above zero, **none a monthly t of 2 or more** (highest 1.41). Across those 880 rules:

| | Lowest | 5th | 25th | Middle | 75th | 95th | Highest |
|---|---|---|---|---|---|---|---|
| Train mean excess | -1.54 | -0.79 | -0.45 | -0.23 | -0.14 | -0.00 | +0.87 |
| Train median excess | -3.41 | -2.83 | -2.50 | -2.07 | -1.88 | -1.62 | -1.56 |
| Train monthly t | -1.49 | -0.86 | -0.32 | -0.13 | +0.34 | +1.00 | +1.41 |
| Validation mean excess (896 rules) | -0.76 | -0.62 | -0.49 | -0.39 | -0.24 | +1.49 | +2.79 |
| Validation median excess | -3.12 | -2.90 | -2.58 | -2.21 | -1.92 | -1.60 | -0.31 |
| Validation monthly t | -2.48 | -2.25 | -1.92 | -1.53 | -0.44 | +1.42 | +2.12 |

No rule has a median excess above zero in train or in validation. The ten rules nearest to passing (150 train trades, train mean above zero, ranked by train median; context only):

| # | Rule | Train n | Train mean | Train median | Train t | Train random mean, median | Valid n | Valid mean | Valid median | Valid t | Valid random mean, median |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `mr_dot_deep+atr_up+tm_tight_up+tm_loose_up; 2 of 4 in 40; exit atr; stop off` | 42,099 | +0.04 | -1.57 | +0.2 | -0.09, -0.47 | 24,073 | -0.24 | -1.83 | -1.4 | -0.21, -0.57 |
| 2 | `mr_dot_deep+atr_up+tm_tight_up+ad_up; 2 of 4 in 40; exit atr; stop off` | 42,207 | +0.03 | -1.57 | +0.2 | -0.09, -0.46 | 24,150 | -0.24 | -1.81 | -1.4 | -0.21, -0.58 |
| 3 | `mr_dot_deep+atr_up+tm_tight_up+tm_loose_up; 2 of 4 in 40; exit atr; stop on` | 42,099 | +0.04 | -1.57 | +0.2 | -0.07, -0.45 | 24,073 | -0.24 | -1.83 | -1.4 | -0.22, -0.57 |
| 4 | `mr_dot_deep+atr_up+tm_tight_up+ad_up; 2 of 4 in 40; exit atr; stop on` | 42,207 | +0.03 | -1.57 | +0.2 | -0.06, -0.46 | 24,150 | -0.24 | -1.81 | -1.4 | -0.21, -0.57 |
| 5 | `mr_dot_deep+atr_up+tm_loose_up; 2 of 3 in 40; exit atr; stop off` | 36,679 | +0.04 | -1.57 | +0.3 | -0.07, -0.46 | 21,027 | -0.25 | -1.85 | -1.5 | -0.23, -0.58 |
| 6 | `mr_dot_deep+atr_up+tm_loose_up; 2 of 3 in 40; exit atr; stop on` | 36,679 | +0.04 | -1.57 | +0.3 | -0.10, -0.46 | 21,027 | -0.25 | -1.85 | -1.5 | -0.23, -0.58 |
| 7 | `mr_dot_deep+atr_up+tm_tight_up; 2 of 3 in 40; exit atr; stop off` | 41,845 | +0.04 | -1.57 | +0.2 | -0.08, -0.47 | 23,921 | -0.24 | -1.82 | -1.4 | -0.20, -0.56 |
| 8 | `mr_dot_deep+atr_up+tm_tight_up; 2 of 3 in 40; exit atr; stop on` | 41,845 | +0.04 | -1.57 | +0.2 | -0.09, -0.46 | 23,921 | -0.24 | -1.82 | -1.4 | -0.24, -0.58 |
| 9 | `mr_dot_deep+atr_up+ad_up; 2 of 3 in 40; exit atr; stop off` | 37,595 | +0.02 | -1.57 | +0.2 | -0.09, -0.47 | 21,931 | -0.25 | -1.80 | -1.4 | -0.23, -0.60 |
| 10 | `mr_dot_deep+atr_up+ad_up; 2 of 3 in 40; exit atr; stop on` | 37,595 | +0.02 | -1.57 | +0.2 | -0.08, -0.45 | 21,931 | -0.25 | -1.80 | -1.4 | -0.22, -0.59 |

Shuffled runs: 199 of 200 had no rule passing the train filter, the same as the real run. Best validation median over all rules: real -0.31, shuffled middle -1.24, 95th percentile -0.58, highest +0.29; 4 shuffled runs did as well or better. The real figure belongs to `mr_dot_deep+tm_loose_up+ad_up; 3 of 3 in 6; exit atr; stop off`: 85 validation trades, mean +1.35, median -0.31, against 155 train trades with mean -0.95, median -2.40 and t -0.4. A rule that loses in train and has a negative median in validation on 85 trades is noise.

Finalists: none, frozen in commit `b40de9688d2a0f86588037e04506513b4b81535e` (`ops/tools/research/combo4h_b_finalists_long.json`). Holdout not computed. **Verdict against 9.6: FAIL (no finalist).**

### 8.2 Short side

Train filter, easy to borrow: 880 rules have 150 train trades, 423 of them a mean excess above zero, **none a monthly t of 2 or more** (highest 1.34). Across those 880 rules:

| | Lowest | 5th | 25th | Middle | 75th | 95th | Highest |
|---|---|---|---|---|---|---|---|
| Train mean excess | -0.26 | -0.20 | -0.15 | -0.02 | +0.46 | +0.84 | +1.47 |
| Train median excess | -2.49 | -2.02 | -1.76 | -1.51 | -1.34 | -1.19 | -1.10 |
| Train monthly t | -1.70 | -1.42 | -1.21 | -0.82 | -0.07 | +0.65 | +1.34 |
| Validation mean excess (896 rules) | -0.97 | -0.42 | -0.28 | -0.20 | +0.04 | +0.60 | +0.86 |
| Validation median excess | -2.60 | -2.28 | -2.08 | -1.72 | -1.56 | -1.43 | -0.14 |
| Validation monthly t | -2.21 | -1.98 | -1.81 | -0.81 | +0.16 | +0.59 | +1.06 |

No rule has a median excess above zero in train or in validation. The ten rules nearest to passing (context only):

| # | Rule | Train n | Train mean | Train median | Train t | Train random mean, median | Valid n | Valid mean | Valid median | Valid t | Valid random mean, median |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `mr_dot_deep+tm_tight_down+ad_down; 3 of 3 in 40; exit atr; stop off` | 8,940 | +0.25 | -1.10 | +0.9 | -0.02, -0.10 | 6,015 | -0.07 | -1.48 | -0.5 | -0.12, -0.10 |
| 2 | `mr_dot_deep+atr_down+tm_tight_down+ad_down; 4 of 4 in 40; exit atr; stop off` | 8,940 | +0.25 | -1.10 | +0.9 | -0.01, -0.12 | 6,014 | -0.07 | -1.49 | -0.5 | -0.10, -0.13 |
| 3 | `mr_dot_deep+tm_tight_down+ad_down; 3 of 3 in 40; exit atr; stop on` | 8,940 | +0.25 | -1.10 | +0.9 | -0.03, -0.13 | 6,015 | -0.06 | -1.49 | -0.5 | -0.17, -0.09 |
| 4 | `mr_dot_deep+atr_down+tm_tight_down+ad_down; 4 of 4 in 40; exit atr; stop on` | 8,940 | +0.25 | -1.10 | +0.9 | +0.01, -0.10 | 6,014 | -0.07 | -1.49 | -0.5 | -0.06, -0.09 |
| 5 | `mr_dot_deep+ad_down; 2 of 2 in 40; exit atr; stop off` | 9,146 | +0.26 | -1.11 | +1.0 | -0.03, -0.14 | 6,192 | -0.08 | -1.48 | -0.5 | -0.21, -0.13 |
| 6 | `mr_dot_deep+atr_down+ad_down; 3 of 3 in 40; exit atr; stop off` | 9,146 | +0.26 | -1.11 | +1.0 | -0.01, -0.11 | 6,191 | -0.08 | -1.48 | -0.5 | -0.13, -0.12 |
| 7 | `mr_dot_deep+ad_down; 2 of 2 in 40; exit atr; stop on` | 9,146 | +0.26 | -1.11 | +1.0 | -0.01, -0.10 | 6,192 | -0.08 | -1.48 | -0.5 | -0.14, -0.13 |
| 8 | `mr_dot_deep+atr_down+ad_down; 3 of 3 in 40; exit atr; stop on` | 9,146 | +0.26 | -1.11 | +1.0 | -0.02, -0.10 | 6,191 | -0.08 | -1.48 | -0.5 | -0.08, -0.11 |
| 9 | `mr_dot_deep+atr_down; 2 of 2 in 40; exit atr; stop off` | 12,694 | +0.21 | -1.13 | +1.3 | -0.02, -0.08 | 8,392 | -0.03 | -1.41 | -0.4 | -0.08, -0.09 |
| 10 | `mr_dot_deep+tm_tight_down; 2 of 2 in 40; exit atr; stop off` | 11,200 | +0.21 | -1.13 | +1.3 | -0.05, -0.12 | 7,380 | -0.08 | -1.48 | -0.6 | -0.07, -0.05 |

Shuffled runs: 198 of 200 had no rule passing the train filter; the real run had none. Best validation median over all rules: real -0.14, shuffled middle -1.05, 95th percentile -0.27, highest +0.46; 5 shuffled runs did as well or better. The real figure belongs to `mr_dot_deep+atr_down+tm_loose_down; 3 of 3 in 6; exit tm_tight; stop off`: 111 validation trades, mean +0.52, median -0.14, t -0.2, against 189 train trades with median -1.82 and t +0.3.

Finalists: none, frozen in the same commit `b40de96` (`ops/tools/research/combo4h_b_finalists_short.json`). Holdout not computed. **Verdict against 9.6: FAIL (no finalist).**

## 9. A against B on the same rule shapes

The same 896 shapes in both analyses: in A the Stretch event is the neutral dot `mr_dot_n30` alone, in B it is `mr_dot_deep`; Turn events, count, window, exit and stop are identical. Percent excess over SPY after costs. "Per name and year" is trades per rule, per name with an eligible bar in the period, per year. "Against" is the share of trades that moved more than 15 percent against the position before the exit.

All 896 shapes pooled:

| | Trades per name and year | Mean excess | Median excess | Worst trade | Against |
|---|---|---|---|---|---|
| Long, train, A | 1.99 | -0.16 | -1.98 | -95 | 1.9 |
| Long, train, B | 1.46 | -0.19 | -1.99 | -95 | 2.0 |
| Long, validation, A | 2.84 | -0.42 | -2.20 | -95 | 2.1 |
| Long, validation, B | 2.06 | -0.41 | -2.19 | -95 | 2.1 |
| Short, train, A | 2.19 | -0.11 | -1.54 | -206 | 2.6 |
| Short, train, B | 1.60 | -0.08 | -1.53 | -206 | 2.7 |
| Short, validation, A | 3.08 | -0.24 | -1.68 | -235 | 3.3 |
| Short, validation, B | 2.28 | -0.21 | -1.69 | -235 | 3.4 |

The pooled count falls by only a quarter because many shapes need 2 of 3 or 2 of 4 events and are satisfied by Turn events alone. The shapes where the dot is required show the real cut. Dot plus one Turn event, both inside 20 bars, exit on the ATR flip, stop off:

| Long side | Period | A per name and year | B per name and year | A mean | B mean | A median | B median | A worst | B worst | A against | B against |
|---|---|---|---|---|---|---|---|---|---|---|---|
| dot + `atr_up` | train | 2.50 | 0.83 | -0.16 | -0.16 | -1.67 | -1.65 | -95 | -95 | 1.6 | 2.1 |
| dot + `atr_up` | validation | 3.30 | 0.91 | -0.27 | -0.25 | -1.88 | -1.95 | -81 | -62 | 1.5 | 1.1 |
| dot + `tm_tight_up` | train | 1.98 | 0.54 | -0.27 | -0.54 | -1.76 | -1.88 | -95 | -95 | 1.3 | 1.3 |
| dot + `tm_tight_up` | validation | 2.75 | 0.64 | -0.35 | -0.35 | -1.88 | -1.88 | -81 | -42 | 1.5 | 1.0 |
| dot + `tm_loose_up` | train | 1.47 | 0.31 | -0.19 | -0.45 | -1.72 | -1.81 | -95 | -95 | 1.2 | 1.1 |
| dot + `tm_loose_up` | validation | 2.10 | 0.39 | -0.42 | -0.26 | -1.90 | -1.63 | -65 | -35 | 1.7 | 1.0 |
| dot + `ad_up` | train | 1.83 | 0.52 | -0.26 | -0.49 | -1.72 | -1.75 | -95 | -95 | 1.3 | 1.5 |
| dot + `ad_up` | validation | 2.56 | 0.62 | -0.36 | -0.36 | -1.87 | -1.90 | -81 | -62 | 1.6 | 0.9 |

| Short side, easy to borrow | Period | A per name and year | B per name and year | A mean | B mean | A median | B median | A worst | B worst | A against | B against |
|---|---|---|---|---|---|---|---|---|---|---|---|
| dot + `atr_down` | train | 2.93 | 0.99 | -0.02 | +0.18 | -1.27 | -1.13 | -154 | -154 | 1.8 | 2.2 |
| dot + `atr_down` | validation | 4.17 | 1.57 | -0.14 | -0.11 | -1.42 | -1.48 | -83 | -59 | 2.2 | 2.5 |
| dot + `tm_tight_down` | train | 2.29 | 0.64 | -0.05 | +0.13 | -1.31 | -1.18 | -154 | -154 | 1.7 | 2.0 |
| dot + `tm_tight_down` | validation | 3.20 | 0.99 | -0.18 | -0.05 | -1.51 | -1.54 | -88 | -41 | 2.2 | 2.7 |
| dot + `tm_loose_down` | train | 1.67 | 0.38 | -0.06 | +0.27 | -1.35 | -1.19 | -184 | -184 | 1.7 | 2.0 |
| dot + `tm_loose_down` | validation | 2.31 | 0.56 | -0.25 | +0.10 | -1.58 | -1.49 | -88 | -42 | 2.3 | 3.0 |
| dot + `ad_down` | train | 1.87 | 0.46 | -0.07 | +0.23 | -1.33 | -1.21 | -154 | -154 | 1.7 | 1.9 |
| dot + `ad_down` | validation | 2.70 | 0.74 | -0.24 | -0.06 | -1.51 | -1.56 | -86 | -41 | 2.2 | 2.8 |

Reading the comparison:

* The deep dot does what it was meant to do to the count: a quarter to a third as many trades, under one a year per name.
* It does nothing for the result. Median excess is the same in A and B to within a few hundredths of a percent pooled, and within about 0.3 either way shape by shape. Means move by a few tenths in both directions with no pattern across train and validation; the short side means that turn slightly positive in train (+0.13 to +0.27) are back at about zero in validation with medians of -1.5.
* Risk is not lower. The share of trades more than 15 percent against the position is about the same, and the worst trade in train is the same trade. The smaller worst trades of B in validation come with a third of the trades.

A deeper stretch before the turn selects fewer trades of the same quality.

## 10. Reference only: the rule of the TSLA example

Selects nothing and belongs to neither grid. Rule: the ATR model's displayed Buy signal (wait of 20 bars) with a neutral buy dot on one of the 20 bars up to and including the signal bar; entry at the next bar's open; exit at the open after the next displayed Sell signal. A uses any neutral dot, B a deep dot.

**The reading reproduces the design chat's figures.** On the vendor's own signals in the two export files, July 2023 to December 2026, closed trades: A 16 trades with a median of +9.0 percent, B 7 trades with a median of +8.6 (a unit test pins both). On our own bars and our own signals over the same window: A 17 closed trades, median +8.5 before costs (median against SPY +5.5); B 7 closed trades, median +8.5 (against SPY +6.5).

On the volatile universe (2,768 names, point in time, entries before 2025-01-01, a trade still open at the end marked at the last close), percent after costs:

| | Trades | Return mean | Return median | Excess mean | Excess median | Winners | Monthly t | Hold in bars | Worst | Against | Random excess mean, median |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A, train | 7,824 | +1.00 | +1.06 | -0.29 | -0.16 | 54 | +0.4 | 56 | -92 | 30 | -0.31, -0.94 |
| A, validation | 4,892 | +1.77 | +1.66 | -0.91 | -0.42 | 55 | -0.9 | 63 | -99 | 32 | -0.71, -1.40 |
| B, train | 2,758 | +0.91 | +0.88 | -0.25 | -0.23 | 53 | +0.8 | 55 | -92 | 31 | -0.43, -0.95 |
| B, validation | 1,462 | +1.58 | +1.54 | -1.25 | -0.70 | 55 | -1.3 | 63 | -82 | 32 | -0.99, -1.86 |

TSLA alone, same rule, bars where TSLA was in the volatile third, entries before 2025-01-01:

| | Trades | Return mean | Return median | Excess mean | Excess median | Winners | Worst |
|---|---|---|---|---|---|---|---|
| A, train (2017-03 to 2022-05) | 22 | +10.59 | +8.69 | +6.94 | +6.26 | 73 | -13 |
| A, validation (2022-05 to 2024) | 13 | +20.34 | +9.68 | +17.09 | +8.26 | 85 | -6 |
| B, train | 6 | +7.03 | +4.36 | +2.90 | +2.93 | 50 | -9 |
| B, validation | 7 | +22.61 | +9.68 | +18.52 | +6.53 | 71 | -6 |

Reading it:

* The TSLA result is real for TSLA and it is long standing: +6 to +8 percent a trade against SPY in both periods. TSLA rose many times over in these years, with deep pullbacks that recovered, which is the one kind of stock this rule is built for.
* On 2,768 names it does not carry over. The typical trade makes about +1 to +1.7 percent in about six weeks and lags SPY by 0.2 to 0.7 percent; the mean lags SPY by 0.3 to 1.3 percent and is no better than random entries held as long (monthly t between -1.3 and +0.8). A third of the trades go more than 15 percent against the position before the exit.
* One thing is better than random: the median. Random entries of the same length have a median excess of -0.9 to -1.9, the rule -0.2 to -0.7. That is the trailing band cutting the left tail, as seen in the ATR review of 2026-12-04. It narrows the loss against SPY; it does not turn it into a gain.
* The deep dot (B) is not better than the standard dot (A) on the wide universe either: a third of the trades, slightly worse excess in validation.
* This table is context. It was not a preregistered test with a pass mark and it selects nothing.
