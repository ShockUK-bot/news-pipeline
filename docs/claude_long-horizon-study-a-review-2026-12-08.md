# Review: long horizon study A, improving business figures (2026-12-08)

Specification: `docs/design_long-horizon-data-and-fundamentals-spec-2026-12-08.md`. Research only: nothing in `src/` or `config/`, no migration, no service action, no order, no model call.

**Result: no cell passes. All 15 cells fail the pass mark.** The list of passed cells, `ops/tools/research/lh_a_passed.json`, is committed empty (commit 9b98acd). Nothing from 2025 or 2026 was requested, stored or used.

In one sentence: among liquid US stocks from 2016 to 2024, buying the tenth with the most improved reported figures did not reliably beat either SPY or the average liquid stock over 3, 6 or 12 months.

## How this run departs from the specification

Three points could not be done as written. I stopped and reported them (`docs/claude_long-horizon-data-report-2026-12-08.md`). Ian answered on 2026-12-08: "use your recommendations for all three". The design chat has not reviewed these rules.

1. **December 2024.** Its return needs the open of 2025-01-02, which is locked. That month is marked at the close of 2024-12-31. All other months run from first session open to first session open.
2. **No bars before 2016.** Alpaca returned no bar before 2016-01-04 for any ticker, although bars were asked for from 2015-01-01. The momentum control therefore starts with the formation day of 2017-01-31 (59 train months instead of 69), and pass line 7 has nothing to remove for the 10 cohorts formed in 2016.
3. **Several companies claim one piece of bars.** As written, such a piece is dropped; that removed about 100 liquid tickers a year (Ford, Citigroup, Disney, META and others). The rule used instead:
   * If exactly one claimant is in the SEC's current ticker file, it gets the piece. A claimant with only a candidate ticker whose last filing is before the winner's first filing, and not more than 200 days before it, is treated as the same company under its earlier SEC number, and its reported figures are pooled with the winner's (the first reported value of each period still wins).
   * If no claimant is in the current file and they hold the ticker one after the other (same 200 day limit), they are one company.
   * Otherwise the piece is dropped, as written.

   Effect: 179 pieces went to the company in the current file, 27 chains were joined, 64 companies have pooled figures, and 74 pieces are still dropped (280 as written). The data report as written is kept in `/home/trader/research/lh/data_report_as_written.md`.

Readings made where the spec left room:

* Between the four sales tags, the earliest filed value for a period wins; the order of preference breaks a tie.
* A company with several share classes in the SEC's ticker file gets the first ticker listed; BRK-B becomes BRK.B for Alpaca.
* A quarter reported alone and a derived fourth quarter for the same end date: the one public earlier is used.
* The quarter k quarters before q0 is the one whose end date is within 20 days of the expected date.
* q0 is the most recent quarter with any of the three figures public strictly before the formation day.
* S4 uses the last 8 yearly changes including q0's own, with the sample standard deviation.
* US dollar figures only.
* The liquid rule uses the 20 sessions ending on the formation day.
* The top tenth is rounded to the nearest whole number of companies.
* A cohort is equal weight at entry and then left untouched.
* A company with no bar on the entry day is not bought.
* A company with no bar at a month boundary is marked at its last adjusted close.
* SPY is built as a cohort of one name and pays the same cost as the cells.
* The share replaced each month is computed on nominal weights, ignoring price drift.

## Data report and gate (written before any return was computed)

### 1. Companies and tickers

| | Count |
|---|---|
| Companies that filed a 10-K or 10-Q from 2014-01-01 to 2024-12-31 | 12,269 |
| With a ticker from the SEC's current ticker file | 4,589 |
| With a candidate ticker from their file names | 7,680 |
| Unmatched (no candidate) | 0 |

The unmatched company numbers are listed in `/home/trader/research/lh/unmatched.json`.

Most frequent candidate tickers (many companies sharing one candidate means the file names were given by a filing agent, not by the company): F 212, D 175, CK 140, CIK 134, FORM 114, BRHC 43, NONE 33, C 26, EA 25, TMB 23, PUB 17, FIL 15, E 12, MEP 11, ARCT 7.

### 2. Bars

| | Count |
|---|---|
| Tickers asked for | 10,748 |
| Tickers for which Alpaca returned no bar | 3,917 |
| Companies with bars in the store | 6,604 |
| of these, ticker from the current file | 3,881 |
| of these, candidate ticker | 2,723 |
| Companies whose bars end before 2024-12-31 (recovered delisted) | 2,173 |
| Pieces given to a company | 6,610 |
| of these, several claimants, given to the one in the current ticker file | 179 |
| of these, several claimants holding the ticker one after the other, treated as one company | 27 |
| Companies whose figures include an earlier SEC number | 64 |
| Pieces dropped, no company claims them | 153 |
| Pieces dropped, two or more companies claim them and neither rule applies | 74 |
| Bars in the store (SPY included) | 9,803,648 |
| First and last bar | 2016-01-04 and 2024-12-31 |

Alpaca holds no bar before 2016-01-04, although bars were asked for from 2015-01-01.

Companies whose bars end before the last session, by last year of trading:

| Last year | Companies |
|---|---|
| 2016 | 256 |
| 2017 | 233 |
| 2018 | 214 |
| 2019 | 220 |
| 2020 | 191 |
| 2021 | 242 |
| 2022 | 279 |
| 2023 | 302 |
| 2024 | 236 |

Pieces still dropped because two or more companies claim them, by ticker (pieces, companies claiming):

AAC (1, 2), AAMC (1, 2), AAN (1, 2), ACC (1, 2), AIRC (1, 2), APEX (1, 4), APOL (1, 2), APTS (1, 2), AT (1, 2), BLUE (1, 2), CARB (1, 2), CERE (1, 2), CFBI (1, 2), CIK (1, 126), CNL (1, 2), CONE (1, 2), COOL (1, 2), CPA (1, 2), CVT (1, 2), CWI (1, 2), DCPH (1, 2), DCT (1, 2), DEAC (1, 2), DFT (1, 2), DNB (1, 2), DRE (1, 2), E (1, 12), EA (1, 25), EAC (1, 2), EDR (1, 2), ENG (1, 2), ENLC (1, 2), EPE (1, 2), EQM (1, 2), FSEA (1, 2), HAWK (1, 2), HFC (1, 2), HOME (1, 2), HPS (1, 2), HRT (1, 2), HYAC (1, 2), IND (1, 2), INST (1, 2), LION (1, 2), LOV (1, 2), LPI (1, 2), LXP (1, 2), MEP (1, 9), MLNK (1, 2), MPAC (1, 2), NMG (1, 3), NOVA (1, 2), NWE (1, 2), ODT (1, 2), ORBC (1, 2), PDCE (1, 3), PTI (1, 2), PUB (1, 17), RMP (1, 2), ROIC (1, 2), RXDX (1, 2), SHCR (1, 2), SSI (1, 3), STAR (1, 2), STR (1, 2), STRZA (1, 2), SWI (1, 2), TAX (1, 2), TEP (1, 2), WGL (1, 2), WIN (1, 2), WMGI (1, 2), WNR (1, 2), YUMA (1, 2)

Full lists of dropped pieces: `/home/trader/research/lh/prices/pieces.json`.

### 3. Gate

| Symbol | Last bar in table A | Last bar of each series in the store | Pass |
|---|---|---|---|
| XLNX | 2022-02-11 | 2022-02-11 | yes |
| CELG | 2019-11-20 | 2019-11-20 | yes |
| RHT | 2019-07-08 | 2019-07-08 | yes |
| ESRX | 2018-12-20 | 2018-12-20 | yes |
| TIF | 2021-01-06 | 2021-01-06 | yes |
| ALXN | 2021-07-20 | 2021-07-20 | yes |
| MXIM | 2021-08-25 | 2021-08-25 | yes |
| CERN | 2022-06-07 | 2022-06-07 | yes |
| VIAB | 2019-12-04 | 2019-12-04 | yes |
| APC | 2019-08-08 | 2019-08-08 | yes |
| RTN | 2020-04-02 | 2020-04-02 | yes |
| ETFC | 2020-10-01 | 2020-10-01 | yes |
| AGN | 2020-05-08 | 2020-05-08 | yes |
| TWTR | 2022-10-27 | 2022-10-27 | yes |
| ATVI | 2023-10-13 | 2023-10-13 | yes |
| MON | must end in 2018 | 2022-12-23 | NO |
| TWX | 2018-06-14 | 2018-06-14 | yes |
| AET | 2018-11-28 | 2018-11-28 | yes |
| SIVB | 2023-03-09 | 2023-03-09 | yes |
| FRC | 2023-04-28 | not in the store | NO |

