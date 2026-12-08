# Filings index study H1: review, 2026-12-07

Spec: `design_filings-index-spec-2026-12-07.md` (branch `design/filings-index`, merged). Script `ops/tools/research/h1.py`, tests `tests/unit/test_h1.py` (11 tests). Results in `/home/trader/research/sec/h1/`. Research only: nothing in `src/` or `config/` changed, no migration, no service touched, no order, no model call. Nothing from 2025-01-01 on was computed; the script drops those price rows and those filings before any return is formed, and a test with poisoned 2025 prices confirms it.

## Result in one paragraph

No cell passes. All 48 cells of part A and all 8 cells of part B fail the pass mark. The list of passed cells is frozen as empty in `ops/tools/research/h1_passed.json`. Not one of the 56 cells reaches the required t of 3.0 in the train period; the highest is 2.67 (short after an ended material agreement, 5 sessions), and that cell then loses money in validation. Old filings are complete: 2016 and 2017 hold 11.3 filings per name a year against 11.0 in 2022 and 2023 (103 percent), so the flag for thin old data does not apply.

## What the numbers say in plain words

* Buying after any of the twelve filing types lost against SPY after cost in the train period, with small exceptions that fail on count (restructuring costs at both holds and auditor change at 5 sessions, means between 0.02 and 0.18 percent). Buying random liquid names on the same days also lost a little, so most of this is the 0.10 percent cost plus smaller names lagging SPY, not the filing.
* The short side looks better in validation for most types, but shorting random easy to borrow names on the same days was also positive in validation (about 0.4 percent over 20 sessions). Seven short cells fail on line 3 alone (train t under 3.0): A01 20 sessions, A02 20 sessions, A03 5 sessions, A04 20 sessions, A10 5 and 20 sessions, A12 20 sessions. Their train t values lie between 0.01 and 2.10. This is a weak general drift, not an effect of an item code.
* The rare types (2.05, 2.06, 4.01, 4.02) do not have enough trades for the count line. 4.02 has 32 train trades.
* Part B: following a large move that has a filing loses on the long side (train mean minus 1.02 percent at 5 sessions, t minus 2.74). Fading a large move that has no filing is positive on the short leg in both periods (0.46 and 0.40 percent at 5 sessions) but the train t is 1.51, and it is no better than fading a move that has a filing (line 9, t of monthly differences minus 0.06). In no cell of part B does the presence or absence of an 8-K separate the outcome.
* For information only: following a large move with no filing loses clearly on the long side in both periods (train t minus 2.95, validation t minus 4.01 at 5 sessions). This is the same fact as the positive short fade, seen from the other side, and it is not a cell of the study.

## How the run went

* Ian allowed the download to start before 21:00 Central on 2026-12-07 only. The script took this as a dated permission (`H1_EARLY_DATE=2026-12-07`); on any other date the 21:00 rule holds.
* Download from 18:27 to 19:46 CT, 4,503 requests, one connection, at most one request per second. No 403, no 429, no name skipped.
* Checks and analysis ran straight after, at 19:46 CT.
* Unit tests after the run: 1,176 passed, 1 skipped.

## Verdict per cell

Pass mark lines: 1 enough trades and months, 2 train mean and median above zero, 3 train t of 3.0 or more, 4 train beats random names, 5 train median above zero without the ten busiest weeks, 6 validation mean and median above zero, 7 validation beats random names, 8 validation median above zero without the ten busiest weeks, 9 (part B only) train mean beats the other group with t of 2.0 or more. Means are after 0.10 percent cost and against SPY. Train is entries 2016-03-01 to 2021-12-31, validation 2022-01-01 to 2024-12-31.

* A01 new material agreement (item 1.01), 5 sessions, long: fails (lines 2, 3, 4, 5, 6, 7, 8). Train 8,404 trades, mean minus 0.23 percent, t minus 2.06; validation mean minus 0.57 percent.
* A01 new material agreement (item 1.01), 5 sessions, short: fails (lines 2, 3). Train 8,027 trades, mean minus 0.05 percent, t minus 0.59; validation mean 0.22 percent.
* A01 new material agreement (item 1.01), 20 sessions, long: fails (lines 2, 3, 4, 5, 6, 7, 8). Train 7,182 trades, mean minus 0.46 percent, t minus 1.28; validation mean minus 1.46 percent.
* A01 new material agreement (item 1.01), 20 sessions, short: fails (line 3). Train 6,865 trades, mean 0.07 percent, t 0.20; validation mean 0.85 percent.
* A02 material agreement ended (item 1.02), 5 sessions, long: fails (lines 2, 3, 4, 5, 6, 7, 8). Train 892 trades, mean minus 0.97 percent, t minus 3.59; validation mean minus 0.02 percent.
* A02 material agreement ended (item 1.02), 5 sessions, short: fails (lines 3, 6, 7). Train 866 trades, mean 0.70 percent, t 2.67; validation mean minus 0.21 percent.
* A02 material agreement ended (item 1.02), 20 sessions, long: fails (lines 2, 3, 4, 5, 6, 7, 8). Train 863 trades, mean minus 1.42 percent, t minus 2.49; validation mean minus 0.72 percent.
* A02 material agreement ended (item 1.02), 20 sessions, short: fails (line 3). Train 838 trades, mean 1.15 percent, t 2.10; validation mean 0.57 percent.
* A03 acquisition or disposal completed (item 2.01), 5 sessions, long: fails (lines 2, 3, 4, 5, 6, 7, 8). Train 923 trades, mean minus 0.58 percent, t minus 1.83; validation mean minus 0.91 percent.
* A03 acquisition or disposal completed (item 2.01), 5 sessions, short: fails (line 3). Train 880 trades, mean 0.30 percent, t 0.90; validation mean 0.48 percent.
* A03 acquisition or disposal completed (item 2.01), 20 sessions, long: fails (lines 2, 3, 4, 5, 6, 7, 8). Train 907 trades, mean minus 1.02 percent, t minus 0.96; validation mean minus 0.93 percent.
* A03 acquisition or disposal completed (item 2.01), 20 sessions, short: fails (lines 3, 7). Train 866 trades, mean 0.65 percent, t 0.63; validation mean 0.30 percent.
* A04 new debt obligation (item 2.03), 5 sessions, long: fails (lines 2, 3, 4, 5, 6, 7, 8). Train 4,887 trades, mean minus 0.14 percent, t minus 1.39; validation mean minus 0.42 percent.
* A04 new debt obligation (item 2.03), 5 sessions, short: fails (lines 2, 3). Train 4,768 trades, mean minus 0.07 percent, t minus 0.54; validation mean 0.11 percent.
* A04 new debt obligation (item 2.03), 20 sessions, long: fails (lines 2, 3, 4, 5, 6, 7, 8). Train 4,386 trades, mean minus 0.28 percent, t minus 0.94; validation mean minus 1.14 percent.
* A04 new debt obligation (item 2.03), 20 sessions, short: fails (line 3). Train 4,287 trades, mean 0.06 percent, t 0.01; validation mean 0.75 percent.
* A05 exit or restructuring costs (item 2.05), 5 sessions, long: fails (lines 1, 3, 5, 6, 7, 8). Train 211 trades, mean 0.02 percent, t minus 0.26; validation mean minus 1.19 percent.
* A05 exit or restructuring costs (item 2.05), 5 sessions, short: fails (lines 1, 2, 3, 4, 5). Train 206 trades, mean minus 0.27 percent, t minus 0.22; validation mean 1.05 percent.
* A05 exit or restructuring costs (item 2.05), 20 sessions, long: fails (lines 1, 2, 3, 4, 5, 6, 7, 8). Train 209 trades, mean 0.18 percent, t 0.19; validation mean minus 1.63 percent.
* A05 exit or restructuring costs (item 2.05), 20 sessions, short: fails (lines 1, 2, 3, 4). Train 205 trades, mean minus 0.54 percent, t minus 0.50; validation mean 1.31 percent.
* A06 material impairment (item 2.06), 5 sessions, long: fails (lines 1, 2, 3, 4, 5, 6, 7, 8). Train 108 trades, mean minus 0.59 percent, t minus 1.43; validation mean minus 2.30 percent.
* A06 material impairment (item 2.06), 5 sessions, short: fails (lines 1, 3). Train 107 trades, mean 0.34 percent, t 1.06; validation mean 1.86 percent.
* A06 material impairment (item 2.06), 20 sessions, long: fails (lines 1, 2, 3, 4, 5, 6, 7, 8). Train 108 trades, mean minus 1.37 percent, t minus 1.00; validation mean minus 2.43 percent.
* A06 material impairment (item 2.06), 20 sessions, short: fails (lines 1, 3). Train 107 trades, mean 0.96 percent, t 0.71; validation mean 1.86 percent.
* A07 unregistered sale of shares (item 3.02), 5 sessions, long: fails (lines 2, 3, 4, 5, 6, 7, 8). Train 931 trades, mean minus 0.76 percent, t minus 1.50; validation mean minus 1.22 percent.
* A07 unregistered sale of shares (item 3.02), 5 sessions, short: fails (lines 3, 6, 7, 8). Train 818 trades, mean 0.01 percent, t minus 0.62; validation mean minus 0.02 percent.
* A07 unregistered sale of shares (item 3.02), 20 sessions, long: fails (lines 2, 3, 4, 5, 6, 7, 8). Train 841 trades, mean minus 2.35 percent, t minus 1.64; validation mean minus 2.85 percent.
* A07 unregistered sale of shares (item 3.02), 20 sessions, short: fails (lines 3, 7). Train 744 trades, mean 0.93 percent, t 0.48; validation mean 0.04 percent.
* A08 change of auditor (item 4.01), 5 sessions, long: fails (lines 1, 2, 3, 4, 5, 6, 7, 8). Train 112 trades, mean 0.12 percent, t minus 0.30; validation mean minus 0.05 percent.
* A08 change of auditor (item 4.01), 5 sessions, short: fails (lines 1, 3). Train 102 trades, mean 2.50 percent, t 2.23; validation mean 0.35 percent.
* A08 change of auditor (item 4.01), 20 sessions, long: fails (lines 1, 2, 3, 4, 5, 6, 7, 8). Train 112 trades, mean minus 3.64 percent, t minus 0.82; validation mean minus 1.11 percent.
* A08 change of auditor (item 4.01), 20 sessions, short: fails (lines 1, 3, 6, 7). Train 102 trades, mean 3.27 percent, t 0.74; validation mean minus 0.01 percent.
* A09 earlier accounts not to be relied on (item 4.02), 5 sessions, long: fails (lines 1, 2, 3, 4, 5, 6, 7, 8). Train 32 trades, mean minus 2.05 percent, t minus 0.09; validation mean minus 6.36 percent.
* A09 earlier accounts not to be relied on (item 4.02), 5 sessions, short: fails (lines 1, 3, 5). Train 27 trades, mean 0.86 percent, t minus 0.45; validation mean 5.46 percent.
* A09 earlier accounts not to be relied on (item 4.02), 20 sessions, long: fails (lines 1, 2, 3, 4, 5, 6, 7, 8). Train 32 trades, mean minus 0.75 percent, t minus 0.76; validation mean minus 10.69 percent.
* A09 earlier accounts not to be relied on (item 4.02), 20 sessions, short: fails (lines 1, 2, 3, 5, 7). Train 27 trades, mean minus 0.02 percent, t 0.47; validation mean 4.44 percent.
* A10 director or officer change (item 5.02), 5 sessions, long: fails (lines 2, 3, 4, 5, 6, 7, 8). Train 12,206 trades, mean minus 0.25 percent, t minus 2.54; validation mean minus 0.41 percent.
* A10 director or officer change (item 5.02), 5 sessions, short: fails (line 3). Train 11,930 trades, mean 0.03 percent, t 0.27; validation mean 0.15 percent.
* A10 director or officer change (item 5.02), 20 sessions, long: fails (lines 2, 3, 4, 5, 6, 7, 8). Train 10,714 trades, mean minus 0.38 percent, t minus 1.30; validation mean minus 0.99 percent.
* A10 director or officer change (item 5.02), 20 sessions, short: fails (line 3). Train 10,473 trades, mean 0.10 percent, t 0.23; validation mean 0.69 percent.
* A11 item 7.01 alone (disclosure under Regulation FD), 5 sessions, long: fails (lines 2, 3, 4, 5, 6, 8). Train 8,317 trades, mean minus 0.00 percent, t minus 0.16; validation mean minus 0.23 percent.
* A11 item 7.01 alone (disclosure under Regulation FD), 5 sessions, short: fails (lines 2, 3, 4, 5, 7). Train 8,160 trades, mean minus 0.22 percent, t minus 2.25; validation mean 0.00 percent.
* A11 item 7.01 alone (disclosure under Regulation FD), 20 sessions, long: fails (lines 2, 3, 4, 5, 6, 7, 8). Train 6,759 trades, mean minus 0.24 percent, t minus 0.80; validation mean minus 0.73 percent.
* A11 item 7.01 alone (disclosure under Regulation FD), 20 sessions, short: fails (lines 2, 3, 7). Train 6,642 trades, mean minus 0.02 percent, t minus 0.08; validation mean 0.41 percent.
* A12 item 8.01 alone (other events), 5 sessions, long: fails (lines 2, 3, 4, 5, 6, 7, 8). Train 9,787 trades, mean minus 0.08 percent, t minus 0.84; validation mean minus 0.66 percent.
* A12 item 8.01 alone (other events), 5 sessions, short: fails (lines 2, 3, 4, 5). Train 9,469 trades, mean minus 0.17 percent, t minus 1.42; validation mean 0.30 percent.
* A12 item 8.01 alone (other events), 20 sessions, long: fails (lines 2, 3, 4, 5, 6, 7, 8). Train 7,966 trades, mean minus 0.48 percent, t minus 1.67; validation mean minus 1.26 percent.
* A12 item 8.01 alone (other events), 20 sessions, short: fails (line 3). Train 7,722 trades, mean 0.07 percent, t 0.35; validation mean 0.87 percent.
* B follow a large move that has an 8-K (group F), 5 sessions, long: fails (lines 2, 3, 4, 5, 6, 7, 8, 9). Train 913 trades, mean minus 1.02 percent, t minus 2.74; validation mean minus 0.28 percent.
* B follow a large move that has an 8-K (group F), 5 sessions, short: fails (lines 2, 3, 4, 5, 9). Train 732 trades, mean minus 0.02 percent, t minus 0.90; validation mean 0.42 percent.
* B fade a large move that has no 8-K (group X), 5 sessions, long: fails (lines 2, 3, 5, 6, 8, 9). Train 10,593 trades, mean 0.17 percent, t 0.83; validation mean 0.08 percent.
* B fade a large move that has no 8-K (group X), 5 sessions, short: fails (lines 3, 9). Train 10,813 trades, mean 0.46 percent, t 1.51; validation mean 0.40 percent.
* B follow a large move that has an 8-K (group F), 10 sessions, long: fails (lines 2, 3, 4, 5, 6, 7, 8, 9). Train 913 trades, mean minus 0.90 percent, t minus 2.11; validation mean minus 0.90 percent.
* B follow a large move that has an 8-K (group F), 10 sessions, short: fails (lines 2, 3, 4, 9). Train 732 trades, mean minus 0.26 percent, t minus 0.51; validation mean 0.89 percent.
* B fade a large move that has no 8-K (group X), 10 sessions, long: fails (lines 2, 3, 5, 6, 7, 8, 9). Train 10,593 trades, mean 0.25 percent, t 0.76; validation mean 0.10 percent.
* B fade a large move that has no 8-K (group X), 10 sessions, short: fails (lines 3, 9). Train 10,813 trades, mean 0.22 percent, t 0.97; validation mean 0.14 percent.

## Download report and the three checks

Check 1 passed: read as UTC, all 200 compared acceptance times lie within five minutes of the time in the journal's EDGAR feed (median difference 0 seconds); read as New York time, none do. The index is therefore read as UTC. Check 2 shows item codes present in every year with no filing lacking item text. Check 3 shows old years as complete as recent ones.
### Download report

| Item | Count |
|---|---|
| Names asked (a liquid day between 2016-03-01 and 2024-12-31) | 2,505 |
| Names found and read | 2,505 |
| Names with no SEC number in the ticker file | 0 |
| Names skipped after three retries | 0 |
| Names read that have at least one 8-K | 2,319 |
| Filings kept, 8-K | 504,010 |
| Filings kept, 8-K/A (stored, not used) | 13,514 |
| First filing date | 1994-01-05 |
| Last filing date | 2026-12-07 |

Names with no SEC number: 

### Filings kept by year of filing

| Year | 8-K | 8-K/A |
|---|---|---|
| 1994 | 529 | 62 |
| 1995 | 755 | 101 |
| 1996 | 1,150 | 141 |
| 1997 | 1,670 | 186 |
| 1998 | 2,030 | 213 |
| 1999 | 2,068 | 182 |
| 2000 | 2,404 | 182 |
| 2001 | 3,306 | 185 |
| 2002 | 4,846 | 229 |
| 2003 | 8,076 | 242 |
| 2004 | 11,100 | 365 |
| 2005 | 15,165 | 468 |
| 2006 | 15,457 | 437 |
| 2007 | 15,803 | 409 |
| 2008 | 15,806 | 395 |
| 2009 | 15,240 | 383 |
| 2010 | 15,963 | 393 |
| 2011 | 16,993 | 702 |
| 2012 | 17,843 | 468 |
| 2013 | 18,100 | 431 |
| 2014 | 18,990 | 418 |
| 2015 | 20,335 | 463 |
| 2016 | 20,706 | 429 |
| 2017 | 21,472 | 676 |
| 2018 | 22,216 | 535 |
| 2019 | 23,202 | 517 |
| 2020 | 26,784 | 572 |
| 2021 | 27,726 | 657 |
| 2022 | 26,492 | 623 |
| 2023 | 27,619 | 644 |
| 2024 | 28,223 | 636 |
| 2025 | 28,708 | 587 |
| 2026 | 27,233 | 583 |

### Check 1: time zone of the acceptance time

| Reading of the index time | Filings compared | Within five minutes of the feed's time | Median difference, seconds |
|---|---|---|---|
| UTC | 200 | 100.0% | 0 |
| New York | 200 | 0.0% | 14400 |

### Check 2: 8-K filings by item code and year, 2016 to 2024

