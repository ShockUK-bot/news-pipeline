# Long horizon research: data report, gate, and three open points (2026-12-08)

Part 1 of `docs/design_long-horizon-data-and-fundamentals-spec-2026-12-08.md` is complete. **The gate passes, 18 of 20, exactly the number needed.** No return, rank against prices or portfolio has been computed. Part 2 (study A) has not been run and waits for decisions on the three points below.

## Downloads

All inside the window (16:16 to 16:43 Central on 2026-12-08), detached, lowest priority.

| Source | Requests | Result |
|---|---|---|
| SEC quarterly files, 2014 Q1 to 2024 Q4 | 44 | `sub.txt` of each kept, zips deleted |
| SEC company facts bulk file | 1 | 1.4 GB, kept in `/home/trader/research/lh/sec/` |
| Alpaca daily bars, split adjusted and dividend adjusted | 2,226 | about 92 a minute; no bar after 2024-12-31 asked for or kept |

No 403 or 429 from the SEC. The SEC's current ticker file was taken from the pipeline's own copy dated 2026-12-07 (`/opt/pipeline/var/cik_map.json`), so no request was needed for it.

## Three open points for the design chat

### 1. December 2024 cannot be measured as written

A month runs from its first session open to the next month's first session open. For December 2024 that needs the open of 2025-01-02, which is locked. The spec also sets validation to end with December 2024. The study code refuses to run until this is decided. Options: mark December 2024 at the close of 2024-12-31 (keeps 36 validation months), or end validation with November 2024 (35 months).

### 2. Alpaca holds no bar before 2016-01-04

The spec asks for bars from 2015-01-01. The request was made from that date; the earliest bar returned for any ticker, SPY included, is 2016-01-04. Consequences:

* The momentum control needs a close 12 months before the formation day. It cannot be formed before the formation day of 2017-01-31, so it is missing for the first 10 formation days (2016-03-31 to 2016-12-30).
* Pass line 7 (remove the momentum names) has nothing to remove for the cohorts formed on those 10 days.
* The liquid rule and the five signals are not affected: the first formation day, 2016-03-31, has more than 20 sessions before it.

### 3. The rule "two companies claim a piece: drop it" removes about 100 liquid tickers a year

280 pieces are dropped under this rule. Counted on the raw bars, the dropped tickers that meet the liquid rule on the last session of June: 93 in 2016, 107 in 2018, 107 in 2020, 114 in 2022, 103 in 2024, against about 1,000 to 1,550 liquid names left in the store. Two causes:

* **File names given by filing agents.** For a company outside the current ticker file the candidate is the leading letters of its file names. Agents name files `f10q...`, `d123...`, `form10-k...`, `ea0123...`, so 212 companies become candidates for F, 175 for D, 114 for FORM, 26 for C, 25 for EA. Each of them has filings inside the real company's bars, so Ford, Dominion, FormFactor, Citigroup and Electronic Arts are dropped.
* **Companies with two SEC numbers.** After a reorganisation the old and the new registrant both filed under the same ticker. Both claim the one series. This drops, among others, META, DIS, AVGO, CAT, AXP, BLK, CMCSA, CB, CI, ALL, DOW, PG, NEE, KKR, MRNA, MRVL, PSX, TFC, JCI, WYNN.

The store was built exactly as written. The full list is in the report below. The spec forbids me to choose a replacement rule.

### Smaller findings

* **MON fails the gate, as the gate intended.** Alpaca's MON series runs without any gap from 2016-01-04 to 2022-12-23, so the gap rule cannot cut it, and the store gives the whole series to Monsanto, whose last filing was 2018-04-05. Bars after June 2018 in that series belong to something else. Any other reused ticker without a gap will have the same defect, and the piece rule cannot see it.
* **FRC fails the gate** because First Republic Bank filed its reports with its bank regulator, not with the SEC, so it is not among the companies of rule 3.1. Other banks without a holding company are missing for the same reason.
* **No company is unmatched**, but that is not good news: every company has some leading letters in its file names. 3,917 of the 10,748 tickers asked for returned no bar, most of them agent prefixes or companies that never traded on an exchange.
* 153 pieces are claimed by no company. Three of them are liquid in June 2020: IGT, Z and VIAC.

## Readings made where the spec left room

