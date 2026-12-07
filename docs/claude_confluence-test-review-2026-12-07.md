# The Confluence confirmed buy on 4 hour bars: review 2026-12-07

Spec: `docs/design_confluence-test-spec-2026-12-07.md` (merged into `main` from branch `design/confluence-test`, commit c3ac820, with the reference script and nine fixture files). Research only: nothing in `src/`, no lane, no shadow journal, no config change, no migration, no service restart, no orders. No data was fetched. The holdout from 2025-01-01 was not computed.

## Verdict, one line per rule

| Rule | Verdict |
|---|---|
| `C1-20` confirmed buy held 10 sessions | **FAIL** at stage 1. Behind SPY on the average and the typical trade in both periods |
| `C1-40` confirmed buy held 20 sessions, the primary rule | **FAIL** at stage 1. Behind SPY in both periods and no better than random entries in train |
| `C1-80` confirmed buy held 40 sessions | **FAIL** at stage 1. A positive train average that comes only from March 2020 and disappears without the ten busiest weeks |
| `C1-X` confirmed buy held to the next confirmed sell | Reported only. Ahead of SPY in train only because of March 2020; behind in validation |
| `C0-40` unconfirmed buy, the control | Same result as `C1-40`. The confirmation adds nothing |

Rules that passed stage 1: none. Frozen in commit `f87caa240a6400cbf0963a98110f22a01ad1d86a` (`ops/tools/research/confluence_passed.json`, empty list). The holdout stays locked and the Confluence signal joins the tested and failed list. Daily bars were not run (the spec allows them only after a pass at stage 2).

In plain words: the green triangle marks a stock that has fallen hard and started to bounce. On Tesla those bounces were large. Across about a thousand volatile stocks the same signal makes about 2 percent in 20 sessions, which is a little less than SPY made over the same days and the same as buying a random volatile stock on the same bar. A third of all signals arrive in ten weeks of market wide selling, and what looks like an edge at the longer holds is the rebound of March 2020.

## 1. The fixture match (spec section 3)

The port is `confluence()` in `ops/tools/research/confluence.py`. On the nine fixture files, from prices alone, after 300 bars of warm up, as signals, missed, extra:

| Signal | Signals | Missed | Extra | Spec table |
|---|---|---|---|---|
| Unconfirmed buy | 200 | 0 | 0 | same |
| Unconfirmed sell | 484 | 0 | 2 | same |
| Confirmed buy | 93 | 0 | 1 | same |
| Confirmed sell | 202 | 0 | 4 | same |

Bands agree to 13 decimal places of the price. The port gives the same signal on every bar of every file as the design chat's reference code (a unit test), including the bullish and bearish files, though only neutral is used in the test.

## 2. The TSLA cross check (spec section 8)

On our own 4 hour bars (Alpaca 30 minute bars, 09:30 ET anchored), `C1-40` on TSLA alone, entries before 2025-01-01 only, every bar counted:

| Signal bar (New York) | Entry | Exit date | Exit | Return | Spec table |
|---|---|---|---|---|---|
| 2016-09-12 13:30 | 13.1 | 2016-10-11 | 13.5 | +2.4 | before the vendor file starts |
| 2017-11-08 09:30 | 20.3 | 2017-12-08 | 21.0 | +3.5 | before the vendor file starts |
| 2018-04-04 09:30 | 18.5 | 2018-05-02 | 20.0 | +8.0 | before the vendor file starts |
| 2018-09-11 13:30 | 18.8 | 2018-10-10 | 17.6 | -6.0 | before the vendor file starts |
| 2019-05-02 13:30 | 16.3 | 2019-06-03 | 12.4 | -24.0 | same (-23.9) |
| 2020-03-23 09:30 | 28.8 | 2020-04-21 | 47.2 | +63.8 | same (+64.0) |
| 2021-05-20 09:30 | 193.1 | 2021-06-18 | 208.3 | +7.9 | same |
| 2022-10-13 13:30 | 224.0 | 2022-11-11 | 185.9 | -17.0 | same |
| 2022-12-29 13:30 | 120.0 | 2023-01-31 | 164.6 | +37.2 | same |
| 2023-04-28 13:30 | 163.2 | 2023-05-30 | 200.1 | +22.6 | same |
| 2023-08-21 13:30 | 240.2 | 2023-09-20 | 267.1 | +11.2 | same (+11.1) |
| 2023-11-01 09:30 | 201.1 | 2023-12-01 | 233.0 | +15.9 | same |
| 2024-01-30 13:30 | 187.0 | 2024-02-29 | 204.2 | +9.2 | same |
| 2024-04-24 09:30 | 160.8 | 2024-05-22 | 179.7 | +11.7 | same |