| Item | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 |
|---|---|---|---|---|---|---|---|---|---|
| 1.01 | 2,651 | 2,929 | 2,937 | 3,112 | 3,852 | 4,069 | 2,969 | 3,132 | 3,621 |
| 1.02 | 258 | 265 | 321 | 271 | 348 | 403 | 313 | 317 | 326 |
| 1.03 | 6 | 5 | 2 | 6 | 9 | 4 | 1 | 3 | 2 |
| 1.04 | 7 | 10 | 6 | 8 | 5 | 8 | 9 | 8 | 10 |
| 1.05 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 | 13 |
| 2.01 | 322 | 315 | 355 | 337 | 301 | 467 | 307 | 257 | 287 |
| 2.02 | 6,270 | 6,504 | 6,812 | 7,081 | 7,717 | 8,303 | 8,811 | 9,011 | 9,165 |
| 2.03 | 1,172 | 1,281 | 1,304 | 1,387 | 1,848 | 1,707 | 1,337 | 1,313 | 1,600 |
| 2.04 | 22 | 26 | 38 | 33 | 41 | 22 | 24 | 12 | 21 |
| 2.05 | 96 | 87 | 92 | 97 | 125 | 50 | 97 | 185 | 162 |
| 2.06 | 42 | 29 | 32 | 43 | 42 | 21 | 19 | 30 | 31 |
| 3.01 | 129 | 140 | 168 | 211 | 219 | 144 | 274 | 451 | 456 |
| 3.02 | 409 | 525 | 519 | 549 | 762 | 893 | 514 | 590 | 825 |
| 3.03 | 199 | 204 | 207 | 237 | 294 | 287 | 236 | 247 | 315 |
| 4.01 | 85 | 75 | 69 | 84 | 95 | 154 | 115 | 163 | 167 |
| 4.02 | 23 | 11 | 26 | 17 | 21 | 125 | 35 | 60 | 50 |
| 5.01 | 39 | 39 | 39 | 41 | 39 | 95 | 43 | 33 | 45 |
| 5.02 | 3,628 | 3,808 | 4,044 | 4,301 | 4,656 | 5,080 | 5,136 | 5,079 | 5,168 |
| 5.03 | 768 | 674 | 630 | 694 | 953 | 872 | 940 | 1,127 | 949 |
| 5.04 | 23 | 18 | 21 | 22 | 21 | 17 | 14 | 10 | 10 |
| 5.05 | 24 | 30 | 36 | 27 | 35 | 31 | 28 | 30 | 32 |
| 5.06 | 5 | 8 | 2 | 8 | 14 | 54 | 16 | 8 | 11 |
| 5.07 | 1,552 | 1,633 | 1,701 | 1,788 | 1,912 | 2,072 | 2,274 | 2,340 | 2,384 |
| 5.08 | 4 | 20 | 19 | 28 | 36 | 24 | 36 | 48 | 39 |
| 7.01 | 4,552 | 4,797 | 5,264 | 5,354 | 6,596 | 6,942 | 6,787 | 7,204 | 7,428 |
| 8.01 | 5,045 | 5,278 | 5,318 | 5,429 | 7,022 | 6,957 | 5,608 | 6,189 | 6,638 |
| 9.01 | 16,058 | 16,721 | 17,239 | 17,917 | 21,316 | 22,249 | 21,112 | 22,161 | 22,736 |
| no item text | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |
| all 8-K | 20,706 | 21,472 | 22,216 | 23,202 | 26,784 | 27,726 | 26,492 | 27,619 | 28,223 |

### Check 3: old filings

| Year | Names read that have price bars that year | 8-K filings | Filings per name | Names with at least one |
|---|---|---|---|---|
| 2016 | 1,736 | 19,788 | 11.4 | 1,523 |
| 2017 | 1,835 | 20,718 | 11.3 | 1,608 |
| 2018 | 1,928 | 21,517 | 11.2 | 1,693 |
| 2019 | 2,032 | 22,668 | 11.2 | 1,791 |
| 2020 | 2,197 | 26,373 | 12.0 | 1,952 |
| 2021 | 2,406 | 27,592 | 11.5 | 2,161 |
| 2022 | 2,441 | 26,415 | 10.8 | 2,209 |
| 2023 | 2,465 | 27,576 | 11.2 | 2,244 |
| 2024 | 2,496 | 28,218 | 11.3 | 2,285 |

2016 and 2017 hold 11.3 filings per name a year, 2022 and 2023 hold 11.0 (103 percent).

## Tables

Columns: plain is the trade's own return after cost, excess is that minus SPY over the same opens. "15% against" is the share of trades that were at some point 15 percent or more against the position. "Less 10 weeks" leaves out the ten calendar weeks with the most trades.

### Study counts

| Item | Count |
|---|---|
| 8-K filings accepted before 2025 on names in the price file | 448,069 |
| of which earnings filings (item 2.02) | 126,056 |
| sessions in the price matrix | 2,264 (2016-01-04 to 2024-12-31) |
| names with a downloaded index | 2,505 |
| time zone of the index | utc |
| A01 (item 1.01) filings | 56,637 |
| A02 (item 1.02) filings | 5,432 |
| A03 (item 2.01) filings | 5,863 |
| A04 (item 2.03) filings | 21,362 |
| A05 (item 2.05) filings | 1,633 |
| A06 (item 2.06) filings | 721 |
| A07 (item 3.02) filings | 8,619 |
| A08 (item 4.01) filings | 1,851 |
| A09 (item 4.02) filings | 580 |
| A10 (item 5.02) filings | 70,348 |
| A11 (item 7.01) filings | 50,092 |
| A12 (item 8.01) filings | 65,654 |


### A1 The 48 cells of part A

| Cell | Period | Trades | Names | Months | Truncated | Mean plain | Median plain | Mean excess | Median excess | Winners | t (monthly) | Worst | 15% against | Random mean | Random median | Mean less 10 weeks | Median less 10 weeks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A01 item 1.01, 5 sessions, long | train | 8,404 | 1411 | 70 | 0 | 0.18% | 0.14% | -0.23% | -0.26% | 51.6% | -2.06 | -66.1% | 3.2% | -0.09% | -0.16% | -0.27% | -0.29% |
| A01 item 1.01, 5 sessions, long | validation | 4,071 | 1234 | 36 | 21 | -0.35% | -0.20% | -0.57% | -0.54% | 47.8% | -3.41 | -65.3% | 4.0% | -0.22% | -0.30% | -0.58% | -0.48% |
| A01 item 1.01, 5 sessions, short | train | 8,027 | 1278 | 70 | 0 | -0.45% | -0.37% | -0.05% | 0.04% | 45.9% | -0.59 | -103.3% | 3.1% | -0.15% | -0.06% | -0.03% | 0.05% |
| A01 item 1.01, 5 sessions, short | validation | 3,875 | 1162 | 36 | 18 | -0.02% | -0.05% | 0.22% | 0.28% | 49.4% | 1.58 | -85.0% | 2.6% | 0.03% | 0.05% | 0.18% | 0.22% |
| A01 item 1.01, 20 sessions, long | train | 7,182 | 1411 | 70 | 0 | 0.92% | 0.80% | -0.46% | -0.65% | 54.0% | -1.28 | -85.0% | 12.2% | 3.09% | -0.38% | -0.43% | -0.64% |
| A01 item 1.01, 20 sessions, long | validation | 3,546 | 1232 | 36 | 132 | -0.53% | -0.44% | -1.46% | -1.28% | 48.0% | -4.16 | -73.6% | 14.7% | -0.61% | -0.90% | -1.46% | -1.12% |
| A01 item 1.01, 20 sessions, short | train | 6,865 | 1278 | 70 | 0 | -1.30% | -1.18% | 0.07% | 0.36% | 44.2% | 0.20 | -256.5% | 12.9% | -0.14% | 0.11% | 0.15% | 0.36% |
| A01 item 1.01, 20 sessions, short | validation | 3,391 | 1161 | 36 | 122 | -0.10% | 0.10% | 0.85% | 0.98% | 50.4% | 2.66 | -107.8% | 12.0% | 0.43% | 0.65% | 0.79% | 0.83% |
| A02 item 1.02, 5 sessions, long | train | 892 | 543 | 70 | 0 | -0.50% | -0.13% | -0.97% | -0.49% | 48.4% | -3.59 | -58.0% | 3.7% | -0.19% | -0.26% | -0.94% | -0.48% |
| A02 item 1.02, 5 sessions, long | validation | 453 | 347 | 36 | 2 | 0.25% | -0.15% | -0.02% | -0.44% | 48.3% | -0.62 | -22.9% | 2.4% | -0.08% | -0.14% | -0.11% | -0.44% |
| A02 item 1.02, 5 sessions, short | train | 866 | 522 | 70 | 0 | 0.24% | -0.08% | 0.70% | 0.26% | 48.8% | 2.67 | -37.0% | 2.0% | -0.04% | -0.01% | 0.69% | 0.26% |
| A02 item 1.02, 5 sessions, short | validation | 437 | 338 | 36 | 2 | -0.48% | -0.06% | -0.21% | 0.26% | 49.2% | 0.05 | -42.8% | 3.4% | 0.06% | 0.04% | 0.02% | 0.26% |
| A02 item 1.02, 20 sessions, long | train | 863 | 543 | 70 | 0 | 0.01% | 0.55% | -1.42% | -0.84% | 53.7% | -2.49 | -72.2% | 12.4% | -0.23% | -0.55% | -1.35% | -0.93% |
| A02 item 1.02, 20 sessions, long | validation | 449 | 347 | 36 | 12 | 0.29% | 0.51% | -0.72% | -1.25% | 51.9% | -1.44 | -51.3% | 15.4% | -0.40% | -0.38% | -1.37% | -1.46% |
| A02 item 1.02, 20 sessions, short | train | 838 | 522 | 70 | 0 | -0.26% | -0.79% | 1.15% | 0.63% | 45.2% | 2.10 | -86.9% | 10.3% | -0.01% | 0.21% | 1.03% | 0.59% |
| A02 item 1.02, 20 sessions, short | validation | 433 | 338 | 36 | 12 | -0.45% | -0.80% | 0.57% | 0.98% | 46.9% | 1.29 | -98.0% | 15.2% | 0.21% | 0.36% | 1.27% | 1.07% |
| A03 item 2.01, 5 sessions, long | train | 923 | 588 | 70 | 0 | -0.11% | 0.06% | -0.58% | -0.26% | 51.0% | -1.83 | -51.1% | 3.3% | -0.07% | -0.17% | -0.66% | -0.34% |
| A03 item 2.01, 5 sessions, long | validation | 337 | 272 | 36 | 3 | -0.66% | -0.29% | -0.91% | -0.41% | 46.6% | -2.32 | -40.9% | 5.3% | -0.28% | -0.16% | -0.83% | -0.55% |
| A03 item 2.01, 5 sessions, short | train | 880 | 559 | 70 | 0 | -0.18% | -0.28% | 0.30% | 0.05% | 47.7% | 0.90 | -71.8% | 2.3% | -0.12% | -0.09% | 0.38% | 0.10% |
| A03 item 2.01, 5 sessions, short | validation | 327 | 264 | 36 | 3 | 0.17% | -0.04% | 0.48% | 0.13% | 49.8% | 1.22 | -42.2% | 1.8% | -0.00% | -0.06% | 0.49% | 0.34% |
| A03 item 2.01, 20 sessions, long | train | 907 | 588 | 70 | 0 | 0.28% | 0.48% | -1.02% | -0.61% | 52.4% | -0.96 | -72.5% | 13.8% | -0.46% | -0.60% | -1.08% | -0.64% |
| A03 item 2.01, 20 sessions, long | validation | 329 | 272 | 36 | 9 | 0.04% | 0.92% | -0.93% | -0.61% | 52.9% | -1.82 | -64.5% | 16.1% | -0.41% | -0.54% | -0.70% | -0.57% |
| A03 item 2.01, 20 sessions, short | train | 866 | 559 | 70 | 0 | -0.60% | -0.90% | 0.65% | 0.34% | 46.4% | 0.63 | -126.7% | 10.0% | -0.14% | 0.21% | 0.57% | 0.40% |
| A03 item 2.01, 20 sessions, short | validation | 319 | 264 | 36 | 9 | -0.75% | -1.36% | 0.30% | 0.32% | 44.5% | 0.99 | -42.7% | 14.4% | -0.07% | 0.39% | 0.44% | 0.32% |
| A04 item 2.03, 5 sessions, long | train | 4,887 | 1071 | 70 | 0 | 0.40% | 0.20% | -0.14% | -0.24% | 52.7% | -1.39 | -50.2% | 2.5% | -0.08% | -0.18% | -0.24% | -0.28% |
| A04 item 2.03, 5 sessions, long | validation | 2,450 | 954 | 36 | 10 | -0.17% | -0.10% | -0.42% | -0.38% | 49.0% | -2.29 | -65.3% | 2.4% | -0.30% | -0.35% | -0.39% | -0.38% |
| A04 item 2.03, 5 sessions, short | train | 4,768 | 1037 | 70 | 0 | -0.61% | -0.40% | -0.07% | 0.05% | 44.9% | -0.54 | -81.9% | 3.0% | -0.10% | -0.00% | 0.01% | 0.07% |
| A04 item 2.03, 5 sessions, short | validation | 2,383 | 933 | 36 | 10 | -0.14% | -0.12% | 0.11% | 0.16% | 48.3% | 0.72 | -50.6% | 1.9% | 0.02% | 0.07% | 0.10% | 0.16% |
| A04 item 2.03, 20 sessions, long | train | 4,386 | 1071 | 70 | 0 | 1.43% | 1.17% | -0.28% | -0.54% | 56.1% | -0.94 | -78.6% | 10.1% | -0.28% | -0.43% | -0.30% | -0.51% |
| A04 item 2.03, 20 sessions, long | validation | 2,242 | 953 | 36 | 83 | -0.17% | -0.02% | -1.14% | -1.00% | 49.9% | -3.08 | -71.2% | 11.2% | -0.61% | -0.80% | -1.27% | -1.08% |
| A04 item 2.03, 20 sessions, short | train | 4,287 | 1037 | 70 | 0 | -1.65% | -1.36% | 0.06% | 0.35% | 43.0% | 0.01 | -142.3% | 12.4% | -0.07% | 0.18% | 0.09% | 0.34% |
| A04 item 2.03, 20 sessions, short | validation | 2,184 | 933 | 36 | 81 | -0.21% | -0.21% | 0.75% | 0.73% | 48.9% | 2.10 | -78.6% | 10.5% | 0.35% | 0.59% | 0.79% | 0.80% |
| A05 item 2.05, 5 sessions, long | train | 211 | 131 | 64 | 0 | 0.55% | 0.12% | 0.02% | 0.08% | 52.1% | -0.26 | -16.6% | 1.4% | -0.04% | -0.07% | -0.14% | -0.18% |
| A05 item 2.05, 5 sessions, long | validation | 112 | 85 | 32 | 0 | -0.81% | -0.72% | -1.19% | -1.44% | 42.9% | -1.99 | -34.5% | 6.2% | -0.18% | -0.13% | -1.15% | -1.61% |
| A05 item 2.05, 5 sessions, short | train | 206 | 128 | 64 | 0 | -0.80% | -0.29% | -0.27% | -0.29% | 45.6% | -0.22 | -35.7% | 3.4% | -0.23% | -0.17% | -0.12% | -0.01% |
| A05 item 2.05, 5 sessions, short | validation | 110 | 84 | 32 | 0 | 0.69% | 0.57% | 1.05% | 1.30% | 57.3% | 1.85 | -33.2% | 3.6% | -0.03% | -0.02% | 1.51% | 1.85% |
| A05 item 2.05, 20 sessions, long | train | 209 | 131 | 64 | 0 | 1.26% | 0.62% | 0.18% | -0.68% | 54.1% | 0.19 | -52.4% | 9.1% | -0.09% | -0.25% | 0.01% | -0.68% |
| A05 item 2.05, 20 sessions, long | validation | 111 | 85 | 32 | 2 | -0.46% | -0.97% | -1.63% | -2.32% | 44.1% | -1.93 | -37.0% | 21.6% | -0.59% | -1.20% | -2.38% | -3.19% |
| A05 item 2.05, 20 sessions, short | train | 205 | 128 | 64 | 0 | -1.63% | -0.82% | -0.54% | 0.48% | 44.4% | -0.50 | -41.4% | 12.2% | -0.24% | 0.39% | -0.39% | 0.48% |
| A05 item 2.05, 20 sessions, short | validation | 109 | 84 | 32 | 2 | 0.17% | 0.64% | 1.31% | 1.78% | 55.0% | 1.77 | -60.4% | 22.9% | 0.94% | 1.07% | 3.04% | 3.12% |
| A06 item 2.06, 5 sessions, long | train | 108 | 80 | 53 | 0 | -0.19% | -0.10% | -0.59% | -0.59% | 47.2% | -1.43 | -16.3% | 0.9% | -0.11% | -0.23% | -0.81% | -0.93% |
| A06 item 2.06, 5 sessions, long | validation | 40 | 34 | 21 | 0 | -2.04% | -0.68% | -2.30% | -1.80% | 35.0% | -2.72 | -20.1% | 10.0% | -0.57% | -0.20% | -1.83% | -1.61% |
| A06 item 2.06, 5 sessions, short | train | 107 | 79 | 53 | 0 | -0.02% | -0.13% | 0.34% | 0.28% | 48.6% | 1.06 | -21.2% | 2.8% | 0.02% | 0.17% | 0.55% | 0.64% |
| A06 item 2.06, 5 sessions, short | validation | 39 | 33 | 21 | 0 | 1.37% | 0.43% | 1.86% | 1.41% | 56.4% | 2.24 | -18.3% | 2.6% | -0.19% | -0.15% | 1.59% | 1.32% |
| A06 item 2.06, 20 sessions, long | train | 108 | 80 | 53 | 0 | 0.14% | -0.32% | -1.37% | -1.24% | 49.1% | -1.00 | -29.8% | 11.1% | -1.14% | -0.73% | -1.48% | -1.67% |
| A06 item 2.06, 20 sessions, long | validation | 39 | 34 | 20 | 2 | -0.92% | -0.53% | -2.43% | -1.98% | 48.7% | -1.52 | -24.2% | 20.5% | -1.05% | -1.61% | -2.14% | -2.43% |
| A06 item 2.06, 20 sessions, short | train | 107 | 79 | 53 | 0 | -0.57% | 0.10% | 0.96% | 0.86% | 50.5% | 0.71 | -59.1% | 7.5% | 0.25% | 0.08% | 1.03% | 1.36% |
| A06 item 2.06, 20 sessions, short | validation | 38 | 33 | 20 | 2 | 0.11% | -0.14% | 1.86% | 1.22% | 50.0% | 1.16 | -34.6% | 5.3% | 0.11% | 0.31% | 1.70% | 1.78% |
| A07 item 3.02, 5 sessions, long | train | 931 | 462 | 70 | 0 | -0.32% | -0.01% | -0.76% | -0.56% | 49.9% | -1.50 | -58.0% | 9.0% | -0.02% | -0.21% | -0.48% | -0.30% |
| A07 item 3.02, 5 sessions, long | validation | 545 | 323 | 36 | 1 | -0.94% | -0.73% | -1.22% | -0.92% | 45.7% | -2.34 | -57.3% | 11.9% | -0.18% | -0.25% | -1.13% | -0.82% |
| A07 item 3.02, 5 sessions, short | train | 818 | 404 | 70 | 0 | -0.40% | -0.37% | 0.01% | 0.12% | 48.3% | -0.62 | -79.3% | 7.0% | -0.16% | -0.07% | -0.12% | 0.11% |
| A07 item 3.02, 5 sessions, short | validation | 453 | 278 | 36 | 0 | -0.37% | -0.18% | -0.02% | 0.14% | 48.6% | 0.34 | -58.9% | 6.6% | 0.19% | 0.21% | -0.22% | -0.16% |
| A07 item 3.02, 20 sessions, long | train | 841 | 462 | 70 | 0 | -0.85% | 0.02% | -2.35% | -1.78% | 50.1% | -1.64 | -79.7% | 26.9% | -0.26% | -0.46% | -1.77% | -1.22% |
| A07 item 3.02, 20 sessions, long | validation | 489 | 322 | 36 | 30 | -2.21% | -1.71% | -2.85% | -1.75% | 43.8% | -3.36 | -90.0% | 29.7% | -0.91% | -1.13% | -3.73% | -1.75% |
| A07 item 3.02, 20 sessions, short | train | 744 | 404 | 70 | 0 | -0.48% | -0.75% | 0.93% | 0.69% | 47.4% | 0.48 | -142.3% | 22.2% | -0.37% | 0.02% | 0.79% | 0.31% |
| A07 item 3.02, 20 sessions, short | validation | 411 | 278 | 36 | 25 | -0.72% | 0.62% | 0.04% | 0.80% | 52.3% | 0.59 | -77.1% | 22.1% | 0.41% | 0.69% | 0.31% | 0.60% |
| A08 item 4.01, 5 sessions, long | train | 112 | 106 | 44 | 0 | -0.08% | -2.11% | 0.12% | -1.97% | 34.8% | -0.30 | -51.1% | 14.3% | -0.62% | -0.34% | 2.12% | -1.57% |
| A08 item 4.01, 5 sessions, long | validation | 78 | 66 | 26 | 0 | 0.36% | -1.09% | -0.05% | -0.98% | 43.6% | 0.00 | -40.2% | 11.5% | -0.14% | -0.44% | 0.61% | -1.88% |
| A08 item 4.01, 5 sessions, short | train | 102 | 96 | 43 | 0 | 2.74% | 1.91% | 2.50% | 1.77% | 64.7% | 2.23 | -85.7% | 4.9% | 0.05% | 0.14% | 1.21% | 1.37% |
| A08 item 4.01, 5 sessions, short | validation | 73 | 62 | 25 | 0 | -0.11% | 0.41% | 0.35% | 0.45% | 50.7% | 0.66 | -55.9% | 6.8% | -0.06% | 0.23% | -0.09% | 0.79% |
| A08 item 4.01, 20 sessions, long | train | 112 | 106 | 44 | 0 | -2.72% | -2.76% | -3.64% | -3.97% | 38.4% | -0.82 | -72.5% | 34.8% | -0.63% | -0.44% | -2.20% | -2.72% |
| A08 item 4.01, 20 sessions, long | validation | 72 | 66 | 26 | 1 | -0.29% | -0.89% | -1.11% | -2.21% | 47.2% | -0.72 | -50.7% | 25.0% | -2.03% | -1.77% | -1.84% | -3.69% |
| A08 item 4.01, 20 sessions, short | train | 102 | 96 | 43 | 0 | 2.33% | 2.32% | 3.27% | 3.50% | 60.8% | 0.74 | -107.1% | 14.7% | 0.39% | 0.26% | 1.22% | 1.22% |
| A08 item 4.01, 20 sessions, short | validation | 67 | 62 | 25 | 1 | -0.86% | 0.11% | -0.01% | 1.62% | 50.7% | 0.28 | -98.9% | 14.9% | 1.10% | 0.94% | 0.26% | 2.74% |
| A09 item 4.02, 5 sessions, long | train | 32 | 30 | 18 | 0 | -1.75% | -1.97% | -2.05% | -1.64% | 37.5% | -0.09 | -23.4% | 12.5% | 0.17% | 0.07% | 0.02% | -0.58% |
| A09 item 4.02, 5 sessions, long | validation | 18 | 16 | 14 | 0 | -6.13% | -2.40% | -6.36% | -4.50% | 38.9% | -1.29 | -38.6% | 33.3% | -0.76% | -0.80% | -9.41% | -1.46% |
| A09 item 4.02, 5 sessions, short | train | 27 | 25 | 17 | 0 | 0.73% | 1.50% | 0.86% | 0.63% | 51.9% | -0.45 | -49.9% | 3.7% | -0.54% | -0.63% | -3.68% | -1.44% |
| A09 item 4.02, 5 sessions, short | validation | 14 | 12 | 10 | 0 | 5.49% | 1.31% | 5.46% | 1.26% | 57.1% | 1.58 | -4.4% | 0.0% | 0.01% | 0.92% | 1.26% | 1.26% |
| A09 item 4.02, 20 sessions, long | train | 32 | 30 | 18 | 0 | 0.65% | -1.69% | -0.75% | -4.05% | 40.6% | -0.76 | -50.6% | 40.6% | 0.26% | -0.03% | -2.61% | -3.83% |
| A09 item 4.02, 20 sessions, long | validation | 17 | 16 | 14 | 0 | -8.78% | -1.05% | -10.69% | -3.84% | 47.1% | -1.96 | -56.0% | 52.9% | -0.45% | 0.01% | -17.65% | -3.07% |
| A09 item 4.02, 20 sessions, short | train | 27 | 25 | 17 | 0 | -1.45% | 1.22% | -0.02% | 3.63% | 55.6% | 0.47 | -91.4% | 22.2% | -0.29% | 0.30% | -8.12% | -1.24% |
| A09 item 4.02, 20 sessions, short | validation | 13 | 12 | 10 | 0 | 2.48% | -2.83% | 4.44% | 2.22% | 46.2% | 1.21 | -54.9% | 15.4% | 1.41% | 2.27% | 2.87% | 2.87% |
| A10 item 5.02, 5 sessions, long | train | 12,206 | 1442 | 70 | 0 | 0.03% | 0.12% | -0.25% | -0.29% | 51.5% | -2.54 | -82.7% | 2.2% | 1.89% | -0.17% | -0.30% | -0.31% |
| A10 item 5.02, 5 sessions, long | validation | 7,275 | 1416 | 36 | 17 | -0.20% | -0.10% | -0.41% | -0.35% | 48.8% | -3.25 | -66.5% | 2.4% | -0.19% | -0.27% | -0.41% | -0.32% |
| A10 item 5.02, 5 sessions, short | train | 11,930 | 1352 | 70 | 0 | -0.25% | -0.33% | 0.03% | 0.08% | 46.2% | 0.27 | -174.1% | 1.9% | -0.07% | -0.04% | 0.06% | 0.09% |
| A10 item 5.02, 5 sessions, short | validation | 7,127 | 1365 | 36 | 16 | -0.06% | -0.10% | 0.15% | 0.14% | 49.0% | 1.16 | -61.3% | 2.1% | -0.02% | 0.04% | 0.14% | 0.10% |
| A10 item 5.02, 20 sessions, long | train | 10,714 | 1442 | 70 | 0 | 0.73% | 0.88% | -0.38% | -0.51% | 54.3% | -1.30 | -88.7% | 10.5% | -0.26% | -0.37% | -0.40% | -0.53% |
| A10 item 5.02, 20 sessions, long | validation | 6,459 | 1415 | 36 | 202 | -0.27% | -0.28% | -0.99% | -1.04% | 48.8% | -2.77 | -69.1% | 12.5% | -0.66% | -0.90% | -0.81% | -0.84% |
| A10 item 5.02, 20 sessions, short | train | 10,473 | 1352 | 70 | 0 | -1.02% | -1.14% | 0.10% | 0.26% | 44.2% | 0.23 | -337.1% | 10.9% | 0.02% | 0.15% | 0.11% | 0.26% |
| A10 item 5.02, 20 sessions, short | validation | 6,326 | 1364 | 36 | 194 | -0.03% | 0.01% | 0.69% | 0.79% | 50.0% | 1.94 | -138.8% | 11.3% | 0.43% | 0.66% | 0.51% | 0.57% |
| A11 item 7.01, 5 sessions, long | train | 8,317 | 1062 | 70 | 0 | 0.32% | 0.24% | -0.00% | -0.16% | 52.5% | -0.16 | -49.4% | 2.6% | -0.05% | -0.12% | -0.07% | -0.17% |
| A11 item 7.01, 5 sessions, long | validation | 4,237 | 930 | 36 | 6 | -0.09% | -0.10% | -0.23% | -0.24% | 49.2% | -1.07 | -94.4% | 2.4% | -0.29% | -0.33% | -0.26% | -0.28% |
| A11 item 7.01, 5 sessions, short | train | 8,160 | 1007 | 70 | 0 | -0.54% | -0.46% | -0.22% | -0.06% | 45.1% | -2.25 | -144.9% | 2.7% | -0.15% | -0.07% | -0.15% | -0.04% |
| A11 item 7.01, 5 sessions, short | validation | 4,124 | 892 | 36 | 4 | -0.14% | -0.13% | 0.00% | 0.00% | 48.8% | -0.22 | -64.6% | 2.3% | 0.04% | 0.08% | 0.06% | 0.06% |
| A11 item 7.01, 20 sessions, long | train | 6,759 | 1062 | 70 | 0 | 1.08% | 0.99% | -0.24% | -0.51% | 55.6% | -0.80 | -82.3% | 9.6% | -0.08% | -0.33% | -0.43% | -0.60% |
| A11 item 7.01, 20 sessions, long | validation | 3,606 | 930 | 36 | 98 | 0.03% | -0.27% | -0.73% | -0.85% | 48.5% | -1.46 | -90.3% | 12.4% | -0.71% | -0.92% | -0.65% | -0.74% |
| A11 item 7.01, 20 sessions, short | train | 6,642 | 1007 | 70 | 0 | -1.32% | -1.22% | -0.02% | 0.26% | 42.9% | -0.08 | -174.1% | 11.2% | -0.07% | 0.10% | 0.08% | 0.31% |
| A11 item 7.01, 20 sessions, short | validation | 3,520 | 892 | 36 | 95 | -0.36% | 0.02% | 0.41% | 0.56% | 50.2% | 0.60 | -212.1% | 11.5% | 0.46% | 0.69% | 0.38% | 0.45% |
| A12 item 8.01, 5 sessions, long | train | 9,787 | 1334 | 70 | 0 | 0.27% | 0.19% | -0.08% | -0.16% | 52.3% | -0.84 | -61.0% | 2.7% | -0.08% | -0.15% | -0.08% | -0.17% |
| A12 item 8.01, 5 sessions, long | validation | 4,794 | 1145 | 36 | 18 | -0.44% | -0.10% | -0.66% | -0.42% | 48.7% | -3.84 | -95.1% | 3.4% | -0.26% | -0.32% | -0.50% | -0.29% |
| A12 item 8.01, 5 sessions, short | train | 9,469 | 1216 | 70 | 0 | -0.50% | -0.41% | -0.17% | -0.05% | 45.1% | -1.42 | -121.6% | 2.6% | -0.13% | -0.05% | -0.11% | -0.03% |
| A12 item 8.01, 5 sessions, short | validation | 4,666 | 1084 | 36 | 14 | 0.09% | -0.13% | 0.30% | 0.19% | 48.7% | 1.71 | -74.5% | 2.0% | 0.03% | 0.06% | 0.18% | 0.09% |
| A12 item 8.01, 20 sessions, long | train | 7,966 | 1334 | 70 | 0 | 0.93% | 0.89% | -0.48% | -0.56% | 55.1% | -1.67 | -84.3% | 10.1% | -0.19% | -0.37% | -0.51% | -0.57% |
| A12 item 8.01, 20 sessions, long | validation | 3,983 | 1145 | 36 | 128 | -0.47% | -0.38% | -1.26% | -1.19% | 47.7% | -3.04 | -98.1% | 12.9% | -0.71% | -0.95% | -1.31% | -1.14% |
| A12 item 8.01, 20 sessions, short | train | 7,722 | 1216 | 70 | 0 | -1.32% | -1.17% | 0.07% | 0.27% | 43.2% | 0.35 | -271.0% | 10.7% | -0.16% | 0.11% | 0.11% | 0.27% |
| A12 item 8.01, 20 sessions, short | validation | 3,878 | 1084 | 36 | 118 | 0.09% | 0.07% | 0.87% | 0.91% | 50.6% | 2.09 | -133.4% | 10.9% | 0.38% | 0.68% | 0.78% | 0.82% |


