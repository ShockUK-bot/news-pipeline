# ATR signal setup on 4 hour bars, four fixed rules: review 2026-12-07

Requested by the design chat spec `docs/design_atr-signal-setup-spec-2026-12-07.md`. Research only: nothing in `src/`, no lane, no shadow journal, no config change, no migration, no service restart, no orders. No bars were fetched; the 4 hour store of the combination search was reused.

## Verdict, one line per rule

| Rule | Long side | Short side, easy to borrow |
|---|---|---|
| `S0` the displayed ATR signal alone | **FAIL** at stage 1 | **FAIL** at stage 1 |
| `S1` with a dot in the prior 20 bars (Ian's setup) | **FAIL** at stage 1 | **FAIL** at stage 1 |
| `S2` with a deep dot | **FAIL** at stage 1 | **FAIL** at stage 1 |
| `S3` `S1` with the adaptive trend agreeing | **FAIL** at stage 1 | **FAIL** at stage 1 |

No rule passed stage 1 on either side. The holdout from 2025-01-01 stays locked: nothing was computed, with or without TSLA. The setup joins the tested and failed list.

In plain words: on TSLA the setup is as good as it looks on the chart. On 2,768 volatile liquid stocks the same setup makes about 1 to 1.5 percent a trade over about 30 sessions, which is less than SPY made over the same windows, and the mean reversion dot adds nothing to the ATR signal alone.

## 1. What was built

* `ops/tools/research/atr_setup.py`: the four rules, the random reference, the dot shuffle, stage 1, and a holdout mode that refuses to run unless the list of passed rules is committed.
* `tests/unit/test_atr_setup.py`: the fast rules equal a slow bar by bar simulation written from the words of spec sections 2 and 3 (four rules, both sides, with and without a dot offset, before and after 2025); no entry on or after 2025-01-01 is formed before the freeze; the spec's TSLA table is reproduced from the vendor's exported signals. Whole unit suite: 1,101 pass.
* Readings fixed before any result: every ATR flip before bar 600 is removed and the wait chain starts after it; a trade occupies its name from the signal bar to the bar of the signal that closes it, across the train and validation boundary; a trade that would exit after 2024 is closed at the close of the name's last bar of 2024, SPY the same; the random reference is truncated the same way; the shuffle moves the dot series of each name (and with it the deep dots) 120 to 500 bars later and leaves the ATR signals, the adaptive trend and eligibility alone.

One thing the spec could not know: section 10 of `claude_combo-search-4h-review-2026-12-07.md`, written after the spec was cut, had already reported a nearly identical rule on the universe (without the one open trade rule and the truncation). Its figures agree with `S1` and `S2` below.

## 2. Cross check on TSLA (spec section 7)

Run before the universe, entries before 2025-01-01 only. On our own 4 hour bars and our own signals, `S1` on TSLA from August 2023:

| Buy signal | Entry | Sell signal | Exit | Return | Spec table |
|---|---|---|---|---|---|
| 2023-08-21 | 228.1 | 2023-09-08 | 247.4 | +8.4 | same |
| 2023-11-01 | 212.9 | 2023-11-16 | 233.8 | +9.8 | same |
| 2024-01-29 | 195.3 | 2024-02-13 | 184.3 | -5.6 | same |
| 2024-04-24 | 160.8 | 2024-07-11 | 248.1 | +54.3 | same |
| 2024-07-29 | 231.2 | 2024-10-01 | 253.1 | +9.5 | same |
| 2024-10-24 | 256.9 | 2024-11-12 | 325.1 | +26.5 | +26.6 in the spec |

Six trades, the same signal dates, prices within 0.1. `S2` gives the first four. The wait chain phase is not an issue. Over the whole period before 2025 TSLA has 26 `S1` trades and 13 `S2` trades; the eligibility filter removes none of them. No TSLA entry from 2025 on was computed or printed.

## 3. Long side

2,768 names, point in time universe. Train entries 2017-03-14 to 2022-05-24, validation 2022-05-25 to 2024-12-31. Percent per trade after the 0.10 percent cost; excess is against SPY over the identical window. "Against" is the share of trades more than 15 percent against the position before the exit. "Truncated" is the number of trades closed at the end of 2024 because their sell signal came later.

### 3.1 The four rules side by side

| Rule | Period | Trades | Per name and year | Return mean | Return median | Excess mean | Excess median | Winners | Monthly t | Hold, bars | Worst | Against | Truncated | Random excess mean, median |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `S0` | train | 8,793 | 1.00 | +1.38 | +1.19 | -0.10 | -0.06 | 54 | -0.0 | 57 | -94 | 29 | 0 | +0.09, -0.76 |
| `S0` | validation | 5,006 | 1.36 | +1.13 | +0.95 | -1.04 | -0.61 | 53 | -1.4 | 59 | -100 | 31 | 274 | -0.93, -1.59 |
| `S1` | train | 5,993 | 0.68 | +1.00 | +1.05 | -0.34 | -0.13 | 54 | +0.4 | 56 | -92 | 29 | 0 | -0.12, -0.82 |
| `S1` | validation | 3,512 | 0.95 | +1.52 | +1.39 | -0.92 | -0.47 | 54 | -1.0 | 60 | -99 | 31 | 163 | -0.80, -1.38 |
| `S2` | train | 2,631 | 0.30 | +0.95 | +0.93 | -0.17 | -0.15 | 53 | +0.9 | 55 | -92 | 30 | 0 | -0.30, -0.83 |
| `S2` | validation | 1,389 | 0.38 | +1.38 | +1.23 | -1.33 | -0.97 | 54 | -1.5 | 61 | -82 | 31 | 61 | -0.87, -1.39 |
| `S3` | train | 1,719 | 0.19 | +0.39 | +0.95 | -0.70 | -0.49 | 53 | +0.4 | 56 | -78 | 29 | 0 | -0.28, -0.71 |
| `S3` | validation | 1,192 | 0.32 | +1.35 | +1.51 | -0.95 | -0.49 | 55 | -1.1 | 62 | -99 | 34 | 46 | -0.50, -1.27 |

* Every rule lags SPY on the mean and on the median in both periods.
* Plain returns are positive (the market rose). A typical trade lasts 55 to 62 bars, about 30 sessions.
* Against random entries held as long, the rules are better on the median by 0.2 to 1.0 percent in every row (the trailing exit cuts the left tail), and no better on the mean except `S2` in train.
* `S1` is not better than `S0`. Requiring the dot removes a third of the trades and leaves the excess where it was.
* About 30 percent of trades move more than 15 percent against the position before the sell signal, and the worst trades lose 78 to 100 percent. Spec section 10 asked for these two figures to size a stop: without one, the setup regularly sits through drawdowns of that size.

### 3.2 What the dot adds: 200 shuffled runs

The dot series of every name moved 60 to 250 sessions later, ATR signals unchanged.

| Rule | Period | Real median excess | Shuffled: 5th, middle, 95th | Runs at or above the real figure (of 200) | Real mean excess | Shuffled mean: 5th, middle, 95th | Runs at or above |
|---|---|---|---|---|---|---|---|
| `S1` | train | -0.13 | -0.31, -0.10, +0.16 | 130 | -0.34 | -0.47, -0.15, +0.15 | 163 |
| `S1` | validation | -0.47 | -0.97, -0.67, -0.38 | 24 | -0.92 | -1.38, -1.07, -0.73 | 46 |
| `S2` | train | -0.15 | -0.44, +0.09, +0.53 | 155 | -0.17 | -0.76, -0.01, +0.77 | 125 |
| `S2` | validation | -0.97 | -1.33, -0.67, -0.18 | 145 | -1.33 | -2.05, -1.13, -0.23 | 130 |
| `S3` | train | -0.49 | -0.47, -0.11, +0.31 | 190 | -0.70 | -0.75, -0.22, +0.34 | 185 |
| `S3` | validation | -0.49 | -1.01, -0.62, -0.27 | 69 | -0.95 | -1.72, -1.18, -0.59 | 50 |

The real dot is not distinguishable from a dot placed months later. `S1` in validation is the best case (24 of 200 shuffled runs do as well or better, about the 88th percentile, below the 95th the pass mark requires) and its figure is still negative. `S2` is in the lower third in both periods; `S3` is near the bottom in train and at about the 65th percentile in validation.

### 3.3 Liquidity tiers and TSLA removed

Excess over SPY: trades, mean, median.

| Rule | Period | TSLA removed: trades, mean, median | ADV 25 to 100 million: trades, mean, median | ADV 100 million to 1 billion: trades, mean, median | ADV above 1 billion: trades, mean, median |
|---|---|---|---|---|---|
| `S0` | train | 8,774, -0.12, -0.07 | 5,601, -0.11, -0.17 | 2,949, -0.01, +0.34 | 243, -1.05, -1.26 |
| `S0` | validation | 4,992, -1.08, -0.63 | 3,075, -1.49, -0.94 | 1,759, -0.56, -0.40 | 172, +2.15, +1.00 |
| `S1` | train | 5,978, -0.36, -0.14 | 3,788, -0.45, -0.24 | 2,046, -0.05, +0.13 | 159, -1.51, -1.66 |
| `S1` | validation | 3,501, -0.97, -0.49 | 2,140, -1.24, -0.74 | 1,254, -0.66, -0.29 | 118, +2.03, +1.48 |
| `S2` | train | 2,625, -0.18, -0.16 | 1,644, -0.21, -0.19 | 920, +0.20, +0.34 | 67, -4.35, -1.89 |
| `S2` | validation | 1,382, -1.43, -0.98 | 846, -2.62, -1.96 | 501, +0.43, -0.08 | 42, +3.74, +1.42 |
| `S3` | train | 1,715, -0.71, -0.50 | 1,097, -0.48, -0.49 | 587, -1.21, -0.13 | 35, +1.11, -1.72 |
| `S3` | validation | 1,190, -0.99, -0.52 | 767, -0.77, -0.47 | 399, -1.43, -0.54 | 26, +1.25, +0.64 |

* Removing TSLA changes nothing (15 train and 11 validation trades of `S1`).
* The only positive cells of any size are the names above 1 billion dollars a day in validation (`S1`: 118 trades, +2.03 mean, +1.48 median). The same tier is negative in train (159 trades, -1.51 and -1.66), so it is the large stocks of 2023 and 2024 rising, not the setup.

### 3.4 Stage 1

| Rule | Stage 1 | Conditions not met |
|---|---|---|
| `S0` | **FAIL** | train mean above zero, train median above zero, train t of 2, train beats random mean, valid mean above zero, valid median above zero, valid beats random mean (7 of 11) |
| `S1` | **FAIL** | train mean above zero, train median above zero, train t of 2, train beats random mean, valid mean above zero, valid median above zero, valid beats random mean, valid median above shuffle p95 (8 of 12) |
| `S2` | **FAIL** | train mean above zero, train median above zero, train t of 2, valid mean above zero, valid median above zero, valid beats random mean, valid median above shuffle p95 (7 of 12) |
| `S3` | **FAIL** | train mean above zero, train median above zero, train t of 2, train beats random mean, valid mean above zero, valid median above zero, valid beats random mean, valid median above shuffle p95 (8 of 12) |

Rules that passed stage 1: none. Frozen in commit `a2b89ce16448492e096ae3918ddad2be9c5d7f81` (`ops/tools/research/atr_setup_passed_long.json`, empty list). The holdout stays locked.

## 4. Short side (spec section 8)

Mirror image: displayed Sell signal to the next displayed Buy signal, sell dots, deep sell dot at or above +1.5, adaptive trend down. Selection on easy to borrow names (today's flag), 2,341 of the 2,768.

### 4.1 The four rules side by side, easy to borrow

| Rule | Period | Trades | Per name and year | Return mean | Return median | Excess mean | Excess median | Winners | Monthly t | Hold, bars | Worst | Against | Truncated | Random excess mean, median |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `S0` | train | 8,447 | 1.09 | -1.20 | +0.47 | -0.04 | +1.53 | 52 | +0.1 | 62 | -358 | 32 | 1 | -0.29, +0.72 |
| `S0` | validation | 4,949 | 1.47 | -1.75 | +0.54 | -0.08 | +1.33 | 52 | -0.1 | 55 | -236 | 34 | 254 | +0.06, +1.06 |
| `S1` | train | 6,148 | 0.79 | -1.10 | +0.62 | -0.13 | +1.56 | 52 | +0.1 | 62 | -333 | 31 | 1 | -0.25, +0.77 |
| `S1` | validation | 3,679 | 1.10 | -1.73 | +0.48 | -0.18 | +1.30 | 52 | +0.2 | 55 | -236 | 34 | 176 | +0.05, +1.06 |
| `S2` | train | 2,794 | 0.36 | -0.72 | +1.25 | +0.30 | +1.76 | 54 | +1.3 | 62 | -197 | 29 | 0 | -0.42, +0.79 |
| `S2` | validation | 1,800 | 0.54 | -1.72 | +0.59 | -0.36 | +1.51 | 52 | -0.2 | 53 | -236 | 32 | 87 | +0.15, +1.15 |
| `S3` | train | 1,281 | 0.16 | -0.39 | +0.59 | +0.52 | +1.64 | 52 | -0.3 | 63 | -154 | 31 | 0 | +0.42, +1.09 |
| `S3` | validation | 788 | 0.23 | -2.19 | +0.04 | -0.27 | +1.00 | 50 | +0.5 | 55 | -103 | 36 | 42 | -0.40, +0.75 |

* Read the plain return first: the mean is negative in every row (-0.4 to -2.2 percent a trade) and the median is between 0 and +1.3. The positive median excess (+1.0 to +1.8) is SPY's own rise added back, and random shorts held as long have a positive median excess too (+0.7 to +1.2).
* The mean excess is about zero or negative in validation for every rule, and no rule reaches a monthly t of 2 in train.
* A third of the trades move more than 15 percent against the position; the worst lose 100 to 360 percent.

### 4.2 What the dot adds: 200 shuffled runs

| Rule | Period | Real median excess | Shuffled: 5th, middle, 95th | Runs at or above the real figure (of 200) | Real mean excess | Shuffled mean: 5th, middle, 95th | Runs at or above |
|---|---|---|---|---|---|---|---|
| `S1` | train | +1.56 | +1.32, +1.53, +1.67 | 77 | -0.13 | -0.41, -0.14, +0.10 | 94 |
| `S1` | validation | +1.30 | +1.06, +1.38, +1.79 | 127 | -0.18 | -0.42, -0.11, +0.26 | 126 |
| `S2` | train | +1.76 | +1.14, +1.59, +1.95 | 47 | +0.30 | -0.90, -0.21, +0.36 | 15 |
| `S2` | validation | +1.51 | +1.01, +1.55, +2.23 | 110 | -0.36 | -0.82, -0.16, +0.69 | 135 |
| `S3` | train | +1.64 | +1.35, +1.69, +2.03 | 123 | +0.52 | -0.04, +0.47, +0.85 | 89 |
| `S3` | validation | +1.00 | +0.74, +1.31, +1.98 | 155 | -0.27 | -0.86, -0.15, +0.50 | 124 |

The real sell dot sits in the lower half of the shuffled distribution in validation for all three rules.

### 4.3 Tiers, TSLA removed, and names that are not easy to borrow

| Rule | Period | TSLA removed: trades, mean, median | ADV 25 to 100 million: trades, mean, median | ADV 100 million to 1 billion: trades, mean, median | ADV above 1 billion: trades, mean, median | Not easy to borrow: trades, mean, median |
|---|---|---|---|---|---|---|
| `S0` | train | 8,428, -0.02, +1.53 | 5,403, -0.16, +1.39 | 2,803, +0.15, +1.77 | 241, +0.26, +1.19 | 394, +7.93, +9.85 |
| `S0` | validation | 4,934, -0.10, +1.33 | 2,991, +0.32, +1.59 | 1,786, -0.62, +0.95 | 172, -1.42, +1.45 | 180, +6.89, +5.86 |
| `S1` | train | 6,131, -0.10, +1.56 | 3,954, -0.29, +1.39 | 2,027, +0.15, +1.75 | 167, +0.11, +1.85 | 271, +9.15, +9.97 |
| `S1` | validation | 3,667, -0.20, +1.29 | 2,215, +0.41, +1.67 | 1,340, -1.03, +0.72 | 124, -1.36, +2.00 | 127, +7.27, +7.74 |
| `S2` | train | 2,784, +0.34, +1.76 | 1,727, +0.28, +1.65 | 985, +0.39, +1.83 | 82, -0.26, +2.64 | 135, +7.56, +10.48 |
| `S2` | validation | 1,796, -0.36, +1.52 | 1,071, +0.06, +2.17 | 665, -0.80, +0.84 | 64, -2.82, +0.65 | 62, +6.45, +8.24 |
| `S3` | train | 1,277, +0.54, +1.65 | 862, +0.11, +1.40 | 390, +1.41, +1.94 | 29, +0.86, +0.69 | 51, +13.88, +12.56 |
| `S3` | validation | 786, -0.31, +0.98 | 471, +0.63, +1.45 | 299, -1.85, +0.28 | 18, +2.76, +4.61 | 33, +13.50, +9.12 |

Names that are not easy to borrow show the usual picture: +6 to +14 percent mean excess on 33 to 394 trades. Not tradable under the ETB only rule, and the flag is today's.

### 4.4 Stage 1

| Rule | Stage 1 | Conditions not met |
|---|---|---|
| `S0` | **FAIL** | train mean above zero, train t of 2, valid mean above zero, valid beats random mean (4 of 11) |
| `S1` | **FAIL** | train mean above zero, train t of 2, valid mean above zero, valid beats random mean, valid median above shuffle p95 (5 of 12) |
| `S2` | **FAIL** | train t of 2, valid mean above zero, valid beats random mean, valid median above shuffle p95 (4 of 12) |
| `S3` | **FAIL** | train t of 2, valid mean above zero, valid median above shuffle p95 (3 of 12) |

Rules that passed stage 1: none. Frozen in commit `3524ea1d21a6dfd579c68b667ea20c0354e94bbc` (`ops/tools/research/atr_setup_passed_short.json`, empty list). The holdout stays locked.

## 5. Holdout

Not computed for any rule on either side, with or without TSLA. It remains available for a different idea.

## 6. Known limits

* Names listed today only: no delisted names. No dividends, no borrow fees. The borrow flag is today's.
* 4 hour bars from Alpaca 30 minute bars; the last bar of a day closes on the last print before 16:00 ET.
* The adaptive trend block is approximate (combination search spec 2.6).
* Trades entered before 2025 and still open at the end of 2024 are closed there: 274 of 5,006 validation trades for `S0`, 163 of 3,512 for `S1`.
* This is the fourth look at the same indicators on overlapping years (daily grid, 4 hour grid A and B, and now the displayed signals). All four agree.

## 7. How it was run

* 2026-12-07 CT, after the 4 hour search: long side run and short side run detached at lowest priority, a few minutes each including the 200 shuffled runs.
* Commits on `main`: 671bdd3 (the spec, from branch `design/atr-signal-setup`), ab8db32 (script and tests, TSLA cross check), a2b89ce (long list frozen: none), 3524ea1 (short list frozen: none).
* Results outside the repo: `/home/trader/research/atrsetup/long/` and `/short/` (`stage1.txt`, `stage1.json`, `shuffle.json`, `holdout.json`).
* To reproduce: `atr_setup.py tsla STORE`, `atr_setup.py run STORE DAILY OUT_DIR long|short PASSED.json`, `atr_setup.py holdout ...` (usage in the file header), with `STORE` = `/home/trader/research/combo4h/store.pkl` and `DAILY` = `/home/trader/research/combo/daily.pkl`.