All ten trades of the spec's table appear with the same signal bars and exit dates, prices within 0.1 and returns within 0.2. The two confirmed buys the spec says are skipped (2019-05-30 and 2022-10-17) are skipped here too. Our bars start in 2016, so there are four earlier trades the vendor file could not show. TSLA was in the volatile third on every signal bar except the one in 2016 (15 of its 16 confirmed buys before 2025). A unit test also reproduces the spec's table from the vendor's own TSLA file. No TSLA entry from 2025 on was computed.

## 3. The rules on the universe

2,768 names, point in time volatile third. Train entries 2017-03-14 to 2022-05-24, validation 2022-05-25 to 2024-12-31. Percent per trade after the 0.10 percent cost; excess is against SPY from the same entry open to the same exit open. "Against" is the share of trades more than 15 percent against the position at any bar. "Truncated" is the number of trades closed at the last bar of 2024 because their exit came later. The random reference is 10 random eligible names on the same signal bar held the same number of bars.

| Rule, period | Trades | Names | Per name and year | Return mean | Return median | Excess mean | Excess median | Winners | Monthly t | Worst | Against | Truncated | Random excess mean, median |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `C1-20` train | 2,595 | 994 | 0.29 | +0.35 | +0.32 | -0.47 | -0.53 | 52 | +1.1 | -88 | 16 | 0 | -0.75, -0.64 |
| `C1-20` validation | 1,224 | 662 | 0.33 | +0.78 | +0.46 | -0.41 | -0.80 | 52 | -0.6 | -43 | 10 | 30 | -0.37, -0.70 |
| `C1-40` train | 2,501 | 994 | 0.28 | +1.83 | +1.34 | -0.24 | -0.70 | 55 | +0.6 | -79 | 26 | 0 | -0.19, -0.64 |
| `C1-40` validation | 1,203 | 662 | 0.33 | +2.09 | +1.24 | -0.26 | -0.64 | 53 | -0.3 | -54 | 21 | 34 | -0.37, -1.16 |
| `C1-80` train | 2,404 | 994 | 0.27 | +3.43 | +1.15 | +0.74 | -0.45 | 53 | +0.2 | -82 | 39 | 0 | +0.19, -1.40 |
| `C1-80` validation | 1,152 | 659 | 0.31 | +2.89 | +1.58 | -1.15 | -1.85 | 54 | -0.6 | -71 | 37 | 76 | -0.53, -1.63 |
| `C1-X` train | 2,032 | 994 | 0.23 | +8.81 | +5.88 | +2.07 | +0.77 | 58 | -0.4 | -93 | 58 | 0 | +2.35, -1.92 |
| `C1-X` validation | 967 | 648 | 0.26 | +6.18 | +6.20 | -1.96 | -0.57 | 60 | -1.3 | -79 | 50 | 145 | -1.00, -3.19 |
| `C0-40` train | 2,786 | 1037 | 0.32 | +0.15 | +0.47 | -0.49 | -0.64 | 52 | +1.9 | -81 | 31 | 0 | -0.80, -0.83 |
| `C0-40` validation | 1,327 | 699 | 0.36 | +2.50 | +1.45 | -0.26 | -1.25 | 55 | +1.1 | -64 | 19 | 41 | -0.71, -1.56 |