### A2 Pass mark, part A

| Cell | 1 counts | 2 train above zero | 3 train t of 3.0 | 4 train beats random | 5 train without 10 weeks | 6 validation above zero | 7 validation beats random | 8 validation without 10 weeks | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| A01 item 1.01, 5 sessions, long | pass | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A01 item 1.01, 5 sessions, short | pass | FAIL | FAIL | pass | pass | pass | pass | pass | fail |
| A01 item 1.01, 20 sessions, long | pass | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A01 item 1.01, 20 sessions, short | pass | pass | FAIL | pass | pass | pass | pass | pass | fail |
| A02 item 1.02, 5 sessions, long | pass | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A02 item 1.02, 5 sessions, short | pass | pass | FAIL | pass | pass | FAIL | FAIL | pass | fail |
| A02 item 1.02, 20 sessions, long | pass | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A02 item 1.02, 20 sessions, short | pass | pass | FAIL | pass | pass | pass | pass | pass | fail |
| A03 item 2.01, 5 sessions, long | pass | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A03 item 2.01, 5 sessions, short | pass | pass | FAIL | pass | pass | pass | pass | pass | fail |
| A03 item 2.01, 20 sessions, long | pass | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A03 item 2.01, 20 sessions, short | pass | pass | FAIL | pass | pass | pass | FAIL | pass | fail |
| A04 item 2.03, 5 sessions, long | pass | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A04 item 2.03, 5 sessions, short | pass | FAIL | FAIL | pass | pass | pass | pass | pass | fail |
| A04 item 2.03, 20 sessions, long | pass | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A04 item 2.03, 20 sessions, short | pass | pass | FAIL | pass | pass | pass | pass | pass | fail |
| A05 item 2.05, 5 sessions, long | FAIL | pass | FAIL | pass | FAIL | FAIL | FAIL | FAIL | fail |
| A05 item 2.05, 5 sessions, short | FAIL | FAIL | FAIL | FAIL | FAIL | pass | pass | pass | fail |
| A05 item 2.05, 20 sessions, long | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A05 item 2.05, 20 sessions, short | FAIL | FAIL | FAIL | FAIL | pass | pass | pass | pass | fail |
| A06 item 2.06, 5 sessions, long | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A06 item 2.06, 5 sessions, short | FAIL | pass | FAIL | pass | pass | pass | pass | pass | fail |
| A06 item 2.06, 20 sessions, long | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A06 item 2.06, 20 sessions, short | FAIL | pass | FAIL | pass | pass | pass | pass | pass | fail |
| A07 item 3.02, 5 sessions, long | pass | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A07 item 3.02, 5 sessions, short | pass | pass | FAIL | pass | pass | FAIL | FAIL | FAIL | fail |
| A07 item 3.02, 20 sessions, long | pass | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A07 item 3.02, 20 sessions, short | pass | pass | FAIL | pass | pass | pass | FAIL | pass | fail |
| A08 item 4.01, 5 sessions, long | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A08 item 4.01, 5 sessions, short | FAIL | pass | FAIL | pass | pass | pass | pass | pass | fail |
| A08 item 4.01, 20 sessions, long | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A08 item 4.01, 20 sessions, short | FAIL | pass | FAIL | pass | pass | FAIL | FAIL | pass | fail |
| A09 item 4.02, 5 sessions, long | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A09 item 4.02, 5 sessions, short | FAIL | pass | FAIL | pass | FAIL | pass | pass | pass | fail |
| A09 item 4.02, 20 sessions, long | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A09 item 4.02, 20 sessions, short | FAIL | FAIL | FAIL | pass | FAIL | pass | FAIL | pass | fail |
| A10 item 5.02, 5 sessions, long | pass | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A10 item 5.02, 5 sessions, short | pass | pass | FAIL | pass | pass | pass | pass | pass | fail |
| A10 item 5.02, 20 sessions, long | pass | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A10 item 5.02, 20 sessions, short | pass | pass | FAIL | pass | pass | pass | pass | pass | fail |
| A11 item 7.01, 5 sessions, long | pass | FAIL | FAIL | FAIL | FAIL | FAIL | pass | FAIL | fail |
| A11 item 7.01, 5 sessions, short | pass | FAIL | FAIL | FAIL | FAIL | pass | FAIL | pass | fail |
| A11 item 7.01, 20 sessions, long | pass | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A11 item 7.01, 20 sessions, short | pass | FAIL | FAIL | pass | pass | pass | FAIL | pass | fail |
| A12 item 8.01, 5 sessions, long | pass | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A12 item 8.01, 5 sessions, short | pass | FAIL | FAIL | FAIL | FAIL | pass | pass | pass | fail |
| A12 item 8.01, 20 sessions, long | pass | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| A12 item 8.01, 20 sessions, short | pass | pass | FAIL | pass | pass | pass | pass | pass | fail |


### A3 For information: short side on names that are not easy to borrow

