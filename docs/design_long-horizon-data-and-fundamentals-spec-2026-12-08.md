# Specification: long horizon price data, and study A (improving business figures)

Date: 2026-12-08. Written by the design chat. For Claude Code on the trading machine. Facts used: `docs/claude_long-horizon-facts-2026-12-08.md`. Background: Ian decided on 2026-12-08 that intraday trading does not win (all lanes are shadow since v0.32.3) and that the search moves to trades held for months.

## 0. Limits

* Research only. Nothing in `src/` or `config/`, no migration, no service start, stop or restart, no orders, no model call.
* Scripts in `ops/tools/research/` with unit tests. Data and results outside the repo in `/home/trader/research/lh/`.
* **The lock.** The new price store holds no bar after 2024-12-31. Every reported figure filed on or after 2025-01-01 is dropped when the file is loaded. No return, rank or portfolio is formed from anything in 2025 or later. Unit tests must prove all three.
* Downloads run after 16:00 Central and before 04:00 Central, detached, lowest priority, resumable. SEC: at most 1 request a second, the pipeline's registered User-Agent, stop at once on a 403 or 429. Alpaca: at most 100 requests a minute.
* The signals, cells and pass marks below are fixed. If something cannot be done as written, stop and report; do not choose a replacement.

## 1. The question

Do companies whose reported business is getting better (sales growing faster, margins widening, profits above their own past pattern) beat SPY when bought and held for 3, 6 or 12 months?

## Part 1: data

### 2. Reported figures

1. Download the SEC bulk file `https://www.sec.gov/Archives/edgar/daily-index/xbrl/companyfacts.zip` (one request, about 1.4 GB). Keep it in `/home/trader/research/lh/sec/`.
2. Download the SEC Financial Statement Data Sets for 2014 Q1 to 2024 Q4 (44 quarterly files). Only `sub.txt` of each is needed; it gives each filing's company number, form, filed date and the name of its data file (`instance`).
3. From the bulk file keep, for every company, the facts with forms 10-Q and 10-K (and their amendments) for these tags, in this order of preference:
   * Sales: `Revenues`, `RevenueFromContractWithCustomerExcludingAssessedTax`, `SalesRevenueNet`, `RevenueFromContractWithCustomerIncludingAssessedTax`.
   * Operating profit: `OperatingIncomeLoss`.
   * Earnings per share: `EarningsPerShareDiluted`.
4. **As first reported.** For each tag and each period (start date and end date), use the value with the earliest `filed` date, and that date is the day the figure became public. Later restated values are never used.
5. **Quarters.** A quarter is a fact whose period is 80 to 100 days long. The fourth quarter is usually not reported alone: derive it as the annual figure (period 350 to 380 days) minus the nine month figure ending at the third quarter (period 260 to 290 days), or minus the three quarters if there is no nine month figure. A derived fourth quarter becomes public on the filed date of the annual figure.

### 3. Prices, including companies that no longer trade

The present file `/home/trader/research/combo/daily.pkl` holds only symbols that trade today and has no dividends. Build a new store `/home/trader/research/lh/prices/` as follows.

1. **Companies.** Every company number that filed a 10-K or 10-Q from 2014-01-01 to 2024-12-31 (from the `sub.txt` files).
2. **Ticker.** For a company in the SEC's current ticker file, that ticker. For any other company, the candidate ticker is the leading letters of its `instance` file names (for example `twtr-20220930.htm` gives TWTR), taking the most frequent one. Companies with no candidate are counted and listed as unmatched.
3. **Bars.** For every ticker, daily bars from Alpaca (SIP feed) from 2015-01-01 to 2024-12-31, twice: `adjustment=split` (for the price and volume filters) and `adjustment=all` (for returns, so dividends are included). Never ask for a bar after 2024-12-31.
4. **One ticker, several companies.** Alpaca stores bars by ticker, and tickers are reused. Split each ticker's series at every gap of more than 10 sessions. Give each piece to the company whose 10-K and 10-Q filed dates fall inside the piece or within 200 days before its first bar or after its last bar. A piece that no company claims is dropped. If two companies claim a piece, drop it and list it.
5. **A company whose bars end before 2024-12-31** is treated as gone from that day: in any portfolio its value stays at its last adjusted close, as cash, until the planned exit.
6. SPY is fetched the same way, both adjustments.

### 4. Data report and gate (no returns)

Write this before part 2 runs and put it at the top of the review.

1. Companies in step 3.1; with a ticker from the current file; with a candidate ticker; unmatched.
2. Companies with bars; companies whose bars end before 2024-12-31 (the recovered delisted ones), by last year of trading; pieces dropped under rule 3.4.
3. **Gate.** The 20 symbols of table A in the facts document must each be in the store with a last bar within 5 sessions of the date in that table, except MON, whose series must end in 2018. At least 18 of the 20 must pass. If fewer pass, stop and report.
4. For each year 2016 to 2024, at the last session of June: liquid names (section 5), and how many of them have each of the five signals.
5. For AAPL, MU, KO, WMT and CRM: the quarterly sales as built for the eight quarters of 2022 and 2023 with their public dates, so a person can check them against the companies' own reports.

