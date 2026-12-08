# Facts for the long horizon research (2026-12-08)

Collected on 2026-12-08 after the close. Counts, dates, sizes and yes or no answers only; no return or outcome figure. Nothing in the pipeline was changed: no service, config or database change, no order, no model call.

Requests made: Alpaca 11 (2 asset lists, 9 pages of daily bars). SEC 24 (1 page, 1 quarterly file, 1 company facts file, 1 size check without download, 10 filing index pages, 10 press release exhibits), spaced at least 1.1 seconds apart.

"The names" below means the 2,505 symbols of the H1 filings study: every symbol with at least one liquid day (previous close 5 or more, 20 day average dollar volume 25 million or more) from 2016-03-01 to 2024-12-31, SPY left out. The list comes from our own daily bars, which hold only symbols Alpaca lists today, so it has no delisted company in it.

## A. Delisted stocks

**Does the Alpaca assets list include inactive US stocks?** Yes. Asked with `status=inactive`, `asset_class=us_equity`: 19,131 inactive entries (active: 14,464).

| Exchange of the inactive entries | Count |
|---|---|
| OTC | 16,238 |
| NASDAQ | 1,340 |
| NYSE | 845 |
| ARCA | 472 |
| BATS | 138 |
| AMEX | 98 |

So 2,893 inactive entries are on a listed exchange; the rest are OTC. The entry carries symbol, name, exchange and status. It carries no listing date and no delisting date.

**The list is not complete.** I checked 30 well known companies that left the market between 2016 and 2024. 13 were in the inactive list. 17 were in neither list (among them TWTR, ATVI, TWX, AET, SIVB, FRC, YHOO, LNKD, WFM, CTXS, ABMD, SGEN, VMW, SPLK, PXD, BBBY, MON). One symbol, APC, is in both lists, because the ticker has been given to a different company since.

**Daily bars for 20 delisted symbols, 2016-01-01 to 2024-12-31 (SIP feed).** 13 of the 20 were taken from the inactive list; I could not find 20 well known ones there, so the other 7 are symbols that are in neither list. This departs from "pick 20 inactive symbols" and is marked in the table.

Alpaca returned history for 20 of 20.

| Symbol | In inactive list | Bars | First bar | Last bar |
|---|---|---|---|---|
| XLNX | yes | 1,540 | 2016-01-04 | 2022-02-11 |
| CELG | yes | 979 | 2016-01-04 | 2019-11-20 |
| RHT | yes | 883 | 2016-01-04 | 2019-07-08 |
| ESRX | yes | 748 | 2016-01-04 | 2018-12-20 |
| TIF | yes | 1,262 | 2016-01-04 | 2021-01-06 |
| ALXN | yes | 1,396 | 2016-01-04 | 2021-07-20 |
| MXIM | yes | 1,422 | 2016-01-04 | 2021-08-25 |
| CERN | yes | 1,619 | 2016-01-04 | 2022-06-07 |
| VIAB | yes | 988 | 2016-01-04 | 2019-12-04 |
| APC | yes (also active) | 906 | 2016-01-04 | 2019-08-08 |
| RTN | yes | 1,070 | 2016-01-04 | 2020-04-02 |
| ETFC | yes | 1,196 | 2016-01-04 | 2020-10-01 |
| AGN | yes | 1,095 | 2016-01-04 | 2020-05-08 |
| TWTR | no | 1,718 | 2016-01-04 | 2022-10-27 |
| ATVI | no | 1,959 | 2016-01-04 | 2023-10-13 |
| MON | no | 1,758 | 2016-01-04 | 2022-12-23 |
| TWX | no | 617 | 2016-01-04 | 2018-06-14 |
| AET | no | 733 | 2016-01-04 | 2018-11-28 |
| SIVB | no | 1,808 | 2016-01-04 | 2023-03-09 |
| FRC | no | 1,843 | 2016-01-04 | 2023-04-28 |

What this shows:

* Bars exist for delisted symbols from the first session of the period asked for up to the last trading day, whether or not the symbol is in the assets list. I did not ask for anything before 2016, so the true first date of the history is not established here.
* Bars are stored by ticker, not by company. MON shows bars up to 2022-12-23, although Monsanto stopped trading in June 2018, so the later bars belong to another security that used the same ticker. Any use of delisted history needs a check for reused tickers.
* The assets list alone cannot produce a full list of delisted names (17 of 30 missing). A full list would have to come from another source, for example the SEC ticker and filing records.

## B. Dividends

Daily bars 2016-01-01 to 2024-12-31 for SPY, KO, T, MU and AAPL (split 4 for 1 in August 2020), asked three times: `adjustment=all`, `split` and `raw`. "Held" is the close in our own file `/home/trader/research/combo/daily.pkl`.

**Are dividend adjusted bars returned for the whole period?** Yes. Each symbol returned 2,264 bars with `adjustment=all`, the same count as split only and as held, and the `all` close differs from the split only close on every one of the 2,264 days, including the last.