| Cell | Period | Trades | Mean plain | Median plain | Mean excess | Median excess |
|---|---|---|---|---|---|---|
| A01 item 1.01, 5 sessions, short, NOT easy to borrow | train | 377 | 1.19% | 0.40% | 1.82% | 1.08% |
| A01 item 1.01, 5 sessions, short, NOT easy to borrow | validation | 196 | 3.43% | 2.73% | 3.43% | 3.07% |
| A01 item 1.01, 20 sessions, short, NOT easy to borrow | train | 317 | 2.62% | 4.98% | 4.36% | 6.54% |
| A01 item 1.01, 20 sessions, short, NOT easy to borrow | validation | 155 | 9.79% | 8.32% | 10.24% | 9.01% |
| A02 item 1.02, 5 sessions, short, NOT easy to borrow | train | 26 | 2.44% | 1.68% | 3.13% | 3.46% |
| A02 item 1.02, 5 sessions, short, NOT easy to borrow | validation | 16 | 0.29% | 0.19% | 0.56% | -0.21% |
| A02 item 1.02, 20 sessions, short, NOT easy to borrow | train | 25 | 1.67% | 4.30% | 3.57% | 5.26% |
| A02 item 1.02, 20 sessions, short, NOT easy to borrow | validation | 16 | -1.62% | 1.86% | -0.59% | 2.41% |
| A03 item 2.01, 5 sessions, short, NOT easy to borrow | train | 43 | 1.85% | 0.54% | 2.12% | 1.55% |
| A03 item 2.01, 5 sessions, short, NOT easy to borrow | validation | 10 | 9.99% | 9.06% | 8.29% | 5.75% |
| A03 item 2.01, 20 sessions, short, NOT easy to borrow | train | 41 | 2.10% | 6.21% | 4.34% | 8.65% |
| A03 item 2.01, 20 sessions, short, NOT easy to borrow | validation | 10 | 15.96% | 18.05% | 14.43% | 12.48% |
| A04 item 2.03, 5 sessions, short, NOT easy to borrow | train | 119 | -0.43% | -0.54% | 0.39% | -0.17% |
| A04 item 2.03, 5 sessions, short, NOT easy to borrow | validation | 67 | 3.88% | 0.94% | 4.11% | 0.87% |
| A04 item 2.03, 20 sessions, short, NOT easy to borrow | train | 99 | -0.73% | -1.49% | 1.25% | 0.11% |
| A04 item 2.03, 20 sessions, short, NOT easy to borrow | validation | 58 | 6.43% | 1.55% | 8.18% | 3.00% |
| A05 item 2.05, 5 sessions, short, NOT easy to borrow | train | 5 | 1.13% | -0.46% | 2.00% | -0.11% |
| A05 item 2.05, 5 sessions, short, NOT easy to borrow | validation | 2 | -3.41% | -3.41% | -2.30% | -2.30% |
| A05 item 2.05, 20 sessions, short, NOT easy to borrow | train | 4 | 7.57% | 5.17% | 7.44% | 6.47% |
| A05 item 2.05, 20 sessions, short, NOT easy to borrow | validation | 2 | 5.39% | 5.39% | 7.81% | 7.81% |
| A06 item 2.06, 5 sessions, short, NOT easy to borrow | train | 1 | 1.27% | 1.27% | 5.76% | 5.76% |
| A06 item 2.06, 5 sessions, short, NOT easy to borrow | validation | 1 | 19.90% | 19.90% | 11.48% | 11.48% |
| A06 item 2.06, 20 sessions, short, NOT easy to borrow | train | 1 | 24.02% | 24.02% | 23.18% | 23.18% |
| A06 item 2.06, 20 sessions, short, NOT easy to borrow | validation | 1 | 24.01% | 24.01% | 16.13% | 16.13% |
| A07 item 3.02, 5 sessions, short, NOT easy to borrow | train | 113 | 3.93% | 2.23% | 4.61% | 2.84% |
| A07 item 3.02, 5 sessions, short, NOT easy to borrow | validation | 92 | 6.23% | 8.40% | 6.12% | 8.19% |
| A07 item 3.02, 20 sessions, short, NOT easy to borrow | train | 97 | 9.38% | 11.23% | 11.52% | 12.31% |
| A07 item 3.02, 20 sessions, short, NOT easy to borrow | validation | 78 | 16.36% | 24.12% | 16.40% | 22.66% |
| A08 item 4.01, 5 sessions, short, NOT easy to borrow | train | 10 | -29.22% | 5.62% | -29.09% | 5.17% |
| A08 item 4.01, 5 sessions, short, NOT easy to borrow | validation | 5 | -7.05% | 9.94% | -7.46% | 12.37% |
| A08 item 4.01, 20 sessions, short, NOT easy to borrow | train | 10 | 4.43% | 5.66% | 5.21% | 7.84% |
| A08 item 4.01, 20 sessions, short, NOT easy to borrow | validation | 5 | 12.89% | 35.88% | 13.23% | 26.11% |
| A09 item 4.02, 5 sessions, short, NOT easy to borrow | train | 5 | 6.02% | 2.02% | 7.16% | 3.80% |
| A09 item 4.02, 5 sessions, short, NOT easy to borrow | validation | 4 | 7.48% | 23.22% | 8.59% | 23.73% |
| A09 item 4.02, 20 sessions, short, NOT easy to borrow | train | 5 | 2.36% | 12.54% | 3.59% | 12.52% |
| A09 item 4.02, 20 sessions, short, NOT easy to borrow | validation | 4 | 28.40% | 42.14% | 30.12% | 44.57% |
| A10 item 5.02, 5 sessions, short, NOT easy to borrow | train | 276 | 0.53% | 0.45% | 0.85% | 0.75% |
| A10 item 5.02, 5 sessions, short, NOT easy to borrow | validation | 148 | 2.60% | 1.15% | 2.84% | 1.60% |
| A10 item 5.02, 20 sessions, short, NOT easy to borrow | train | 241 | 2.65% | 3.24% | 3.91% | 4.26% |
| A10 item 5.02, 20 sessions, short, NOT easy to borrow | validation | 133 | 4.94% | 4.48% | 5.13% | 5.47% |
| A11 item 7.01, 5 sessions, short, NOT easy to borrow | train | 157 | 0.57% | 2.19% | 1.09% | 3.14% |
| A11 item 7.01, 5 sessions, short, NOT easy to borrow | validation | 113 | 0.92% | 2.53% | 1.08% | 2.89% |
| A11 item 7.01, 20 sessions, short, NOT easy to borrow | train | 117 | 1.47% | 4.15% | 3.31% | 5.29% |
| A11 item 7.01, 20 sessions, short, NOT easy to borrow | validation | 86 | 5.00% | 6.61% | 5.33% | 6.82% |
| A12 item 8.01, 5 sessions, short, NOT easy to borrow | train | 318 | 0.62% | 1.26% | 1.26% | 1.78% |
| A12 item 8.01, 5 sessions, short, NOT easy to borrow | validation | 128 | 5.65% | 5.57% | 6.03% | 5.22% |
| A12 item 8.01, 20 sessions, short, NOT easy to borrow | train | 244 | 4.93% | 5.48% | 7.06% | 8.14% |
| A12 item 8.01, 20 sessions, short, NOT easy to borrow | validation | 105 | 7.19% | 10.94% | 8.16% | 11.12% |


### B0 Signals of part B

| Period | Signals | Group F | Group E | Group X | Up | Down |
|---|---|---|---|---|---|---|
| Train | 29,796 | 1,712 | 5,780 | 22,304 | 15,578 | 14,218 |
| Validation | 21,483 | 1,077 | 4,646 | 15,760 | 10,911 | 10,572 |


### B1 The 8 cells of part B

| Cell | Period | Trades | Names | Months | Truncated | Mean plain | Median plain | Mean excess | Median excess | Winners | t (monthly) | Worst | 15% against | Random mean | Random median | Mean less 10 weeks | Median less 10 weeks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B follow group F, 5 sessions, long | train | 913 | 610 | 70 | 0 | -0.44% | -0.03% | -1.02% | -0.72% | 49.6% | -2.74 | -70.9% | 9.7% | -0.08% | -0.23% | -1.13% | -0.94% |
| B follow group F, 5 sessions, long | validation | 510 | 392 | 36 | 2 | -0.15% | -0.66% | -0.28% | -0.88% | 46.1% | -0.35 | -57.8% | 12.0% | -0.32% | -0.34% | -0.47% | -0.98% |
| B follow group F, 5 sessions, short | train | 732 | 477 | 70 | 0 | -0.19% | -0.56% | -0.02% | -0.11% | 45.6% | -0.90 | -45.4% | 5.3% | -0.12% | -0.05% | -0.12% | -0.17% |
| B follow group F, 5 sessions, short | validation | 530 | 383 | 36 | 2 | 0.07% | 0.48% | 0.42% | 1.02% | 53.2% | 0.14 | -43.9% | 6.0% | 0.11% | 0.18% | -0.48% | 0.46% |
| B fade group X, 5 sessions, long | train | 10,593 | 1794 | 70 | 0 | 0.42% | 0.39% | 0.17% | -0.02% | 51.9% | 0.83 | -85.9% | 8.7% | -0.09% | -0.17% | 0.32% | -0.03% |
| B fade group X, 5 sessions, long | validation | 7,682 | 1570 | 36 | 20 | 0.45% | 0.26% | 0.08% | -0.11% | 51.4% | 0.51 | -85.1% | 6.2% | -0.16% | -0.22% | 0.11% | -0.09% |
| B fade group X, 5 sessions, short | train | 10,813 | 1608 | 70 | 0 | -0.19% | -0.20% | 0.46% | 0.59% | 48.8% | 1.51 | -116.2% | 6.4% | -0.22% | -0.04% | 0.40% | 0.61% |
| B fade group X, 5 sessions, short | validation | 7,615 | 1381 | 36 | 33 | 0.27% | 0.25% | 0.40% | 0.59% | 51.5% | 2.38 | -133.8% | 6.3% | 0.04% | 0.05% | 0.60% | 0.78% |
| B follow group F, 10 sessions, long | train | 913 | 610 | 70 | 0 | 0.19% | 0.68% | -0.90% | -0.51% | 53.3% | -2.11 | -79.8% | 16.0% | -0.03% | -0.29% | -1.59% | -0.99% |
| B follow group F, 10 sessions, long | validation | 510 | 392 | 36 | 10 | -0.49% | -0.86% | -0.90% | -0.96% | 44.9% | -1.91 | -78.7% | 17.5% | -0.46% | -0.49% | -1.22% | -0.82% |
| B follow group F, 10 sessions, short | train | 732 | 477 | 70 | 0 | -0.79% | -0.84% | -0.26% | 0.01% | 46.0% | -0.51 | -59.3% | 12.7% | -0.22% | -0.06% | -0.28% | 0.10% |
| B follow group F, 10 sessions, short | validation | 530 | 383 | 36 | 7 | 0.62% | 0.97% | 0.89% | 1.17% | 54.3% | 0.65 | -107.9% | 11.9% | 0.11% | 0.19% | 0.12% | 1.00% |
| B fade group X, 10 sessions, long | train | 10,593 | 1794 | 70 | 0 | 1.13% | 1.04% | 0.25% | -0.20% | 54.2% | 0.76 | -86.7% | 16.2% | -0.02% | -0.25% | 0.36% | -0.19% |
| B fade group X, 10 sessions, long | validation | 7,682 | 1570 | 36 | 79 | 0.64% | 0.07% | 0.10% | -0.42% | 50.3% | 0.22 | -88.5% | 14.1% | -0.25% | -0.36% | 0.13% | -0.45% |
| B fade group X, 10 sessions, short | train | 10,813 | 1608 | 70 | 0 | -1.05% | -0.71% | 0.22% | 0.82% | 47.1% | 0.97 | -896.9% | 14.6% | -0.28% | 0.03% | 0.25% | 0.77% |
| B fade group X, 10 sessions, short | validation | 7,615 | 1381 | 36 | 68 | -0.13% | 0.10% | 0.14% | 0.60% | 50.4% | 1.38 | -147.6% | 13.0% | -0.01% | 0.11% | 0.62% | 1.00% |


### B2 Pass mark, part B

| Cell | 1 counts | 2 train above zero | 3 train t of 3.0 | 4 train beats random | 5 train without 10 weeks | 6 validation above zero | 7 validation beats random | 8 validation without 10 weeks | 9 beats the other group, t of 2.0 | Other group mean (train) | t of monthly differences | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B follow group F, 5 sessions, long | pass | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | -0.72% | -1.38 (70 months) | fail |
| B follow group F, 5 sessions, short | pass | FAIL | FAIL | FAIL | FAIL | pass | pass | pass | FAIL | -0.35% | 0.15 (70 months) | fail |
| B fade group X, 5 sessions, long | pass | FAIL | FAIL | pass | FAIL | FAIL | pass | FAIL | FAIL | -0.34% | 0.35 (70 months) | fail |
| B fade group X, 5 sessions, short | pass | pass | FAIL | pass | pass | pass | pass | pass | FAIL | -0.06% | -0.06 (70 months) | fail |
| B follow group F, 10 sessions, long | pass | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | -0.60% | -1.02 (70 months) | fail |
| B follow group F, 10 sessions, short | pass | FAIL | FAIL | FAIL | pass | pass | pass | pass | FAIL | -0.52% | 0.65 (70 months) | fail |
| B fade group X, 10 sessions, long | pass | FAIL | FAIL | pass | FAIL | FAIL | FAIL | FAIL | FAIL | -0.32% | 1.06 (70 months) | fail |
| B fade group X, 10 sessions, short | pass | pass | FAIL | pass | pass | pass | pass | pass | FAIL | -0.33% | -0.28 (70 months) | fail |


### B3 For information: mirror trades and group E (earnings filings)

| Cell | Period | Trades | Names | Months | Truncated | Mean plain | Median plain | Mean excess | Median excess | Winners | t (monthly) | Worst | 15% against | Random mean | Random median | Mean less 10 weeks | Median less 10 weeks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B fade group F, 5 sessions, long (information) | train | 799 | 522 | 70 | 0 | -0.12% | 0.26% | -0.34% | -0.16% | 51.3% | 0.09 | -52.4% | 9.0% | -0.29% | -0.23% | -0.16% | -0.09% |
| B fade group F, 5 sessions, long (information) | validation | 567 | 408 | 36 | 2 | -0.37% | -0.68% | -0.68% | -1.29% | 45.3% | -0.65 | -53.2% | 6.5% | -0.23% | -0.31% | 0.10% | -0.82% |
| B fade group F, 5 sessions, short (information) | train | 812 | 535 | 70 | 0 | -0.69% | -0.34% | -0.06% | 0.34% | 47.5% | 0.76 | -127.3% | 8.0% | -0.19% | -0.00% | 0.06% | 0.41% |
| B fade group F, 5 sessions, short (information) | validation | 452 | 348 | 36 | 0 | -0.05% | 0.39% | 0.05% | 0.65% | 52.9% | -0.26 | -47.6% | 8.6% | 0.16% | 0.17% | -0.05% | 0.59% |
| B follow group X, 5 sessions, long (information) | train | 11,711 | 1827 | 70 | 0 | -0.08% | -0.14% | -0.72% | -0.88% | 49.2% | -2.95 | -82.2% | 7.4% | 0.04% | -0.20% | -0.66% | -0.90% |
| B follow group X, 5 sessions, long (information) | validation | 8,078 | 1526 | 36 | 43 | -0.66% | -0.59% | -0.76% | -0.93% | 46.3% | -4.01 | -93.5% | 6.9% | -0.28% | -0.26% | -0.98% | -1.10% |
| B follow group X, 5 sessions, short (information) | train | 9,770 | 1609 | 70 | 0 | -0.59% | -0.69% | -0.35% | -0.26% | 46.4% | -1.90 | -175.6% | 7.2% | -0.10% | -0.05% | -0.51% | -0.24% |
| B follow group X, 5 sessions, short (information) | validation | 7,190 | 1444 | 36 | 17 | -0.83% | -0.53% | -0.46% | -0.14% | 46.6% | -2.16 | -255.9% | 7.0% | -0.06% | 0.03% | -0.51% | -0.17% |
| B follow group E, 5 sessions, long (information) | train | 2,954 | 993 | 70 | 0 | -0.02% | -0.02% | -0.24% | -0.33% | 49.8% | -0.63 | -33.5% | 1.5% | -0.23% | -0.22% | -0.18% | -0.29% |
| B follow group E, 5 sessions, long (information) | validation | 2,323 | 1056 | 36 | 0 | 0.37% | 0.44% | -0.08% | -0.10% | 53.0% | -1.11 | -36.6% | 2.1% | -0.26% | -0.25% | 0.03% | -0.02% |
| B follow group E, 5 sessions, short (information) | train | 2,770 | 966 | 70 | 0 | -0.01% | 0.05% | 0.09% | 0.11% | 50.5% | 0.45 | -43.7% | 1.6% | -0.02% | -0.05% | 0.07% | 0.09% |
| B follow group E, 5 sessions, short (information) | validation | 2,278 | 1028 | 36 | 0 | -0.38% | -0.34% | 0.10% | 0.23% | 46.9% | 0.93 | -39.9% | 2.2% | -0.01% | -0.00% | 0.19% | 0.26% |
| B fade group E, 5 sessions, long (information) | train | 2,826 | 992 | 70 | 0 | -0.19% | -0.25% | -0.29% | -0.31% | 47.8% | -1.56 | -44.3% | 1.6% | -0.16% | -0.20% | -0.32% | -0.35% |
| B fade group E, 5 sessions, long (information) | validation | 2,323 | 1049 | 36 | 0 | 0.19% | 0.17% | -0.28% | -0.39% | 51.3% | -1.80 | -34.5% | 2.1% | -0.18% | -0.25% | -0.38% | -0.46% |
| B fade group E, 5 sessions, short (information) | train | 2,911 | 971 | 70 | 0 | -0.17% | -0.18% | 0.05% | 0.11% | 48.1% | -0.39 | -31.5% | 1.9% | -0.02% | 0.00% | -0.02% | 0.07% |
| B fade group E, 5 sessions, short (information) | validation | 2,299 | 1039 | 36 | 0 | -0.64% | -0.66% | -0.18% | -0.11% | 45.0% | -0.51 | -34.1% | 2.7% | 0.06% | 0.12% | -0.20% | -0.15% |
| B fade group F, 10 sessions, long (information) | train | 799 | 522 | 70 | 0 | 0.28% | 0.36% | -0.32% | -0.57% | 51.6% | -0.58 | -68.2% | 14.5% | -0.04% | -0.24% | -0.32% | -0.67% |
| B fade group F, 10 sessions, long (information) | validation | 567 | 408 | 36 | 8 | -1.03% | -1.47% | -1.32% | -1.52% | 43.7% | -1.26 | -60.5% | 16.4% | -0.14% | -0.32% | -0.58% | -1.34% |
| B fade group F, 10 sessions, short (information) | train | 812 | 535 | 70 | 0 | -1.43% | -1.16% | -0.33% | 0.06% | 43.7% | 0.79 | -120.5% | 16.4% | -0.25% | -0.04% | 0.06% | 0.31% |
| B fade group F, 10 sessions, short (information) | validation | 452 | 348 | 36 | 6 | 0.11% | 0.48% | 0.58% | 0.56% | 53.1% | 1.24 | -78.4% | 15.0% | 0.21% | 0.35% | 0.59% | 0.45% |
| B follow group X, 10 sessions, long (information) | train | 11,711 | 1827 | 70 | 0 | 0.64% | 0.27% | -0.60% | -1.22% | 51.1% | -2.05 | -88.9% | 14.7% | 0.08% | -0.28% | -0.67% | -1.19% |
| B follow group X, 10 sessions, long (information) | validation | 8,078 | 1526 | 36 | 83 | -0.42% | -0.50% | -0.67% | -1.03% | 47.5% | -2.82 | -97.0% | 14.9% | -0.31% | -0.36% | -1.19% | -1.42% |
| B follow group X, 10 sessions, short (information) | train | 9,770 | 1609 | 70 | 0 | -1.39% | -1.43% | -0.52% | -0.13% | 44.2% | -1.61 | -544.7% | 16.7% | -0.17% | 0.02% | -0.65% | -0.15% |
| B follow group X, 10 sessions, short (information) | validation | 7,190 | 1444 | 36 | 72 | -1.09% | -0.42% | -0.56% | 0.09% | 48.3% | -1.50 | -480.0% | 15.8% | 0.01% | 0.15% | -0.61% | 0.13% |
| B follow group E, 10 sessions, long (information) | train | 2,954 | 993 | 70 | 0 | 0.21% | 0.39% | -0.23% | -0.27% | 52.2% | -0.06 | -44.7% | 4.3% | -0.30% | -0.31% | -0.16% | -0.19% |
| B follow group E, 10 sessions, long (information) | validation | 2,323 | 1056 | 36 | 4 | 0.68% | 0.77% | -0.17% | -0.21% | 53.8% | -1.17 | -44.2% | 4.7% | -0.54% | -0.59% | -0.04% | -0.13% |
| B follow group E, 10 sessions, short (information) | train | 2,770 | 966 | 70 | 0 | 0.25% | 0.13% | 0.46% | 0.60% | 50.8% | 1.39 | -68.3% | 4.4% | 0.12% | 0.13% | 0.41% | 0.60% |
| B follow group E, 10 sessions, short (information) | validation | 2,278 | 1028 | 36 | 3 | -0.71% | -0.64% | 0.26% | 0.34% | 46.2% | 1.41 | -88.3% | 5.9% | 0.18% | 0.35% | 0.41% | 0.38% |
| B fade group E, 10 sessions, long (information) | train | 2,826 | 992 | 70 | 0 | -0.47% | -0.32% | -0.67% | -0.78% | 48.2% | -2.21 | -79.3% | 5.3% | -0.42% | -0.33% | -0.71% | -0.86% |
| B fade group E, 10 sessions, long (information) | validation | 2,323 | 1049 | 36 | 3 | 0.45% | 0.43% | -0.51% | -0.56% | 52.3% | -2.09 | -53.4% | 4.8% | -0.39% | -0.55% | -0.67% | -0.59% |
| B fade group E, 10 sessions, short (information) | train | 2,911 | 971 | 70 | 0 | -0.45% | -0.61% | -0.01% | 0.05% | 46.2% | -0.93 | -54.3% | 4.4% | 0.11% | 0.12% | -0.13% | -0.06% |
| B fade group E, 10 sessions, short (information) | validation | 2,299 | 1039 | 36 | 4 | -0.96% | -1.00% | -0.11% | -0.00% | 44.9% | -0.00 | -75.0% | 6.2% | 0.22% | 0.29% | -0.26% | -0.09% |