## Part 2: study A

### 5. Definitions

| Term | Meaning |
|---|---|
| Formation day | The last session of each month, from 2016-03-31 to 2024-11-29 |
| Liquid | On the formation day: split adjusted close 5 dollars or more and 20 day average dollar volume 25 million or more |
| Latest quarter, q0 | The most recent quarter whose figures became public before the formation day and not more than 135 days before it. Without one, the company has no signal that month |
| q1, q4, q5 | The quarter before q0, the same quarter a year before q0, and the quarter before that |
| Sales growth of a quarter | Its sales divided by the sales of the same quarter a year earlier, minus 1. Needs the earlier sales to be 10 million dollars or more |
| Entry | The open of the first session after the formation day |
| Hold | 3, 6 or 12 calendar months. Exit at the open of the first session after the formation day that ends the hold |
| Cost | 0.10 percent of each position, charged once, in its first month |
| Train | Calendar months 2016-04 to 2021-12 |
| Validation | Calendar months 2022-01 to 2024-12 |

### 6. The five signals

| Signal | Name | Calculation |
|---|---|---|
| S1 | Sales speeding up | Sales growth of q0 minus sales growth of q1 |
| S2 | Sales growth | Sales growth of q0 |
| S3 | Margin widening | Operating profit divided by sales in q0, minus the same in q4 |
| S4 | Profit above its own pattern | Earnings per share of q0 minus that of q4, divided by the standard deviation of the last 8 such yearly changes (at least 6 needed) |
| S5 | Improving business | The average of a company's percentile ranks on S1, S3 and S4, among liquid companies that have all three |

All inputs are the figures as first reported.

### 7. Portfolios

For each signal and each formation day: rank the liquid companies that have the signal and take the top tenth, equal weight. That group is one cohort, held for the hold period.

The monthly return of a cell is the average, over all cohorts alive in that calendar month, of the cohort's return in that month (first session open to next month's first session open, dividend adjusted), less cost. This is the usual overlapping portfolio.

Cells: 5 signals, 3 holds, 15 cells, long only. No other signal, cut off, weighting, hold or filter may be tested.

Reference series, built the same way for each hold:

* **SPY**, dividend adjusted.
* **Universe:** all liquid companies with at least one of the signals, equal weight.
* **Momentum control:** the top tenth of liquid companies by price return from 12 months before the formation day to 1 month before it. This is the old rule of buying what has gone up; it is reported in full but it is not a cell.

### 8. Pass mark for a cell (all lines must hold)

1. At least 50 companies in the portfolio in every month on average, in train and in validation.
2. Train: mean monthly return above SPY and above the universe.
3. Train: t of 2.0 or more on the monthly difference between the portfolio and the universe.
4. Train: the portfolio beats the universe in at least 55 percent of months.
5. Validation: mean monthly return above SPY and above the universe.
6. Validation: the portfolio beats the universe in more than half the months.
7. Not momentum in disguise: with every company that is also in the momentum control that month removed from the portfolio, lines 2 and 5 still hold.

Why t of 2.0 here and not 3.0: with nine years of monthly figures a bar of 3.0 could not be met by any known long horizon effect. The lower bar is paid for by two further tests: validation, and then the locked period, which is the final exam and has never been looked at for this.

After the tables are complete, write the list of passed cells to `ops/tools/research/lh_a_passed.json` and commit it, even if it is empty. Only after that commit may a second specification open 2025 and 2026 for the cells on the list.

### 9. Report for every cell and for the three references

Months, average number of companies, mean and median monthly return, yearly return, the same against SPY and against the universe, t, share of months beating each, worst month, deepest fall from a peak, the share of the portfolio replaced each month, and returns by calendar year. For information only: the bottom tenth of each signal, the overlap with the momentum control, and the mix by sector label from `journal.sectors` (today's labels).

To let a person see what the rule picks: for S5 with the 6 month hold, list the 20 highest ranked companies at the formation days of 2017-06, 2019-06, 2021-06 and 2023-06, with their signal values.

### 10. Tests

* The quarter builder on built examples: a plain quarter, a derived fourth quarter, a restated figure that must be ignored, a figure filed in 2025 that must be dropped.
* The ticker piece rule on built examples: a reused ticker, a long halt, a company that stops trading.
* Each signal on built examples, including the stale quarter rule.
* The portfolio returns against a slow, position by position simulation.
* No bar after 2024-12-31 exists in the store; no figure filed in 2025 or later survives loading.

### 11. Limits to state in the review

* Companies that could not be matched to a ticker are missing, so the store is fuller than before but not complete.
* A company that stops trading is held at its last price; a takeover premium paid after the last bar and a final loss in bankruptcy are both missed.
* Figures become public on the filed date of the 10-Q or 10-K, which is later than the earnings release, so the study is late by days to weeks, never early.
* Banks, insurers and others that do not report operating profit drop out of S3 and S5.
* Today's easy to borrow flag is not used: the study is long only.

### 12. Output

`docs/claude_long-horizon-study-a-review-2026-12-XX.md`: the data report and gate first, then a one line verdict per cell in plain words, the tables, the four lists of names and the limits. Then a new current state note.