* Between the four sales tags, the earliest filed value for a period wins and the order of preference breaks a tie. Otherwise a figure shown again under a newer tag would count as public a year late and with a restated value.
* A company with several share classes in the SEC's ticker file gets the first ticker the file lists. The SEC writes BRK-B, Alpaca BRK.B; the hyphen is turned into a dot.
* A candidate ticker tie is broken alphabetically.
* A quarter reported alone and a derived fourth quarter for the same quarter end: the one public earlier is used.
* A derived fourth quarter is public on the filed date of the annual figure, or of the nine month figure if that was filed later (not seen in normal cases).
* The quarter k quarters before q0 is the quarter whose end date is within 20 days of the expected date.
* q0 is the most recent quarter with any of the three figures public before the formation day; its public date is the earliest of them.
* "Before the formation day" is strict: a figure filed on the formation day is not used.
* S4: the last 8 yearly changes include q0's own change; sample standard deviation.
* Sales and operating profit in US dollars only; earnings per share in dollars a share only.
* Liquid: the 20 sessions end on the formation day itself.
* Not yet used, in the study code: top tenth rounded to the nearest whole number; equal weight at entry and then untouched; a company without a bar on the entry day is not bought; SPY pays the same cost as the cells.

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
| Companies with bars in the store | 6,398 |
| of these, ticker from the current file | 3,702 |
| of these, candidate ticker | 2,696 |
| Companies whose bars end before 2024-12-31 (recovered delisted) | 2,151 |
| Pieces given to a company | 6,404 |
| Pieces dropped, no company claims them | 153 |
| Pieces dropped, two or more companies claim them | 280 |
| Bars in the store (SPY included) | 9,399,407 |
| First and last bar | 2016-01-04 and 2024-12-31 |

Companies whose bars end before the last session, by last year of trading:

| Last year | Companies |
|---|---|
| 2016 | 254 |
| 2017 | 232 |
| 2018 | 211 |
| 2019 | 218 |
| 2020 | 191 |
| 2021 | 240 |
| 2022 | 273 |
| 2023 | 300 |
| 2024 | 232 |

Pieces dropped because two or more companies claim them, by ticker (pieces, companies claiming):