### B4 For information: short legs on names that are not easy to borrow

| Cell | Period | Trades | Mean plain | Median plain | Mean excess | Median excess |
|---|---|---|---|---|---|---|
| B follow group F, 5 sessions, short, NOT easy to borrow | train | 67 | 1.10% | 2.32% | 1.90% | 2.45% |
| B follow group F, 5 sessions, short, NOT easy to borrow | validation | 37 | 1.55% | 0.26% | 1.37% | 1.42% |
| B fade group X, 5 sessions, short, NOT easy to borrow | train | 898 | 0.74% | 2.62% | 1.28% | 3.24% |
| B fade group X, 5 sessions, short, NOT easy to borrow | validation | 463 | 3.56% | 4.20% | 3.26% | 4.26% |
| B follow group F, 10 sessions, short, NOT easy to borrow | train | 67 | 2.99% | 4.17% | 4.29% | 4.97% |
| B follow group F, 10 sessions, short, NOT easy to borrow | validation | 37 | 3.92% | 7.65% | 4.37% | 5.97% |
| B fade group X, 10 sessions, short, NOT easy to borrow | train | 898 | 1.67% | 4.11% | 2.62% | 5.17% |
| B fade group X, 10 sessions, short, NOT easy to borrow | validation | 463 | 6.03% | 7.80% | 5.92% | 7.91% |


### C1 For information: every cell by liquidity tier (train and validation together)

| Cell | Tier | Trades | Mean excess | Median excess |
|---|---|---|---|---|
| A01 item 1.01, 5 sessions, long | 25-100M | 6,450 | -0.43% | -0.40% |
| A01 item 1.01, 5 sessions, long | 100M-1B | 5,709 | -0.24% | -0.30% |
| A01 item 1.01, 5 sessions, long | >1B | 316 | -0.40% | -0.45% |
| A01 item 1.01, 5 sessions, short | 25-100M | 6,005 | 0.06% | 0.15% |
| A01 item 1.01, 5 sessions, short | 100M-1B | 5,587 | 0.01% | 0.08% |
| A01 item 1.01, 5 sessions, short | >1B | 310 | 0.18% | 0.25% |
| A01 item 1.01, 20 sessions, long | 25-100M | 5,645 | -1.05% | -1.05% |
| A01 item 1.01, 20 sessions, long | 100M-1B | 4,827 | -0.44% | -0.61% |
| A01 item 1.01, 20 sessions, long | >1B | 256 | -1.65% | -2.23% |
| A01 item 1.01, 20 sessions, short | 25-100M | 5,278 | 0.44% | 0.60% |
| A01 item 1.01, 20 sessions, short | 100M-1B | 4,728 | 0.13% | 0.39% |
| A01 item 1.01, 20 sessions, short | >1B | 250 | 1.71% | 2.05% |
| A02 item 1.02, 5 sessions, long | 25-100M | 633 | -0.83% | -0.86% |
| A02 item 1.02, 5 sessions, long | 100M-1B | 656 | -0.57% | -0.20% |
| A02 item 1.02, 5 sessions, long | >1B | 56 | 0.46% | 0.41% |
| A02 item 1.02, 5 sessions, short | 25-100M | 597 | 0.54% | 0.60% |
| A02 item 1.02, 5 sessions, short | 100M-1B | 650 | 0.36% | 0.00% |
| A02 item 1.02, 5 sessions, short | >1B | 56 | -0.66% | -0.61% |
| A02 item 1.02, 20 sessions, long | 25-100M | 619 | -2.10% | -2.00% |
| A02 item 1.02, 20 sessions, long | 100M-1B | 637 | -0.41% | -0.27% |
| A02 item 1.02, 20 sessions, long | >1B | 56 | 0.13% | -0.97% |
| A02 item 1.02, 20 sessions, short | 25-100M | 584 | 1.83% | 1.77% |
| A02 item 1.02, 20 sessions, short | 100M-1B | 631 | 0.26% | 0.07% |
| A02 item 1.02, 20 sessions, short | >1B | 56 | -0.33% | 0.77% |
| A03 item 2.01, 5 sessions, long | 25-100M | 687 | -0.58% | -0.20% |
| A03 item 2.01, 5 sessions, long | 100M-1B | 540 | -0.74% | -0.39% |
| A03 item 2.01, 5 sessions, long | >1B | 33 | -1.39% | -0.84% |
| A03 item 2.01, 5 sessions, short | 25-100M | 644 | 0.27% | -0.01% |
| A03 item 2.01, 5 sessions, short | 100M-1B | 530 | 0.38% | 0.10% |
| A03 item 2.01, 5 sessions, short | >1B | 33 | 1.19% | 0.64% |
| A03 item 2.01, 20 sessions, long | 25-100M | 672 | -0.89% | -0.66% |
| A03 item 2.01, 20 sessions, long | 100M-1B | 531 | -1.25% | -0.64% |
| A03 item 2.01, 20 sessions, long | >1B | 33 | 0.91% | 0.16% |
| A03 item 2.01, 20 sessions, short | 25-100M | 631 | 0.31% | 0.36% |
| A03 item 2.01, 20 sessions, short | 100M-1B | 521 | 0.96% | 0.41% |
| A03 item 2.01, 20 sessions, short | >1B | 33 | -1.11% | -0.36% |
| A04 item 2.03, 5 sessions, long | 25-100M | 3,567 | -0.33% | -0.40% |
| A04 item 2.03, 5 sessions, long | 100M-1B | 3,576 | -0.19% | -0.19% |
| A04 item 2.03, 5 sessions, long | >1B | 194 | 0.81% | -0.29% |
| A04 item 2.03, 5 sessions, short | 25-100M | 3,418 | 0.07% | 0.20% |
| A04 item 2.03, 5 sessions, short | 100M-1B | 3,542 | -0.03% | -0.01% |
| A04 item 2.03, 5 sessions, short | >1B | 191 | -1.08% | 0.05% |
| A04 item 2.03, 20 sessions, long | 25-100M | 3,253 | -0.85% | -0.98% |
| A04 item 2.03, 20 sessions, long | 100M-1B | 3,205 | -0.30% | -0.41% |
| A04 item 2.03, 20 sessions, long | >1B | 170 | -0.34% | -2.18% |
| A04 item 2.03, 20 sessions, short | 25-100M | 3,128 | 0.48% | 0.75% |
| A04 item 2.03, 20 sessions, short | 100M-1B | 3,176 | 0.11% | 0.21% |
| A04 item 2.03, 20 sessions, short | >1B | 167 | 0.08% | 2.02% |
| A05 item 2.05, 5 sessions, long | 25-100M | 155 | 0.28% | 0.13% |
| A05 item 2.05, 5 sessions, long | 100M-1B | 157 | -0.97% | -0.68% |
| A05 item 2.05, 5 sessions, long | >1B | 11 | -1.91% | -2.05% |
| A05 item 2.05, 5 sessions, short | 25-100M | 150 | -0.50% | -0.32% |
| A05 item 2.05, 5 sessions, short | 100M-1B | 155 | 0.74% | 0.48% |
| A05 item 2.05, 5 sessions, short | >1B | 11 | 1.71% | 1.85% |
| A05 item 2.05, 20 sessions, long | 25-100M | 153 | 0.11% | -1.06% |
| A05 item 2.05, 20 sessions, long | 100M-1B | 156 | -1.10% | -1.42% |
| A05 item 2.05, 20 sessions, long | >1B | 11 | 1.08% | -1.14% |
| A05 item 2.05, 20 sessions, short | 25-100M | 149 | -0.43% | 0.86% |
| A05 item 2.05, 20 sessions, short | 100M-1B | 154 | 0.72% | 1.04% |
| A05 item 2.05, 20 sessions, short | >1B | 11 | -1.28% | 0.94% |
| A06 item 2.06, 5 sessions, long | 25-100M | 55 | -2.09% | -1.61% |
| A06 item 2.06, 5 sessions, long | 100M-1B | 89 | -0.67% | -0.81% |
| A06 item 2.06, 5 sessions, long | >1B | 4 | 4.67% | 1.82% |
| A06 item 2.06, 5 sessions, short | 25-100M | 54 | 1.71% | 1.32% |
| A06 item 2.06, 5 sessions, short | 100M-1B | 88 | 0.41% | 0.56% |
| A06 item 2.06, 5 sessions, short | >1B | 4 | -4.87% | -2.02% |
| A06 item 2.06, 20 sessions, long | 25-100M | 55 | -2.63% | -1.99% |
| A06 item 2.06, 20 sessions, long | 100M-1B | 88 | -1.39% | -0.98% |
| A06 item 2.06, 20 sessions, long | >1B | 4 | 6.11% | 1.69% |
| A06 item 2.06, 20 sessions, short | 25-100M | 54 | 2.17% | 1.79% |
| A06 item 2.06, 20 sessions, short | 100M-1B | 87 | 0.94% | 0.70% |
| A06 item 2.06, 20 sessions, short | >1B | 4 | -6.31% | -1.89% |
| A07 item 3.02, 5 sessions, long | 25-100M | 806 | -1.63% | -0.76% |
| A07 item 3.02, 5 sessions, long | 100M-1B | 600 | -0.37% | -0.75% |
| A07 item 3.02, 5 sessions, long | >1B | 70 | 2.33% | -0.55% |
| A07 item 3.02, 5 sessions, short | 25-100M | 656 | 0.26% | 0.02% |
| A07 item 3.02, 5 sessions, short | 100M-1B | 549 | 0.02% | 0.19% |
| A07 item 3.02, 5 sessions, short | >1B | 66 | -2.74% | 0.35% |
| A07 item 3.02, 20 sessions, long | 25-100M | 733 | -3.67% | -1.85% |
| A07 item 3.02, 20 sessions, long | 100M-1B | 535 | -1.17% | -1.68% |
| A07 item 3.02, 20 sessions, long | >1B | 62 | -0.84% | -1.88% |
| A07 item 3.02, 20 sessions, short | 25-100M | 603 | 0.91% | 0.57% |
| A07 item 3.02, 20 sessions, short | 100M-1B | 494 | 0.33% | 1.01% |
| A07 item 3.02, 20 sessions, short | >1B | 58 | -0.07% | 1.68% |
| A08 item 4.01, 5 sessions, long | 25-100M | 124 | 0.43% | -1.74% |
| A08 item 4.01, 5 sessions, long | 100M-1B | 64 | -0.60% | -1.01% |
| A08 item 4.01, 5 sessions, long | >1B | 2 | -2.71% | -2.71% |
| A08 item 4.01, 5 sessions, short | 25-100M | 113 | 2.48% | 1.49% |
| A08 item 4.01, 5 sessions, short | 100M-1B | 60 | -0.07% | 0.44% |
| A08 item 4.01, 5 sessions, short | >1B | 2 | 2.51% | 2.51% |
| A08 item 4.01, 20 sessions, long | 25-100M | 121 | -2.48% | -4.00% |
| A08 item 4.01, 20 sessions, long | 100M-1B | 62 | -2.99% | -1.11% |
| A08 item 4.01, 20 sessions, long | >1B | 1 | -2.22% | -2.22% |
| A08 item 4.01, 20 sessions, short | 25-100M | 110 | 1.91% | 3.67% |
| A08 item 4.01, 20 sessions, short | 100M-1B | 58 | 2.08% | 0.59% |
| A08 item 4.01, 20 sessions, short | >1B | 1 | 2.02% | 2.02% |
| A09 item 4.02, 5 sessions, long | 25-100M | 31 | -1.64% | -0.58% |
| A09 item 4.02, 5 sessions, long | 100M-1B | 18 | -7.22% | -4.88% |
| A09 item 4.02, 5 sessions, long | >1B | 1 | 0.82% | 0.82% |
| A09 item 4.02, 5 sessions, short | 25-100M | 25 | -0.26% | -0.39% |
| A09 item 4.02, 5 sessions, short | 100M-1B | 15 | 7.15% | 5.56% |
| A09 item 4.02, 5 sessions, short | >1B | 1 | -1.02% | -1.02% |
| A09 item 4.02, 20 sessions, long | 25-100M | 31 | -5.51% | -5.29% |
| A09 item 4.02, 20 sessions, long | 100M-1B | 17 | -0.43% | -2.42% |
| A09 item 4.02, 20 sessions, long | >1B | 1 | -27.33% | -27.33% |
| A09 item 4.02, 20 sessions, short | 25-100M | 25 | 0.60% | 3.63% |
| A09 item 4.02, 20 sessions, short | 100M-1B | 14 | 1.09% | 2.50% |
| A09 item 4.02, 20 sessions, short | >1B | 1 | 27.13% | 27.13% |
| A10 item 5.02, 5 sessions, long | 25-100M | 9,352 | -0.41% | -0.40% |
| A10 item 5.02, 5 sessions, long | 100M-1B | 9,306 | -0.27% | -0.24% |
| A10 item 5.02, 5 sessions, long | >1B | 823 | 0.37% | -0.14% |
| A10 item 5.02, 5 sessions, short | 25-100M | 9,031 | 0.16% | 0.17% |
| A10 item 5.02, 5 sessions, short | 100M-1B | 9,208 | 0.05% | 0.04% |
| A10 item 5.02, 5 sessions, short | >1B | 818 | -0.59% | -0.07% |
| A10 item 5.02, 20 sessions, long | 25-100M | 8,364 | -0.74% | -0.99% |
| A10 item 5.02, 20 sessions, long | 100M-1B | 8,109 | -0.60% | -0.46% |
| A10 item 5.02, 20 sessions, long | >1B | 700 | 0.89% | 0.25% |
| A10 item 5.02, 20 sessions, short | 25-100M | 8,077 | 0.43% | 0.71% |
| A10 item 5.02, 20 sessions, short | 100M-1B | 8,026 | 0.33% | 0.23% |
| A10 item 5.02, 20 sessions, short | >1B | 696 | -1.07% | -0.45% |
| A11 item 7.01, 5 sessions, long | 25-100M | 5,897 | -0.14% | -0.24% |
| A11 item 7.01, 5 sessions, long | 100M-1B | 6,279 | -0.04% | -0.15% |
| A11 item 7.01, 5 sessions, long | >1B | 378 | 0.12% | -0.05% |
| A11 item 7.01, 5 sessions, short | 25-100M | 5,676 | -0.08% | 0.00% |
| A11 item 7.01, 5 sessions, short | 100M-1B | 6,231 | -0.20% | -0.07% |
| A11 item 7.01, 5 sessions, short | >1B | 377 | -0.31% | -0.15% |
| A11 item 7.01, 20 sessions, long | 25-100M | 5,037 | -0.58% | -0.84% |
| A11 item 7.01, 20 sessions, long | 100M-1B | 5,026 | -0.26% | -0.45% |
| A11 item 7.01, 20 sessions, long | >1B | 302 | -0.03% | -0.45% |
| A11 item 7.01, 20 sessions, short | 25-100M | 4,867 | 0.22% | 0.56% |
| A11 item 7.01, 20 sessions, short | 100M-1B | 4,994 | 0.03% | 0.23% |
| A11 item 7.01, 20 sessions, short | >1B | 301 | 0.15% | 0.26% |
| A12 item 8.01, 5 sessions, long | 25-100M | 6,442 | -0.31% | -0.29% |
| A12 item 8.01, 5 sessions, long | 100M-1B | 7,276 | -0.22% | -0.17% |
| A12 item 8.01, 5 sessions, long | >1B | 863 | -0.34% | -0.44% |
| A12 item 8.01, 5 sessions, short | 25-100M | 6,115 | -0.01% | 0.05% |
| A12 item 8.01, 5 sessions, short | 100M-1B | 7,167 | -0.02% | -0.04% |
| A12 item 8.01, 5 sessions, short | >1B | 853 | 0.06% | 0.22% |
| A12 item 8.01, 20 sessions, long | 25-100M | 5,489 | -0.82% | -0.90% |
| A12 item 8.01, 20 sessions, long | 100M-1B | 5,809 | -0.67% | -0.64% |
| A12 item 8.01, 20 sessions, long | >1B | 651 | -0.68% | -0.78% |
| A12 item 8.01, 20 sessions, short | 25-100M | 5,228 | 0.32% | 0.56% |
| A12 item 8.01, 20 sessions, short | 100M-1B | 5,728 | 0.34% | 0.39% |
| A12 item 8.01, 20 sessions, short | >1B | 644 | 0.43% | 0.57% |
| B follow group F, 5 sessions, long | 25-100M | 898 | -1.25% | -0.90% |
| B follow group F, 5 sessions, long | 100M-1B | 477 | 0.21% | -0.48% |
| B follow group F, 5 sessions, long | >1B | 48 | -1.18% | -2.32% |
| B follow group F, 5 sessions, short | 25-100M | 705 | -0.08% | 0.28% |
| B follow group F, 5 sessions, short | 100M-1B | 513 | 0.39% | 0.32% |
| B follow group F, 5 sessions, short | >1B | 44 | 1.55% | 1.46% |
| B fade group X, 5 sessions, long | 25-100M | 11,078 | 0.09% | -0.09% |
| B fade group X, 5 sessions, long | 100M-1B | 6,655 | 0.25% | -0.01% |
| B fade group X, 5 sessions, long | >1B | 542 | -0.48% | -0.09% |
| B fade group X, 5 sessions, short | 25-100M | 11,300 | 0.41% | 0.58% |
| B fade group X, 5 sessions, short | 100M-1B | 6,494 | 0.45% | 0.59% |
| B fade group X, 5 sessions, short | >1B | 634 | 0.65% | 0.97% |
| B follow group F, 10 sessions, long | 25-100M | 898 | -1.99% | -1.31% |
| B follow group F, 10 sessions, long | 100M-1B | 477 | 1.04% | 0.17% |
| B follow group F, 10 sessions, long | >1B | 48 | 0.15% | -1.09% |
| B follow group F, 10 sessions, short | 25-100M | 705 | -0.11% | 0.70% |
| B follow group F, 10 sessions, short | 100M-1B | 513 | 0.50% | 0.65% |
| B follow group F, 10 sessions, short | >1B | 44 | 2.23% | 1.28% |
| B fade group X, 10 sessions, long | 25-100M | 11,078 | 0.15% | -0.48% |
| B fade group X, 10 sessions, long | 100M-1B | 6,655 | 0.31% | -0.02% |
| B fade group X, 10 sessions, long | >1B | 542 | -0.63% | -0.37% |
| B fade group X, 10 sessions, short | 25-100M | 11,300 | 0.25% | 0.78% |
| B fade group X, 10 sessions, short | 100M-1B | 6,494 | 0.03% | 0.63% |
| B fade group X, 10 sessions, short | >1B | 634 | 0.57% | 0.93% |