* The signal is rare: about one trade per name every three years, 2,500 train and 1,200 validation trades across about 1,000 and 660 names.
* Plain returns are positive and the typical trade wins a little more often than not (52 to 55 percent). Against SPY over the same window every tested rule is behind on the median in both periods, and behind on the mean everywhere except `C1-80` in train.
* Against random entries the picture is "no different": `C1-40` is slightly worse than random in train (-0.24 against -0.19 mean, -0.70 against -0.64 median) and somewhat better in validation (-0.26 against -0.37, -0.64 against -1.16). `C1-20` and `C1-80` are better than random in train and worse in validation.
* Monthly t is between -0.6 and +1.1 for the tested rules. Nothing is near 2.
* The risk is real: one trade in four or five of `C1-40` is at some point more than 15 percent under water within 20 sessions, and the worst lose more than half.
* `C1-X` holds about 190 bars (95 sessions). Its train figures (+2.07 mean, +0.77 median) look good until the next section.

## 4. Clustering: the ten busiest entry weeks

| Rule, period | Share of trades in the ten busiest weeks | The five busiest (week starting, entries) | Trades left | Return mean | Return median | Excess mean | Excess median | Winners | Monthly t | Worst | Against |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `C1-20` train | 31 percent | 2020-03-23 150, 2020-03-16 145, 2020-03-02 85, 2018-10-29 76, 2022-05-16 76 | 1,793 | +0.49 | +0.10 | -0.09 | -0.40 | 51 | +1.0 | -51 | 10 |
| `C1-20` validation | 33 percent | 2023-03-20 61, 2022-09-26 60, 2023-10-30 46, 2022-06-20 41, 2024-08-12 41 | 819 | -0.06 | -0.69 | -0.86 | -1.20 | 47 | -1.5 | -43 | 12 |
| `C1-40` train | 31 percent | 2020-03-23 139, 2020-03-16 136, 2020-03-02 77, 2022-05-16 74, 2018-10-29 70 | 1,737 | +0.57 | +0.59 | -0.16 | -0.72 | 53 | +0.3 | -72 | 21 |
| `C1-40` validation | 33 percent | 2023-03-20 61, 2022-09-26 59, 2023-10-30 44, 2022-06-20 41, 2024-08-12 41 | 804 | +1.17 | +0.10 | -0.57 | -1.19 | 50 | -0.8 | -54 | 24 |
| `C1-80` train | 30 percent | 2020-03-23 135, 2020-03-16 122, 2020-03-02 77, 2022-05-16 74, 2018-10-29 68 | 1,671 | +0.56 | +0.23 | -0.61 | -0.78 | 51 | +0.0 | -82 | 34 |
| `C1-80` validation | 33 percent | 2023-03-20 61, 2022-09-26 59, 2023-10-30 42, 2024-08-12 40, 2022-06-20 36 | 771 | +1.04 | -0.06 | -1.80 | -2.37 | 50 | -1.0 | -71 | 39 |
| `C1-X` train | 32 percent | 2020-03-23 129, 2020-03-16 118, 2020-03-02 75, 2018-10-29 55, 2022-05-16 53 | 1,385 | -0.05 | +1.33 | -2.88 | -2.80 | 52 | -0.8 | -93 | 59 |
| `C1-X` validation | 32 percent | 2023-03-20 49, 2022-09-26 45, 2023-10-30 36, 2022-11-07 31, 2024-08-12 29 | 656 | +3.75 | +2.89 | -3.37 | -1.45 | 55 | -1.7 | -79 | 51 |
| `C0-40` train | 29 percent | 2020-03-09 182, 2022-05-09 98, 2020-03-16 86, 2020-02-24 84, 2020-03-02 74 | 1,988 | +1.18 | +0.86 | +0.26 | -0.40 | 54 | +1.8 | -72 | 21 |
| `C0-40` validation | 33 percent | 2023-03-13 82, 2024-08-05 62, 2022-09-26 61, 2022-06-13 46, 2023-10-23 38 | 888 | +1.58 | +0.40 | -0.50 | -1.55 | 52 | +0.7 | -64 | 22 |