**18 of 20 pass; 18 are needed. The gate PASSES.**

### 4. Liquid names and signals at the last session of June

| Day | Liquid | of these delisted later | S1 | S2 | S3 | S4 | S5 |
|---|---|---|---|---|---|---|---|
| 2016-06-30 | 1,113 | 249 | 801 | 821 | 691 | 881 | 560 |
| 2017-06-30 | 1,172 | 225 | 837 | 862 | 729 | 932 | 598 |
| 2018-06-29 | 1,323 | 230 | 938 | 1,024 | 865 | 997 | 635 |
| 2019-06-28 | 1,247 | 170 | 1,100 | 1,132 | 926 | 964 | 731 |
| 2020-06-30 | 1,407 | 172 | 1,215 | 1,242 | 1,050 | 1,047 | 790 |
| 2021-06-30 | 1,658 | 179 | 1,335 | 1,395 | 1,239 | 1,147 | 861 |
| 2022-06-30 | 1,434 | 102 | 1,250 | 1,281 | 1,081 | 1,107 | 836 |
| 2023-06-30 | 1,346 | 45 | 1,201 | 1,215 | 1,024 | 1,156 | 890 |
| 2024-06-28 | 1,388 | 18 | 1,236 | 1,257 | 1,064 | 1,248 | 958 |

### 5. Quarterly sales as built, 2022 and 2023, for checking against the companies' own reports

Quarters with an end date in 2022 or 2023. Sales in millions of dollars, as first reported.

| Company | Quarter end | Sales, million | Public date |
|---|---|---|---|
| AAPL | 2022-03-26 | 97,278 | 2022-04-29 |
| AAPL | 2022-06-25 | 82,959 | 2022-07-29 |
| AAPL | 2022-09-24 | 90,146 | 2022-10-28 |
| AAPL | 2022-12-31 | 117,154 | 2023-02-03 |
| AAPL | 2023-04-01 | 94,836 | 2023-05-05 |
| AAPL | 2023-07-01 | 81,797 | 2023-08-04 |
| AAPL | 2023-09-30 | 89,498 | 2023-11-03 |
| AAPL | 2023-12-30 | 119,575 | 2024-02-02 |
| MU | 2022-03-03 | 7,786 | 2022-03-30 |
| MU | 2022-06-02 | 8,642 | 2022-07-01 |
| MU | 2022-09-01 | 6,643 | 2022-10-07 |
| MU | 2022-12-01 | 4,085 | 2022-12-22 |
| MU | 2023-03-02 | 3,693 | 2023-03-29 |
| MU | 2023-06-01 | 3,752 | 2023-06-29 |
| MU | 2023-08-31 | 4,010 | 2023-10-06 |
| MU | 2023-11-30 | 4,726 | 2023-12-21 |
| KO | 2022-04-01 | 10,491 | 2022-04-28 |
| KO | 2022-07-01 | 11,325 | 2022-07-27 |
| KO | 2022-09-30 | 11,063 | 2022-10-26 |
| KO | 2022-12-31 | 10,125 | 2023-02-21 |
| KO | 2023-03-31 | 10,980 | 2023-04-26 |
| KO | 2023-06-30 | 11,972 | 2023-07-27 |
| KO | 2023-09-29 | 11,953 | 2023-10-24 |
| KO | 2023-12-31 | 10,849 | 2024-02-20 |
| WMT | 2022-01-31 | 152,871 | 2022-03-18 |
| WMT | 2022-04-30 | 141,569 | 2022-06-03 |
| WMT | 2022-07-31 | 152,859 | 2022-09-02 |
| WMT | 2022-10-31 | 152,813 | 2022-12-01 |
| WMT | 2023-01-31 | 164,048 | 2023-03-17 |
| WMT | 2023-04-30 | 152,301 | 2023-06-02 |
| WMT | 2023-07-31 | 161,632 | 2023-09-01 |
| WMT | 2023-10-31 | 160,804 | 2023-11-30 |
| CRM | 2022-01-31 | 7,326 | 2022-03-11 |
| CRM | 2022-04-30 | 7,411 | 2022-06-01 |
| CRM | 2022-07-31 | 7,720 | 2022-08-25 |
| CRM | 2022-10-31 | 7,837 | 2022-12-01 |
| CRM | 2023-01-31 | 8,384 | 2023-03-08 |
| CRM | 2023-04-30 | 8,247 | 2023-06-01 |
| CRM | 2023-07-31 | 8,603 | 2023-08-31 |
| CRM | 2023-10-31 | 8,720 | 2023-11-30 |

Notes on the gate:

* MON fails as the gate intended. Alpaca's MON series runs without a gap from 2016-01-04 to 2022-12-23, so the gap rule cannot cut it, and the whole series goes to Monsanto, whose last filing was 2018-04-05. Any other reused ticker without a gap has the same defect and nothing in the rules can see it.
* FRC fails because First Republic Bank filed with its bank regulator and not with the SEC, so it is not a company under rule 3.1.
* The gate passes with exactly the 18 needed.
* "Unmatched 0" is misleading: every company has some leading letters in its file names. 3,917 of the 10,748 tickers asked for returned no bar; most are filing agents' prefixes or companies that never traded on an exchange.

Downloads: SEC 45 requests (44 quarterly files, 1 bulk file), no 403 or 429; Alpaca 2,226 requests at about 92 a minute; all between 16:16 and 16:43 Central on 2026-12-08.

## Verdicts

* **S1, hold 3 months: fails.** Train +1.26 a month (universe +1.34, SPY +1.45), t against the universe -0.41; validation +0.74 (universe +0.30, SPY +0.79). Lines failed: 2, 3, 4, 5, 7.
* **S2, hold 3 months: fails.** Train +1.77 a month (universe +1.34, SPY +1.45), t against the universe 1.29; validation +0.62 (universe +0.30, SPY +0.79). Lines failed: 3, 5, 6, 7.
* **S3, hold 3 months: fails.** Train +1.19 a month (universe +1.34, SPY +1.45), t against the universe -0.42; validation +0.25 (universe +0.30, SPY +0.79). Lines failed: 2, 3, 4, 5, 6, 7.
* **S4, hold 3 months: fails.** Train +1.28 a month (universe +1.34, SPY +1.45), t against the universe -0.27; validation +0.66 (universe +0.30, SPY +0.79). Lines failed: 2, 3, 4, 5, 7.
* **S5, hold 3 months: fails.** Train +1.33 a month (universe +1.34, SPY +1.45), t against the universe -0.03; validation +0.51 (universe +0.30, SPY +0.79). Lines failed: 2, 3, 4, 5, 7.
* **S1, hold 6 months: fails.** Train +1.32 a month (universe +1.37, SPY +1.47), t against the universe -0.27; validation +0.68 (universe +0.33, SPY +0.80). Lines failed: 2, 3, 4, 5, 7.
* **S2, hold 6 months: fails.** Train +1.81 a month (universe +1.37, SPY +1.47), t against the universe 1.31; validation +0.60 (universe +0.33, SPY +0.80). Lines failed: 3, 5, 6, 7.
* **S3, hold 6 months: fails.** Train +1.41 a month (universe +1.37, SPY +1.47), t against the universe 0.12; validation +0.14 (universe +0.33, SPY +0.80). Lines failed: 2, 3, 4, 5, 6, 7.
* **S4, hold 6 months: fails.** Train +1.37 a month (universe +1.37, SPY +1.47), t against the universe 0.04; validation +0.74 (universe +0.33, SPY +0.80). Lines failed: 2, 3, 4, 5, 7.
* **S5, hold 6 months: fails.** Train +1.22 a month (universe +1.37, SPY +1.47), t against the universe -0.71; validation +0.75 (universe +0.33, SPY +0.80). Lines failed: 2, 3, 4, 5, 7.
* **S1, hold 12 months: fails.** Train +1.36 a month (universe +1.37, SPY +1.48), t against the universe -0.14; validation +0.61 (universe +0.37, SPY +0.81). Lines failed: 2, 3, 4, 5, 7.
* **S2, hold 12 months: fails.** Train +1.75 a month (universe +1.37, SPY +1.48), t against the universe 1.17; validation +0.42 (universe +0.37, SPY +0.81). Lines failed: 3, 5, 6, 7.
* **S3, hold 12 months: fails.** Train +1.34 a month (universe +1.37, SPY +1.48), t against the universe -0.11; validation +0.18 (universe +0.37, SPY +0.81). Lines failed: 2, 3, 4, 5, 6, 7.
* **S4, hold 12 months: fails.** Train +1.37 a month (universe +1.37, SPY +1.48), t against the universe -0.06; validation +0.79 (universe +0.37, SPY +0.81). Lines failed: 2, 3, 4, 5, 7.
* **S5, hold 12 months: fails.** Train +1.26 a month (universe +1.37, SPY +1.48), t against the universe -0.70; validation +0.76 (universe +0.37, SPY +0.81). Lines failed: 2, 3, 4, 5, 7.