AAC (1, 2), AAMC (1, 2), AAN (1, 2), ACC (1, 2), ACET (1, 2), ACI (1, 2), ADT (1, 2), AEI (1, 6), AEP (1, 2), AESI (1, 2), AI (1, 2), AIRC (1, 2), ALCO (1, 2), ALF (1, 2), ALIT (1, 2), ALL (1, 2), AM (1, 3), AMAM (1, 2), AMC (1, 2), AMP (1, 2), AMR (1, 2), ANAT (1, 2), ANGI (1, 2), APA (1, 2), APEX (1, 4), APO (1, 2), APOL (1, 2), APTS (1, 2), ARCT (1, 7), ARRS (1, 2), ASH (1, 2), AT (1, 2), ATI (1, 2), AVGO (1, 3), AWR (1, 2), AXON (1, 2), AXP (1, 2), AZPN (1, 2), BANC (1, 2), BC (1, 2), BCOW (1, 2), BDC (1, 3), BG (1, 2), BGC (1, 2), BHE (1, 2), BHVN (1, 2), BIOA (1, 2), BLK (1, 2), BLUE (1, 2), BOLD (1, 2), BV (1, 2), BYD (1, 2), C (1, 21), CARB (1, 2), CARS (1, 2), CART (1, 2), CAT (1, 2), CATM (1, 2), CB (1, 2), CBL (1, 2), CBNK (1, 2), CC (1, 2), CCI (1, 3), CERE (1, 2), CFBI (1, 2), CI (1, 2), CIFC (1, 2), CIK (1, 126), CIM (1, 2), CLB (1, 2), CLMT (1, 2), CMCSA (1, 2), CNL (1, 2), CNNB (1, 2), CNR (1, 2), CNTM (1, 2), CNXC (1, 2), COHR (1, 2), CONE (1, 2), COOL (1, 2), COR (1, 2), CPA (1, 2), CPHC (1, 2), CSL (1, 2), CUB (1, 2), CURR (1, 2), CVT (1, 2), CWBC (1, 2), CWEN (1, 2), CWI (1, 2), CZR (1, 3), D (1, 176), DCOM (1, 2), DCPH (1, 2), DCT (1, 2), DEAC (1, 2), DFT (1, 2), DH (1, 2), DHC (1, 2), DIS (1, 2), DK (1, 2), DM (1, 2), DNB (1, 2), DOC (1, 3), DOW (1, 2), DRE (1, 2), DTE (1, 2), E (1, 12), EA (1, 25), EAC (1, 2), ECHO (1, 2), ECOL (1, 2), EDR (1, 2), EMMA (1, 2), ENG (1, 2), ENLC (1, 2), EPE (1, 2), EQM (1, 2), EQT (1, 2), ESI (1, 2), ET (1, 2), EVER (1, 2), EVHC (1, 2), EVLV (1, 2), EXXI (1, 2), EYE (1, 2), F (1, 213), FERG (1, 2), FFBW (1, 2), FLEX (1, 2), FORM (1, 115), FSEA (1, 2), FTI (1, 2), FUN (1, 2), G (1, 4), GBDC (1, 4), GCC (1, 2), GEN (1, 2), GOGO (1, 2), GOLD (1, 2), GYRO (1, 2), HAWK (1, 2), HE (1, 2), HESM (1, 2), HFC (1, 2), HNI (1, 2), HOME (1, 2), HONE (1, 2), HOS (1, 2), HPP (1, 2), HPS (1, 2), HR (1, 2), HRI (1, 2), HRT (1, 2), HYAC (1, 2), HZN (1, 2), IDA (1, 2), IEP (1, 2), IMA (1, 2), IND (1, 2), INST (1, 2), JCI (1, 2), JEF (1, 2), KKR (1, 3), KNX (1, 2), KRG (1, 2), LGCY (1, 3), LINE (1, 2), LION (1, 2), LIVE (1, 2), LLL (1, 2), LOV (1, 2), LPI (1, 2), LQDA (1, 2), LTHM (1, 2), LXP (1, 2), MEP (1, 9), META (1, 2), MGEE (1, 2), MIC (1, 2), MLNK (1, 2), MNR (1, 2), MPAC (1, 2), MPT (1, 2), MRNA (1, 2), MRVL (1, 2), MTCH (1, 2), NATL (1, 2), NCNO (1, 2), NE (1, 2), NEE (1, 2), NMG (1, 3), NOVA (1, 2), NRG (1, 2), NTRP (1, 2), NWE (1, 2), NWLI (1, 2), NWN (1, 2), OBDC (1, 2), ODT (1, 2), OGE (1, 2), OLP (1, 2), ORBC (1, 2), P (1, 2), PBF (1, 4), PDCE (1, 3), PDLB (1, 2), PFSI (1, 3), PG (1, 3), PKOH (1, 2), PKY (1, 2), PNK (1, 2), PPL (1, 2), PSX (1, 2), PTI (1, 2), PUB (1, 17), PVBC (1, 2), QDEL (1, 2), REAL (1, 3), RLJ (1, 2), RMP (1, 2), ROIC (1, 2), ROVI (1, 2), RPT (1, 2), RXDX (1, 2), SAFE (1, 2), SBGI (1, 2), SCOR (1, 2), SER (1, 2), SGI (1, 2), SGRP (1, 2), SHCR (1, 2), SHO (1, 2), SIRI (1, 2), SKIN (1, 2), SKYA (1, 2), SMC (1, 2), SPWR (1, 2), SQBG (1, 2), SSI (1, 3), STAR (1, 2), STE (1, 3), STON (1, 2), STR (1, 2), STRZA (1, 2), SUN (1, 2), SUNE (1, 2), SWI (1, 2), SWX (1, 2), SXC (1, 2), TAX (1, 2), TBIO (1, 2), TECH (1, 2), TEP (1, 2), TFC (1, 2), TPC (1, 2), TPL (1, 2), TRAK (1, 2), TRU (1, 3), TTGT (1, 2), UBOH (1, 2), UNL (1, 2), USAC (1, 2), VAL (1, 2), WCN (1, 2), WES (1, 2), WGL (1, 2), WIN (1, 2), WMGI (1, 2), WNR (1, 2), WRK (1, 2), WT (1, 2), WTI (1, 3), WYNN (1, 2), XERS (1, 2), XPER (1, 2), XPL (1, 2), XRX (1, 2), YUMA (1, 2), ZYME (1, 2)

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
| 2016-06-30 | 1,041 | 244 | 748 | 766 | 652 | 821 | 525 |
| 2017-06-30 | 1,092 | 220 | 777 | 798 | 681 | 863 | 558 |
| 2018-06-29 | 1,237 | 225 | 872 | 950 | 810 | 926 | 591 |
| 2019-06-28 | 1,163 | 168 | 1,025 | 1,056 | 871 | 898 | 684 |
| 2020-06-30 | 1,315 | 169 | 1,132 | 1,157 | 985 | 972 | 734 |
| 2021-06-30 | 1,558 | 176 | 1,250 | 1,309 | 1,169 | 1,075 | 810 |
| 2022-06-30 | 1,333 | 100 | 1,160 | 1,188 | 1,012 | 1,030 | 782 |
| 2023-06-30 | 1,254 | 43 | 1,116 | 1,128 | 958 | 1,076 | 832 |
| 2024-06-28 | 1,291 | 17 | 1,146 | 1,167 | 991 | 1,161 | 893 |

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