### C2 For information: every cell by year of entry

| Cell | Year | Trades | Mean excess | Median excess |
|---|---|---|---|---|
| A01 item 1.01, 5 sessions, long | 2016 | 927 | -0.11% | 0.03% |
| A01 item 1.01, 5 sessions, long | 2017 | 1,211 | -0.24% | -0.23% |
| A01 item 1.01, 5 sessions, long | 2018 | 1,261 | -0.29% | -0.14% |
| A01 item 1.01, 5 sessions, long | 2019 | 1,303 | -0.29% | -0.27% |
| A01 item 1.01, 5 sessions, long | 2020 | 1,671 | 0.03% | -0.51% |
| A01 item 1.01, 5 sessions, long | 2021 | 2,031 | -0.43% | -0.39% |
| A01 item 1.01, 5 sessions, long | 2022 | 1,288 | -0.38% | -0.02% |
| A01 item 1.01, 5 sessions, long | 2023 | 1,238 | -0.78% | -0.55% |
| A01 item 1.01, 5 sessions, long | 2024 | 1,545 | -0.56% | -0.83% |
| A01 item 1.01, 5 sessions, short | 2016 | 920 | -0.07% | -0.19% |
| A01 item 1.01, 5 sessions, short | 2017 | 1,194 | 0.01% | 0.04% |
| A01 item 1.01, 5 sessions, short | 2018 | 1,231 | 0.04% | -0.06% |
| A01 item 1.01, 5 sessions, short | 2019 | 1,258 | -0.02% | 0.03% |
| A01 item 1.01, 5 sessions, short | 2020 | 1,577 | -0.31% | 0.20% |
| A01 item 1.01, 5 sessions, short | 2021 | 1,847 | 0.05% | 0.14% |
| A01 item 1.01, 5 sessions, short | 2022 | 1,234 | 0.00% | -0.20% |
| A01 item 1.01, 5 sessions, short | 2023 | 1,181 | 0.40% | 0.31% |
| A01 item 1.01, 5 sessions, short | 2024 | 1,460 | 0.25% | 0.61% |
| A01 item 1.01, 20 sessions, long | 2016 | 797 | 0.02% | 0.13% |
| A01 item 1.01, 20 sessions, long | 2017 | 1,031 | -0.43% | -0.07% |
| A01 item 1.01, 20 sessions, long | 2018 | 1,103 | -0.87% | -0.64% |
| A01 item 1.01, 20 sessions, long | 2019 | 1,121 | -0.60% | -0.58% |
| A01 item 1.01, 20 sessions, long | 2020 | 1,396 | 1.34% | -0.64% |
| A01 item 1.01, 20 sessions, long | 2021 | 1,734 | -1.79% | -1.88% |
| A01 item 1.01, 20 sessions, long | 2022 | 1,122 | -0.76% | 0.15% |
| A01 item 1.01, 20 sessions, long | 2023 | 1,085 | -2.10% | -1.76% |
| A01 item 1.01, 20 sessions, long | 2024 | 1,339 | -1.52% | -1.75% |
| A01 item 1.01, 20 sessions, short | 2016 | 790 | -0.18% | -0.29% |
| A01 item 1.01, 20 sessions, short | 2017 | 1,016 | 0.23% | -0.15% |
| A01 item 1.01, 20 sessions, short | 2018 | 1,078 | 0.55% | 0.43% |
| A01 item 1.01, 20 sessions, short | 2019 | 1,085 | 0.25% | 0.36% |
| A01 item 1.01, 20 sessions, short | 2020 | 1,317 | -1.23% | 0.34% |
| A01 item 1.01, 20 sessions, short | 2021 | 1,579 | 0.72% | 1.36% |
| A01 item 1.01, 20 sessions, short | 2022 | 1,080 | 0.19% | -0.44% |
| A01 item 1.01, 20 sessions, short | 2023 | 1,039 | 1.52% | 1.52% |
| A01 item 1.01, 20 sessions, short | 2024 | 1,272 | 0.85% | 1.30% |
| A02 item 1.02, 5 sessions, long | 2016 | 102 | -0.90% | -0.43% |
| A02 item 1.02, 5 sessions, long | 2017 | 124 | -0.57% | -0.07% |
| A02 item 1.02, 5 sessions, long | 2018 | 155 | -0.60% | -0.32% |
| A02 item 1.02, 5 sessions, long | 2019 | 127 | -0.43% | 0.12% |
| A02 item 1.02, 5 sessions, long | 2020 | 167 | -1.93% | -1.43% |
| A02 item 1.02, 5 sessions, long | 2021 | 217 | -1.06% | -0.69% |
| A02 item 1.02, 5 sessions, long | 2022 | 160 | -0.33% | -0.44% |
| A02 item 1.02, 5 sessions, long | 2023 | 146 | 0.41% | -0.03% |
| A02 item 1.02, 5 sessions, long | 2024 | 147 | -0.12% | -0.75% |
| A02 item 1.02, 5 sessions, short | 2016 | 102 | 0.70% | 0.23% |
| A02 item 1.02, 5 sessions, short | 2017 | 123 | 0.37% | -0.16% |
| A02 item 1.02, 5 sessions, short | 2018 | 151 | 0.34% | -0.03% |
| A02 item 1.02, 5 sessions, short | 2019 | 126 | 0.11% | -0.33% |
| A02 item 1.02, 5 sessions, short | 2020 | 159 | 1.72% | 1.23% |
| A02 item 1.02, 5 sessions, short | 2021 | 205 | 0.72% | 0.46% |
| A02 item 1.02, 5 sessions, short | 2022 | 156 | 0.22% | 0.27% |
| A02 item 1.02, 5 sessions, short | 2023 | 138 | -0.57% | -0.19% |
| A02 item 1.02, 5 sessions, short | 2024 | 143 | -0.32% | 0.55% |
| A02 item 1.02, 20 sessions, long | 2016 | 101 | 0.03% | 0.01% |
| A02 item 1.02, 20 sessions, long | 2017 | 121 | -0.70% | -0.34% |
| A02 item 1.02, 20 sessions, long | 2018 | 148 | -0.63% | -0.27% |
| A02 item 1.02, 20 sessions, long | 2019 | 125 | 0.18% | 0.64% |
| A02 item 1.02, 20 sessions, long | 2020 | 156 | -2.21% | -3.27% |
| A02 item 1.02, 20 sessions, long | 2021 | 212 | -3.45% | -2.16% |
| A02 item 1.02, 20 sessions, long | 2022 | 160 | -0.48% | -0.32% |
| A02 item 1.02, 20 sessions, long | 2023 | 144 | -0.14% | -1.34% |
| A02 item 1.02, 20 sessions, long | 2024 | 145 | -1.57% | -1.56% |
| A02 item 1.02, 20 sessions, short | 2016 | 101 | -0.23% | -0.21% |
| A02 item 1.02, 20 sessions, short | 2017 | 120 | 0.44% | 0.11% |
| A02 item 1.02, 20 sessions, short | 2018 | 144 | 0.51% | 0.21% |
| A02 item 1.02, 20 sessions, short | 2019 | 124 | -0.55% | -0.86% |
| A02 item 1.02, 20 sessions, short | 2020 | 148 | 1.91% | 2.95% |
| A02 item 1.02, 20 sessions, short | 2021 | 201 | 3.23% | 1.94% |
| A02 item 1.02, 20 sessions, short | 2022 | 156 | 0.34% | 0.00% |
| A02 item 1.02, 20 sessions, short | 2023 | 136 | 0.43% | 1.24% |
| A02 item 1.02, 20 sessions, short | 2024 | 141 | 0.95% | 1.10% |
| A03 item 2.01, 5 sessions, long | 2016 | 122 | 0.24% | 0.19% |
| A03 item 2.01, 5 sessions, long | 2017 | 128 | -0.51% | -0.22% |
| A03 item 2.01, 5 sessions, long | 2018 | 158 | -0.30% | -0.31% |
| A03 item 2.01, 5 sessions, long | 2019 | 159 | -0.24% | -0.01% |
| A03 item 2.01, 5 sessions, long | 2020 | 141 | -0.77% | -0.40% |
| A03 item 2.01, 5 sessions, long | 2021 | 215 | -1.43% | -0.76% |
| A03 item 2.01, 5 sessions, long | 2022 | 128 | -0.60% | -0.32% |
| A03 item 2.01, 5 sessions, long | 2023 | 101 | -0.36% | -0.17% |
| A03 item 2.01, 5 sessions, long | 2024 | 108 | -1.78% | -0.66% |
| A03 item 2.01, 5 sessions, short | 2016 | 122 | -0.44% | -0.39% |
| A03 item 2.01, 5 sessions, short | 2017 | 126 | 0.34% | 0.05% |
| A03 item 2.01, 5 sessions, short | 2018 | 158 | 0.10% | 0.11% |
| A03 item 2.01, 5 sessions, short | 2019 | 151 | -0.16% | -0.19% |
| A03 item 2.01, 5 sessions, short | 2020 | 135 | 0.58% | 0.22% |
| A03 item 2.01, 5 sessions, short | 2021 | 188 | 1.08% | 0.49% |
| A03 item 2.01, 5 sessions, short | 2022 | 122 | 0.03% | -0.12% |
| A03 item 2.01, 5 sessions, short | 2023 | 98 | -0.01% | -0.15% |
| A03 item 2.01, 5 sessions, short | 2024 | 107 | 1.43% | 0.44% |
| A03 item 2.01, 20 sessions, long | 2016 | 118 | 1.11% | 0.43% |
| A03 item 2.01, 20 sessions, long | 2017 | 128 | -0.51% | 0.41% |
| A03 item 2.01, 20 sessions, long | 2018 | 155 | -1.45% | -0.60% |
| A03 item 2.01, 20 sessions, long | 2019 | 157 | -0.36% | -0.18% |
| A03 item 2.01, 20 sessions, long | 2020 | 137 | 1.71% | 0.61% |
| A03 item 2.01, 20 sessions, long | 2021 | 212 | -4.46% | -3.37% |
| A03 item 2.01, 20 sessions, long | 2022 | 128 | -0.62% | 1.15% |
| A03 item 2.01, 20 sessions, long | 2023 | 98 | -0.90% | -0.75% |
| A03 item 2.01, 20 sessions, long | 2024 | 103 | -1.35% | -1.18% |
| A03 item 2.01, 20 sessions, short | 2016 | 118 | -1.31% | -0.63% |
| A03 item 2.01, 20 sessions, short | 2017 | 126 | 0.40% | -0.49% |
| A03 item 2.01, 20 sessions, short | 2018 | 155 | 1.25% | 0.40% |
| A03 item 2.01, 20 sessions, short | 2019 | 149 | -0.07% | -0.02% |
| A03 item 2.01, 20 sessions, short | 2020 | 132 | -1.89% | -0.43% |
| A03 item 2.01, 20 sessions, short | 2021 | 186 | 3.96% | 2.56% |
| A03 item 2.01, 20 sessions, short | 2022 | 122 | -0.24% | -1.47% |
| A03 item 2.01, 20 sessions, short | 2023 | 95 | 0.46% | 0.51% |
| A03 item 2.01, 20 sessions, short | 2024 | 102 | 0.81% | 0.94% |
| A04 item 2.03, 5 sessions, long | 2016 | 522 | -0.00% | 0.22% |
| A04 item 2.03, 5 sessions, long | 2017 | 700 | -0.16% | -0.14% |
| A04 item 2.03, 5 sessions, long | 2018 | 735 | -0.21% | -0.21% |
| A04 item 2.03, 5 sessions, long | 2019 | 766 | -0.34% | -0.23% |
| A04 item 2.03, 5 sessions, long | 2020 | 1,075 | 0.18% | -0.55% |
| A04 item 2.03, 5 sessions, long | 2021 | 1,089 | -0.32% | -0.38% |
| A04 item 2.03, 5 sessions, long | 2022 | 777 | -0.06% | 0.18% |
| A04 item 2.03, 5 sessions, long | 2023 | 750 | -0.63% | -0.45% |
| A04 item 2.03, 5 sessions, long | 2024 | 923 | -0.55% | -0.65% |
| A04 item 2.03, 5 sessions, short | 2016 | 518 | -0.19% | -0.42% |
| A04 item 2.03, 5 sessions, short | 2017 | 693 | -0.03% | -0.05% |
| A04 item 2.03, 5 sessions, short | 2018 | 718 | 0.01% | 0.03% |
| A04 item 2.03, 5 sessions, short | 2019 | 741 | 0.07% | -0.00% |
| A04 item 2.03, 5 sessions, short | 2020 | 1,046 | -0.35% | 0.36% |
| A04 item 2.03, 5 sessions, short | 2021 | 1,052 | 0.08% | 0.18% |
| A04 item 2.03, 5 sessions, short | 2022 | 761 | -0.18% | -0.35% |
| A04 item 2.03, 5 sessions, short | 2023 | 727 | 0.25% | 0.20% |
| A04 item 2.03, 5 sessions, short | 2024 | 895 | 0.23% | 0.44% |
| A04 item 2.03, 20 sessions, long | 2016 | 475 | 0.29% | 0.13% |
| A04 item 2.03, 20 sessions, long | 2017 | 621 | -0.34% | -0.12% |
| A04 item 2.03, 20 sessions, long | 2018 | 671 | -0.68% | -0.60% |
| A04 item 2.03, 20 sessions, long | 2019 | 697 | -0.34% | -0.44% |
| A04 item 2.03, 20 sessions, long | 2020 | 928 | 0.22% | -0.74% |
| A04 item 2.03, 20 sessions, long | 2021 | 994 | -0.69% | -1.23% |
| A04 item 2.03, 20 sessions, long | 2022 | 712 | -0.11% | 0.49% |
| A04 item 2.03, 20 sessions, long | 2023 | 687 | -1.63% | -1.41% |
| A04 item 2.03, 20 sessions, long | 2024 | 843 | -1.61% | -1.65% |
| A04 item 2.03, 20 sessions, short | 2016 | 471 | -0.47% | -0.27% |
| A04 item 2.03, 20 sessions, short | 2017 | 615 | 0.15% | -0.10% |
| A04 item 2.03, 20 sessions, short | 2018 | 658 | 0.50% | 0.46% |
| A04 item 2.03, 20 sessions, short | 2019 | 679 | 0.18% | 0.24% |
| A04 item 2.03, 20 sessions, short | 2020 | 904 | -0.41% | 0.60% |
| A04 item 2.03, 20 sessions, short | 2021 | 960 | 0.32% | 0.98% |
| A04 item 2.03, 20 sessions, short | 2022 | 698 | -0.10% | -0.67% |
| A04 item 2.03, 20 sessions, short | 2023 | 665 | 1.27% | 1.18% |
| A04 item 2.03, 20 sessions, short | 2024 | 821 | 1.04% | 1.38% |
| A05 item 2.05, 5 sessions, long | 2016 | 33 | 0.43% | 0.94% |
| A05 item 2.05, 5 sessions, long | 2017 | 29 | -0.19% | -0.30% |
| A05 item 2.05, 5 sessions, long | 2018 | 38 | 0.78% | -0.22% |
| A05 item 2.05, 5 sessions, long | 2019 | 32 | -0.73% | -0.29% |
| A05 item 2.05, 5 sessions, long | 2020 | 56 | -0.27% | -0.08% |
| A05 item 2.05, 5 sessions, long | 2021 | 23 | 0.20% | 0.57% |
| A05 item 2.05, 5 sessions, long | 2022 | 18 | -1.67% | -0.09% |
| A05 item 2.05, 5 sessions, long | 2023 | 51 | 1.27% | -0.40% |
| A05 item 2.05, 5 sessions, long | 2024 | 43 | -3.92% | -2.43% |
| A05 item 2.05, 5 sessions, short | 2016 | 31 | -0.89% | -1.14% |
| A05 item 2.05, 5 sessions, short | 2017 | 27 | 0.09% | 0.71% |
| A05 item 2.05, 5 sessions, short | 2018 | 38 | -0.98% | 0.02% |
| A05 item 2.05, 5 sessions, short | 2019 | 32 | 0.53% | 0.09% |
| A05 item 2.05, 5 sessions, short | 2020 | 55 | -0.03% | -0.48% |
| A05 item 2.05, 5 sessions, short | 2021 | 23 | -0.40% | -0.77% |
| A05 item 2.05, 5 sessions, short | 2022 | 18 | 1.47% | -0.11% |
| A05 item 2.05, 5 sessions, short | 2023 | 50 | -1.51% | 0.03% |
| A05 item 2.05, 5 sessions, short | 2024 | 42 | 3.92% | 2.47% |
| A05 item 2.05, 20 sessions, long | 2016 | 32 | 1.73% | 0.65% |
| A05 item 2.05, 20 sessions, long | 2017 | 29 | -1.63% | -1.83% |
| A05 item 2.05, 20 sessions, long | 2018 | 38 | -1.92% | -2.01% |
| A05 item 2.05, 20 sessions, long | 2019 | 32 | -2.15% | -2.34% |
| A05 item 2.05, 20 sessions, long | 2020 | 55 | 1.89% | 2.21% |
| A05 item 2.05, 20 sessions, long | 2021 | 23 | 2.95% | 2.02% |
| A05 item 2.05, 20 sessions, long | 2022 | 18 | -6.40% | -9.64% |
| A05 item 2.05, 20 sessions, long | 2023 | 50 | 1.66% | -1.02% |
| A05 item 2.05, 20 sessions, long | 2024 | 43 | -3.45% | -2.32% |
| A05 item 2.05, 20 sessions, short | 2016 | 31 | -2.46% | -0.89% |
| A05 item 2.05, 20 sessions, short | 2017 | 27 | 1.83% | 1.70% |
| A05 item 2.05, 20 sessions, short | 2018 | 38 | 1.72% | 1.81% |
| A05 item 2.05, 20 sessions, short | 2019 | 32 | 1.95% | 2.14% |
| A05 item 2.05, 20 sessions, short | 2020 | 54 | -2.56% | -2.46% |
| A05 item 2.05, 20 sessions, short | 2021 | 23 | -3.15% | -2.22% |
| A05 item 2.05, 20 sessions, short | 2022 | 18 | 6.20% | 9.44% |
| A05 item 2.05, 20 sessions, short | 2023 | 49 | -2.02% | 0.79% |
| A05 item 2.05, 20 sessions, short | 2024 | 42 | 3.09% | 1.95% |
| A06 item 2.06, 5 sessions, long | 2016 | 18 | -0.80% | -0.44% |
| A06 item 2.06, 5 sessions, long | 2017 | 16 | -1.83% | -1.92% |
| A06 item 2.06, 5 sessions, long | 2018 | 18 | -1.22% | -0.60% |
| A06 item 2.06, 5 sessions, long | 2019 | 21 | 0.04% | -0.70% |
| A06 item 2.06, 5 sessions, long | 2020 | 18 | -0.44% | -0.62% |
| A06 item 2.06, 5 sessions, long | 2021 | 17 | 0.53% | 0.66% |
| A06 item 2.06, 5 sessions, long | 2022 | 12 | -4.90% | -3.45% |
| A06 item 2.06, 5 sessions, long | 2023 | 15 | -1.73% | -2.65% |
| A06 item 2.06, 5 sessions, long | 2024 | 13 | -0.57% | -0.26% |
| A06 item 2.06, 5 sessions, short | 2016 | 18 | 0.60% | 0.24% |
| A06 item 2.06, 5 sessions, short | 2017 | 16 | 1.63% | 1.72% |
| A06 item 2.06, 5 sessions, short | 2018 | 18 | 1.02% | 0.40% |
| A06 item 2.06, 5 sessions, short | 2019 | 21 | -0.24% | 0.50% |
| A06 item 2.06, 5 sessions, short | 2020 | 17 | -0.08% | 0.28% |
| A06 item 2.06, 5 sessions, short | 2021 | 17 | -0.73% | -0.86% |
| A06 item 2.06, 5 sessions, short | 2022 | 11 | 4.08% | 2.78% |
| A06 item 2.06, 5 sessions, short | 2023 | 15 | 1.53% | 2.45% |
| A06 item 2.06, 5 sessions, short | 2024 | 13 | 0.37% | 0.06% |
| A06 item 2.06, 20 sessions, long | 2016 | 18 | 0.80% | 0.34% |
| A06 item 2.06, 20 sessions, long | 2017 | 16 | -4.28% | -3.61% |
| A06 item 2.06, 20 sessions, long | 2018 | 18 | -1.78% | -2.24% |
| A06 item 2.06, 20 sessions, long | 2019 | 21 | -2.16% | -3.01% |
| A06 item 2.06, 20 sessions, long | 2020 | 18 | 1.87% | 0.20% |
| A06 item 2.06, 20 sessions, long | 2021 | 17 | -2.94% | -0.77% |
| A06 item 2.06, 20 sessions, long | 2022 | 12 | -5.85% | -3.32% |
| A06 item 2.06, 20 sessions, long | 2023 | 15 | -3.87% | -5.46% |
| A06 item 2.06, 20 sessions, long | 2024 | 12 | 2.80% | 2.58% |
| A06 item 2.06, 20 sessions, short | 2016 | 18 | -1.00% | -0.54% |
| A06 item 2.06, 20 sessions, short | 2017 | 16 | 4.08% | 3.41% |
| A06 item 2.06, 20 sessions, short | 2018 | 18 | 1.58% | 2.04% |
| A06 item 2.06, 20 sessions, short | 2019 | 21 | 1.96% | 2.81% |
| A06 item 2.06, 20 sessions, short | 2020 | 17 | -3.55% | -1.50% |
| A06 item 2.06, 20 sessions, short | 2021 | 17 | 2.74% | 0.57% |
| A06 item 2.06, 20 sessions, short | 2022 | 11 | 4.69% | 0.65% |
| A06 item 2.06, 20 sessions, short | 2023 | 15 | 3.67% | 5.26% |
| A06 item 2.06, 20 sessions, short | 2024 | 12 | -3.00% | -2.78% |
| A07 item 3.02, 5 sessions, long | 2016 | 80 | -0.29% | 0.22% |
| A07 item 3.02, 5 sessions, long | 2017 | 88 | 0.57% | 0.06% |
| A07 item 3.02, 5 sessions, long | 2018 | 94 | -0.32% | 0.46% |
| A07 item 3.02, 5 sessions, long | 2019 | 106 | -0.86% | -1.00% |
| A07 item 3.02, 5 sessions, long | 2020 | 225 | -0.20% | 0.17% |
| A07 item 3.02, 5 sessions, long | 2021 | 338 | -1.69% | -1.42% |
| A07 item 3.02, 5 sessions, long | 2022 | 142 | -1.95% | -1.04% |
| A07 item 3.02, 5 sessions, long | 2023 | 167 | -1.91% | -0.89% |
| A07 item 3.02, 5 sessions, long | 2024 | 236 | -0.28% | -0.92% |
| A07 item 3.02, 5 sessions, short | 2016 | 80 | 0.09% | -0.42% |
| A07 item 3.02, 5 sessions, short | 2017 | 85 | -0.88% | -0.31% |
| A07 item 3.02, 5 sessions, short | 2018 | 88 | -0.17% | -0.57% |
| A07 item 3.02, 5 sessions, short | 2019 | 94 | -0.15% | 0.72% |
| A07 item 3.02, 5 sessions, short | 2020 | 208 | -0.49% | -0.38% |
| A07 item 3.02, 5 sessions, short | 2021 | 263 | 0.77% | 0.95% |
| A07 item 3.02, 5 sessions, short | 2022 | 122 | -0.16% | -0.16% |
| A07 item 3.02, 5 sessions, short | 2023 | 143 | 0.33% | 0.01% |
| A07 item 3.02, 5 sessions, short | 2024 | 188 | -0.19% | 0.42% |
| A07 item 3.02, 20 sessions, long | 2016 | 72 | 0.94% | 1.00% |
| A07 item 3.02, 20 sessions, long | 2017 | 76 | 0.70% | 0.04% |
| A07 item 3.02, 20 sessions, long | 2018 | 85 | 0.36% | 1.19% |
| A07 item 3.02, 20 sessions, long | 2019 | 96 | -2.50% | -2.04% |
| A07 item 3.02, 20 sessions, long | 2020 | 208 | 0.99% | 0.01% |
| A07 item 3.02, 20 sessions, long | 2021 | 304 | -6.89% | -5.74% |
| A07 item 3.02, 20 sessions, long | 2022 | 123 | -5.21% | -1.17% |
| A07 item 3.02, 20 sessions, long | 2023 | 152 | -3.80% | -1.52% |
| A07 item 3.02, 20 sessions, long | 2024 | 214 | -0.81% | -2.56% |
| A07 item 3.02, 20 sessions, short | 2016 | 72 | -1.14% | -1.20% |
| A07 item 3.02, 20 sessions, short | 2017 | 73 | -0.50% | -0.18% |
| A07 item 3.02, 20 sessions, short | 2018 | 80 | -1.23% | -2.42% |
| A07 item 3.02, 20 sessions, short | 2019 | 88 | 0.77% | 1.03% |
| A07 item 3.02, 20 sessions, short | 2020 | 192 | -2.06% | -0.72% |
| A07 item 3.02, 20 sessions, short | 2021 | 239 | 5.17% | 4.30% |
| A07 item 3.02, 20 sessions, short | 2022 | 106 | 1.25% | -0.52% |
| A07 item 3.02, 20 sessions, short | 2023 | 133 | 1.19% | 0.80% |
| A07 item 3.02, 20 sessions, short | 2024 | 172 | -1.60% | 1.32% |
| A08 item 4.01, 5 sessions, long | 2016 | 13 | -0.57% | -0.11% |
| A08 item 4.01, 5 sessions, long | 2017 | 15 | -1.57% | -0.94% |
| A08 item 4.01, 5 sessions, long | 2018 | 10 | -0.44% | 1.35% |
| A08 item 4.01, 5 sessions, long | 2019 | 9 | -5.74% | -4.05% |
| A08 item 4.01, 5 sessions, long | 2020 | 22 | -0.21% | -0.63% |
| A08 item 4.01, 5 sessions, long | 2021 | 43 | 2.45% | -4.94% |
| A08 item 4.01, 5 sessions, long | 2022 | 15 | -2.29% | 0.38% |
| A08 item 4.01, 5 sessions, long | 2023 | 30 | -0.41% | 0.03% |
| A08 item 4.01, 5 sessions, long | 2024 | 33 | 1.31% | -2.32% |
| A08 item 4.01, 5 sessions, short | 2016 | 13 | 0.37% | -0.09% |
| A08 item 4.01, 5 sessions, short | 2017 | 15 | 1.37% | 0.74% |
| A08 item 4.01, 5 sessions, short | 2018 | 9 | 0.60% | -0.15% |
| A08 item 4.01, 5 sessions, short | 2019 | 8 | 3.65% | 2.83% |
| A08 item 4.01, 5 sessions, short | 2020 | 21 | 0.23% | 0.97% |
| A08 item 4.01, 5 sessions, short | 2021 | 36 | 5.28% | 4.64% |
| A08 item 4.01, 5 sessions, short | 2022 | 14 | 0.46% | -0.86% |
| A08 item 4.01, 5 sessions, short | 2023 | 28 | -0.35% | -0.52% |
| A08 item 4.01, 5 sessions, short | 2024 | 31 | 0.93% | 2.12% |
| A08 item 4.01, 20 sessions, long | 2016 | 13 | -0.73% | -1.24% |
| A08 item 4.01, 20 sessions, long | 2017 | 15 | -4.14% | -4.13% |
| A08 item 4.01, 20 sessions, long | 2018 | 10 | 5.81% | 5.63% |
| A08 item 4.01, 20 sessions, long | 2019 | 9 | -2.22% | -6.12% |
| A08 item 4.01, 20 sessions, long | 2020 | 22 | 2.10% | -1.42% |
| A08 item 4.01, 20 sessions, long | 2021 | 43 | -9.78% | -9.22% |
| A08 item 4.01, 20 sessions, long | 2022 | 15 | -2.42% | -1.14% |
| A08 item 4.01, 20 sessions, long | 2023 | 26 | -3.28% | -3.26% |
| A08 item 4.01, 20 sessions, long | 2024 | 31 | 1.33% | -2.22% |
| A08 item 4.01, 20 sessions, short | 2016 | 13 | 0.53% | 1.04% |
| A08 item 4.01, 20 sessions, short | 2017 | 15 | 3.94% | 3.93% |
| A08 item 4.01, 20 sessions, short | 2018 | 9 | -6.32% | -5.94% |
| A08 item 4.01, 20 sessions, short | 2019 | 8 | 1.41% | 0.08% |
| A08 item 4.01, 20 sessions, short | 2020 | 21 | -1.28% | 3.39% |
| A08 item 4.01, 20 sessions, short | 2021 | 36 | 9.45% | 8.09% |
| A08 item 4.01, 20 sessions, short | 2022 | 14 | 0.52% | -0.34% |
| A08 item 4.01, 20 sessions, short | 2023 | 24 | 0.92% | 2.23% |
| A08 item 4.01, 20 sessions, short | 2024 | 29 | -1.02% | 2.02% |
| A09 item 4.02, 5 sessions, long | 2016 | 1 | 4.61% | 4.61% |
| A09 item 4.02, 5 sessions, long | 2017 | 2 | 2.04% | 2.04% |
| A09 item 4.02, 5 sessions, long | 2018 | 3 | -5.87% | -4.63% |
| A09 item 4.02, 5 sessions, long | 2019 | 2 | -0.70% | -0.70% |
| A09 item 4.02, 5 sessions, long | 2020 | 2 | 18.64% | 18.64% |
| A09 item 4.02, 5 sessions, long | 2021 | 22 | -4.20% | -4.88% |
| A09 item 4.02, 5 sessions, long | 2022 | 4 | -12.64% | -9.32% |
| A09 item 4.02, 5 sessions, long | 2023 | 6 | -1.94% | -9.46% |
| A09 item 4.02, 5 sessions, long | 2024 | 8 | -6.53% | 0.51% |
| A09 item 4.02, 5 sessions, short | 2016 | 1 | -4.81% | -4.81% |
| A09 item 4.02, 5 sessions, short | 2017 | 2 | -2.24% | -2.24% |
| A09 item 4.02, 5 sessions, short | 2018 | 3 | 5.67% | 4.43% |
| A09 item 4.02, 5 sessions, short | 2019 | 2 | 0.50% | 0.50% |
| A09 item 4.02, 5 sessions, short | 2020 | 2 | -18.84% | -18.84% |
| A09 item 4.02, 5 sessions, short | 2021 | 17 | 3.07% | 5.56% |
| A09 item 4.02, 5 sessions, short | 2022 | 4 | 12.44% | 9.12% |
| A09 item 4.02, 5 sessions, short | 2023 | 4 | 8.42% | 9.26% |
| A09 item 4.02, 5 sessions, short | 2024 | 6 | -1.16% | -1.12% |
| A09 item 4.02, 20 sessions, long | 2016 | 1 | 1.00% | 1.00% |
| A09 item 4.02, 20 sessions, long | 2017 | 2 | 6.50% | 6.50% |
| A09 item 4.02, 20 sessions, long | 2018 | 3 | -11.99% | -8.66% |
| A09 item 4.02, 20 sessions, long | 2019 | 2 | -0.41% | -0.41% |
| A09 item 4.02, 20 sessions, long | 2020 | 2 | 15.22% | 15.22% |
| A09 item 4.02, 20 sessions, long | 2021 | 22 | -1.43% | -6.25% |
| A09 item 4.02, 20 sessions, long | 2022 | 4 | -21.50% | -20.05% |
| A09 item 4.02, 20 sessions, long | 2023 | 6 | 2.10% | -3.95% |
| A09 item 4.02, 20 sessions, long | 2024 | 7 | -15.47% | -2.42% |
| A09 item 4.02, 20 sessions, short | 2016 | 1 | -1.20% | -1.20% |
| A09 item 4.02, 20 sessions, short | 2017 | 2 | -6.70% | -6.70% |
| A09 item 4.02, 20 sessions, short | 2018 | 3 | 11.79% | 8.46% |
| A09 item 4.02, 20 sessions, short | 2019 | 2 | 0.21% | 0.21% |
| A09 item 4.02, 20 sessions, short | 2020 | 2 | -15.42% | -15.42% |
| A09 item 4.02, 20 sessions, short | 2021 | 17 | 0.54% | 5.09% |
| A09 item 4.02, 20 sessions, short | 2022 | 4 | 21.30% | 19.85% |
| A09 item 4.02, 20 sessions, short | 2023 | 4 | -5.67% | 3.75% |
| A09 item 4.02, 20 sessions, short | 2024 | 5 | -0.95% | 1.68% |
| A10 item 5.02, 5 sessions, long | 2016 | 1,342 | -0.29% | -0.21% |
| A10 item 5.02, 5 sessions, long | 2017 | 1,709 | -0.22% | -0.23% |
| A10 item 5.02, 5 sessions, long | 2018 | 2,037 | -0.18% | -0.19% |
| A10 item 5.02, 5 sessions, long | 2019 | 2,093 | -0.25% | -0.33% |
| A10 item 5.02, 5 sessions, long | 2020 | 2,274 | -0.17% | -0.34% |
| A10 item 5.02, 5 sessions, long | 2021 | 2,751 | -0.38% | -0.35% |
| A10 item 5.02, 5 sessions, long | 2022 | 2,453 | -0.27% | 0.01% |
| A10 item 5.02, 5 sessions, long | 2023 | 2,326 | -0.36% | -0.43% |
| A10 item 5.02, 5 sessions, long | 2024 | 2,496 | -0.58% | -0.63% |
| A10 item 5.02, 5 sessions, short | 2016 | 1,333 | 0.09% | 0.02% |
| A10 item 5.02, 5 sessions, short | 2017 | 1,692 | -0.01% | 0.02% |
| A10 item 5.02, 5 sessions, short | 2018 | 2,013 | -0.02% | -0.01% |
| A10 item 5.02, 5 sessions, short | 2019 | 2,061 | 0.04% | 0.12% |
| A10 item 5.02, 5 sessions, short | 2020 | 2,220 | -0.00% | 0.12% |
| A10 item 5.02, 5 sessions, short | 2021 | 2,611 | 0.10% | 0.13% |
| A10 item 5.02, 5 sessions, short | 2022 | 2,393 | -0.01% | -0.23% |
| A10 item 5.02, 5 sessions, short | 2023 | 2,280 | 0.15% | 0.24% |
| A10 item 5.02, 5 sessions, short | 2024 | 2,454 | 0.31% | 0.42% |
| A10 item 5.02, 20 sessions, long | 2016 | 1,194 | -0.02% | -0.41% |
| A10 item 5.02, 20 sessions, long | 2017 | 1,523 | -0.36% | -0.32% |
| A10 item 5.02, 20 sessions, long | 2018 | 1,772 | -0.32% | -0.24% |
| A10 item 5.02, 20 sessions, long | 2019 | 1,839 | -0.58% | -0.57% |
| A10 item 5.02, 20 sessions, long | 2020 | 1,987 | 0.73% | -0.01% |
| A10 item 5.02, 20 sessions, long | 2021 | 2,399 | -1.39% | -1.34% |
| A10 item 5.02, 20 sessions, long | 2022 | 2,197 | -0.08% | 0.28% |
| A10 item 5.02, 20 sessions, long | 2023 | 2,050 | -1.35% | -1.42% |
| A10 item 5.02, 20 sessions, long | 2024 | 2,212 | -1.55% | -1.78% |
| A10 item 5.02, 20 sessions, short | 2016 | 1,186 | -0.16% | 0.22% |
| A10 item 5.02, 20 sessions, short | 2017 | 1,508 | 0.11% | 0.07% |
| A10 item 5.02, 20 sessions, short | 2018 | 1,749 | 0.12% | 0.04% |
| A10 item 5.02, 20 sessions, short | 2019 | 1,811 | 0.29% | 0.34% |
| A10 item 5.02, 20 sessions, short | 2020 | 1,943 | -0.86% | -0.18% |
| A10 item 5.02, 20 sessions, short | 2021 | 2,276 | 0.85% | 0.92% |
| A10 item 5.02, 20 sessions, short | 2022 | 2,143 | -0.30% | -0.56% |
| A10 item 5.02, 20 sessions, short | 2023 | 2,008 | 1.09% | 1.18% |
| A10 item 5.02, 20 sessions, short | 2024 | 2,175 | 1.31% | 1.56% |
| A11 item 7.01, 5 sessions, long | 2016 | 1,046 | 0.11% | -0.19% |
| A11 item 7.01, 5 sessions, long | 2017 | 1,285 | -0.04% | -0.08% |
| A11 item 7.01, 5 sessions, long | 2018 | 1,419 | -0.06% | -0.02% |
| A11 item 7.01, 5 sessions, long | 2019 | 1,288 | 0.06% | -0.04% |
| A11 item 7.01, 5 sessions, long | 2020 | 1,695 | 0.29% | -0.28% |
| A11 item 7.01, 5 sessions, long | 2021 | 1,584 | -0.36% | -0.28% |
| A11 item 7.01, 5 sessions, long | 2022 | 1,420 | -0.18% | 0.14% |
| A11 item 7.01, 5 sessions, long | 2023 | 1,366 | -0.33% | -0.35% |
| A11 item 7.01, 5 sessions, long | 2024 | 1,451 | -0.19% | -0.43% |
| A11 item 7.01, 5 sessions, short | 2016 | 1,039 | -0.32% | -0.02% |
| A11 item 7.01, 5 sessions, short | 2017 | 1,279 | -0.13% | -0.11% |
| A11 item 7.01, 5 sessions, short | 2018 | 1,406 | -0.13% | -0.16% |
| A11 item 7.01, 5 sessions, short | 2019 | 1,274 | -0.31% | -0.19% |
| A11 item 7.01, 5 sessions, short | 2020 | 1,655 | -0.53% | 0.03% |
| A11 item 7.01, 5 sessions, short | 2021 | 1,507 | 0.09% | 0.03% |
| A11 item 7.01, 5 sessions, short | 2022 | 1,372 | -0.16% | -0.38% |
| A11 item 7.01, 5 sessions, short | 2023 | 1,335 | 0.10% | 0.13% |
| A11 item 7.01, 5 sessions, short | 2024 | 1,417 | 0.07% | 0.23% |
| A11 item 7.01, 20 sessions, long | 2016 | 844 | 0.53% | -0.18% |
| A11 item 7.01, 20 sessions, long | 2017 | 1,016 | -0.12% | 0.07% |
| A11 item 7.01, 20 sessions, long | 2018 | 1,134 | -0.50% | -0.28% |
| A11 item 7.01, 20 sessions, long | 2019 | 1,059 | -0.24% | -0.18% |
| A11 item 7.01, 20 sessions, long | 2020 | 1,379 | 0.06% | -1.08% |
| A11 item 7.01, 20 sessions, long | 2021 | 1,327 | -0.90% | -1.21% |
| A11 item 7.01, 20 sessions, long | 2022 | 1,212 | -0.34% | 0.26% |
| A11 item 7.01, 20 sessions, long | 2023 | 1,161 | -1.14% | -1.52% |
| A11 item 7.01, 20 sessions, long | 2024 | 1,233 | -0.73% | -1.30% |
| A11 item 7.01, 20 sessions, short | 2016 | 837 | -0.73% | -0.02% |
| A11 item 7.01, 20 sessions, short | 2017 | 1,010 | -0.04% | -0.26% |
| A11 item 7.01, 20 sessions, short | 2018 | 1,123 | 0.28% | 0.02% |
| A11 item 7.01, 20 sessions, short | 2019 | 1,046 | 0.00% | -0.05% |
| A11 item 7.01, 20 sessions, short | 2020 | 1,355 | -0.27% | 0.82% |
| A11 item 7.01, 20 sessions, short | 2021 | 1,271 | 0.44% | 0.85% |
| A11 item 7.01, 20 sessions, short | 2022 | 1,171 | -0.19% | -0.53% |
| A11 item 7.01, 20 sessions, short | 2023 | 1,138 | 0.74% | 1.27% |
| A11 item 7.01, 20 sessions, short | 2024 | 1,211 | 0.68% | 1.04% |
| A12 item 8.01, 5 sessions, long | 2016 | 1,179 | -0.12% | -0.04% |
| A12 item 8.01, 5 sessions, long | 2017 | 1,493 | -0.11% | -0.17% |
| A12 item 8.01, 5 sessions, long | 2018 | 1,468 | -0.27% | -0.06% |
| A12 item 8.01, 5 sessions, long | 2019 | 1,502 | -0.13% | -0.16% |
| A12 item 8.01, 5 sessions, long | 2020 | 1,964 | 0.14% | -0.40% |
| A12 item 8.01, 5 sessions, long | 2021 | 2,181 | -0.06% | -0.17% |
| A12 item 8.01, 5 sessions, long | 2022 | 1,547 | -0.23% | -0.08% |
| A12 item 8.01, 5 sessions, long | 2023 | 1,547 | -0.69% | -0.44% |
| A12 item 8.01, 5 sessions, long | 2024 | 1,700 | -1.00% | -0.65% |
| A12 item 8.01, 5 sessions, short | 2016 | 1,174 | -0.07% | -0.16% |
| A12 item 8.01, 5 sessions, short | 2017 | 1,467 | -0.10% | -0.03% |
| A12 item 8.01, 5 sessions, short | 2018 | 1,435 | 0.00% | -0.11% |
| A12 item 8.01, 5 sessions, short | 2019 | 1,483 | -0.06% | -0.03% |
| A12 item 8.01, 5 sessions, short | 2020 | 1,877 | -0.31% | 0.13% |
| A12 item 8.01, 5 sessions, short | 2021 | 2,033 | -0.33% | -0.07% |
| A12 item 8.01, 5 sessions, short | 2022 | 1,511 | 0.00% | -0.10% |
| A12 item 8.01, 5 sessions, short | 2023 | 1,507 | 0.25% | 0.21% |
| A12 item 8.01, 5 sessions, short | 2024 | 1,648 | 0.62% | 0.38% |
| A12 item 8.01, 20 sessions, long | 2016 | 958 | -0.23% | -0.26% |
| A12 item 8.01, 20 sessions, long | 2017 | 1,223 | -0.53% | -0.48% |
| A12 item 8.01, 20 sessions, long | 2018 | 1,196 | -0.58% | -0.07% |
| A12 item 8.01, 20 sessions, long | 2019 | 1,225 | -0.66% | -0.57% |
| A12 item 8.01, 20 sessions, long | 2020 | 1,583 | 0.42% | -1.02% |
| A12 item 8.01, 20 sessions, long | 2021 | 1,781 | -1.19% | -1.13% |
| A12 item 8.01, 20 sessions, long | 2022 | 1,286 | -0.19% | 0.13% |
| A12 item 8.01, 20 sessions, long | 2023 | 1,281 | -1.92% | -1.72% |
| A12 item 8.01, 20 sessions, long | 2024 | 1,416 | -1.64% | -1.95% |
| A12 item 8.01, 20 sessions, short | 2016 | 953 | 0.05% | 0.06% |
| A12 item 8.01, 20 sessions, short | 2017 | 1,203 | 0.26% | 0.21% |
| A12 item 8.01, 20 sessions, short | 2018 | 1,173 | 0.26% | -0.20% |
| A12 item 8.01, 20 sessions, short | 2019 | 1,209 | 0.50% | 0.37% |
| A12 item 8.01, 20 sessions, short | 2020 | 1,516 | -0.78% | 0.68% |
| A12 item 8.01, 20 sessions, short | 2021 | 1,668 | 0.25% | 0.46% |
| A12 item 8.01, 20 sessions, short | 2022 | 1,253 | -0.18% | -0.39% |
| A12 item 8.01, 20 sessions, short | 2023 | 1,249 | 1.45% | 1.46% |
| A12 item 8.01, 20 sessions, short | 2024 | 1,376 | 1.30% | 1.59% |
| B follow group F, 5 sessions, long | 2016 | 68 | 0.51% | 0.02% |
| B follow group F, 5 sessions, long | 2017 | 69 | -0.10% | -0.35% |
| B follow group F, 5 sessions, long | 2018 | 102 | -1.46% | -1.26% |
| B follow group F, 5 sessions, long | 2019 | 92 | -0.61% | -1.09% |
| B follow group F, 5 sessions, long | 2020 | 292 | -0.65% | -0.46% |
| B follow group F, 5 sessions, long | 2021 | 290 | -1.96% | -1.31% |
| B follow group F, 5 sessions, long | 2022 | 153 | 1.19% | 0.18% |
| B follow group F, 5 sessions, long | 2023 | 159 | -1.12% | -1.58% |
| B follow group F, 5 sessions, long | 2024 | 198 | -0.73% | -1.18% |
| B follow group F, 5 sessions, short | 2016 | 68 | 0.16% | 0.25% |
| B follow group F, 5 sessions, short | 2017 | 69 | -1.42% | -1.37% |
| B follow group F, 5 sessions, short | 2018 | 108 | 0.17% | -0.01% |
| B follow group F, 5 sessions, short | 2019 | 91 | 0.19% | -0.48% |
| B follow group F, 5 sessions, short | 2020 | 206 | 0.10% | 0.63% |
| B follow group F, 5 sessions, short | 2021 | 190 | 0.09% | -0.02% |
| B follow group F, 5 sessions, short | 2022 | 202 | -0.42% | 0.60% |
| B follow group F, 5 sessions, short | 2023 | 153 | 0.11% | 0.10% |
| B follow group F, 5 sessions, short | 2024 | 175 | 1.67% | 1.96% |
| B fade group X, 5 sessions, long | 2016 | 784 | 0.02% | -0.45% |
| B fade group X, 5 sessions, long | 2017 | 761 | -0.30% | -0.24% |
| B fade group X, 5 sessions, long | 2018 | 1,300 | 0.21% | 0.27% |
| B fade group X, 5 sessions, long | 2019 | 1,162 | -0.15% | -0.03% |
| B fade group X, 5 sessions, long | 2020 | 3,448 | 0.54% | 0.52% |
| B fade group X, 5 sessions, long | 2021 | 3,138 | 0.03% | -0.58% |
| B fade group X, 5 sessions, long | 2022 | 3,580 | 0.41% | 0.26% |
| B fade group X, 5 sessions, long | 2023 | 1,878 | 0.26% | 0.06% |
| B fade group X, 5 sessions, long | 2024 | 2,224 | -0.59% | -0.81% |
| B fade group X, 5 sessions, short | 2016 | 827 | -0.15% | -0.01% |
| B fade group X, 5 sessions, short | 2017 | 702 | -0.20% | 0.20% |
| B fade group X, 5 sessions, short | 2018 | 908 | 0.69% | 0.76% |
| B fade group X, 5 sessions, short | 2019 | 944 | -0.48% | -0.33% |
| B fade group X, 5 sessions, short | 2020 | 4,197 | 0.61% | 0.94% |
| B fade group X, 5 sessions, short | 2021 | 3,235 | 0.77% | 0.85% |
| B fade group X, 5 sessions, short | 2022 | 2,936 | 0.56% | 0.69% |
| B fade group X, 5 sessions, short | 2023 | 2,176 | 0.01% | 0.30% |
| B fade group X, 5 sessions, short | 2024 | 2,503 | 0.55% | 0.82% |
| B follow group F, 10 sessions, long | 2016 | 68 | 2.01% | 1.86% |
| B follow group F, 10 sessions, long | 2017 | 69 | -1.10% | -0.88% |
| B follow group F, 10 sessions, long | 2018 | 102 | -1.65% | -0.89% |
| B follow group F, 10 sessions, long | 2019 | 92 | -0.91% | -1.71% |
| B follow group F, 10 sessions, long | 2020 | 292 | 0.70% | 0.87% |
| B follow group F, 10 sessions, long | 2021 | 290 | -2.87% | -2.01% |
| B follow group F, 10 sessions, long | 2022 | 153 | -0.84% | 0.17% |
| B follow group F, 10 sessions, long | 2023 | 159 | -1.73% | -0.82% |
| B follow group F, 10 sessions, long | 2024 | 198 | -0.27% | -1.33% |
| B follow group F, 10 sessions, short | 2016 | 68 | -0.30% | 0.73% |
| B follow group F, 10 sessions, short | 2017 | 69 | -2.56% | -2.83% |
| B follow group F, 10 sessions, short | 2018 | 108 | -0.35% | -0.60% |
| B follow group F, 10 sessions, short | 2019 | 91 | 1.44% | 0.85% |
| B follow group F, 10 sessions, short | 2020 | 206 | -0.66% | -0.39% |
| B follow group F, 10 sessions, short | 2021 | 190 | 0.24% | 0.40% |
| B follow group F, 10 sessions, short | 2022 | 202 | -0.14% | 0.69% |
| B follow group F, 10 sessions, short | 2023 | 153 | 0.97% | 1.37% |
| B follow group F, 10 sessions, short | 2024 | 175 | 2.01% | 2.47% |
| B fade group X, 10 sessions, long | 2016 | 784 | 1.06% | 1.09% |
| B fade group X, 10 sessions, long | 2017 | 761 | -0.08% | 0.06% |
| B fade group X, 10 sessions, long | 2018 | 1,300 | 0.36% | -0.12% |
| B fade group X, 10 sessions, long | 2019 | 1,162 | -0.30% | -0.16% |
| B fade group X, 10 sessions, long | 2020 | 3,448 | 1.15% | 0.51% |
| B fade group X, 10 sessions, long | 2021 | 3,138 | -0.72% | -1.58% |
| B fade group X, 10 sessions, long | 2022 | 3,580 | 0.36% | -0.00% |
| B fade group X, 10 sessions, long | 2023 | 1,878 | 0.22% | -0.08% |
| B fade group X, 10 sessions, long | 2024 | 2,224 | -0.41% | -1.21% |
| B fade group X, 10 sessions, short | 2016 | 827 | -0.50% | -0.40% |
| B fade group X, 10 sessions, short | 2017 | 702 | 0.16% | 0.06% |
| B fade group X, 10 sessions, short | 2018 | 908 | 0.91% | 1.44% |
| B fade group X, 10 sessions, short | 2019 | 944 | -0.09% | 0.27% |
| B fade group X, 10 sessions, short | 2020 | 4,197 | -0.21% | 0.54% |
| B fade group X, 10 sessions, short | 2021 | 3,235 | 0.86% | 1.85% |
| B fade group X, 10 sessions, short | 2022 | 2,936 | 0.53% | 0.78% |
| B fade group X, 10 sessions, short | 2023 | 2,176 | -0.58% | 0.11% |
| B fade group X, 10 sessions, short | 2024 | 2,503 | 0.30% | 0.96% |

