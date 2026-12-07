# Specification: nine years of company filings by type (study H1)

Date: 2026-12-07. Written by the design chat. For Claude Code on the trading machine. Programme: `docs/design_overnight-research-programme-draft-2026-12-07.md`. Follows `docs/claude_news-timing-review-2026-12-07.md`, which closed off news trading inside the session.

## 0. Limits

* Research only. Nothing in `src/` or `config/`, no migration, no service start, stop or restart, no orders, no model call.
* Script in `ops/tools/research/` with unit tests. Data and results outside the repo in `/home/trader/research/sec/h1/`.
* No trade, return or event is formed from any date on or after 2025-01-01. The index may hold later filings; they are stored and never used. A unit test must prove this.
* The cells, thresholds, holds and pass marks below are fixed. If something cannot be done as written, stop and report; do not choose a replacement.
* No price data is fetched. Prices come from `/home/trader/research/combo/daily.pkl`.

## 1. The question

A company must file a form 8-K with the SEC when certain things happen, and each filing carries item codes that say what kind of event it is. The SEC stamps the acceptance time to the second. Does buying or shorting a liquid stock at the first open after a given kind of filing beat SPY over the following 5 or 20 sessions? And does a large daily move behave differently afterwards when it came with a filing than when it came with none?

## 2. Download (the only network use)

For every name in `daily.pkl` that has at least one liquid day (previous close 5 dollars or more and 20 day average dollar volume 25 million or more) between 2016-03-01 and 2024-12-31:

1. Find its SEC company number from the SEC's ticker file, as `edgar_earn.py` does.
2. Read `https://data.sec.gov/submissions/CIK##########.json`. **Also read every older page listed under `filings.files` in that document.** `edgar_earn.py` read only the recent block, which is why its data starts in 2023; this study needs 2016 on.
3. Keep every filing whose form is `8-K` or `8-K/A`: ticker, company number, accession number, form, filing date, acceptance time, the items text. Write one line per filing to `/home/trader/research/sec/h1/8k_index.jsonl`.

Rules for the download, because the live SEC feed uses the same internet address:

* Start after 21:00 Central. Be finished or paused by 04:00 Central. Never run it between 04:00 and 21:00 Central on a weekday.
* At most 1 request per second, one connection, the pipeline's registered User-Agent.
* On any 403 or 429 answer: stop at once, wait until the next night, and say so. On other errors retry three times with a growing wait, then skip the name and list it.
* Resumable: a progress file records finished names, and a rerun continues from it.
* Run detached at lowest priority.

Report: names asked, names found, names with no SEC number, filings kept by year, and the first and last filing date.

## 3. Checks before any return is computed

1. **Time zone of the acceptance time.** For 200 accession numbers that are also in `news.news_items` (`source = 'edgar'`, form 8-K), compare the index's acceptance time with the feed's time for the same filing. State which time zone the index uses and convert everything to New York time. If the two disagree by more than five minutes on more than 5 percent of the 200, stop and report.
2. **Item codes.** Table of filings by item code and year. Share of filings with no item text.
3. **Old filings.** Confirm that 2016 and 2017 hold a number of filings per name similar to 2022 and 2023. If they hold less than half, say so at the top of the review.

## 4. Definitions

| Term | Meaning |
|---|---|
| Liquid | Previous close 5 dollars or more and 20 day average dollar volume 25 million or more on the entry day, point in time |
| Train | Entries 2016-03-01 to 2021-12-31 |
| Validation | Entries 2022-01-01 to 2024-12-31 |
| Entry | The first 09:30 New York open after the acceptance time, from the daily bar. A filing accepted before 09:30 on a session day enters at that day's open; any later filing enters at the next session's open |
| Exit | The open 5 sessions or 20 sessions after the entry session. A trade that would exit after 2024-12-31 is closed at the last open of 2024 and counted as truncated |
| Excess | Trade return after 0.10 percent round trip cost, minus SPY's return open to open over the same sessions, with the sign of the trade's side |
| Earnings filing | Any 8-K whose items include 2.02. Excluded from part A, because earnings were tested on 2026-12-03 and failed |
| Easy to borrow | Today's flag in `assets.json`. Stated as a limit |
| Random reference | For each trade, 10 random liquid names entered at the same open and held the same sessions, same side |
| t | On monthly means, one value per calendar month of entry |