* Three in ten trades of every rule fall in ten weeks, and in train those weeks are March 2020, late October 2018 and May 2022.
* With those weeks removed no tested rule has a positive median excess in either period, so every rule fails the clustering condition as well.
* `C1-80` in train: +0.74 mean excess with all trades, -0.61 without the ten weeks. `C1-X` in train: +2.07 becomes -2.88. The apparent edge at long holds is one event, buying the whole market within days of the 2020 low.

## 5. What the confirmation adds: `C1-40` beside `C0-40`

| | `C1-40` confirmed | `C0-40` unconfirmed |
|---|---|---|
| Train: trades | 2,501 | 2,786 |
| Train: excess mean, median | -0.24, -0.70 | -0.49, -0.64 |
| Train: random excess mean, median | -0.19, -0.64 | -0.80, -0.83 |
| Train: winners, monthly t | 55, +0.6 | 52, +1.9 |
| Train: more than 15 percent against | 26 | 31 |
| Validation: trades | 1,203 | 1,327 |
| Validation: excess mean, median | -0.26, -0.64 | -0.26, -1.25 |
| Validation: random excess mean, median | -0.37, -1.16 | -0.71, -1.56 |
| Validation: winners, monthly t | 53, -0.3 | 55, +1.1 |
| Validation: more than 15 percent against | 21 | 19 |

The unconfirmed buy gives slightly more trades and the same result: behind SPY, about level with random. If anything the control has the higher monthly t (+1.9 and +1.1 against +0.6 and -0.3). Waiting for the MACD cross lowers the share of trades that go deep under water in train (26 against 31 percent) and changes nothing else.

## 6. Liquidity tiers and TSLA removed

Excess over SPY: trades, mean, median.

| Rule, period | TSLA removed | ADV 25 to 100 million | ADV 100 million to 1 billion | ADV above 1 billion |
|---|---|---|---|---|
| `C1-20` train | 2,588, -0.48, -0.54 | 1,548, -0.51, -0.50 | 966, -0.43, -0.57 | 81, -0.18, +0.69 |
| `C1-20` validation | 1,217, -0.43, -0.83 | 718, -0.69, -1.08 | 466, -0.15, -0.56 | 40, +1.46, +0.18 |
| `C1-40` train | 2,495, -0.25, -0.70 | 1,503, -0.17, -0.57 | 921, -0.11, -0.68 | 77, -2.94, -2.91 |
| `C1-40` validation | 1,196, -0.31, -0.79 | 703, -0.60, -1.35 | 460, -0.01, +0.02 | 40, +2.71, +1.23 |
| `C1-80` train | 2,398, +0.70, -0.47 | 1,446, +1.35, +0.11 | 886, +0.07, -1.16 | 72, -3.32, -5.15 |
| `C1-80` validation | 1,145, -1.24, -1.90 | 671, -1.99, -3.05 | 441, -0.54, -1.07 | 40, +6.17, +5.10 |
| `C1-X` train | 2,027, +1.93, +0.76 | 1,218, +2.45, +0.86 | 755, +1.75, +0.82 | 59, -1.52, -7.95 |
| `C1-X` validation | 963, -2.00, -0.57 | 556, -3.31, -2.32 | 376, -0.54, +1.60 | 35, +4.10, -0.41 |
| `C0-40` train | 2,779, -0.52, -0.65 | 1,745, -0.88, -0.92 | 968, +0.23, -0.33 | 73, -0.67, -0.36 |
| `C0-40` validation | 1,320, -0.30, -1.26 | 820, -0.28, -1.75 | 469, -0.22, -0.69 | 38, -0.34, -0.85 |

* Removing TSLA changes nothing (its 13 or 14 trades per rule are a few thousandths of the sample).
* No tier is positive on mean and median in both periods for any tested rule.

## 7. Stage 1