| Symbol | First day | Close, all | Close, split only | Close, held | Last day | Close, all | Close, split only | Close, held |
|---|---|---|---|---|---|---|---|---|
| SPY | 2016-01-04 | 170.68 | 201.0192 | 201.0192 | 2024-12-31 | 574.76 | 586.08 | 586.08 |
| KO | 2016-01-04 | 30.21 | 42.40 | 42.40 | 2024-12-31 | 59.00 | 62.26 | 62.26 |
| T | 2016-01-04 | 13.90 | 34.35 | 34.35 | 2024-12-31 | 20.80 | 22.77 | 22.77 |
| MU | 2016-01-04 | 13.97 | 14.33 | 14.33 | 2024-12-31 | 83.82 | 84.16 | 84.16 |
| AAPL | 2016-01-04 | 23.67 | 26.34 | 26.34 | 2024-12-31 | 248.43 | 250.42 | 250.42 |

What this shows:

* Our held file is split only: it equals Alpaca's `split` series on both days for all five. For AAPL the raw close on 2016-01-04 is 105.35, so the split is applied in what we hold.
* The `all` series is adjusted back from today, not from the end of the period asked for. The close on 2024-12-31 already differs from the split only close, because dividends paid in 2025 and 2026 are included. The values therefore change each time a new dividend is paid, and a stored copy goes stale.
* MU paid no dividend before 2021, and its `all` close in 2016 still differs slightly, which is consistent with the adjustment running back from later dividends.
* For T the `all` close in 2016 is far below split only. This is consistent with the 2022 spin off being treated as a distribution; I did not verify the cause.
* Cost: 5 symbols for 9 years took 2 pages (10,000 bars a page). At that rate 2,500 symbols take about 570 pages for each adjustment type.

## C. Reported figures

### Financial Statement Data Sets (quarterly files)

* **Years:** 71 quarterly zip files, 2009 Q1 to 2026 Q3, at `https://www.sec.gov/files/dera/data/financial-statement-data-sets/YYYYqN.zip`.
* **Size of one file:** 2024 Q3 is 118 MB as a zip (118,280,418 bytes). Unpacked: `num.txt` 498 MB with 3,521,878 figures, `pre.txt` 90 MB, `tag.txt` 18 MB, `sub.txt` 2 MB with 6,699 filings. About 610 MB unpacked.
* **What it covers:** all filers in one file, not one company at a time. The 2024 Q3 file holds filings filed from 2024-07-01 to 2024-09-30: 5,390 forms 10-Q, 403 forms 10-K, and smaller numbers of other forms.
* **Does each figure carry the date it was filed?** Yes, by a join. A figure row in `num.txt` has no date of its own, only the filing number (`adsh`). The filing row in `sub.txt` has `filed` (the day) and `accepted` (day and time to the minute, for example 2024-08-07 17:20).
* **Requests for a full download from 2014 on:** 51 files (2014 Q1 to 2026 Q3), whatever the number of companies. At the size of the one file checked that is about 6 GB zipped and about 31 GB unpacked; older quarters are probably smaller, which I did not measure.
* **Limit:** these files hold the figures from the financial statements of 10-Q and 10-K filings. Figures that appear only in the earnings press release (8-K) are not in them.

### Company facts API

* **Address:** `https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json`, one file per company.
* **Years:** in the sample (Apple) the figures were filed from 2009-07-22 to 2026-11-06. Structured reporting began in 2009 for the largest companies and later for smaller ones, so the first year differs by company.
* **Size of one file:** Apple is 3.9 MB (277 KB compressed in transit) and holds 25,604 figures under 520 tags.
* **Does each figure carry the date it was filed?** Yes, directly. All 25,604 figures in the sample have `filed` (the day), plus the filing number, the form, the fiscal year and the fiscal period. There is no time of day; that needs the filing index we already hold for 8-K, or `sub.txt`.
* **Requests for 2,500 companies:** 2,500, one per company, with the whole history from 2009 in each. At 1 a second that is about 42 minutes. There is no way to ask for 2014 on only.
* **Alternative:** one bulk file of all companies, `https://www.sec.gov/Archives/edgar/daily-index/xbrl/companyfacts.zip`, 1.43 GB (1,431,463,374 bytes), rebuilt nightly (last changed 2026-12-08 06:22 GMT). That is 1 request. I checked its size only and did not download it.

## D. Earnings releases

Source: `/home/trader/research/sec/h1/8k_index.jsonl`, 517,524 rows (504,010 forms 8-K and 13,514 forms 8-K/A), filed 1994-01-05 to 2026-12-07. Of the 2,505 names, 2,319 have at least one row; 186 have none (funds and other names that do not file 8-K).

**Filings with item 2.02 per year, the names only.**