What the verdicts show, in plain words:

* **Train (2016-04 to 2021-12).** Four of the five signals did not beat the universe at all; their t values against the universe lie between minus 0.71 and plus 0.12. Only S2, plain sales growth, was ahead (about plus 0.4 percent a month), with a t of 1.17 to 1.31, short of the 2.0 required. Its train result comes largely from 2020 (plus 70.6 percent that year at the 6 month hold).
* **Validation (2022-01 to 2024-12).** Every cell was ahead of the universe on the mean except S3, but no cell beat SPY. SPY made about 0.8 percent a month while the average liquid stock made about 0.3.
* **S2 in validation** fell behind SPY and beat the universe in fewer than half the months.
* **S5, the combined signal,** was behind the universe in train and ahead in validation (t 1.68 at the 6 month hold). One half agreeing and the other not is what chance looks like.
* **The bottom tenth** did not do worse than the top tenth in train for S5 (plus 1.79 against plus 1.22 a month at the 6 month hold), which is the opposite of what the idea predicts.
* **The momentum control** stayed within about 0.2 percent a month of SPY in both periods at every hold, and none of its differences against SPY or against the universe has a t above 1.12. It is not a cell.
* The universe trailed SPY in both periods. In these years an equal weight basket of liquid stocks lost to the index, so any long only selection from it starts behind.

## Study A tables

Months 2016-04 to 2024-12. Train 2016-04 to 2021-12, validation 2022-01 to 2024-12. Returns in percent a month unless said otherwise, after the cost of 0.10 percent charged in a position's first month.

## Hold 3 months

### Reference: SPY, hold 3

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 1 | 1 | 1 |
| Mean monthly return | +1.45 | +0.79 | +1.23 |
| Median monthly return | +1.91 | +1.49 | +1.85 |
| Yearly return | +17.4 | +8.3 | +14.2 |
| Mean monthly, against SPY | +0.00 | +0.00 | +0.00 |
| t against SPY | nan | nan | nan |
| Share of months beating SPY | 0 | 0 | 0 |
| Worst month | -16.4 | -9.1 | -16.4 |
| Deepest fall from a peak | -23.0 | -23.6 | -23.6 |
| Share of the portfolio replaced each month | 33 | 33 | 33 |

By calendar year, percent for the year: 2016 +11.5, 2017 +20.9, 2018 -7.2, 2019 +33.5, 2020 +17.7, 2021 +28.1, 2022 -18.3, 2023 +24.2, 2024 +25.2

### Reference: universe, hold 3

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 1292 | 1431 | 1340 |
| Mean monthly return | +1.34 | +0.30 | +0.98 |
| Median monthly return | +1.63 | -0.56 | +1.54 |
| Yearly return | +14.8 | +1.6 | +10.1 |
| Mean monthly, against SPY | -0.12 | -0.48 | -0.24 |
| t against SPY | -0.44 | -1.17 | -1.08 |
| Share of months beating SPY | 43 | 42 | 43 |
| Worst month | -24.8 | -10.2 | -24.8 |
| Deepest fall from a peak | -32.3 | -25.5 | -32.3 |
| Share of the portfolio replaced each month | 4 | 4 | 4 |

By calendar year, percent for the year: 2016 +14.3, 2017 +17.1, 2018 -11.7, 2019 +30.1, 2020 +21.9, 2021 +17.9, 2022 -20.2, 2023 +17.2, 2024 +12.1

### Reference: momentum control, hold 3

| | Train | Validation | All |
|---|---|---|---|
| Months | 59 | 36 | 95 |
| Average number of companies | 165 | 208 | 180 |
| Mean monthly return | +1.62 | +0.91 | +1.35 |
| Median monthly return | +1.26 | +1.21 | +1.26 |
| Yearly return | +16.7 | +7.9 | +13.3 |
| Mean monthly, against SPY | +0.12 | +0.12 | +0.12 |
| t against SPY | 0.17 | 0.17 | 0.23 |
| Share of months beating SPY | 51 | 47 | 49 |
| Mean monthly, against the universe | +0.32 | +0.60 | +0.43 |
| t against the universe | 0.57 | 1.12 | 1.07 |
| Share of months beating the universe | 59 | 58 | 59 |
| Worst month | -22.3 | -15.4 | -22.3 |
| Deepest fall from a peak | -28.2 | -21.5 | -33.5 |
| Share of the portfolio replaced each month | 18 | 17 | 18 |

By calendar year, percent for the year: 2016 +0.0, 2017 +11.5, 2018 -10.6, 2019 +31.2, 2020 +56.3, 2021 +4.5, 2022 -13.8, 2023 +15.6, 2024 +26.0

### Cell S1, hold 3

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 168 | 199 | 179 |
| Mean monthly return | +1.26 | +0.74 | +1.08 |
| Median monthly return | +1.28 | -1.18 | +1.15 |
| Yearly return | +13.4 | +6.7 | +11.0 |
| Mean monthly, against SPY | -0.20 | -0.05 | -0.15 |
| t against SPY | -0.52 | -0.10 | -0.49 |
| Share of months beating SPY | 48 | 56 | 50 |
| Mean monthly, against the universe | -0.08 | +0.43 | +0.10 |
| t against the universe | -0.41 | 2.03 | 0.65 |
| Share of months beating the universe | 51 | 58 | 53 |
| Worst month | -26.1 | -10.9 | -26.1 |
| Deepest fall from a peak | -31.3 | -16.4 | -31.3 |
| Share of the portfolio replaced each month | 27 | 27 | 27 |

By calendar year, percent for the year: 2016 +16.3, 2017 +9.3, 2018 -17.7, 2019 +34.5, 2020 +20.4, 2021 +21.6, 2022 -12.7, 2023 +19.7, 2024 +16.2