## Limits

From section 10 of the spec:

* Names that trade today only. Companies delisted or bought since 2016 are missing, which flatters long results a little.
* Tickers are matched to SEC company numbers as they stand today.
* Today's easy to borrow flag, not the flag on the day.
* No dividends in the returns.
* Entry at the next 09:30 open, so a reaction inside the session of the filing is not captured.

Further limits:

* Group X in part B means "no 8-K filed", not "no news". A press release, an analyst note or a foreign filer's 6-K can sit behind a group X move.
* 186 of the 2,505 names have no 8-K at all (funds, and foreign companies that file other forms). They take part in part B only as group X.
* The price file holds a few faulty bars. Examples found: SLND opens near 10 in early 2023 and near 2,000 ten sessions later; ASTI shows 1,200 with no volume in August 2022. Such bars distort some means, the "worst" column (for example minus 897 percent on one short cell) and two random reference means (3.09 and 1.89 percent). Medians are not affected. I did not remove or repair any bar, because the spec does not say to. No verdict hangs on it: every cell fails line 3, and the cells closest to passing have ordinary worst trades.

Reading choices I made where the spec left room (none changes a verdict):

* A name must be liquid on the entry day.
* Part B uses only names whose index was downloaded (all 2,505).
* The random reference draws 10 liquid names per trade on the entry session, with replacement; for short legs from easy to borrow names only.
* A trade whose entry is the last open of 2024 is kept with zero length (the "Truncated" column counts all shortened trades).
* If a name has no bar on the exit session, the exit is its next bar.
* The item code table of check 2 covers filings before 2025 only.

## Files

* `ops/tools/research/h1.py`, `tests/unit/test_h1.py`, `ops/tools/research/h1_passed.json` (empty list).
* `/home/trader/research/sec/h1/8k_index.jsonl` (517,524 filings, 84 MB), `checks.md`, `tables.md`, `verdicts.md`, `download.log`.