`8-K/A` filings (amendments) are stored and not used. Item 9.01 (exhibits) is ignored everywhere.

## 5. Part A: filings by item code

The twelve event types. A filing counts for an event type when its items include that code and do not include 2.02. A filing can count for more than one type.

| Type | Item | What it reports |
|---|---|---|
| A01 | 1.01 | Entry into a material agreement |
| A02 | 1.02 | Termination of a material agreement |
| A03 | 2.01 | Completion of an acquisition or disposal |
| A04 | 2.03 | New direct financial obligation (borrowing) |
| A05 | 2.05 | Restructuring costs |
| A06 | 2.06 | Material impairment |
| A07 | 3.02 | Unregistered sale of shares |
| A08 | 4.01 | Change of auditor |
| A09 | 4.02 | Earlier financial statements can no longer be relied on |
| A10 | 5.02 | Director or senior officer leaves or is appointed |
| A11 | 7.01 only | Regulation FD disclosure, with no other item except 9.01 |
| A12 | 8.01 only | Other events, with no other item except 9.01 |

For each type: one trade per name at a time for each hold (a filing of the same type while a trade of that type and hold is open is ignored).

Cells: 12 types, 2 holds (5 and 20 sessions), 2 sides (long on all names; short on easy to borrow names only). 48 cells. No other type, hold, filter or split may be tested. Liquidity tiers, years and the short side on names that are not easy to borrow are reported for information.

## 6. Part B: large moves with and without a filing

Signal: a liquid name closes 5 percent or more above or below its previous close after subtracting SPY's close to close move, on a session D from 2016-03-01 to 2024-12-31. One signal per name per 10 sessions.

Groups, by 8-K filings accepted after 16:00 New York on the previous session and up to 16:00 on session D:

| Group | Rule |
|---|---|
| F | At least one 8-K and none of them an earnings filing |
| E | At least one earnings filing (reported for information only) |
| X | No 8-K at all |

Entry at the open of session D+1. Holds of 5 and 10 sessions.

Cells: follow the move in group F and fade the move in group X, 2 holds, long leg and short leg (easy to borrow only). 8 cells. The mirror trades (fade F, follow X) and group E are reported for information.

State in the review that group X means "no 8-K", which is not the same as "no news": analyst notes, sector moves and press releases without a filing all fall in X.

## 7. Pass mark for every cell in parts A and B (all lines must hold)

1. Train: at least 500 trades in at least 48 months. Validation: at least 250 trades in at least 24 months.
2. Train: mean excess and median excess both above zero.
3. Train: t of 3.0 or more. The bar is 3 because 56 cells are tested.
4. Train: mean and median excess both higher than the random reference.
5. Train: median excess above zero after removing the ten calendar weeks with the most entries.
6. Validation: mean excess and median excess both above zero.
7. Validation: mean and median excess both higher than the random reference.
8. Validation: median excess above zero after removing the ten calendar weeks with the most entries.
9. Part B only: train mean excess higher than the same trade in the other group (F against X), with t of 2.0 or more on the monthly differences.

After the tables are complete, write the list of passed cells to `ops/tools/research/h1_passed.json` and commit it, even if it is empty. Only after that commit may a second specification open the locked period for the cells on that list. Do not compute anything from 2025 on in this study.

## 8. Report for every cell

Trades, names, months, truncated trades, mean and median plain return, mean and median excess, winners, t, worst trade, share of trades more than 15 percent against the position at any close, the random reference mean and median, the figures without the ten busiest weeks, and the result of each pass mark line.

## 9. Tests

* The parser for the items text on built examples, including filings with several items and with none.
* Entry and exit dates on built examples: accepted before the open, in the session, after the close, on a weekend, on a holiday.
* Each part against a slow, trade by trade simulation.
* No entry on or after 2025-01-01 and no price from 2025 on is read.
* No overlapping trades of the same type and hold on one name.

## 10. Limits to state in the review

* Names that trade today only. Companies that were delisted or bought since 2016 are missing, which flatters long results a little.
* Tickers are matched to SEC company numbers as they stand today.
* Today's easy to borrow flag, not the flag on the day.
* No dividends in the returns.
* Entry at the next 09:30 open, so a reaction inside the session of the filing is not captured.

## 11. Output

`docs/claude_filings-index-review-2026-12-XX.md` with a one line verdict per cell in plain words first, then the download report, the three checks, the tables and the limits. Then a new current state note.