For information. Bottom tenth, mean monthly: train +1.46, validation +0.10. Without the momentum names, mean monthly: train +1.18, validation +0.68. Share of the picks that are also in the momentum control: 16 percent.
Sector mix of the picks (today's labels): no label 18, Information Technology 12, Financials 12, Energy 10, Health Care 10, Consumer Discretionary 10, Industrials 10, Utilities 5, Materials 4, Real Estate 3, Communication Services 3, Consumer Staples 2.
Pass lines: 1 at least 50 companies on average, train and validation: yes; 2 train: mean above SPY and above the universe: NO; 3 train: t of 2.0 or more against the universe: NO; 4 train: beats the universe in 55 percent of months or more: NO; 5 validation: mean above SPY and above the universe: NO; 6 validation: beats the universe in more than half the months: yes; 7 without the momentum names, lines 2 and 5 still hold: NO.

### Cell S2, hold 3

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 142 | 162 | 149 |
| Mean monthly return | +1.77 | +0.62 | +1.38 |
| Median monthly return | +1.68 | +1.55 | +1.56 |
| Yearly return | +19.9 | +4.3 | +14.3 |
| Mean monthly, against SPY | +0.32 | -0.16 | +0.15 |
| t against SPY | 0.66 | -0.23 | 0.39 |
| Share of months beating SPY | 52 | 50 | 51 |
| Mean monthly, against the universe | +0.44 | +0.32 | +0.40 |
| t against the universe | 1.29 | 0.68 | 1.45 |
| Share of months beating the universe | 62 | 50 | 58 |
| Worst month | -22.5 | -16.8 | -22.5 |
| Deepest fall from a peak | -27.9 | -24.6 | -29.4 |
| Share of the portfolio replaced each month | 15 | 13 | 14 |

By calendar year, percent for the year: 2016 +4.9, 2017 +28.4, 2018 -14.4, 2019 +35.6, 2020 +63.6, 2021 +11.0, 2022 -20.9, 2023 +18.9, 2024 +20.5

For information. Bottom tenth, mean monthly: train +1.57, validation +0.31. Without the momentum names, mean monthly: train +1.68, validation +0.33. Share of the picks that are also in the momentum control: 24 percent.
Sector mix of the picks (today's labels): no label 20, Information Technology 19, Health Care 13, Industrials 10, Financials 9, Energy 8, Consumer Discretionary 8, Real Estate 4, Communication Services 3, Materials 2, Utilities 2, Consumer Staples 2.
Pass lines: 1 at least 50 companies on average, train and validation: yes; 2 train: mean above SPY and above the universe: yes; 3 train: t of 2.0 or more against the universe: NO; 4 train: beats the universe in 55 percent of months or more: yes; 5 validation: mean above SPY and above the universe: NO; 6 validation: beats the universe in more than half the months: NO; 7 without the momentum names, lines 2 and 5 still hold: NO.

### Cell S3, hold 3

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 135 | 152 | 141 |
| Mean monthly return | +1.19 | +0.25 | +0.87 |
| Median monthly return | +1.18 | +0.82 | +1.17 |
| Yearly return | +11.9 | -0.3 | +7.5 |
| Mean monthly, against SPY | -0.26 | -0.53 | -0.36 |
| t against SPY | -0.50 | -0.75 | -0.84 |
| Share of months beating SPY | 46 | 42 | 45 |
| Mean monthly, against the universe | -0.15 | -0.05 | -0.11 |
| t against the universe | -0.42 | -0.11 | -0.41 |
| Share of months beating the universe | 52 | 50 | 51 |
| Worst month | -23.1 | -13.8 | -23.1 |
| Deepest fall from a peak | -27.6 | -32.2 | -43.7 |
| Share of the portfolio replaced each month | 21 | 19 | 20 |

By calendar year, percent for the year: 2016 +11.5, 2017 +14.7, 2018 -15.4, 2019 +32.3, 2020 +41.0, 2021 -5.4, 2022 -28.6, 2023 +21.3, 2024 +14.3

For information. Bottom tenth, mean monthly: train +1.48, validation -0.41. Without the momentum names, mean monthly: train +0.99, validation -0.05. Share of the picks that are also in the momentum control: 22 percent.
Sector mix of the picks (today's labels): no label 26, Health Care 22, Information Technology 16, Industrials 7, Energy 7, Consumer Discretionary 5, Utilities 3, Real Estate 3, Financials 3, Materials 3, Communication Services 2, Consumer Staples 1.
Pass lines: 1 at least 50 companies on average, train and validation: yes; 2 train: mean above SPY and above the universe: NO; 3 train: t of 2.0 or more against the universe: NO; 4 train: beats the universe in 55 percent of months or more: NO; 5 validation: mean above SPY and above the universe: NO; 6 validation: beats the universe in more than half the months: NO; 7 without the momentum names, lines 2 and 5 still hold: NO.

### Cell S4, hold 3

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 153 | 173 | 160 |
| Mean monthly return | +1.28 | +0.66 | +1.07 |
| Median monthly return | +1.55 | +0.83 | +1.38 |
| Yearly return | +14.1 | +6.0 | +11.3 |
| Mean monthly, against SPY | -0.17 | -0.12 | -0.16 |
| t against SPY | -0.69 | -0.30 | -0.73 |
| Share of months beating SPY | 46 | 47 | 47 |
| Mean monthly, against the universe | -0.06 | +0.36 | +0.09 |
| t against the universe | -0.27 | 1.63 | 0.57 |
| Share of months beating the universe | 45 | 64 | 51 |
| Worst month | -25.7 | -10.7 | -25.7 |
| Deepest fall from a peak | -32.7 | -25.4 | -32.7 |
| Share of the portfolio replaced each month | 23 | 22 | 23 |

By calendar year, percent for the year: 2016 +10.4, 2017 +20.2, 2018 -14.3, 2019 +26.5, 2020 +11.2, 2021 +33.6, 2022 -20.0, 2023 +25.1, 2024 +18.9

For information. Bottom tenth, mean monthly: train +1.46, validation +0.28. Without the momentum names, mean monthly: train +1.21, validation +0.56. Share of the picks that are also in the momentum control: 14 percent.
Sector mix of the picks (today's labels): Industrials 20, Information Technology 14, Consumer Discretionary 14, no label 13, Financials 12, Health Care 9, Real Estate 5, Consumer Staples 4, Materials 4, Utilities 3, Energy 2, Communication Services 2.
Pass lines: 1 at least 50 companies on average, train and validation: yes; 2 train: mean above SPY and above the universe: NO; 3 train: t of 2.0 or more against the universe: NO; 4 train: beats the universe in 55 percent of months or more: NO; 5 validation: mean above SPY and above the universe: NO; 6 validation: beats the universe in more than half the months: yes; 7 without the momentum names, lines 2 and 5 still hold: NO.

### Cell S5, hold 3

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 114 | 144 | 124 |
| Mean monthly return | +1.33 | +0.51 | +1.05 |
| Median monthly return | +1.09 | +0.03 | +0.77 |
| Yearly return | +14.9 | +3.8 | +11.0 |
| Mean monthly, against SPY | -0.13 | -0.28 | -0.18 |
| t against SPY | -0.39 | -0.64 | -0.69 |
| Share of months beating SPY | 46 | 50 | 48 |
| Mean monthly, against the universe | -0.01 | +0.20 | +0.06 |
| t against the universe | -0.03 | 0.82 | 0.35 |
| Share of months beating the universe | 48 | 56 | 50 |
| Worst month | -19.0 | -12.3 | -19.0 |
| Deepest fall from a peak | -27.6 | -20.6 | -27.6 |
| Share of the portfolio replaced each month | 26 | 27 | 27 |

By calendar year, percent for the year: 2016 +10.2, 2017 +17.1, 2018 -12.6, 2019 +32.1, 2020 +19.0, 2021 +25.4, 2022 -14.1, 2023 +16.8, 2024 +11.4

For information. Bottom tenth, mean monthly: train +1.68, validation -0.14. Without the momentum names, mean monthly: train +1.39, validation +0.36. Share of the picks that are also in the momentum control: 20 percent.
Sector mix of the picks (today's labels): Information Technology 17, no label 17, Industrials 15, Consumer Discretionary 12, Health Care 11, Energy 6, Materials 5, Utilities 5, Financials 4, Consumer Staples 3, Real Estate 2, Communication Services 2.
Pass lines: 1 at least 50 companies on average, train and validation: yes; 2 train: mean above SPY and above the universe: NO; 3 train: t of 2.0 or more against the universe: NO; 4 train: beats the universe in 55 percent of months or more: NO; 5 validation: mean above SPY and above the universe: NO; 6 validation: beats the universe in more than half the months: yes; 7 without the momentum names, lines 2 and 5 still hold: NO.

## Hold 6 months

### Reference: SPY, hold 6

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 1 | 1 | 1 |
| Mean monthly return | +1.47 | +0.80 | +1.24 |
| Median monthly return | +1.93 | +1.51 | +1.87 |
| Yearly return | +17.6 | +8.5 | +14.4 |
| Mean monthly, against SPY | +0.00 | +0.00 | +0.00 |
| t against SPY | nan | nan | nan |
| Share of months beating SPY | 0 | 0 | 0 |
| Worst month | -16.4 | -9.1 | -16.4 |
| Deepest fall from a peak | -22.9 | -23.4 | -23.4 |
| Share of the portfolio replaced each month | 17 | 17 | 17 |

By calendar year, percent for the year: 2016 +11.6, 2017 +21.1, 2018 -7.0, 2019 +33.8, 2020 +17.9, 2021 +28.3, 2022 -18.2, 2023 +24.5, 2024 +25.5

### Reference: universe, hold 6

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 1392 | 1557 | 1449 |
| Mean monthly return | +1.37 | +0.33 | +1.01 |
| Median monthly return | +1.72 | -0.45 | +1.56 |
| Yearly return | +15.3 | +2.0 | +10.5 |
| Mean monthly, against SPY | -0.10 | -0.47 | -0.23 |
| t against SPY | -0.41 | -1.15 | -1.05 |
| Share of months beating SPY | 43 | 42 | 43 |
| Worst month | -24.4 | -10.1 | -24.4 |
| Deepest fall from a peak | -32.0 | -24.7 | -32.0 |
| Share of the portfolio replaced each month | 3 | 2 | 2 |

By calendar year, percent for the year: 2016 +14.5, 2017 +17.3, 2018 -11.4, 2019 +30.2, 2020 +22.8, 2021 +18.8, 2022 -19.4, 2023 +17.0, 2024 +12.5

### Reference: momentum control, hold 6

| | Train | Validation | All |
|---|---|---|---|
| Months | 59 | 36 | 95 |
| Average number of companies | 231 | 297 | 254 |
| Mean monthly return | +1.50 | +0.88 | +1.27 |
| Median monthly return | +1.09 | +1.08 | +1.09 |
| Yearly return | +15.4 | +7.4 | +12.3 |
| Mean monthly, against SPY | -0.00 | +0.07 | +0.03 |
| t against SPY | -0.00 | 0.10 | 0.05 |
| Share of months beating SPY | 51 | 50 | 51 |
| Mean monthly, against the universe | +0.18 | +0.54 | +0.32 |
| t against the universe | 0.32 | 1.06 | 0.81 |
| Share of months beating the universe | 56 | 58 | 57 |
| Worst month | -20.9 | -15.5 | -20.9 |
| Deepest fall from a peak | -27.4 | -22.7 | -35.5 |
| Share of the portfolio replaced each month | 12 | 12 | 12 |

By calendar year, percent for the year: 2016 +0.0, 2017 +10.0, 2018 -12.7, 2019 +32.3, 2020 +58.5, 2021 +0.4, 2022 -15.7, 2023 +16.3, 2024 +26.6

### Cell S1, hold 6

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 252 | 305 | 270 |
| Mean monthly return | +1.32 | +0.68 | +1.10 |
| Median monthly return | +1.29 | -1.03 | +1.25 |
| Yearly return | +14.3 | +6.1 | +11.4 |
| Mean monthly, against SPY | -0.15 | -0.12 | -0.14 |
| t against SPY | -0.41 | -0.25 | -0.48 |
| Share of months beating SPY | 45 | 56 | 49 |
| Mean monthly, against the universe | -0.04 | +0.34 | +0.09 |
| t against the universe | -0.27 | 1.52 | 0.70 |
| Share of months beating the universe | 45 | 53 | 48 |
| Worst month | -26.0 | -10.9 | -26.0 |
| Deepest fall from a peak | -31.7 | -16.4 | -31.7 |
| Share of the portfolio replaced each month | 14 | 14 | 14 |

By calendar year, percent for the year: 2016 +16.4, 2017 +14.1, 2018 -17.1, 2019 +31.2, 2020 +22.5, 2021 +21.6, 2022 -10.0, 2023 +16.5, 2024 +14.0

For information. Bottom tenth, mean monthly: train +1.41, validation +0.20. Without the momentum names, mean monthly: train +1.29, validation +0.60. Share of the picks that are also in the momentum control: 16 percent.
Sector mix of the picks (today's labels): no label 18, Information Technology 12, Financials 12, Energy 10, Health Care 10, Consumer Discretionary 10, Industrials 10, Utilities 5, Materials 4, Real Estate 3, Communication Services 3, Consumer Staples 2.
Pass lines: 1 at least 50 companies on average, train and validation: yes; 2 train: mean above SPY and above the universe: NO; 3 train: t of 2.0 or more against the universe: NO; 4 train: beats the universe in 55 percent of months or more: NO; 5 validation: mean above SPY and above the universe: NO; 6 validation: beats the universe in more than half the months: yes; 7 without the momentum names, lines 2 and 5 still hold: NO.

### Cell S2, hold 6

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 187 | 212 | 195 |
| Mean monthly return | +1.81 | +0.60 | +1.40 |
| Median monthly return | +1.58 | +1.66 | +1.58 |
| Yearly return | +20.4 | +4.0 | +14.5 |
| Mean monthly, against SPY | +0.34 | -0.20 | +0.15 |
| t against SPY | 0.71 | -0.29 | 0.39 |
| Share of months beating SPY | 52 | 44 | 50 |
| Mean monthly, against the universe | +0.44 | +0.27 | +0.38 |
| t against the universe | 1.31 | 0.58 | 1.41 |
| Share of months beating the universe | 61 | 47 | 56 |
| Worst month | -22.6 | -16.6 | -22.6 |
| Deepest fall from a peak | -26.9 | -24.0 | -29.1 |
| Share of the portfolio replaced each month | 10 | 9 | 10 |

By calendar year, percent for the year: 2016 +5.1, 2017 +31.2, 2018 -15.5, 2019 +33.2, 2020 +70.6, 2021 +9.9, 2022 -20.6, 2023 +16.1, 2024 +22.1

For information. Bottom tenth, mean monthly: train +1.56, validation +0.43. Without the momentum names, mean monthly: train +1.77, validation +0.36. Share of the picks that are also in the momentum control: 24 percent.
Sector mix of the picks (today's labels): no label 20, Information Technology 19, Health Care 13, Industrials 10, Financials 9, Energy 8, Consumer Discretionary 8, Real Estate 4, Communication Services 3, Materials 2, Utilities 2, Consumer Staples 2.
Pass lines: 1 at least 50 companies on average, train and validation: yes; 2 train: mean above SPY and above the universe: yes; 3 train: t of 2.0 or more against the universe: NO; 4 train: beats the universe in 55 percent of months or more: yes; 5 validation: mean above SPY and above the universe: NO; 6 validation: beats the universe in more than half the months: NO; 7 without the momentum names, lines 2 and 5 still hold: NO.

### Cell S3, hold 6

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 193 | 216 | 201 |
| Mean monthly return | +1.41 | +0.14 | +0.97 |
| Median monthly return | +1.20 | +0.54 | +1.17 |
| Yearly return | +14.8 | -1.4 | +9.0 |
| Mean monthly, against SPY | -0.06 | -0.66 | -0.27 |
| t against SPY | -0.12 | -0.95 | -0.65 |
| Share of months beating SPY | 48 | 39 | 45 |
| Mean monthly, against the universe | +0.04 | -0.19 | -0.04 |
| t against the universe | 0.12 | -0.44 | -0.14 |
| Share of months beating the universe | 52 | 42 | 49 |
| Worst month | -22.8 | -13.3 | -22.8 |
| Deepest fall from a peak | -27.9 | -30.0 | -39.3 |
| Share of the portfolio replaced each month | 12 | 11 | 12 |

By calendar year, percent for the year: 2016 +12.5, 2017 +17.5, 2018 -12.7, 2019 +29.9, 2020 +49.5, 2021 -1.3, 2022 -26.0, 2023 +17.4, 2024 +10.4

For information. Bottom tenth, mean monthly: train +1.62, validation -0.32. Without the momentum names, mean monthly: train +1.27, validation -0.13. Share of the picks that are also in the momentum control: 22 percent.
Sector mix of the picks (today's labels): no label 26, Health Care 22, Information Technology 16, Industrials 7, Energy 7, Consumer Discretionary 5, Utilities 3, Real Estate 3, Financials 3, Materials 3, Communication Services 2, Consumer Staples 1.
Pass lines: 1 at least 50 companies on average, train and validation: yes; 2 train: mean above SPY and above the universe: NO; 3 train: t of 2.0 or more against the universe: NO; 4 train: beats the universe in 55 percent of months or more: NO; 5 validation: mean above SPY and above the universe: NO; 6 validation: beats the universe in more than half the months: NO; 7 without the momentum names, lines 2 and 5 still hold: NO.

### Cell S4, hold 6

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 223 | 253 | 233 |
| Mean monthly return | +1.37 | +0.74 | +1.15 |
| Median monthly return | +1.70 | +0.57 | +1.38 |
| Yearly return | +15.5 | +6.8 | +12.4 |
| Mean monthly, against SPY | -0.10 | -0.07 | -0.09 |
| t against SPY | -0.45 | -0.16 | -0.44 |
| Share of months beating SPY | 42 | 56 | 47 |
| Mean monthly, against the universe | +0.01 | +0.40 | +0.14 |
| t against the universe | 0.04 | 1.74 | 1.05 |
| Share of months beating the universe | 49 | 58 | 52 |
| Worst month | -24.3 | -10.6 | -24.3 |
| Deepest fall from a peak | -30.9 | -27.0 | -30.9 |
| Share of the portfolio replaced each month | 13 | 13 | 13 |

By calendar year, percent for the year: 2016 +9.6, 2017 +20.8, 2018 -10.4, 2019 +27.4, 2020 +17.3, 2021 +29.3, 2022 -21.1, 2023 +27.2, 2024 +21.4

For information. Bottom tenth, mean monthly: train +1.57, validation +0.33. Without the momentum names, mean monthly: train +1.29, validation +0.59. Share of the picks that are also in the momentum control: 14 percent.
Sector mix of the picks (today's labels): Industrials 20, Information Technology 14, Consumer Discretionary 14, no label 13, Financials 12, Health Care 9, Real Estate 5, Consumer Staples 4, Materials 4, Utilities 3, Energy 2, Communication Services 2.
Pass lines: 1 at least 50 companies on average, train and validation: yes; 2 train: mean above SPY and above the universe: NO; 3 train: t of 2.0 or more against the universe: NO; 4 train: beats the universe in 55 percent of months or more: NO; 5 validation: mean above SPY and above the universe: NO; 6 validation: beats the universe in more than half the months: yes; 7 without the momentum names, lines 2 and 5 still hold: NO.

### Cell S5, hold 6

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 172 | 221 | 189 |
| Mean monthly return | +1.22 | +0.75 | +1.06 |
| Median monthly return | +1.26 | -0.02 | +1.21 |
| Yearly return | +13.5 | +6.8 | +11.2 |
| Mean monthly, against SPY | -0.25 | -0.05 | -0.18 |
| t against SPY | -0.91 | -0.12 | -0.76 |
| Share of months beating SPY | 39 | 53 | 44 |
| Mean monthly, against the universe | -0.14 | +0.41 | +0.05 |
| t against the universe | -0.71 | 1.68 | 0.30 |
| Share of months beating the universe | 49 | 67 | 55 |
| Worst month | -20.3 | -12.2 | -20.3 |
| Deepest fall from a peak | -30.7 | -18.0 | -30.7 |
| Share of the portfolio replaced each month | 14 | 14 | 14 |

By calendar year, percent for the year: 2016 +11.0, 2017 +19.0, 2018 -14.3, 2019 +26.7, 2020 +18.9, 2021 +21.6, 2022 -10.8, 2023 +18.3, 2024 +15.5

For information. Bottom tenth, mean monthly: train +1.79, validation +0.03. Without the momentum names, mean monthly: train +1.28, validation +0.58. Share of the picks that are also in the momentum control: 20 percent.
Sector mix of the picks (today's labels): Information Technology 17, no label 17, Industrials 15, Consumer Discretionary 12, Health Care 11, Energy 6, Materials 5, Utilities 5, Financials 4, Consumer Staples 3, Real Estate 2, Communication Services 2.
Pass lines: 1 at least 50 companies on average, train and validation: yes; 2 train: mean above SPY and above the universe: NO; 3 train: t of 2.0 or more against the universe: NO; 4 train: beats the universe in 55 percent of months or more: NO; 5 validation: mean above SPY and above the universe: NO; 6 validation: beats the universe in more than half the months: yes; 7 without the momentum names, lines 2 and 5 still hold: NO.

## Hold 12 months

### Reference: SPY, hold 12

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 1 | 1 | 1 |
| Mean monthly return | +1.48 | +0.81 | +1.25 |
| Median monthly return | +1.94 | +1.52 | +1.87 |
| Yearly return | +17.7 | +8.6 | +14.5 |
| Mean monthly, against SPY | +0.00 | +0.00 | +0.00 |
| t against SPY | nan | nan | nan |
| Share of months beating SPY | 0 | 0 | 0 |
| Worst month | -16.4 | -9.1 | -16.4 |
| Deepest fall from a peak | -22.9 | -23.4 | -23.4 |
| Share of the portfolio replaced each month | 8 | 8 | 8 |

By calendar year, percent for the year: 2016 +11.6, 2017 +21.2, 2018 -6.9, 2019 +33.9, 2020 +18.0, 2021 +28.5, 2022 -18.1, 2023 +24.6, 2024 +25.6

### Reference: universe, hold 12

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 1506 | 1753 | 1591 |
| Mean monthly return | +1.37 | +0.37 | +1.03 |
| Median monthly return | +1.74 | -0.36 | +1.55 |
| Yearly return | +15.5 | +2.6 | +10.9 |
| Mean monthly, against SPY | -0.10 | -0.44 | -0.22 |
| t against SPY | -0.42 | -1.10 | -1.03 |
| Share of months beating SPY | 42 | 44 | 43 |
| Worst month | -24.0 | -10.0 | -24.0 |
| Deepest fall from a peak | -31.6 | -23.7 | -31.6 |
| Share of the portfolio replaced each month | 2 | 1 | 2 |

By calendar year, percent for the year: 2016 +14.5, 2017 +17.4, 2018 -10.9, 2019 +30.3, 2020 +22.2, 2021 +19.8, 2022 -18.3, 2023 +16.8, 2024 +13.1

### Reference: momentum control, hold 12

| | Train | Validation | All |
|---|---|---|---|
| Months | 59 | 36 | 95 |
| Average number of companies | 337 | 460 | 380 |
| Mean monthly return | +1.30 | +0.78 | +1.10 |
| Median monthly return | +1.21 | +1.34 | +1.21 |
| Yearly return | +13.1 | +6.2 | +10.4 |
| Mean monthly, against SPY | -0.22 | -0.03 | -0.15 |
| t against SPY | -0.36 | -0.05 | -0.32 |
| Share of months beating SPY | 51 | 50 | 51 |
| Mean monthly, against the universe | -0.04 | +0.40 | +0.13 |
| t against the universe | -0.09 | 0.80 | 0.36 |
| Share of months beating the universe | 53 | 53 | 53 |
| Worst month | -19.6 | -16.0 | -19.6 |
| Deepest fall from a peak | -26.3 | -28.1 | -41.2 |
| Share of the portfolio replaced each month | 8 | 8 | 8 |

By calendar year, percent for the year: 2016 +0.0, 2017 +9.7, 2018 -14.6, 2019 +32.3, 2020 +59.0, 2021 -7.1, 2022 -21.4, 2023 +16.6, 2024 +30.5

### Cell S1, hold 12

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 367 | 486 | 408 |
| Mean monthly return | +1.36 | +0.61 | +1.10 |
| Median monthly return | +1.57 | -0.42 | +1.20 |
| Yearly return | +14.8 | +5.2 | +11.4 |
| Mean monthly, against SPY | -0.12 | -0.20 | -0.15 |
| t against SPY | -0.37 | -0.39 | -0.53 |
| Share of months beating SPY | 46 | 58 | 50 |
| Mean monthly, against the universe | -0.02 | +0.24 | +0.07 |
| t against the universe | -0.14 | 1.04 | 0.57 |
| Share of months beating the universe | 48 | 56 | 50 |
| Worst month | -24.9 | -13.0 | -24.9 |
| Deepest fall from a peak | -32.4 | -17.8 | -32.4 |
| Share of the portfolio replaced each month | 8 | 8 | 8 |

By calendar year, percent for the year: 2016 +16.2, 2017 +15.0, 2018 -16.3, 2019 +28.8, 2020 +27.1, 2021 +20.6, 2022 -13.1, 2023 +16.7, 2024 +14.8

For information. Bottom tenth, mean monthly: train +1.42, validation +0.36. Without the momentum names, mean monthly: train +1.34, validation +0.51. Share of the picks that are also in the momentum control: 16 percent.
Sector mix of the picks (today's labels): no label 18, Information Technology 12, Financials 12, Energy 10, Health Care 10, Consumer Discretionary 10, Industrials 10, Utilities 5, Materials 4, Real Estate 3, Communication Services 3, Consumer Staples 2.
Pass lines: 1 at least 50 companies on average, train and validation: yes; 2 train: mean above SPY and above the universe: NO; 3 train: t of 2.0 or more against the universe: NO; 4 train: beats the universe in 55 percent of months or more: NO; 5 validation: mean above SPY and above the universe: NO; 6 validation: beats the universe in more than half the months: yes; 7 without the momentum names, lines 2 and 5 still hold: NO.

### Cell S2, hold 12

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 253 | 311 | 273 |
| Mean monthly return | +1.75 | +0.42 | +1.30 |
| Median monthly return | +1.63 | +1.27 | +1.63 |
| Yearly return | +19.8 | +1.9 | +13.3 |
| Mean monthly, against SPY | +0.28 | -0.39 | +0.05 |
| t against SPY | 0.61 | -0.60 | 0.13 |
| Share of months beating SPY | 52 | 44 | 50 |
| Mean monthly, against the universe | +0.38 | +0.05 | +0.27 |
| t against the universe | 1.17 | 0.12 | 1.04 |
| Share of months beating the universe | 59 | 50 | 56 |
| Worst month | -22.5 | -16.1 | -22.5 |
| Deepest fall from a peak | -26.5 | -29.5 | -34.9 |
| Share of the portfolio replaced each month | 7 | 7 | 7 |

By calendar year, percent for the year: 2016 +5.6, 2017 +28.6, 2018 -12.9, 2019 +31.0, 2020 +71.3, 2021 +6.4, 2022 -26.1, 2023 +18.0, 2024 +21.5

For information. Bottom tenth, mean monthly: train +1.55, validation +0.58. Without the momentum names, mean monthly: train +1.72, validation +0.25. Share of the picks that are also in the momentum control: 24 percent.
Sector mix of the picks (today's labels): no label 20, Information Technology 19, Health Care 13, Industrials 10, Financials 9, Energy 8, Consumer Discretionary 8, Real Estate 4, Communication Services 3, Materials 2, Utilities 2, Consumer Staples 2.
Pass lines: 1 at least 50 companies on average, train and validation: yes; 2 train: mean above SPY and above the universe: yes; 3 train: t of 2.0 or more against the universe: NO; 4 train: beats the universe in 55 percent of months or more: yes; 5 validation: mean above SPY and above the universe: NO; 6 validation: beats the universe in more than half the months: NO; 7 without the momentum names, lines 2 and 5 still hold: NO.

### Cell S3, hold 12

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 279 | 332 | 297 |
| Mean monthly return | +1.34 | +0.18 | +0.94 |
| Median monthly return | +1.20 | +0.98 | +1.07 |
| Yearly return | +14.2 | -0.8 | +8.8 |
| Mean monthly, against SPY | -0.14 | -0.63 | -0.31 |
| t against SPY | -0.29 | -0.98 | -0.81 |
| Share of months beating SPY | 46 | 44 | 46 |
| Mean monthly, against the universe | -0.04 | -0.20 | -0.09 |
| t against the universe | -0.11 | -0.51 | -0.37 |
| Share of months beating the universe | 51 | 47 | 50 |
| Worst month | -21.8 | -13.5 | -21.8 |
| Deepest fall from a peak | -29.5 | -27.9 | -37.2 |
| Share of the portfolio replaced each month | 7 | 7 | 7 |

By calendar year, percent for the year: 2016 +12.5, 2017 +17.1, 2018 -12.4, 2019 +27.0, 2020 +49.5, 2021 -2.0, 2022 -25.7, 2023 +17.4, 2024 +12.1

For information. Bottom tenth, mean monthly: train +1.60, validation -0.19. Without the momentum names, mean monthly: train +1.30, validation -0.05. Share of the picks that are also in the momentum control: 22 percent.
Sector mix of the picks (today's labels): no label 26, Health Care 22, Information Technology 16, Industrials 7, Energy 7, Consumer Discretionary 5, Utilities 3, Real Estate 3, Financials 3, Materials 3, Communication Services 2, Consumer Staples 1.
Pass lines: 1 at least 50 companies on average, train and validation: yes; 2 train: mean above SPY and above the universe: NO; 3 train: t of 2.0 or more against the universe: NO; 4 train: beats the universe in 55 percent of months or more: NO; 5 validation: mean above SPY and above the universe: NO; 6 validation: beats the universe in more than half the months: NO; 7 without the momentum names, lines 2 and 5 still hold: NO.

### Cell S4, hold 12

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 335 | 392 | 355 |
| Mean monthly return | +1.37 | +0.79 | +1.17 |
| Median monthly return | +1.90 | +0.47 | +1.52 |
| Yearly return | +15.5 | +7.4 | +12.7 |
| Mean monthly, against SPY | -0.11 | -0.03 | -0.08 |
| t against SPY | -0.56 | -0.06 | -0.43 |
| Share of months beating SPY | 41 | 56 | 46 |
| Mean monthly, against the universe | -0.01 | +0.41 | +0.14 |
| t against the universe | -0.06 | 1.75 | 1.12 |
| Share of months beating the universe | 48 | 64 | 53 |
| Worst month | -23.5 | -10.6 | -23.5 |
| Deepest fall from a peak | -30.5 | -27.9 | -30.5 |
| Share of the portfolio replaced each month | 8 | 7 | 8 |

By calendar year, percent for the year: 2016 +9.7, 2017 +20.8, 2018 -9.9, 2019 +29.0, 2020 +17.4, 2021 +26.7, 2022 -21.2, 2023 +28.2, 2024 +22.8

For information. Bottom tenth, mean monthly: train +1.61, validation +0.35. Without the momentum names, mean monthly: train +1.36, validation +0.61. Share of the picks that are also in the momentum control: 14 percent.
Sector mix of the picks (today's labels): Industrials 20, Information Technology 14, Consumer Discretionary 14, no label 13, Financials 12, Health Care 9, Real Estate 5, Consumer Staples 4, Materials 4, Utilities 3, Energy 2, Communication Services 2.
Pass lines: 1 at least 50 companies on average, train and validation: yes; 2 train: mean above SPY and above the universe: NO; 3 train: t of 2.0 or more against the universe: NO; 4 train: beats the universe in 55 percent of months or more: NO; 5 validation: mean above SPY and above the universe: NO; 6 validation: beats the universe in more than half the months: yes; 7 without the momentum names, lines 2 and 5 still hold: NO.

### Cell S5, hold 12

| | Train | Validation | All |
|---|---|---|---|
| Months | 69 | 36 | 105 |
| Average number of companies | 261 | 355 | 293 |
| Mean monthly return | +1.26 | +0.76 | +1.09 |
| Median monthly return | +1.42 | +0.16 | +1.33 |
| Yearly return | +14.0 | +7.0 | +11.6 |
| Mean monthly, against SPY | -0.22 | -0.05 | -0.16 |
| t against SPY | -0.89 | -0.10 | -0.70 |
| Share of months beating SPY | 42 | 58 | 48 |
| Mean monthly, against the universe | -0.11 | +0.39 | +0.06 |
| t against the universe | -0.70 | 1.61 | 0.43 |
| Share of months beating the universe | 49 | 64 | 54 |
| Worst month | -20.6 | -13.5 | -20.6 |
| Deepest fall from a peak | -29.3 | -22.8 | -29.3 |
| Share of the portfolio replaced each month | 9 | 8 | 8 |

By calendar year, percent for the year: 2016 +11.3, 2017 +19.2, 2018 -15.1, 2019 +28.0, 2020 +21.9, 2021 +21.3, 2022 -16.5, 2023 +21.6, 2024 +20.5

For information. Bottom tenth, mean monthly: train +1.75, validation +0.28. Without the momentum names, mean monthly: train +1.32, validation +0.53. Share of the picks that are also in the momentum control: 20 percent.
Sector mix of the picks (today's labels): Information Technology 17, no label 17, Industrials 15, Consumer Discretionary 12, Health Care 11, Energy 6, Materials 5, Utilities 5, Financials 4, Consumer Staples 3, Real Estate 2, Communication Services 2.
Pass lines: 1 at least 50 companies on average, train and validation: yes; 2 train: mean above SPY and above the universe: NO; 3 train: t of 2.0 or more against the universe: NO; 4 train: beats the universe in 55 percent of months or more: NO; 5 validation: mean above SPY and above the universe: NO; 6 validation: beats the universe in more than half the months: yes; 7 without the momentum names, lines 2 and 5 still hold: NO.

## What the rule picks: S5, the 20 highest ranked companies

### Formation day 2017-06-30

| Rank | Ticker | S5 | S1 | S3 | S4 |
|---|---|---|---|---|---|
| 1 | VRTX | 0.974 | +0.698 | +0.415 | +3.20 |
| 2 | AAOI | 0.943 | +0.305 | +0.284 | +2.26 |
| 3 | LRCX | 0.938 | +0.319 | +0.105 | +2.54 |
| 4 | SM | 0.929 | +1.354 | +4.126 | +1.23 |
| 5 | COG | 0.917 | +0.710 | +0.564 | +1.28 |
| 6 | MU | 0.916 | +0.399 | +0.226 | +1.57 |
| 7 | IRBT | 0.914 | +0.259 | +0.086 | +1.96 |
| 8 | RSPP | 0.882 | +1.372 | +0.583 | +0.74 |
| 9 | SWN | 0.882 | +0.466 | +2.214 | +0.83 |
| 10 | DVN | 0.881 | +0.508 | +1.845 | +0.80 |
| 11 | GPOR | 0.881 | +1.788 | +1.793 | +0.67 |
| 12 | MTDR | 0.876 | +1.790 | +2.714 | +0.61 |
| 13 | CLR | 0.876 | +0.557 | +0.640 | +0.77 |
| 14 | AR | 0.874 | +1.486 | +0.310 | +0.70 |
| 15 | BTU | 0.873 | +0.194 | +0.249 | +1.07 |
| 16 | UCTT | 0.861 | +0.135 | +0.103 | +1.19 |
| 17 | RES | 0.860 | +0.752 | +0.402 | +0.63 |
| 18 | NTAP | 0.857 | +0.060 | +0.120 | +1.89 |
| 19 | EGN | 0.856 | +1.285 | +2.609 | +0.47 |
| 20 | XEC | 0.846 | +0.631 | +1.651 | +0.46 |

### Formation day 2019-06-28

| Rank | Ticker | S5 | S1 | S3 | S4 |
|---|---|---|---|---|---|
| 1 | OLED | 0.962 | +1.409 | +0.288 | +1.21 |
| 2 | BR | 0.955 | +0.201 | +0.069 | +3.04 |
| 3 | RGLD | 0.953 | +0.093 | +2.062 | +1.85 |
| 4 | MKL | 0.953 | +0.942 | +0.255 | +1.10 |
| 5 | PAYX | 0.951 | +0.196 | +0.064 | +3.07 |
| 6 | SAM | 0.948 | +0.230 | +0.068 | +2.02 |
| 7 | IONS | 0.940 | +0.943 | +0.432 | +0.78 |
| 8 | HAS | 0.939 | +0.152 | +0.162 | +1.26 |
| 9 | CBS | 0.938 | +0.082 | +0.089 | +2.38 |
| 10 | AFG | 0.938 | +0.315 | +0.097 | +1.14 |
| 11 | INCY | 0.935 | +0.113 | +0.324 | +1.12 |
| 12 | MRCY | 0.924 | +0.152 | +0.068 | +1.34 |
| 13 | AAT | 0.923 | +0.046 | +0.178 | +2.10 |
| 14 | HF | 0.917 | +0.047 | +0.098 | +2.29 |
| 15 | GWRE | 0.917 | +0.126 | +0.111 | +0.99 |
| 16 | AZPN | 0.908 | +0.051 | +0.072 | +1.87 |
| 17 | SIG | 0.900 | +0.027 | +0.386 | +1.50 |
| 18 | BHC | 0.900 | +0.030 | +1.286 | +1.28 |
| 19 | ACIA | 0.897 | +0.205 | +0.230 | +0.46 |
| 20 | PUMP | 0.882 | +0.062 | +0.046 | +1.30 |

### Formation day 2021-06-30

| Rank | Ticker | S5 | S1 | S3 | S4 |
|---|---|---|---|---|---|
| 1 | BKE | 0.968 | +1.415 | +0.394 | +2.57 |
| 2 | CTRN | 0.954 | +1.264 | +0.374 | +2.31 |
| 3 | DKS | 0.950 | +0.991 | +0.303 | +2.40 |
| 4 | FIVE | 0.947 | +1.726 | +0.466 | +2.09 |
| 5 | TRGP | 0.943 | +0.733 | +1.109 | +1.96 |
| 6 | GES | 0.940 | +1.228 | +0.675 | +1.93 |
| 7 | AEO | 0.940 | +0.892 | +0.778 | +1.94 |
| 8 | HIBB | 0.940 | +0.675 | +0.299 | +2.38 |
| 9 | M | 0.934 | +0.747 | +1.411 | +1.85 |
| 10 | ANF | 0.933 | +0.663 | +0.504 | +2.05 |
| 11 | MKL | 0.933 | +7.340 | +5.635 | +1.72 |
| 12 | PVH | 0.933 | +0.744 | +1.001 | +1.86 |
| 13 | SIG | 0.929 | +0.967 | +0.451 | +1.90 |
| 14 | URBN | 0.920 | +0.645 | +0.417 | +1.92 |
| 15 | PR | 0.919 | +0.420 | +3.334 | +1.82 |
| 16 | RVTY | 0.913 | +0.323 | +0.289 | +2.34 |
| 17 | GAP | 0.913 | +0.948 | +0.651 | +1.69 |
| 18 | RH | 0.913 | +0.561 | +0.145 | +2.50 |
| 19 | UAA | 0.912 | +0.377 | +0.685 | +1.87 |
| 20 | FL | 0.906 | +0.845 | +0.220 | +1.90 |

### Formation day 2023-06-30

| Rank | Ticker | S5 | S1 | S3 | S4 |
|---|---|---|---|---|---|
| 1 | IDCC | 0.982 | +0.951 | +0.291 | +2.77 |
| 2 | MUR | 0.969 | +0.229 | +0.429 | +2.31 |
| 3 | EOG | 0.968 | +0.406 | +0.288 | +2.12 |
| 4 | CRC | 0.962 | +5.617 | +1.619 | +1.33 |
| 5 | NCLH | 0.958 | +0.374 | +1.325 | +1.49 |
| 6 | RHP | 0.954 | +0.137 | +0.189 | +3.49 |
| 7 | WMB | 0.951 | +0.321 | +0.182 | +1.99 |
| 8 | RCL | 0.943 | +0.073 | +0.905 | +2.22 |
| 9 | PEG | 0.939 | +0.596 | +0.461 | +1.08 |
| 10 | DLB | 0.931 | +0.172 | +0.161 | +1.77 |
| 11 | APP | 0.930 | +0.259 | +0.290 | +1.17 |
| 12 | SDGR | 0.925 | +0.100 | +0.118 | +2.21 |
| 13 | VRT | 0.924 | +0.142 | +0.125 | +1.66 |
| 14 | VST | 0.923 | +0.249 | +0.348 | +1.03 |
| 15 | CZR | 0.921 | +0.146 | +0.217 | +1.27 |
| 16 | RPRX | 0.916 | +0.234 | +0.309 | +0.97 |
| 17 | KBR | 0.914 | +0.350 | +0.103 | +1.25 |
| 18 | CDAY | 0.907 | +0.072 | +0.168 | +1.78 |
| 19 | AR | 0.906 | +0.918 | +0.495 | +0.65 |
| 20 | CALM | 0.904 | +0.038 | +0.326 | +2.39 |

## Limits

* Companies that could not be matched to a ticker are missing, so the store is fuller than before but not complete. 74 pieces are still dropped because two companies claim them, 153 because no company does (among them IGT, Z and VIAC), and banks that do not file with the SEC are absent.
* The rule for several claimants was written by me on Ian's word and has not been reviewed by the design chat.
* A reused ticker without a gap in its bars (MON) is given whole to one company; bars of the later user are then counted as the first company's.
* A company that stops trading is held at its last price; a takeover premium paid after the last bar and a final loss in bankruptcy are both missed.
* Figures become public on the filed date of the 10-Q or 10-K, which is later than the earnings release, so the study is late by days to weeks, never early. An effect that is spent in the first days after the release would not be seen here.
* Banks, insurers and others that do not report operating profit drop out of S3 and S5.
* Earnings per share are used as first reported and are not corrected for share splits, so a split between q0 and the quarter a year before distorts S4 for that company.
* The split adjusted close used for the 5 dollar rule is adjusted for splits up to today, including splits after 2024.
* The dividend adjusted series is adjusted back from today. Returns inside the period are not affected, but stored values will differ from a later download.
* Sector labels are today's, and 17 to 20 percent of the picks have no label, mostly delisted companies.
* No bars before 2016-01-04: the momentum control is missing for the cohorts of 2016.
* December 2024 ends at the close of 2024-12-31 and not at the next open.
* Today's easy to borrow flag is not used: the study is long only.
* The period is nine years with one long rise, one crash and one bear market. Fifteen cells were tested; none came near the bar, so the count of cells does not change the conclusion.

## Files

* Scripts: `ops/tools/research/lh_fetch.py`, `lh_build.py`, `lh_a.py`; tests `tests/unit/test_lh_build.py`, `tests/unit/test_lh_a.py` (41 tests). Unit suite 1,269 passed, 1 skipped.
* Passed cells: `ops/tools/research/lh_a_passed.json` (empty).
* Data, outside the repo in `/home/trader/research/lh/`: `sec/` (bulk facts file 1.4 GB and 44 `sub.txt`), `prices/raw/` (Alpaca bars as downloaded), `prices/store.pkl` (9.8 million bars, 6,604 companies and SPY), `prices/pieces.json`, `quarters.pkl`, `companies.json`, `data_report.md`, `tables.md`, `verdicts.md`, `lists.md`.
* The store and the quarterly figures can be used again for another long horizon study without any new download.