| Year | 8-K with item 2.02 | 8-K/A with item 2.02 | Names with at least one |
|---|---|---|---|
| 2014 | 5,763 | 47 | 1,374 |
| 2015 | 6,074 | 41 | 1,453 |
| 2016 | 6,270 | 46 | 1,502 |
| 2017 | 6,504 | 52 | 1,559 |
| 2018 | 6,812 | 57 | 1,632 |
| 2019 | 7,081 | 62 | 1,722 |
| 2020 | 7,717 | 65 | 1,824 |
| 2021 | 8,303 | 73 | 2,046 |
| 2022 | 8,811 | 85 | 2,106 |
| 2023 | 9,011 | 74 | 2,144 |
| 2024 | 9,165 | 75 | 2,187 |
| 2025 | 9,251 | 69 | 2,204 |
| 2026 (to 12-07) | 9,231 | 49 | 2,226 |
| Total 2014 to 2026 | 99,993 | 795 | |

The count rises over the years mostly because the names are today's listed companies, and many of them were not yet public in 2014.

**How the press release is addressed.** Ten filings, one drawn at random from each of ten years (PNW 2014, CRBP 2016, SYF 2017, AIV 2019, MDB 2020, POST 2021, MNST 2022, COHU 2023, SEER 2024, HCC 2026).

* The filing index page is at `https://www.sec.gov/Archives/edgar/data/{company number}/{filing number without hyphens}/{filing number}-index.htm`. Both parts are already in our index file, so the address can be built without a lookup. All 10 returned normally.
* The index page has a table of documents with a type column. In all 10 the press release is the document of type `EX-99.1`, in the same folder as the index page.
* The file name of the exhibit follows no rule (`ex99-1.htm`, `earningsrelease3q17.htm`, `ex_553318.htm`, `hcc-ex99_1.htm`), so it cannot be guessed. The index page has to be read first.
* 8 of the 10 have one exhibit 99. 2 have four (PNW and SYF: release, financial tables, slides, other measures). In both, 99.1 is the release.
* In one filing (PNW) the link to the exhibit sits under the company number of a second filer on the same filing. The link on the index page has to be followed as given, not rebuilt.

**Requests for one release:** 2 (the index page, then the exhibit). For the 99,993 filings of 2014 to 2026 that is about 200,000 requests, about 56 hours of sending at 1 a second. The SEC also keeps each filing as one complete text file (`{filing number}.txt` in the same folder), which would be 1 request per filing, but it includes every exhibit and embedded picture (from 160 KB to 7.8 MB in the ten).

**Size of a release, in characters of plain text** (tags removed, spaces collapsed):

| | Characters |
|---|---|
| Smallest | 9,316 |
| Median of the ten | about 26,900 |
| Largest | 109,264 |

The ten values: 9,316; 10,396; 13,731; 15,032; 25,422; 28,434; 29,108; 35,977; 60,362; 109,264. The largest (AIV, a property company) includes a long supplement of tables in the same exhibit. As downloaded, with markup, the exhibits are 34 KB to 6.2 MB. Ten filings is a small sample; the median is a rough guide only.

## E. Industries

`journal.sectors` has 7,440 rows. Of the 2,505 names:

| | Count |
|---|---|
| With an industry code (SIC) | 2,361 |
| In the table but without a code | 11 |
| Not in the table | 133 |
| Distinct industry codes among the 2,361 | 336 |
| With a sector label | 2,359 |
| Distinct sector labels | 11 |

The code is the company's current code from the SEC, read in September 2026. It is not a history: a company that changed industry shows only its present code.

## F. Capacity

**Disk:** one volume of 3.7 TB, 221 GB used, 3.3 TB free (7 percent used).

**Heavy model speed**, from the model server's own timing lines for every request of the news labels run (2026-12-07 21:06 to 2026-12-08 10:28 Central, 25,823 timed requests, three requests in flight at once). The figures are per request stream; with three streams the machine as a whole did about three times as much.

| | Requests | Reading, tokens a second | Writing, tokens a second |
|---|---|---|---|
| Night (heavy model beside the two live models, market closed) | 22,903 | 114 | 13.9 |
| Market hours on 2026-12-08 (memory nearly full, about 5 GB in swap) | 2,920 | 98 | 12.6 |
| All three streams together, night (approximate) | | about 340 | about 42 |

Notes on these figures:

* Reading speed counts only the tokens the server had to process fresh. The fixed instruction text at the start of each request was held in the server's cache and is not counted. A fresh request read about 190 tokens and wrote about 30.
* Over the whole run the model read 4.86 million fresh tokens and wrote 786,000 tokens in 12.3 hours of sending.
* For scale, using the median release of about 26,900 characters: I did not count its tokens. At a rough 4 characters a token it would be near 6,700 tokens, about 20 seconds of reading at the combined night rate. That is an estimate, not a measurement.

## Files kept

Outside the repo, in the session scratch folder, which a reboot can clear: the 2024 Q3 quarterly file (118 MB), the Apple company facts file, and the table of the ten releases. Nothing was written to the research folders.

## Departures from the task as written

1. Part A: 7 of the 20 delisted symbols are not in Alpaca's inactive list, because the list lacks many well known delisted companies. They are marked in the table.
2. Part B: I also asked for the `split` and `raw` series (4 more pages) to be able to say whether the `all` series differs and what our held file is.
3. Part C: besides the one quarterly file, I downloaded one company facts file (3.9 MB) to check the filed date, and asked for the size of the bulk file without downloading it.