| Rule | Stage 1 | Conditions not met |
|---|---|---|
| `C1-20` | **FAIL** | 9 of 13: train mean above zero, train median above zero, train t of 2, valid mean above zero, valid median above zero, valid beats random mean, valid beats random median, train median above zero without the ten busiest weeks, valid median above zero without the ten busiest weeks |
| `C1-40` | **FAIL** | 9 of 13: train mean above zero, train median above zero, train t of 2, train beats random mean, train beats random median, valid mean above zero, valid median above zero, train median above zero without the ten busiest weeks, valid median above zero without the ten busiest weeks |
| `C1-80` | **FAIL** | 8 of 13: train median above zero, train t of 2, valid mean above zero, valid median above zero, valid beats random mean, valid beats random median, train median above zero without the ten busiest weeks, valid median above zero without the ten busiest weeks |

The 13 conditions are the eleven of the ATR setup test without the shuffle (counts, train mean, median and t, train and validation better than random on both, validation mean and median) and the two clustering conditions. Frozen as an empty list in commit `f87caa240a6400cbf0963a98110f22a01ad1d86a`.

## 8. The short side mirror, for information only

Confirmed sell, 40 bars, no pass mark.

| Period, names | Trades | Return mean | Return median | Excess mean | Excess median | Winners | Monthly t | Worst | Against | Random excess mean, median |
|---|---|---|---|---|---|---|---|---|---|---|
| Train, easy to borrow | 3,120 | -0.60 | +0.06 | +0.28 | +1.06 | 50 | -0.4 | -387 | 25 | -0.26, +0.78 |
| Train, not easy to borrow | 275 | +3.81 | +9.86 | +5.38 | +11.07 | 67 | +3.1 | -228 | 45 |  |
| Validation, easy to borrow | 1,925 | -0.95 | +0.28 | -0.04 | +1.38 | 51 | -0.5 | -301 | 27 | +0.58, +1.54 |
| Validation, not easy to borrow | 117 | +6.86 | +11.78 | +6.86 | +10.76 | 68 | +3.1 | -189 | 48 |  |

The usual picture. On easy to borrow names the plain return is negative on average, the positive median excess is SPY's own rise and matches the random reference, and t is about -0.5. Names that are not easy to borrow show +5 to +7 percent mean excess on a few hundred trades with half of them more than 15 percent against the position at some point; not tradable under the ETB only rule, and the flag is today's.

## 9. Holdout

Not computed for any rule, with or without TSLA.

## 10. How the spec was read, and known limits

* A signal on a name's first 300 bars does not count. A signal while a trade of the same rule is open is ignored; a signal on the exit bar or later can start the next trade.
* `C1-X` exits after the first confirmed sell on any later bar, eligible or not, or after 240 bars.
* The ten busiest weeks are calendar weeks counted for each rule and each period separately.
* Names listed today only, no dividends, no borrow fees, today's borrow flag. The last 4 hour bar of a day closes on the last print before 16:00 ET.
* Trades entered before 2025 that would exit later are closed at the last bar of 2024: 34 of 1,203 for `C1-40`, 76 of 1,152 for `C1-80`, 145 of 967 for `C1-X`.
* This is the seventh test of the vendor's indicators on overlapping years. All seven agree. The holdout from 2025-01-01 has still never been touched.

## 11. How it was run

* 2026-12-07 CT, about 16:00 to 16:30, offline, detached at lowest priority, a few minutes.
* Commits on `main`: c3ac820 (spec, reference, fixtures), 84cf70e (port, rules, tests, fixture match and cross check), f87caa2 (list frozen: none).
* Tests: `tests/unit/test_confluence.py` (port equals the reference on every bar of nine files, the match table, no later close is used, six rules equal a slow bar by bar simulation before and after 2025, no entry from 2025 before the freeze, the spec's TSLA table from the vendor file). Whole unit suite: 1,150 pass.
* Results outside the repo: `/home/trader/research/confluence/` (`stage1.txt`, `stage1.json`, `holdout.json`, `nohup.log`).
* To reproduce: `confluence.py fixtures tests/fixtures/confluence`, `confluence.py tsla STORE`, `confluence.py run STORE DAILY OUT_DIR PASSED.json`, with `STORE` = `/home/trader/research/combo4h/store.pkl` and `DAILY` = `/home/trader/research/combo/daily.pkl`.
