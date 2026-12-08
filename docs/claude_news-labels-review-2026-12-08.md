# News labels study (L and E): review, 2026-12-08

Spec: `design_news-labels-spec-2026-12-07.md` (branch `design/news-labels`, merged). Scripts `ops/tools/research/newsl_members.py`, `newsl_label.py`, `newsl.py`; tests `tests/unit/test_newsl_label.py` and `tests/unit/test_newsl.py`. Results in `/home/trader/research/newsl/`. Research only: nothing in `src/` or `config/`, no migration, no order. The only service touched was `llama-heavy.service` (two starts and one stop by the job).

## Result in one paragraph

No cell passes. All 20 cells fail the pass mark, and the list of passed cells is frozen as empty in `ops/tools/research/newsl_passed.json`. The labelling itself worked well: 25,822 items, not one invalid reply, all five keyword gates passed. But knowing the kind of news did not give a trade at the 09:30 open that beats SPY after cost. No cell has a discovery t above 1.40, where 3.0 was needed, and three cells have a t near minus 2 or below (buying after a contract win, both exits, and buying after an analyst upgrade, same day). The check period looks better than discovery for most long cells, but the check period is the new supplier only and one month, and no cell carries a positive result through both periods.

## What the numbers say in plain words

* Good news bought at the open did not pay in discovery. Upgrades, contract wins and positive trial news all lost against SPY after cost (means between minus 0.24 and minus 1.22 percent). The stock had usually already moved before the open: the median gap from the previous close to the entry was plus 1.5 percent for upgrades and plus 0.8 percent for raised forecasts.
* A raised forecast is the closest thing to a positive result: mean excess plus 0.58 percent over 5 sessions in discovery and plus 0.92 percent in check. But the t on daily means is 0.32, and without the ten busiest sessions the discovery median turns negative (minus 0.75 percent). It rests on a few crowded earnings days.
* Bad news shorted at the open lost in nearly every cell. Downgrades and cut forecasts had already gapped down about 2 percent at the open (median gap minus 1.6 and minus 2.2 percent), and shorting after that lost money.
* Two short types are too rare to judge: cut forecasts have 24 trades in the check period, negative trial news has 20 and 19.
* For information only, not a test: after news that a company is to be bought, the stock lagged SPY the same day in discovery (long t minus 3.12 on 80 trades), which is what one expects once a bid has fixed the price. Earnings results, target raises and target cuts show nothing in either direction.

## The labelling run

* Items: 25,822 (13,107 Benzinga, 12,715 fiscal.ai). Selection: 110,283 first revisions in the date range; 10,510 did not have exactly one ticker; 32,399 outside the window; 40,662 on a ticker not liquid that session; 890 mover headlines.
* Start 2026-12-07 21:06 CT. The job started `llama-heavy` itself; ready after 80 seconds. Measured speed after 300 items: 2,499 an hour, 3 requests in flight.
* Overnight to 08:00 CT: 22,905 items in 10.7 hours of sending (about 2,300 an hour until 06:00, then slower).
* Pauses for batch agents: four, 180 seconds in all (06:00 for `a4-premarket` and `a4-late`, then 06:10, 07:20 and 07:50 for `a4-late`). No request was lost and none had to be sent again.
* 08:00 CT: the job stopped sending. An A4 agent was active at that moment, so the job left the server alone, as the spec says. The morning guard (`llama-heavy-guard`, 08:15) stopped the server.
* **Departure from the spec, by Ian's permission:** on 2026-12-08 Ian asked to continue without waiting for 16:00. The job was restarted at 08:53 CT with a permission for that one date (`NEWSL_EARLY_DATE=2026-12-08`); on any other date the window rule holds. It started `llama-heavy` again (ready after 95 seconds) and labelled the last 2,917 items between 08:55 and 10:28 CT, in market hours, at about 770 an hour at first and 1,886 an hour on average. The live models were not paused or touched.
* During those 95 minutes the machine had under 1 GB of memory available and about 5 GB in swap. A safety watch checked both live models and the free swap every 30 seconds (173 checks, all good, free swap never below 10.4 GB) and would have stopped the heavy model if a live model had failed twice in a row. It never had to act.
* 10:28 CT: all items labelled; the job stopped `llama-heavy` (it had started it, no agent was running). Total sending time 12.3 hours. Server starts by the job: 2. Server stops by the job: 1. Process starts: 2.
* 10:28 to 10:29 CT: label checks, freeze commit (965ba0d), event study, passed list commit (cb386be), all by the detached follow-on step.
* The model was shown the ticker, headline, summary and body cut to 1,500 characters, and nothing else. The labelling script reads no price file; two unit tests enforce it.

## Verdict per cell

Pass mark lines: 1 enough trades and sessions, 2 discovery mean and median above zero, 3 discovery t of 3.0 or more on daily means, 4 discovery mean and median above the random names, 5 discovery median above zero without the ten busiest sessions, 6 check mean and median above zero and above the random names. Means are after 0.10 percent cost and against SPY. Short cells use easy to borrow names only.

* Buy after: company raises its forecast (`guidance_raise`), exit same day: fails (lines 2, 3, 5). Discovery 573 trades, mean 0.20 percent, t minus 1.06; check 175 trades, mean 0.37 percent.
* Buy after: company raises its forecast (`guidance_raise`), exit 5 sessions: fails (lines 3, 5). Discovery 573 trades, mean 0.58 percent, t 0.32; check 175 trades, mean 0.92 percent.
* Buy after: analyst upgrade (`analyst_upgrade`), exit same day: fails (lines 2, 3, 4, 5). Discovery 285 trades, mean minus 0.31 percent, t minus 2.04; check 118 trades, mean 0.21 percent.
* Buy after: analyst upgrade (`analyst_upgrade`), exit 5 sessions: fails (lines 2, 3, 4, 5). Discovery 285 trades, mean minus 0.26 percent, t minus 0.80; check 118 trades, mean 1.14 percent.
* Buy after: contract win (`contract_win`), exit same day: fails (lines 2, 3, 4, 5). Discovery 427 trades, mean minus 0.55 percent, t minus 2.87; check 312 trades, mean 0.23 percent.
* Buy after: contract win (`contract_win`), exit 5 sessions: fails (lines 2, 3, 4, 5, 6). Discovery 427 trades, mean minus 1.22 percent, t minus 2.88; check 312 trades, mean 0.30 percent.
* Buy after: positive trial result or approval (`clinical_regulatory_positive`), exit same day: fails (lines 2, 3, 4, 5, 6). Discovery 331 trades, mean minus 0.24 percent, t minus 0.75; check 113 trades, mean 0.06 percent.
* Buy after: positive trial result or approval (`clinical_regulatory_positive`), exit 5 sessions: fails (lines 2, 3, 4, 5). Discovery 331 trades, mean minus 0.51 percent, t minus 0.94; check 113 trades, mean 0.83 percent.
* Buy after: buyback or higher dividend (`buyback_or_dividend_raise`), exit same day: fails (lines 2, 3, 4, 5, 6). Discovery 304 trades, mean 0.15 percent, t minus 0.96; check 346 trades, mean 0.12 percent.
* Buy after: buyback or higher dividend (`buyback_or_dividend_raise`), exit 5 sessions: fails (lines 3, 5, 6). Discovery 304 trades, mean 0.32 percent, t minus 0.86; check 346 trades, mean 0.52 percent.
* Short after: company cuts its forecast (`guidance_cut`), exit same day: fails (lines 1, 2, 3, 4, 5, 6). Discovery 134 trades, mean minus 0.35 percent, t 0.19; check 24 trades, mean minus 1.31 percent.
* Short after: company cuts its forecast (`guidance_cut`), exit 5 sessions: fails (lines 1, 2, 3, 5, 6). Discovery 134 trades, mean minus 0.27 percent, t minus 0.46; check 24 trades, mean minus 1.14 percent.
* Short after: analyst downgrade (`analyst_downgrade`), exit same day: fails (lines 2, 3, 4, 6). Discovery 251 trades, mean minus 0.31 percent, t minus 1.40; check 150 trades, mean minus 0.60 percent.
* Short after: analyst downgrade (`analyst_downgrade`), exit 5 sessions: fails (lines 2, 3, 4, 5, 6). Discovery 251 trades, mean minus 1.22 percent, t minus 1.29; check 150 trades, mean minus 0.87 percent.
* Short after: failed trial, rejection or safety problem (`clinical_regulatory_negative`), exit same day: fails (lines 1, 3, 6). Discovery 20 trades, mean 1.11 percent, t 1.40; check 19 trades, mean 0.20 percent.
* Short after: failed trial, rejection or safety problem (`clinical_regulatory_negative`), exit 5 sessions: fails (lines 1, 2, 3, 4, 5, 6). Discovery 20 trades, mean minus 2.31 percent, t minus 0.90; check 19 trades, mean minus 1.17 percent.
* Short after: share or convertible offering (`offering_or_dilution`), exit same day: fails (lines 2, 3, 4, 6). Discovery 203 trades, mean 0.14 percent, t 0.82; check 150 trades, mean minus 0.41 percent.
* Short after: share or convertible offering (`offering_or_dilution`), exit 5 sessions: fails (lines 2, 3, 4, 6). Discovery 203 trades, mean minus 0.22 percent, t 0.59; check 150 trades, mean minus 0.12 percent.
* Short after: lawsuit, inquiry, recall or short seller report (`legal_or_investigation`), exit same day: fails (lines 2, 3, 4, 6). Discovery 251 trades, mean minus 0.42 percent, t minus 0.77; check 331 trades, mean minus 0.34 percent.
* Short after: lawsuit, inquiry, recall or short seller report (`legal_or_investigation`), exit 5 sessions: fails (lines 2, 3, 4, 6). Discovery 251 trades, mean minus 0.48 percent, t 0.15; check 331 trades, mean minus 0.37 percent.

## Label checks (made before any price was read)

### Check 1: replies that were not valid

| Items | Invalid after one retry | Share | Valid only on the retry | Limit |
|---|---|---|---|---|
| 25,822 | 0 | 0.00% | 0 | 2% |

### Check 2: keyword gates (Benzinga period only)

| Gate | Expected label | Headlines | With that label | Share | Needed | Result |
|---|---|---|---|---|---|---|
| `headline contains 'upgrades'` | analyst_upgrade | 261 | 252 | 96.6% | 90% | pass |
| `headline contains 'downgrades'` | analyst_downgrade | 235 | 235 | 100.0% | 90% | pass |
| `raises (fy|full|q[1-4]).*(guidance|outlook)` | guidance_raise | 369 | 353 | 95.7% | 85% | pass |
| `(lowers|cuts) (fy|full|q[1-4]).*(guidance|outlook)` | guidance_cut | 96 | 82 | 85.4% | 85% | pass |
| `public offering|registered direct|private placement` | offering_or_dilution | 42 | 39 | 92.9% | 85% | pass |

Examples labelled otherwise, gate `headline contains 'upgrades'`:

* partnership_or_product: X-Energy To Invest Up To $8M In Milestone-Based Payments To Support New Facilities And Equipment Upgrades At SGL’s Site In Chedde, France
* other: American Airlines Just Made Elite Upgrades Harder— Some Fliers Will Get Premium Economy Instead of Business on Key Routes
* partnership_or_product: Meta Platforms Rolls Out New Account Security Features For WhatsApp; Upgrades Two-Step Security Verification To Full Password
* partnership_or_product: BP Whiting Refinery Says Proposes 6-Year Labor Contract With 150-Day No-Strike/No-Lockout Period After Expiry; Offers 13% Base Wage Increase Over 4 Years, Plus 
* commentary: &#39;Analysts Snap Longest Run of US Earnings Upgrades in Five Years&#39; - Bloomberg
* contract_win: CenterPoint Energy Secures $50M DOE Award For Advanced Substation Upgrades
* partnership_or_product: RTX&#39;s Raytheon Announces Completion Of Three Tests Of Its New Coyote Block 2C+RM Upgrades
* analyst_target_cut: Morgan Stanley Upgrades Quantinuum to Overweight, Lowers Price Target to $62

Examples labelled otherwise, gate `raises (fy|full|q[1-4]).*(guidance|outlook)`:

* guidance_cut: Graphic Packaging Holding Lowers FY2026 Adj EPS Guidance from $0.75-$1.15 to $0.65-$0.90 vs $0.82 Est; Raises FY2026 Sales Guidance from $8.400B-$8.600B to $8.6
* guidance_cut: Merck &amp; Co Lowers FY2026 Adj EPS Guidance from $5.04-$5.16 to $2.66-$2.76 vs $2.76 Est; Raises FY2026 Sales Guidance from $65.800B-$67.000B to $66.300B-$67.
* guidance_other: Rockwell Automation Raises FY2026 Adj EPS Guidance from $12.50-$13.10 to $13.00-$13.30 vs $13.02 Est; Lowers FY2026 Sales Guidance from $9.345B-$9.701B to $8.96
* guidance_other: Dynatrace Raises FY2027 Adj EPS Guidance from $1.93-$1.95 to $1.97-$1.99 vs $1.96 Est; Lowers FY2027 Sales Guidance from $2.317B-$2.335B to $2.306B-$2.320B vs $
* guidance_other: Walt Disney Raises FY2026 Adj EPS Guidance of $6.64 vs $6.81 Est
* guidance_cut: Veeco Instruments Lowers FY2026 Adj EPS Guidance from $1.50-$1.85 to $1.36-$1.61 vs $1.63 Est; Raises FY2026 Sales Guidance from $740.000M-$800.000M to $780.000
* guidance_other: Crane NXT Raises FY2026 Adj EPS Guidance from $4.10-$4.40 to $4.22-$4.42 vs $4.23 Est; Lowers FY2026 Sales Guidance of $1.906B-$1.939B vs $1.927B Est
* guidance_other: HubSpot Raises FY2026 Adj EPS Guidance from $13.04-$13.12 to $13.23-$13.31 vs $13.10 Est; Lowers FY2026 Sales Guidance from $3.700B-$3.708B to $3.678B-$3.686B v

Examples labelled otherwise, gate `(lowers|cuts) (fy|full|q[1-4]).*(guidance|outlook)`:

* guidance_other: Smith &amp; Nephew Lowers FY2026 Sales Guidance from $6B to $6B vs $1.602B Est
* guidance_other: Rockwell Automation Raises FY2026 Adj EPS Guidance from $12.50-$13.10 to $13.00-$13.30 vs $13.02 Est; Lowers FY2026 Sales Guidance from $9.345B-$9.701B to $8.96
* guidance_other: Bio-Rad Laboratories Lowers FY2026 Sales Guidance of $2.506B-$2.596B vs $2.567B Est
* guidance_other: Dynatrace Raises FY2027 Adj EPS Guidance from $1.93-$1.95 to $1.97-$1.99 vs $1.96 Est; Lowers FY2027 Sales Guidance from $2.317B-$2.335B to $2.306B-$2.320B vs $
* guidance_other: Crane NXT Raises FY2026 Adj EPS Guidance from $4.10-$4.40 to $4.22-$4.42 vs $4.23 Est; Lowers FY2026 Sales Guidance of $1.906B-$1.939B vs $1.927B Est
* guidance_other: HubSpot Raises FY2026 Adj EPS Guidance from $13.04-$13.12 to $13.23-$13.31 vs $13.10 Est; Lowers FY2026 Sales Guidance from $3.700B-$3.708B to $3.678B-$3.686B v
* guidance_other: Planet Fitness Raises FY2026 Adj EPS Guidance from $3.19 to $3.25 vs $3.20 Est; Lowers FY2026 Sales Guidance from $1.418B to $1.417B vs $1.419B Est
* guidance_raise: Teleflex Raises FY2026 Adj EPS Guidance from $6.25-$6.55 to $6.90-$7.20 vs $6.68 Est; Lowers FY2026 Sales Guidance from $2.280B-$2.300B to $2.260B-$2.280B vs $2

Examples labelled otherwise, gate `public offering|registered direct|private placement`:

* buyback_or_dividend_raise: OPENLANE Announces Secondary Public Offering Of 8M Shares By Ignition Acquisition; Company Intends To Purchase $25M Of Stock From The Underwriter
* clinical_regulatory_positive: Surrozen Says FDA Cleared IND For SZN-8141 In Diabetic Macular Edema, Triggering About $95.1M Second Tranche Of Private Placement
* partnership_or_product: 3M Expects To Make A Strategic Investment To Acquire Approximately 4.7% Of GSEO&#39;s Common Shares As Part Of The Company&#39;s Private Placement Of Newly Issu

### Check 3a: model label (rows) against the headline pattern class of `news_study.py` (columns)

| Label | offering | guidance | earnings | m&a | rating | clinical | contract | buyback | insider | other | All |
|---|---|---|---|---|---|---|---|---|---|---|---|
| guidance_raise | 0 | 578 | 293 | 1 | 1 | 0 | 1 | 2 | 0 | 46 | 922 |
| analyst_upgrade | 0 | 26 | 11 | 0 | 406 | 0 | 0 | 0 | 0 | 6 | 449 |
| contract_win | 0 | 2 | 18 | 5 | 5 | 16 | 365 | 0 | 1 | 417 | 829 |
| clinical_regulatory_positive | 1 | 3 | 9 | 5 | 8 | 341 | 0 | 0 | 0 | 138 | 505 |
| buyback_or_dividend_raise | 1 | 5 | 26 | 5 | 9 | 9 | 4 | 576 | 0 | 56 | 691 |
| guidance_cut | 0 | 119 | 83 | 0 | 0 | 0 | 0 | 1 | 0 | 24 | 227 |
| analyst_downgrade | 0 | 139 | 9 | 2 | 305 | 0 | 0 | 0 | 0 | 7 | 462 |
| clinical_regulatory_negative | 0 | 0 | 0 | 0 | 0 | 29 | 0 | 0 | 0 | 16 | 45 |
| offering_or_dilution | 178 | 0 | 2 | 20 | 0 | 1 | 6 | 3 | 0 | 260 | 470 |
| legal_or_investigation | 0 | 12 | 7 | 30 | 10 | 21 | 12 | 0 | 0 | 598 | 690 |
| earnings_results | 0 | 94 | 2,635 | 2 | 1 | 2 | 0 | 6 | 1 | 215 | 2,956 |
| guidance_other | 0 | 271 | 327 | 2 | 10 | 0 | 1 | 3 | 1 | 150 | 765 |
| analyst_target_raise | 0 | 8 | 77 | 3 | 2,998 | 0 | 0 | 0 | 0 | 34 | 3,120 |
| analyst_target_cut | 0 | 1,358 | 69 | 0 | 714 | 0 | 0 | 1 | 0 | 22 | 2,164 |
| analyst_initiation | 0 | 23 | 15 | 1 | 1,472 | 1 | 0 | 1 | 0 | 51 | 1,564 |
| mna_target | 0 | 4 | 4 | 135 | 0 | 2 | 2 | 0 | 4 | 77 | 228 |
| mna_acquirer | 1 | 3 | 21 | 403 | 1 | 1 | 2 | 2 | 20 | 150 | 604 |
| partnership_or_product | 3 | 22 | 35 | 33 | 26 | 119 | 392 | 1 | 12 | 3,247 | 3,890 |
| management_change | 0 | 7 | 5 | 5 | 4 | 2 | 9 | 2 | 4 | 676 | 714 |
| holder_transaction | 0 | 0 | 1 | 22 | 0 | 1 | 2 | 0 | 381 | 377 | 784 |
| commentary | 0 | 44 | 236 | 9 | 51 | 17 | 11 | 7 | 5 | 2,039 | 2,419 |
| other | 4 | 16 | 93 | 28 | 8 | 31 | 15 | 2 | 11 | 1,116 | 1,324 |
| invalid | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

### Check 3b: label counts for each supplier, with the two yes or no fields

| Label | benzinga | fiscal.ai | All | about_company true | new_information true | both true | both true, benzinga | both true, fiscal.ai |
|---|---|---|---|---|---|---|---|---|
| guidance_raise | 630 | 292 | 922 | 917 | 921 | 916 | 630 | 286 |
| analyst_upgrade | 262 | 187 | 449 | 413 | 446 | 410 | 259 | 151 |
| contract_win | 374 | 455 | 829 | 782 | 818 | 771 | 357 | 414 |
| clinical_regulatory_positive | 306 | 199 | 505 | 493 | 497 | 485 | 295 | 190 |
| buyback_or_dividend_raise | 177 | 514 | 691 | 680 | 675 | 664 | 168 | 496 |
| guidance_cut | 185 | 42 | 227 | 226 | 226 | 225 | 184 | 41 |
| analyst_downgrade | 238 | 224 | 462 | 432 | 459 | 429 | 237 | 192 |
| clinical_regulatory_negative | 16 | 29 | 45 | 43 | 45 | 43 | 16 | 27 |
| offering_or_dilution | 240 | 230 | 470 | 446 | 431 | 407 | 198 | 209 |
| legal_or_investigation | 186 | 504 | 690 | 661 | 654 | 626 | 156 | 470 |
| earnings_results | 1,686 | 1,270 | 2,956 | 2,931 | 2,915 | 2,890 | 1,650 | 1,240 |
| guidance_other | 604 | 161 | 765 | 759 | 708 | 703 | 555 | 148 |
| analyst_target_raise | 1,683 | 1,437 | 3,120 | 2,994 | 3,101 | 2,975 | 1,665 | 1,310 |
| analyst_target_cut | 1,194 | 970 | 2,164 | 2,070 | 2,155 | 2,061 | 1,184 | 877 |
| analyst_initiation | 1,137 | 427 | 1,564 | 1,527 | 873 | 845 | 620 | 225 |
| mna_target | 62 | 166 | 228 | 175 | 213 | 161 | 55 | 106 |
| mna_acquirer | 267 | 337 | 604 | 557 | 588 | 542 | 248 | 294 |
| partnership_or_product | 1,083 | 2,807 | 3,890 | 3,646 | 3,799 | 3,559 | 1,020 | 2,539 |
| management_change | 250 | 464 | 714 | 665 | 704 | 655 | 237 | 418 |
| holder_transaction | 129 | 655 | 784 | 730 | 781 | 727 | 123 | 604 |
| commentary | 1,999 | 420 | 2,419 | 2,003 | 37 | 9 | 3 | 6 |
| other | 399 | 925 | 1,324 | 1,038 | 1,286 | 1,001 | 180 | 821 |
| invalid | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

Frozen: SHA-256 `16c5c10ab7883a035e3aefa4d7680fbe382783c6a222a3896f5556585ce2c451`, 25,822 items, in `ops/tools/research/newsl_labels_frozen.json` (commit 965ba0d). The event study refuses to run on any other label file.

## Tables

Columns: plain is the trade's own return after cost; excess is that minus SPY over the same span, with the sign of the side. t is on one mean per session. The gap is from the previous close to the 09:30 entry. "Less 10 sessions" leaves out the ten sessions with the most trades.

### E0 Counts

| Item | Count |
|---|---|
| Labelled items (frozen) | 25,822 |
| Frozen SHA-256 | `16c5c10ab7883a035e3aefa4d7680fbe382783c6a222a3896f5556585ce2c451` |
| Signals (ticker, session, event type; both fields true) | 19,014 |
| Signals with entry and same day exit | 19,014 |
| Signals with entry and 5 session exit | 19,014 |
| Sessions with prices | 88 (2026-08-03 to 2026-12-04) |

| Event type | Signals | Discovery | Check | Easy to borrow |
|---|---|---|---|---|
| guidance_raise | 748 | 573 | 175 | 745 |
| analyst_upgrade | 403 | 285 | 118 | 398 |
| contract_win | 739 | 427 | 312 | 715 |
| clinical_regulatory_positive | 444 | 331 | 113 | 434 |
| buyback_or_dividend_raise | 650 | 304 | 346 | 633 |
| guidance_cut | 166 | 138 | 28 | 158 |
| analyst_downgrade | 406 | 255 | 151 | 401 |
| clinical_regulatory_negative | 40 | 20 | 20 | 39 |
| offering_or_dilution | 369 | 218 | 151 | 353 |
| legal_or_investigation | 594 | 259 | 335 | 582 |
| earnings_results | 2,504 | 1,766 | 738 | 2,457 |
| guidance_other | 575 | 482 | 93 | 568 |
| analyst_target_raise | 2,533 | 1,622 | 911 | 2,513 |
| analyst_target_cut | 1,880 | 1,278 | 602 | 1,860 |
| analyst_initiation | 842 | 670 | 172 | 833 |
| mna_target | 157 | 80 | 77 | 153 |
| mna_acquirer | 514 | 294 | 220 | 500 |
| partnership_or_product | 3,173 | 1,517 | 1,656 | 3,103 |
| management_change | 639 | 333 | 306 | 619 |
| holder_transaction | 667 | 178 | 489 | 661 |
| commentary | 9 | 5 | 4 | 9 |
| other | 962 | 336 | 626 | 942 |

### E1 The 20 cells

| Row | Period | Trades | Names | Sessions | Mean plain | Median plain | Mean excess | Median excess | Winners | t (daily) | Worst | Median gap at entry | Random mean | Random median | Mean less 10 sessions | Median less 10 sessions |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| guidance_raise, long, same day | discovery | 573 | 496 | 59 | 0.26% | 0.04% | 0.20% | -0.05% | 50.6% | -1.06 | -28.3% | 0.76% | -0.05% | -0.15% | -0.33% | -0.50% |
| guidance_raise, long, same day | check | 175 | 169 | 19 | -0.33% | -0.02% | 0.37% | 0.80% | 49.7% | 0.10 | -20.0% | 0.44% | -0.03% | 0.06% | 0.82% | 0.83% |
| guidance_raise, long, 5 sessions | discovery | 573 | 496 | 59 | 0.60% | 0.40% | 0.58% | 0.35% | 51.8% | 0.32 | -31.6% | 0.76% | -0.05% | -0.22% | -0.23% | -0.75% |
| guidance_raise, long, 5 sessions | check | 175 | 169 | 19 | 0.49% | 1.00% | 0.92% | 0.91% | 57.1% | 0.80 | -25.1% | 0.44% | 0.10% | 0.13% | 1.05% | -0.23% |
| analyst_upgrade, long, same day | discovery | 285 | 240 | 63 | -0.32% | -0.33% | -0.31% | -0.23% | 44.6% | -2.04 | -16.3% | 1.52% | -0.17% | -0.17% | -0.40% | -0.26% |
| analyst_upgrade, long, same day | check | 118 | 101 | 19 | -0.26% | -0.14% | 0.21% | 0.34% | 47.5% | 0.70 | -11.3% | 1.48% | 0.21% | 0.18% | 0.09% | 0.20% |
| analyst_upgrade, long, 5 sessions | discovery | 285 | 240 | 63 | -0.40% | -0.72% | -0.26% | -0.80% | 43.5% | -0.80 | -21.5% | 1.52% | -0.19% | -0.13% | -0.40% | -0.88% |
| analyst_upgrade, long, 5 sessions | check | 118 | 101 | 19 | 0.52% | 0.88% | 1.14% | 0.87% | 58.5% | 1.47 | -28.3% | 1.48% | 0.31% | 0.35% | 1.52% | 1.25% |
| contract_win, long, same day | discovery | 427 | 233 | 64 | -0.58% | -0.40% | -0.55% | -0.36% | 42.9% | -2.87 | -23.5% | 0.29% | -0.10% | -0.15% | -0.84% | -0.64% |
| contract_win, long, same day | check | 312 | 228 | 19 | -0.20% | -0.24% | 0.23% | 0.14% | 44.2% | 0.93 | -15.9% | 0.03% | 0.03% | 0.10% | 0.29% | 0.16% |
| contract_win, long, 5 sessions | discovery | 427 | 233 | 64 | -1.40% | -1.18% | -1.22% | -1.08% | 42.6% | -2.88 | -39.4% | 0.29% | -0.03% | -0.22% | -2.30% | -2.14% |
| contract_win, long, 5 sessions | check | 312 | 228 | 19 | -0.65% | -0.54% | 0.30% | 0.10% | 45.2% | 0.87 | -29.0% | 0.03% | 0.39% | 0.46% | 1.25% | 0.64% |
| clinical_regulatory_positive, long, same day | discovery | 331 | 136 | 62 | -0.21% | -0.37% | -0.24% | -0.43% | 39.0% | -0.75 | -17.2% | 0.06% | -0.18% | -0.21% | -0.43% | -0.43% |
| clinical_regulatory_positive, long, same day | check | 113 | 71 | 19 | -0.41% | -0.14% | 0.06% | 0.36% | 46.0% | 0.37 | -20.7% | 0.18% | 0.25% | 0.24% | 0.04% | 0.02% |
| clinical_regulatory_positive, long, 5 sessions | discovery | 331 | 136 | 62 | -0.64% | -0.18% | -0.51% | -0.26% | 48.9% | -0.94 | -45.2% | 0.06% | 0.06% | -0.01% | -0.76% | -0.33% |
| clinical_regulatory_positive, long, 5 sessions | check | 113 | 71 | 19 | -0.43% | -0.15% | 0.83% | 1.29% | 48.7% | 1.02 | -44.9% | 0.18% | 0.55% | 0.67% | 0.84% | 0.45% |
| buyback_or_dividend_raise, long, same day | discovery | 304 | 286 | 62 | 0.08% | -0.18% | 0.15% | -0.13% | 44.7% | -0.96 | -17.8% | 0.39% | 0.05% | -0.11% | -0.08% | -0.31% |
| buyback_or_dividend_raise, long, same day | check | 346 | 288 | 19 | -0.46% | -0.44% | 0.12% | 0.10% | 40.8% | 1.26 | -15.5% | 0.29% | 0.09% | 0.16% | 0.49% | 0.25% |
| buyback_or_dividend_raise, long, 5 sessions | discovery | 304 | 286 | 62 | -0.04% | 0.32% | 0.32% | 0.50% | 52.6% | -0.86 | -45.1% | 0.39% | 0.29% | 0.35% | -0.48% | -0.58% |
| buyback_or_dividend_raise, long, 5 sessions | check | 346 | 288 | 19 | -0.57% | -0.86% | 0.52% | 0.01% | 44.5% | 2.23 | -22.6% | 0.29% | 0.24% | 0.13% | 0.87% | 0.08% |
| guidance_cut, short, same day | discovery | 134 | 125 | 44 | -0.40% | -0.50% | -0.35% | -0.16% | 47.0% | 0.19 | -22.3% | -2.19% | -0.21% | -0.09% | -0.40% | -1.11% |
| guidance_cut, short, same day | check | 24 | 24 | 12 | -0.34% | 0.31% | -1.31% | -0.58% | 50.0% | -0.91 | -10.7% | -0.64% | -0.30% | -0.58% | 1.44% | 1.44% |
| guidance_cut, short, 5 sessions | discovery | 134 | 125 | 44 | -0.36% | 0.29% | -0.27% | 0.63% | 50.7% | -0.46 | -24.6% | -2.19% | -0.34% | -0.08% | -0.39% | -0.81% |
| guidance_cut, short, 5 sessions | check | 24 | 24 | 12 | -0.97% | -0.56% | -1.14% | -2.07% | 45.8% | -0.49 | -11.9% | -0.64% | -0.84% | -0.44% | -2.65% | -2.65% |
| analyst_downgrade, short, same day | discovery | 251 | 197 | 63 | -0.34% | -0.19% | -0.31% | -0.11% | 43.0% | -1.40 | -11.7% | -1.63% | -0.11% | -0.06% | -0.20% | 0.02% |
| analyst_downgrade, short, same day | check | 150 | 131 | 19 | -0.16% | -0.11% | -0.60% | -0.51% | 46.7% | -2.12 | -13.4% | -0.35% | -0.20% | -0.37% | -0.33% | -0.32% |
| analyst_downgrade, short, 5 sessions | discovery | 251 | 197 | 63 | -1.01% | -0.70% | -1.22% | -0.88% | 41.4% | -1.29 | -35.6% | -1.63% | -0.12% | -0.08% | -0.84% | -0.71% |
| analyst_downgrade, short, 5 sessions | check | 150 | 131 | 19 | 0.28% | -0.53% | -0.87% | -1.22% | 49.3% | -0.47 | -12.4% | -0.35% | -0.54% | -0.67% | 0.12% | -0.24% |
| clinical_regulatory_negative, short, same day | discovery | 20 | 17 | 18 | 1.09% | 0.50% | 1.11% | 0.61% | 60.0% | 1.40 | -6.0% | -0.89% | 0.07% | 0.09% | 0.77% | 0.19% |
| clinical_regulatory_negative, short, same day | check | 19 | 15 | 14 | 0.62% | -0.25% | 0.20% | -1.25% | 42.1% | 0.28 | -3.7% | -0.81% | -0.27% | -0.23% | -1.04% | -1.59% |
| clinical_regulatory_negative, short, 5 sessions | discovery | 20 | 17 | 18 | -1.86% | -3.35% | -2.31% | -3.85% | 35.0% | -0.90 | -33.5% | -0.89% | -0.52% | -0.55% | -1.70% | -4.00% |
| clinical_regulatory_negative, short, 5 sessions | check | 19 | 15 | 14 | -0.26% | -0.63% | -1.17% | -2.66% | 36.8% | -1.13 | -13.6% | -0.81% | -0.79% | -0.49% | -4.20% | -4.84% |
| offering_or_dilution, short, same day | discovery | 203 | 165 | 58 | 0.20% | -0.06% | 0.14% | -0.10% | 49.3% | 0.82 | -10.5% | -0.62% | -0.10% | -0.02% | 0.12% | 0.09% |
| offering_or_dilution, short, same day | check | 150 | 121 | 19 | 0.02% | -0.12% | -0.41% | -0.72% | 48.7% | -1.03 | -6.8% | -0.02% | -0.26% | -0.34% | -0.22% | -0.46% |
| offering_or_dilution, short, 5 sessions | discovery | 203 | 165 | 58 | 0.04% | -0.26% | -0.22% | -0.64% | 49.3% | 0.59 | -19.4% | -0.62% | -0.30% | -0.17% | 0.48% | 0.40% |
| offering_or_dilution, short, 5 sessions | check | 150 | 121 | 19 | 1.10% | 0.29% | -0.12% | -0.53% | 52.7% | 0.47 | -17.0% | -0.02% | -0.27% | -0.53% | 1.15% | 0.18% |
| legal_or_investigation, short, same day | discovery | 251 | 175 | 58 | -0.40% | -0.14% | -0.42% | -0.09% | 45.8% | -0.77 | -21.1% | 0.00% | -0.27% | -0.17% | -0.19% | 0.01% |
| legal_or_investigation, short, same day | check | 331 | 214 | 19 | 0.10% | 0.08% | -0.34% | -0.32% | 51.7% | -1.45 | -14.2% | 0.11% | -0.31% | -0.36% | -0.27% | -0.29% |
| legal_or_investigation, short, 5 sessions | discovery | 251 | 175 | 58 | -0.08% | -1.00% | -0.48% | -1.19% | 44.2% | 0.15 | -20.1% | 0.00% | -1.05% | -0.89% | 0.82% | 0.14% |
| legal_or_investigation, short, 5 sessions | check | 331 | 214 | 19 | 0.32% | -0.10% | -0.37% | -0.58% | 49.5% | -1.04 | -34.6% | 0.11% | -0.69% | -0.62% | -0.66% | -0.81% |

### E2 Pass mark

| Cell | 1 counts | 2 discovery above zero | 3 discovery t of 3.0 | 4 discovery beats random | 5 discovery without 10 sessions | 6 check above zero and beats random | Verdict |
|---|---|---|---|---|---|---|---|
| guidance_raise, long, same day | pass | FAIL | FAIL | pass | FAIL | pass | fail |
| guidance_raise, long, 5 sessions | pass | pass | FAIL | pass | FAIL | pass | fail |
| analyst_upgrade, long, same day | pass | FAIL | FAIL | FAIL | FAIL | pass | fail |
| analyst_upgrade, long, 5 sessions | pass | FAIL | FAIL | FAIL | FAIL | pass | fail |
| contract_win, long, same day | pass | FAIL | FAIL | FAIL | FAIL | pass | fail |
| contract_win, long, 5 sessions | pass | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| clinical_regulatory_positive, long, same day | pass | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| clinical_regulatory_positive, long, 5 sessions | pass | FAIL | FAIL | FAIL | FAIL | pass | fail |
| buyback_or_dividend_raise, long, same day | pass | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| buyback_or_dividend_raise, long, 5 sessions | pass | pass | FAIL | pass | FAIL | FAIL | fail |
| guidance_cut, short, same day | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| guidance_cut, short, 5 sessions | FAIL | FAIL | FAIL | pass | FAIL | FAIL | fail |
| analyst_downgrade, short, same day | pass | FAIL | FAIL | FAIL | pass | FAIL | fail |
| analyst_downgrade, short, 5 sessions | pass | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| clinical_regulatory_negative, short, same day | FAIL | pass | FAIL | pass | pass | FAIL | fail |
| clinical_regulatory_negative, short, 5 sessions | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | fail |
| offering_or_dilution, short, same day | pass | FAIL | FAIL | FAIL | pass | FAIL | fail |
| offering_or_dilution, short, 5 sessions | pass | FAIL | FAIL | FAIL | pass | FAIL | fail |
| legal_or_investigation, short, same day | pass | FAIL | FAIL | FAIL | pass | FAIL | fail |
| legal_or_investigation, short, 5 sessions | pass | FAIL | FAIL | FAIL | pass | FAIL | fail |

### E3 The 20 cells by supplier period and by liquidity tier (discovery and check together)

| Row | Split | Trades | Mean excess | Median excess | Winners | t (daily) |
|---|---|---|---|---|---|---|
| guidance_raise, long, same day | to 10-21 | 464 | -0.03% | -0.25% | 48.9% | -1.33 |
| guidance_raise, long, same day | from 10-22 | 284 | 0.68% | 0.68% | 52.8% | 0.44 |
| guidance_raise, long, same day | 25-100M | 271 | 0.08% | 0.07% | 49.1% | -1.31 |
| guidance_raise, long, same day | 100M-1B | 406 | 0.27% | 0.17% | 51.0% | -0.12 |
| guidance_raise, long, same day | >1B | 71 | 0.66% | 0.15% | 52.1% | 1.04 |
| guidance_raise, long, 5 sessions | to 10-21 | 464 | 0.01% | -0.62% | 48.9% | -0.37 |
| guidance_raise, long, 5 sessions | from 10-22 | 284 | 1.71% | 1.83% | 59.9% | 1.76 |
| guidance_raise, long, 5 sessions | 25-100M | 271 | 0.32% | 0.22% | 51.3% | 0.64 |
| guidance_raise, long, 5 sessions | 100M-1B | 406 | 0.90% | 0.86% | 54.7% | 1.03 |
| guidance_raise, long, 5 sessions | >1B | 71 | 0.58% | -0.07% | 50.7% | 0.53 |
| analyst_upgrade, long, same day | to 10-21 | 255 | -0.34% | -0.27% | 43.5% | -2.04 |
| analyst_upgrade, long, same day | from 10-22 | 148 | 0.16% | 0.27% | 48.6% | 0.42 |
| analyst_upgrade, long, same day | 25-100M | 104 | -0.70% | -0.32% | 44.2% | -0.96 |
| analyst_upgrade, long, same day | 100M-1B | 241 | 0.01% | 0.08% | 46.5% | -0.68 |
| analyst_upgrade, long, same day | >1B | 58 | 0.14% | -0.23% | 43.1% | 0.73 |
| analyst_upgrade, long, 5 sessions | to 10-21 | 255 | -0.45% | -0.93% | 43.1% | -1.16 |
| analyst_upgrade, long, 5 sessions | from 10-22 | 148 | 1.19% | 1.09% | 56.1% | 2.17 |
| analyst_upgrade, long, 5 sessions | 25-100M | 104 | -0.40% | -0.89% | 41.3% | -0.10 |
| analyst_upgrade, long, 5 sessions | 100M-1B | 241 | 0.13% | -0.04% | 49.4% | -0.30 |
| analyst_upgrade, long, 5 sessions | >1B | 58 | 1.24% | 0.72% | 53.4% | 1.64 |
| contract_win, long, same day | to 10-21 | 344 | -0.74% | -0.52% | 39.5% | -2.97 |
| contract_win, long, same day | from 10-22 | 395 | 0.23% | 0.09% | 46.8% | 0.89 |
| contract_win, long, same day | 25-100M | 260 | -0.11% | -0.15% | 43.8% | -0.99 |
| contract_win, long, same day | 100M-1B | 364 | -0.21% | 0.00% | 43.7% | -1.04 |
| contract_win, long, same day | >1B | 115 | -0.51% | -0.42% | 41.7% | -2.85 |
| contract_win, long, 5 sessions | to 10-21 | 344 | -2.10% | -1.92% | 37.2% | -3.42 |
| contract_win, long, 5 sessions | from 10-22 | 395 | 0.74% | 0.74% | 49.4% | 1.54 |
| contract_win, long, 5 sessions | 25-100M | 260 | -0.35% | -0.85% | 43.8% | -0.99 |
| contract_win, long, 5 sessions | 100M-1B | 364 | -0.69% | -0.28% | 43.7% | -2.06 |
| contract_win, long, 5 sessions | >1B | 115 | -0.77% | -0.61% | 43.5% | -1.34 |
| clinical_regulatory_positive, long, same day | to 10-21 | 274 | -0.17% | -0.41% | 38.0% | -0.70 |
| clinical_regulatory_positive, long, same day | from 10-22 | 170 | -0.17% | 0.04% | 45.3% | 0.10 |
| clinical_regulatory_positive, long, same day | 25-100M | 167 | -0.20% | -0.53% | 42.5% | -0.36 |
| clinical_regulatory_positive, long, same day | 100M-1B | 186 | -0.25% | -0.21% | 38.2% | -1.77 |
| clinical_regulatory_positive, long, same day | >1B | 91 | 0.08% | -0.08% | 42.9% | 0.19 |
| clinical_regulatory_positive, long, 5 sessions | to 10-21 | 274 | -0.99% | -0.74% | 43.4% | -1.15 |
| clinical_regulatory_positive, long, 5 sessions | from 10-22 | 170 | 1.16% | 1.94% | 57.6% | 1.28 |
| clinical_regulatory_positive, long, 5 sessions | 25-100M | 167 | -0.96% | -1.53% | 41.9% | -0.44 |
| clinical_regulatory_positive, long, 5 sessions | 100M-1B | 186 | -0.03% | 0.41% | 49.5% | -1.48 |
| clinical_regulatory_positive, long, 5 sessions | >1B | 91 | 1.00% | 0.99% | 60.4% | 1.60 |
| buyback_or_dividend_raise, long, same day | to 10-21 | 165 | 0.09% | -0.21% | 44.2% | -0.98 |
| buyback_or_dividend_raise, long, same day | from 10-22 | 485 | 0.15% | 0.09% | 42.1% | 1.12 |
| buyback_or_dividend_raise, long, same day | 25-100M | 271 | 0.18% | -0.06% | 41.7% | 0.99 |
| buyback_or_dividend_raise, long, same day | 100M-1B | 331 | 0.01% | 0.03% | 42.3% | -1.75 |
| buyback_or_dividend_raise, long, same day | >1B | 48 | 0.68% | 0.41% | 50.0% | 1.42 |
| buyback_or_dividend_raise, long, 5 sessions | to 10-21 | 165 | -0.41% | -0.37% | 47.3% | -1.15 |
| buyback_or_dividend_raise, long, 5 sessions | from 10-22 | 485 | 0.72% | 0.47% | 48.7% | 3.11 |
| buyback_or_dividend_raise, long, 5 sessions | 25-100M | 271 | 0.38% | 0.13% | 45.4% | 0.47 |
| buyback_or_dividend_raise, long, 5 sessions | 100M-1B | 331 | 0.43% | 0.31% | 49.8% | -0.96 |
| buyback_or_dividend_raise, long, 5 sessions | >1B | 48 | 0.69% | 0.80% | 54.2% | 0.73 |
| guidance_cut, short, same day | to 10-21 | 121 | -0.26% | 0.30% | 47.9% | 0.43 |
| guidance_cut, short, same day | from 10-22 | 37 | -1.24% | -0.89% | 45.9% | -1.08 |
| guidance_cut, short, same day | 25-100M | 59 | -0.68% | -0.21% | 45.8% | -0.86 |
| guidance_cut, short, same day | 100M-1B | 80 | -0.32% | -0.97% | 48.8% | 0.59 |
| guidance_cut, short, same day | >1B | 19 | -0.64% | 0.11% | 47.4% | -0.88 |
| guidance_cut, short, 5 sessions | to 10-21 | 121 | 0.33% | 1.23% | 54.5% | 0.74 |
| guidance_cut, short, 5 sessions | from 10-22 | 37 | -2.80% | -3.56% | 35.1% | -1.77 |
| guidance_cut, short, 5 sessions | 25-100M | 59 | 0.41% | 1.30% | 54.2% | -0.42 |
| guidance_cut, short, 5 sessions | 100M-1B | 80 | -0.76% | -0.56% | 50.0% | -0.11 |
| guidance_cut, short, 5 sessions | >1B | 19 | -1.41% | -4.35% | 36.8% | -0.94 |
| analyst_downgrade, short, same day | to 10-21 | 213 | -0.27% | -0.12% | 42.7% | -0.94 |
| analyst_downgrade, short, same day | from 10-22 | 188 | -0.58% | -0.45% | 46.3% | -2.74 |
| analyst_downgrade, short, same day | 25-100M | 117 | -0.70% | -0.45% | 42.7% | -2.49 |
| analyst_downgrade, short, same day | 100M-1B | 223 | -0.40% | -0.28% | 45.7% | -0.97 |
| analyst_downgrade, short, same day | >1B | 61 | 0.09% | -0.31% | 42.6% | -0.54 |
| analyst_downgrade, short, 5 sessions | to 10-21 | 213 | -0.48% | -0.49% | 44.6% | -0.10 |
| analyst_downgrade, short, 5 sessions | from 10-22 | 188 | -1.78% | -1.64% | 44.1% | -2.04 |
| analyst_downgrade, short, 5 sessions | 25-100M | 117 | -0.75% | -0.43% | 44.4% | -0.84 |
| analyst_downgrade, short, 5 sessions | 100M-1B | 223 | -1.77% | -1.24% | 40.8% | -2.22 |
| analyst_downgrade, short, 5 sessions | >1B | 61 | 0.74% | 0.16% | 57.4% | 0.63 |
| clinical_regulatory_negative, short, same day | to 10-21 | 14 | 1.41% | 0.61% | 57.1% | 1.30 |
| clinical_regulatory_negative, short, same day | from 10-22 | 25 | 0.25% | -0.03% | 48.0% | 0.44 |
| clinical_regulatory_negative, short, same day | 25-100M | 10 | 4.05% | 4.97% | 80.0% | 2.61 |
| clinical_regulatory_negative, short, same day | 100M-1B | 17 | -0.41% | -0.03% | 47.1% | -1.13 |
| clinical_regulatory_negative, short, same day | >1B | 12 | -0.62% | -1.02% | 33.3% | -2.37 |
| clinical_regulatory_negative, short, 5 sessions | to 10-21 | 14 | -1.44% | -2.78% | 42.9% | -0.42 |
| clinical_regulatory_negative, short, 5 sessions | from 10-22 | 25 | -1.93% | -3.71% | 32.0% | -1.93 |
| clinical_regulatory_negative, short, 5 sessions | 25-100M | 10 | 2.12% | 5.17% | 70.0% | 0.47 |
| clinical_regulatory_negative, short, 5 sessions | 100M-1B | 17 | -3.14% | -3.75% | 17.6% | -3.64 |
| clinical_regulatory_negative, short, 5 sessions | >1B | 12 | -3.03% | -4.19% | 33.3% | -2.60 |
| offering_or_dilution, short, same day | to 10-21 | 163 | 0.30% | 0.00% | 49.1% | 1.11 |
| offering_or_dilution, short, same day | from 10-22 | 190 | -0.43% | -0.61% | 48.9% | -1.56 |
| offering_or_dilution, short, same day | 25-100M | 121 | 0.14% | -0.03% | 52.1% | 0.65 |
| offering_or_dilution, short, same day | 100M-1B | 177 | -0.21% | -0.39% | 47.5% | -0.97 |
| offering_or_dilution, short, same day | >1B | 55 | -0.24% | -0.65% | 47.3% | -0.38 |
| offering_or_dilution, short, 5 sessions | to 10-21 | 163 | 0.51% | 0.37% | 50.9% | 1.27 |
| offering_or_dilution, short, 5 sessions | from 10-22 | 190 | -0.77% | -0.76% | 50.5% | -0.51 |
| offering_or_dilution, short, 5 sessions | 25-100M | 121 | 0.25% | -0.10% | 54.5% | 0.91 |
| offering_or_dilution, short, 5 sessions | 100M-1B | 177 | -0.46% | -0.64% | 49.2% | -0.56 |
| offering_or_dilution, short, 5 sessions | >1B | 55 | -0.22% | -0.51% | 47.3% | 0.09 |
| legal_or_investigation, short, same day | to 10-21 | 137 | -0.26% | -0.04% | 47.4% | -0.41 |
| legal_or_investigation, short, same day | from 10-22 | 445 | -0.41% | -0.30% | 49.7% | -2.46 |
| legal_or_investigation, short, same day | 25-100M | 114 | -0.67% | 0.03% | 47.4% | -0.72 |
| legal_or_investigation, short, same day | 100M-1B | 252 | -0.54% | -0.45% | 45.6% | -1.35 |
| legal_or_investigation, short, same day | >1B | 216 | -0.02% | -0.02% | 54.2% | -0.53 |
| legal_or_investigation, short, 5 sessions | to 10-21 | 137 | 0.62% | -0.05% | 51.8% | 0.54 |
| legal_or_investigation, short, 5 sessions | from 10-22 | 445 | -0.74% | -0.98% | 45.8% | -2.16 |
| legal_or_investigation, short, 5 sessions | 25-100M | 114 | -1.70% | -1.03% | 44.7% | -1.86 |
| legal_or_investigation, short, 5 sessions | 100M-1B | 252 | -0.51% | -1.31% | 43.3% | 0.52 |
| legal_or_investigation, short, 5 sessions | >1B | 216 | 0.37% | -0.08% | 53.2% | 0.40 |

### E4 For information: the opposite side of each cell

| Row | Period | Trades | Names | Sessions | Mean plain | Median plain | Mean excess | Median excess | Winners | t (daily) | Worst | Median gap at entry | Random mean | Random median | Mean less 10 sessions | Median less 10 sessions |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| guidance_raise, short, same day | discovery | 570 | 493 | 59 | -0.47% | -0.24% | -0.41% | -0.17% | 47.9% | 0.41 | -22.3% | 0.78% | -0.18% | -0.10% | 0.13% | 0.30% |
| guidance_raise, short, same day | check | 175 | 169 | 19 | 0.13% | -0.18% | -0.57% | -1.00% | 49.1% | -0.42 | -22.2% | 0.44% | -0.14% | -0.18% | -1.02% | -1.03% |
| guidance_raise, short, 5 sessions | discovery | 570 | 493 | 59 | -0.81% | -0.60% | -0.79% | -0.57% | 46.5% | -0.69 | -38.7% | 0.78% | -0.41% | -0.26% | 0.03% | 0.59% |
| guidance_raise, short, 5 sessions | check | 175 | 169 | 19 | -0.69% | -1.20% | -1.12% | -1.11% | 41.7% | -1.00 | -36.7% | 0.44% | -0.81% | -0.54% | -1.25% | 0.03% |
| analyst_upgrade, short, same day | discovery | 281 | 237 | 63 | 0.13% | 0.16% | 0.12% | 0.06% | 52.3% | 1.12 | -14.2% | 1.53% | -0.06% | -0.04% | 0.16% | 0.05% |
| analyst_upgrade, short, same day | check | 117 | 100 | 19 | 0.07% | -0.03% | -0.41% | -0.59% | 49.6% | -1.38 | -12.5% | 1.49% | -0.38% | -0.43% | -0.29% | -0.42% |
| analyst_upgrade, short, 5 sessions | discovery | 281 | 237 | 63 | 0.15% | 0.47% | 0.02% | 0.60% | 55.2% | 0.44 | -26.5% | 1.53% | -0.03% | -0.04% | 0.37% | 0.86% |
| analyst_upgrade, short, 5 sessions | check | 117 | 100 | 19 | -0.74% | -1.33% | -1.34% | -1.04% | 41.0% | -1.76 | -28.8% | 1.49% | -0.84% | -0.72% | -1.72% | -1.33% |
| contract_win, short, same day | discovery | 409 | 224 | 63 | 0.34% | 0.20% | 0.31% | 0.16% | 54.3% | 1.99 | -12.2% | 0.26% | -0.09% | -0.00% | 0.51% | 0.47% |
| contract_win, short, same day | check | 306 | 223 | 19 | 0.04% | 0.06% | -0.40% | -0.29% | 51.6% | -1.73 | -14.9% | 0.02% | -0.38% | -0.37% | -0.57% | -0.73% |
| contract_win, short, 5 sessions | discovery | 409 | 224 | 63 | 0.95% | 0.87% | 0.77% | 0.83% | 55.5% | 2.34 | -24.7% | 0.26% | -0.15% | -0.02% | 1.38% | 1.61% |
| contract_win, short, 5 sessions | check | 306 | 223 | 19 | 0.37% | 0.29% | -0.58% | -0.38% | 51.6% | -1.47 | -27.6% | 0.02% | -0.49% | -0.57% | -0.67% | -0.06% |
| clinical_regulatory_positive, short, same day | discovery | 322 | 131 | 62 | -0.10% | 0.13% | -0.07% | 0.21% | 52.5% | -0.24 | -49.5% | 0.06% | -0.00% | 0.06% | 0.13% | 0.19% |
| clinical_regulatory_positive, short, same day | check | 112 | 70 | 19 | 0.21% | 0.01% | -0.27% | -0.58% | 50.0% | -0.89 | -9.8% | 0.18% | -0.45% | -0.41% | -0.24% | -0.22% |
| clinical_regulatory_positive, short, 5 sessions | discovery | 322 | 131 | 62 | 0.18% | -0.18% | 0.06% | -0.09% | 48.4% | 0.17 | -49.0% | 0.06% | -0.25% | -0.10% | 0.51% | 0.13% |
| clinical_regulatory_positive, short, 5 sessions | check | 112 | 70 | 19 | 0.18% | -0.11% | -1.09% | -1.52% | 48.2% | -1.22 | -29.8% | 0.18% | -0.59% | -0.46% | -1.04% | -0.65% |
| buyback_or_dividend_raise, short, same day | discovery | 295 | 279 | 61 | -0.26% | -0.01% | -0.34% | -0.07% | 49.8% | -0.30 | -21.4% | 0.38% | -0.28% | -0.20% | 0.00% | 0.19% |
| buyback_or_dividend_raise, short, same day | check | 338 | 282 | 19 | 0.28% | 0.24% | -0.31% | -0.30% | 55.3% | -2.41 | -9.3% | 0.29% | -0.22% | -0.28% | -0.67% | -0.45% |
| buyback_or_dividend_raise, short, 5 sessions | discovery | 295 | 279 | 61 | -0.39% | -0.57% | -0.77% | -0.77% | 44.4% | -0.67 | -21.3% | 0.38% | -0.97% | -0.69% | 0.17% | 0.17% |
| buyback_or_dividend_raise, short, 5 sessions | check | 338 | 282 | 19 | 0.37% | 0.64% | -0.72% | -0.21% | 53.0% | -2.73 | -22.7% | 0.29% | -0.32% | -0.27% | -0.93% | -0.21% |
| guidance_cut, long, same day | discovery | 138 | 129 | 44 | 0.10% | 0.23% | 0.04% | -0.17% | 51.4% | -0.58 | -14.4% | -2.52% | -0.23% | -0.18% | 0.24% | 1.06% |
| guidance_cut, long, same day | check | 28 | 26 | 13 | 0.26% | -0.49% | 1.11% | 0.38% | 46.4% | 0.82 | -8.1% | -0.60% | 0.13% | 0.16% | -1.15% | -0.31% |
| guidance_cut, long, 5 sessions | discovery | 138 | 129 | 44 | 0.14% | -0.49% | 0.04% | -0.83% | 49.3% | 0.26 | -20.7% | -2.52% | 0.20% | -0.02% | 0.19% | 0.60% |
| guidance_cut, long, 5 sessions | check | 28 | 26 | 13 | 0.17% | -0.60% | 0.78% | 0.82% | 46.4% | 0.35 | -11.6% | -0.60% | 0.12% | 0.02% | 2.40% | 2.30% |
| analyst_downgrade, long, same day | discovery | 255 | 199 | 63 | 0.06% | -0.02% | 0.03% | -0.13% | 48.6% | 0.12 | -9.2% | -1.63% | -0.20% | -0.20% | -0.10% | -0.29% |
| analyst_downgrade, long, same day | check | 151 | 132 | 19 | -0.08% | -0.10% | 0.37% | 0.31% | 47.7% | 1.15 | -10.1% | -0.37% | 0.09% | 0.17% | 0.03% | 0.09% |
| analyst_downgrade, long, 5 sessions | discovery | 255 | 199 | 63 | 0.61% | 0.33% | 0.83% | 0.50% | 54.5% | 0.53 | -22.8% | -1.63% | 0.24% | 0.22% | 0.43% | 0.44% |
| analyst_downgrade, long, 5 sessions | check | 151 | 132 | 19 | -0.52% | 0.29% | 0.65% | 1.02% | 50.3% | 0.09 | -18.4% | -0.37% | 0.70% | 0.68% | -0.39% | -0.03% |
| clinical_regulatory_negative, long, same day | discovery | 20 | 17 | 18 | -1.29% | -0.70% | -1.31% | -0.81% | 35.0% | -1.63 | -9.4% | -0.89% | -0.33% | -0.40% | -0.97% | -0.39% |
| clinical_regulatory_negative, long, same day | check | 20 | 16 | 14 | -0.70% | 0.18% | -0.30% | 1.10% | 55.0% | -0.52 | -8.5% | -0.96% | 0.14% | 0.20% | 0.00% | 0.05% |
| clinical_regulatory_negative, long, 5 sessions | discovery | 20 | 17 | 18 | 1.66% | 3.15% | 2.11% | 3.65% | 65.0% | 0.82 | -18.2% | -0.89% | 0.60% | 0.48% | 1.50% | 3.80% |
| clinical_regulatory_negative, long, 5 sessions | check | 20 | 16 | 14 | 0.83% | 0.56% | 1.61% | 2.53% | 60.0% | 1.09 | -16.2% | -0.96% | -0.36% | -0.23% | 2.05% | 0.74% |
| offering_or_dilution, long, same day | discovery | 218 | 178 | 59 | -0.53% | -0.16% | -0.47% | -0.12% | 48.6% | -1.65 | -17.7% | -0.62% | -0.02% | -0.17% | -0.46% | -0.35% |
| offering_or_dilution, long, same day | check | 151 | 122 | 19 | -0.23% | -0.09% | 0.20% | 0.51% | 47.7% | 0.44 | -10.6% | -0.02% | 0.18% | 0.18% | 0.02% | 0.26% |
| offering_or_dilution, long, 5 sessions | discovery | 218 | 178 | 59 | -1.37% | -0.37% | -1.10% | 0.24% | 49.1% | -2.76 | -54.4% | -0.62% | 0.07% | -0.14% | -1.65% | -0.62% |
| offering_or_dilution, long, 5 sessions | check | 151 | 122 | 19 | -1.32% | -0.56% | -0.11% | 0.31% | 43.0% | -0.81 | -34.8% | -0.02% | 0.56% | 0.50% | -1.35% | -0.38% |
| legal_or_investigation, long, same day | discovery | 259 | 181 | 58 | 0.14% | -0.07% | 0.16% | -0.14% | 47.5% | -0.40 | -15.9% | 0.00% | 0.01% | -0.12% | -0.14% | -0.36% |
| legal_or_investigation, long, same day | check | 335 | 216 | 19 | -0.31% | -0.28% | 0.14% | 0.12% | 44.8% | 0.31 | -10.7% | 0.10% | 0.14% | 0.19% | 0.10% | 0.09% |
| legal_or_investigation, long, 5 sessions | discovery | 259 | 181 | 58 | -0.06% | 0.73% | 0.32% | 0.88% | 54.1% | -0.18 | -85.0% | 0.00% | 0.62% | 0.47% | -0.94% | -0.35% |
| legal_or_investigation, long, 5 sessions | check | 335 | 216 | 19 | -0.52% | -0.10% | 0.18% | 0.39% | 48.7% | 0.64 | -26.7% | 0.10% | 0.66% | 0.49% | 0.53% | 0.67% |

| Row | Split | Trades | Mean excess | Median excess | Winners | t (daily) |
|---|---|---|---|---|---|---|
| guidance_raise, short, same day | to 10-21 | 462 | -0.18% | 0.04% | 49.8% | 0.74 |
| guidance_raise, short, same day | from 10-22 | 283 | -0.87% | -0.87% | 45.6% | -0.85 |
| guidance_raise, short, same day | 25-100M | 270 | -0.30% | -0.28% | 49.6% | 0.95 |
| guidance_raise, short, same day | 100M-1B | 404 | -0.47% | -0.37% | 47.8% | -0.45 |
| guidance_raise, short, same day | >1B | 71 | -0.86% | -0.35% | 45.1% | -1.41 |
| guidance_raise, short, 5 sessions | to 10-21 | 462 | -0.23% | 0.42% | 49.4% | 0.02 |
| guidance_raise, short, 5 sessions | from 10-22 | 283 | -1.90% | -2.02% | 38.9% | -2.00 |
| guidance_raise, short, 5 sessions | 25-100M | 270 | -0.54% | -0.49% | 46.7% | -0.88 |
| guidance_raise, short, 5 sessions | 100M-1B | 404 | -1.09% | -1.06% | 44.1% | -1.30 |
| guidance_raise, short, 5 sessions | >1B | 71 | -0.78% | -0.13% | 47.9% | -0.72 |
| analyst_upgrade, short, same day | to 10-21 | 252 | 0.15% | 0.12% | 53.6% | 1.20 |
| analyst_upgrade, short, same day | from 10-22 | 146 | -0.36% | -0.54% | 47.9% | -1.21 |
| analyst_upgrade, short, same day | 25-100M | 100 | 0.56% | 0.28% | 55.0% | 0.40 |
| analyst_upgrade, short, same day | 100M-1B | 240 | -0.21% | -0.27% | 50.0% | -0.35 |
| analyst_upgrade, short, same day | >1B | 58 | -0.34% | 0.03% | 51.7% | -1.06 |
| analyst_upgrade, short, 5 sessions | to 10-21 | 252 | 0.20% | 0.69% | 55.6% | 0.82 |
| analyst_upgrade, short, 5 sessions | from 10-22 | 146 | -1.38% | -1.17% | 43.2% | -2.52 |
| analyst_upgrade, short, 5 sessions | 25-100M | 100 | 0.09% | 0.69% | 56.0% | -0.55 |
| analyst_upgrade, short, 5 sessions | 100M-1B | 240 | -0.32% | -0.14% | 50.0% | -0.10 |
| analyst_upgrade, short, 5 sessions | >1B | 58 | -1.44% | -0.92% | 46.6% | -1.79 |
| contract_win, short, same day | to 10-21 | 327 | 0.51% | 0.32% | 58.1% | 2.22 |
| contract_win, short, same day | from 10-22 | 388 | -0.42% | -0.26% | 49.0% | -1.94 |
| contract_win, short, same day | 25-100M | 250 | -0.09% | 0.01% | 52.8% | 0.60 |
| contract_win, short, same day | 100M-1B | 350 | -0.03% | -0.18% | 52.0% | 0.31 |
| contract_win, short, same day | >1B | 115 | 0.31% | 0.22% | 57.4% | 2.19 |
| contract_win, short, 5 sessions | to 10-21 | 327 | 1.66% | 1.72% | 61.2% | 2.96 |
| contract_win, short, 5 sessions | from 10-22 | 388 | -1.04% | -0.96% | 47.7% | -2.16 |
| contract_win, short, 5 sessions | 25-100M | 250 | -0.07% | 0.61% | 54.0% | 0.07 |
| contract_win, short, 5 sessions | 100M-1B | 350 | 0.26% | 0.00% | 53.4% | 1.71 |
| contract_win, short, 5 sessions | >1B | 115 | 0.57% | 0.41% | 54.8% | 1.09 |
| clinical_regulatory_positive, short, same day | to 10-21 | 267 | -0.14% | 0.19% | 51.7% | -0.20 |
| clinical_regulatory_positive, short, same day | from 10-22 | 167 | -0.08% | -0.26% | 52.1% | -0.79 |
| clinical_regulatory_positive, short, same day | 25-100M | 158 | -0.17% | 0.23% | 54.4% | -0.35 |
| clinical_regulatory_positive, short, same day | 100M-1B | 185 | -0.00% | 0.00% | 50.8% | 0.95 |
| clinical_regulatory_positive, short, same day | >1B | 91 | -0.28% | -0.12% | 49.5% | -1.15 |
| clinical_regulatory_positive, short, 5 sessions | to 10-21 | 267 | 0.63% | 0.44% | 54.3% | 0.55 |
| clinical_regulatory_positive, short, 5 sessions | from 10-22 | 167 | -1.62% | -2.19% | 38.9% | -1.75 |
| clinical_regulatory_positive, short, 5 sessions | 25-100M | 158 | 0.43% | 0.71% | 55.1% | -0.15 |
| clinical_regulatory_positive, short, 5 sessions | 100M-1B | 185 | -0.34% | -0.66% | 48.1% | 0.98 |
| clinical_regulatory_positive, short, 5 sessions | >1B | 91 | -1.20% | -1.19% | 37.4% | -2.01 |
| buyback_or_dividend_raise, short, same day | to 10-21 | 158 | -0.29% | 0.01% | 51.9% | -0.19 |
| buyback_or_dividend_raise, short, same day | from 10-22 | 475 | -0.33% | -0.29% | 53.1% | -2.33 |
| buyback_or_dividend_raise, short, same day | 25-100M | 259 | -0.26% | -0.13% | 53.3% | -0.88 |
| buyback_or_dividend_raise, short, same day | 100M-1B | 326 | -0.29% | -0.23% | 53.4% | 0.54 |
| buyback_or_dividend_raise, short, same day | >1B | 48 | -0.88% | -0.61% | 45.8% | -1.85 |
| buyback_or_dividend_raise, short, 5 sessions | to 10-21 | 158 | -0.21% | 0.03% | 48.7% | -0.24 |
| buyback_or_dividend_raise, short, 5 sessions | from 10-22 | 475 | -0.92% | -0.67% | 49.1% | -3.70 |
| buyback_or_dividend_raise, short, 5 sessions | 25-100M | 259 | -0.70% | -0.33% | 51.0% | -1.13 |
| buyback_or_dividend_raise, short, 5 sessions | 100M-1B | 326 | -0.75% | -0.55% | 48.2% | -0.12 |
| buyback_or_dividend_raise, short, 5 sessions | >1B | 48 | -0.89% | -1.00% | 43.8% | -0.95 |
| guidance_cut, long, same day | to 10-21 | 125 | -0.05% | -0.51% | 50.4% | -0.79 |
| guidance_cut, long, same day | from 10-22 | 41 | 1.05% | 0.69% | 51.2% | 0.93 |
| guidance_cut, long, same day | 25-100M | 66 | 0.36% | -0.03% | 51.5% | 0.47 |
| guidance_cut, long, same day | 100M-1B | 81 | 0.06% | 0.77% | 49.4% | -0.90 |
| guidance_cut, long, same day | >1B | 19 | 0.44% | -0.31% | 52.6% | 0.65 |
| guidance_cut, long, 5 sessions | to 10-21 | 125 | -0.54% | -1.43% | 45.6% | -0.96 |
| guidance_cut, long, 5 sessions | from 10-22 | 41 | 2.33% | 2.86% | 58.5% | 1.62 |
| guidance_cut, long, 5 sessions | 25-100M | 66 | -0.57% | -1.44% | 45.5% | 0.21 |
| guidance_cut, long, 5 sessions | 100M-1B | 81 | 0.52% | 0.20% | 49.4% | -0.09 |
| guidance_cut, long, 5 sessions | >1B | 19 | 1.21% | 4.15% | 57.9% | 0.83 |
| analyst_downgrade, long, same day | to 10-21 | 217 | -0.02% | -0.10% | 48.8% | -0.29 |
| analyst_downgrade, long, same day | from 10-22 | 189 | 0.36% | 0.25% | 47.6% | 1.79 |
| analyst_downgrade, long, same day | 25-100M | 121 | 0.33% | 0.16% | 49.6% | 1.28 |
| analyst_downgrade, long, same day | 100M-1B | 224 | 0.19% | 0.04% | 46.4% | 0.13 |
| analyst_downgrade, long, same day | >1B | 61 | -0.29% | 0.11% | 52.5% | -0.15 |
| analyst_downgrade, long, 5 sessions | to 10-21 | 217 | 0.07% | 0.20% | 52.1% | -0.79 |
| analyst_downgrade, long, 5 sessions | from 10-22 | 189 | 1.56% | 1.39% | 54.0% | 1.76 |
| analyst_downgrade, long, 5 sessions | 25-100M | 121 | 0.16% | -0.03% | 52.9% | -0.11 |
| analyst_downgrade, long, 5 sessions | 100M-1B | 224 | 1.55% | 1.03% | 55.8% | 1.76 |
| analyst_downgrade, long, 5 sessions | >1B | 61 | -0.94% | -0.36% | 42.6% | -0.90 |
| clinical_regulatory_negative, long, same day | to 10-21 | 14 | -1.61% | -0.81% | 35.7% | -1.47 |
| clinical_regulatory_negative, long, same day | from 10-22 | 26 | -0.37% | 0.14% | 50.0% | -0.77 |
| clinical_regulatory_negative, long, same day | 25-100M | 11 | -3.72% | -4.57% | 27.3% | -2.47 |
| clinical_regulatory_negative, long, same day | 100M-1B | 17 | 0.21% | -0.17% | 47.1% | 0.59 |
| clinical_regulatory_negative, long, same day | >1B | 12 | 0.42% | 0.82% | 58.3% | 1.76 |
| clinical_regulatory_negative, long, 5 sessions | to 10-21 | 14 | 1.24% | 2.58% | 57.1% | 0.36 |
| clinical_regulatory_negative, long, 5 sessions | from 10-22 | 26 | 2.19% | 3.57% | 65.4% | 1.84 |
| clinical_regulatory_negative, long, 5 sessions | 25-100M | 11 | -0.86% | -4.37% | 36.4% | -0.20 |
| clinical_regulatory_negative, long, 5 sessions | 100M-1B | 17 | 2.94% | 3.55% | 76.5% | 3.41 |
| clinical_regulatory_negative, long, 5 sessions | >1B | 12 | 2.83% | 3.99% | 66.7% | 2.44 |
| offering_or_dilution, long, same day | to 10-21 | 176 | -0.65% | -0.26% | 48.3% | -1.83 |
| offering_or_dilution, long, same day | from 10-22 | 193 | 0.22% | 0.41% | 48.2% | 0.81 |
| offering_or_dilution, long, same day | 25-100M | 131 | -0.71% | -0.21% | 42.0% | -1.77 |
| offering_or_dilution, long, same day | 100M-1B | 183 | 0.10% | 0.20% | 51.9% | 0.57 |
| offering_or_dilution, long, same day | >1B | 55 | 0.04% | 0.45% | 50.9% | -0.20 |
| offering_or_dilution, long, 5 sessions | to 10-21 | 176 | -2.11% | -0.88% | 46.6% | -3.64 |
| offering_or_dilution, long, 5 sessions | from 10-22 | 193 | 0.59% | 0.60% | 46.6% | 0.23 |
| offering_or_dilution, long, 5 sessions | 25-100M | 131 | -1.43% | -0.17% | 42.7% | -2.20 |
| offering_or_dilution, long, 5 sessions | 100M-1B | 183 | -0.39% | 0.37% | 48.6% | -0.76 |
| offering_or_dilution, long, 5 sessions | >1B | 55 | 0.02% | 0.31% | 49.1% | -0.25 |
| legal_or_investigation, long, same day | to 10-21 | 145 | -0.05% | -0.27% | 45.5% | -0.68 |
| legal_or_investigation, long, same day | from 10-22 | 449 | 0.21% | 0.09% | 46.1% | 1.16 |
| legal_or_investigation, long, same day | 25-100M | 122 | 0.32% | -0.35% | 50.0% | 0.05 |
| legal_or_investigation, long, same day | 100M-1B | 256 | 0.34% | 0.24% | 48.4% | 0.47 |
| legal_or_investigation, long, same day | >1B | 216 | -0.18% | -0.18% | 40.7% | -0.57 |
| legal_or_investigation, long, 5 sessions | to 10-21 | 145 | -0.69% | -0.15% | 46.9% | -0.49 |
| legal_or_investigation, long, 5 sessions | from 10-22 | 449 | 0.54% | 0.81% | 52.3% | 1.69 |
| legal_or_investigation, long, 5 sessions | 25-100M | 122 | 1.50% | 0.72% | 53.3% | 1.28 |
| legal_or_investigation, long, 5 sessions | 100M-1B | 256 | 0.33% | 1.18% | 55.5% | -0.71 |
| legal_or_investigation, long, 5 sessions | >1B | 216 | -0.57% | -0.12% | 44.4% | -0.85 |

### E5 For information: every other event type, both sides

| Row | Period | Trades | Names | Sessions | Mean plain | Median plain | Mean excess | Median excess | Winners | t (daily) | Worst | Median gap at entry | Random mean | Random median | Mean less 10 sessions | Median less 10 sessions |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| earnings_results, long, same day | discovery | 1,766 | 1411 | 62 | 0.01% | -0.02% | 0.03% | 0.02% | 49.8% | -1.91 | -41.7% | 0.02% | -0.03% | -0.10% | -0.38% | -0.08% |
| earnings_results, long, same day | check | 738 | 675 | 19 | -0.39% | -0.36% | 0.47% | 0.26% | 45.0% | 0.65 | -22.7% | 0.00% | -0.05% | 0.07% | 0.19% | 0.08% |
| earnings_results, long, 5 sessions | discovery | 1,766 | 1411 | 62 | 0.55% | 0.64% | 0.71% | 0.72% | 54.0% | 0.41 | -86.7% | 0.02% | 0.47% | 0.28% | -0.60% | -0.11% |
| earnings_results, long, 5 sessions | check | 738 | 675 | 19 | 0.35% | 0.20% | 0.75% | 0.74% | 51.9% | 0.65 | -34.3% | 0.00% | 0.39% | 0.16% | 0.68% | -0.38% |
| earnings_results, short, same day | discovery | 1,732 | 1381 | 61 | -0.27% | -0.22% | -0.28% | -0.25% | 47.2% | 0.80 | -30.9% | 0.04% | -0.16% | -0.08% | 0.02% | -0.18% |
| earnings_results, short, same day | check | 725 | 663 | 19 | 0.20% | 0.17% | -0.67% | -0.45% | 52.7% | -1.17 | -27.5% | 0.00% | -0.16% | -0.28% | -0.42% | -0.28% |
| earnings_results, short, 5 sessions | discovery | 1,732 | 1381 | 61 | -0.86% | -0.88% | -1.02% | -0.99% | 44.7% | -1.53 | -60.6% | 0.04% | -0.74% | -0.62% | 0.04% | -0.23% |
| earnings_results, short, 5 sessions | check | 725 | 663 | 19 | -0.58% | -0.39% | -0.98% | -0.94% | 47.0% | -1.18 | -72.8% | 0.00% | -0.43% | -0.30% | -0.89% | 0.18% |
| guidance_other, long, same day | discovery | 482 | 434 | 58 | -0.03% | -0.54% | -0.05% | -0.48% | 44.4% | -0.61 | -28.3% | -0.02% | -0.10% | -0.22% | -0.16% | -0.48% |
| guidance_other, long, same day | check | 93 | 91 | 19 | -0.39% | -0.23% | -0.26% | -0.15% | 46.2% | 0.16 | -12.1% | 0.13% | -0.00% | -0.02% | 1.11% | 1.02% |
| guidance_other, long, 5 sessions | discovery | 482 | 434 | 58 | 0.20% | -0.28% | 0.08% | -0.50% | 48.1% | -0.54 | -31.6% | -0.02% | -0.10% | -0.33% | 0.17% | -0.43% |
| guidance_other, long, 5 sessions | check | 93 | 91 | 19 | -1.65% | -0.01% | -0.87% | -0.67% | 49.5% | 0.30 | -27.1% | 0.13% | 0.80% | 0.63% | 0.70% | 2.01% |
| guidance_other, short, same day | discovery | 477 | 429 | 58 | -0.15% | 0.34% | -0.13% | 0.28% | 53.5% | 0.15 | -30.9% | 0.00% | -0.14% | 0.04% | -0.03% | 0.28% |
| guidance_other, short, same day | check | 91 | 89 | 19 | 0.16% | 0.03% | 0.03% | -0.05% | 50.5% | -0.64 | -6.6% | 0.13% | -0.04% | -0.07% | -1.31% | -1.22% |
| guidance_other, short, 5 sessions | discovery | 477 | 429 | 58 | -0.34% | 0.10% | -0.22% | 0.35% | 51.2% | 0.36 | -38.7% | 0.00% | -0.21% | 0.05% | -0.36% | 0.30% |
| guidance_other, short, 5 sessions | check | 91 | 89 | 19 | 1.48% | -0.19% | 0.69% | 0.47% | 48.4% | -0.43 | -15.2% | 0.13% | -0.36% | -0.47% | -0.90% | -2.21% |
| analyst_target_raise, long, same day | discovery | 1,622 | 829 | 64 | -0.15% | -0.18% | -0.18% | -0.18% | 47.3% | -1.05 | -19.1% | 0.14% | -0.07% | -0.13% | -0.11% | -0.14% |
| analyst_target_raise, long, same day | check | 911 | 554 | 19 | -0.09% | -0.05% | 0.25% | 0.30% | 48.5% | 1.79 | -17.1% | 0.08% | 0.13% | 0.12% | 0.48% | 0.52% |
| analyst_target_raise, long, 5 sessions | discovery | 1,622 | 829 | 64 | -0.05% | 0.01% | 0.06% | 0.09% | 50.1% | -0.69 | -30.3% | 0.14% | 0.13% | 0.06% | -0.15% | 0.02% |
| analyst_target_raise, long, 5 sessions | check | 911 | 554 | 19 | -0.51% | -0.66% | 0.33% | 0.27% | 44.8% | 1.20 | -81.4% | 0.08% | 0.10% | 0.18% | 1.36% | 0.72% |
| analyst_target_raise, short, same day | discovery | 1,613 | 822 | 64 | -0.06% | -0.02% | -0.03% | -0.02% | 49.3% | -0.60 | -22.3% | 0.14% | -0.16% | -0.07% | -0.11% | -0.06% |
| analyst_target_raise, short, same day | check | 900 | 546 | 19 | -0.12% | -0.14% | -0.45% | -0.49% | 46.8% | -3.17 | -13.4% | 0.08% | -0.32% | -0.31% | -0.68% | -0.72% |
| analyst_target_raise, short, 5 sessions | discovery | 1,613 | 822 | 64 | -0.18% | -0.23% | -0.30% | -0.29% | 48.4% | -0.09 | -76.1% | 0.14% | -0.38% | -0.23% | -0.10% | -0.23% |
| analyst_target_raise, short, 5 sessions | check | 900 | 546 | 19 | 0.21% | 0.47% | -0.64% | -0.49% | 53.9% | -1.92 | -26.0% | 0.08% | -0.35% | -0.34% | -1.57% | -0.92% |
| analyst_target_cut, long, same day | discovery | 1,278 | 737 | 64 | 0.11% | 0.03% | 0.10% | -0.04% | 50.8% | 0.36 | -14.4% | -0.13% | -0.02% | -0.09% | 0.04% | -0.13% |
| analyst_target_cut, long, same day | check | 602 | 412 | 19 | -0.23% | -0.22% | 0.07% | 0.00% | 46.7% | -0.45 | -30.3% | 0.23% | 0.15% | 0.18% | -0.01% | -0.19% |
| analyst_target_cut, long, 5 sessions | discovery | 1,278 | 737 | 64 | 0.61% | 0.54% | 0.86% | 0.73% | 54.3% | 0.37 | -35.4% | -0.13% | 0.23% | 0.38% | 0.29% | -0.13% |
| analyst_target_cut, long, 5 sessions | check | 602 | 412 | 19 | -0.29% | -0.71% | 0.50% | 0.09% | 46.5% | 0.89 | -34.3% | 0.23% | 0.21% | 0.25% | 1.13% | 0.15% |
| analyst_target_cut, short, same day | discovery | 1,270 | 730 | 64 | -0.31% | -0.23% | -0.30% | -0.16% | 44.3% | -1.61 | -14.9% | -0.13% | -0.18% | -0.11% | -0.23% | -0.07% |
| analyst_target_cut, short, same day | check | 590 | 404 | 19 | 0.01% | 0.02% | -0.29% | -0.22% | 50.2% | -0.45 | -14.9% | 0.23% | -0.32% | -0.30% | -0.19% | -0.24% |
| analyst_target_cut, short, 5 sessions | discovery | 1,270 | 730 | 64 | -0.77% | -0.73% | -1.02% | -0.89% | 44.3% | -0.77 | -35.6% | -0.13% | -0.49% | -0.58% | -0.41% | 0.01% |
| analyst_target_cut, short, 5 sessions | check | 590 | 404 | 19 | 0.02% | 0.42% | -0.77% | -0.34% | 52.0% | -1.32 | -55.3% | 0.23% | -0.42% | -0.32% | -2.22% | -1.48% |
| analyst_initiation, long, same day | discovery | 670 | 495 | 62 | -0.14% | -0.26% | -0.07% | -0.22% | 43.1% | 0.61 | -13.5% | 0.28% | -0.21% | -0.21% | 0.06% | -0.06% |
| analyst_initiation, long, same day | check | 172 | 156 | 19 | -0.39% | -0.47% | -0.01% | -0.15% | 42.4% | -0.42 | -12.6% | 0.03% | 0.15% | 0.21% | -0.11% | -0.19% |
| analyst_initiation, long, 5 sessions | discovery | 670 | 495 | 62 | -1.05% | -1.17% | -0.99% | -1.34% | 40.4% | -2.73 | -31.2% | 0.28% | -0.47% | -0.50% | -1.04% | -1.42% |
| analyst_initiation, long, 5 sessions | check | 172 | 156 | 19 | 0.66% | -0.59% | 1.28% | -0.20% | 45.9% | 1.61 | -19.4% | 0.03% | 0.23% | 0.33% | 1.69% | 0.20% |
| analyst_initiation, short, same day | discovery | 664 | 491 | 62 | -0.07% | 0.05% | -0.14% | 0.01% | 51.7% | -1.94 | -12.3% | 0.27% | -0.03% | -0.00% | -0.28% | -0.15% |
| analyst_initiation, short, same day | check | 169 | 155 | 19 | 0.22% | 0.27% | -0.18% | -0.05% | 52.1% | -0.21 | -10.6% | 0.05% | -0.36% | -0.35% | 0.05% | 0.06% |
| analyst_initiation, short, 5 sessions | discovery | 664 | 491 | 62 | 0.83% | 0.95% | 0.76% | 1.13% | 58.4% | 2.05 | -39.6% | 0.27% | 0.13% | 0.39% | 0.79% | 1.14% |
| analyst_initiation, short, 5 sessions | check | 169 | 155 | 19 | -0.35% | 0.42% | -1.02% | 0.10% | 52.1% | -1.70 | -29.2% | 0.05% | -0.94% | -0.69% | -1.12% | 0.35% |
| mna_target, long, same day | discovery | 80 | 63 | 42 | -0.67% | -0.56% | -0.65% | -0.44% | 28.7% | -3.12 | -7.9% | 0.43% | -0.16% | -0.22% | -0.87% | -0.51% |
| mna_target, long, same day | check | 77 | 61 | 19 | -0.75% | -0.23% | -0.25% | 0.26% | 40.3% | -0.70 | -16.4% | 0.15% | 0.27% | 0.28% | -0.89% | -0.32% |
| mna_target, long, 5 sessions | discovery | 80 | 63 | 42 | -0.99% | -0.16% | -0.75% | 0.24% | 50.0% | -1.28 | -37.4% | 0.43% | 0.18% | -0.20% | -1.78% | -0.75% |
| mna_target, long, 5 sessions | check | 77 | 61 | 19 | -0.80% | 0.18% | -0.21% | 0.17% | 53.2% | -0.41 | -31.8% | 0.15% | 0.66% | 0.76% | 0.01% | 0.50% |
| mna_target, short, same day | discovery | 77 | 60 | 41 | 0.42% | 0.33% | 0.39% | 0.24% | 58.4% | 2.03 | -9.0% | 0.38% | -0.20% | -0.10% | 0.62% | 0.28% |
| mna_target, short, same day | check | 76 | 60 | 19 | 0.57% | 0.08% | 0.04% | -0.47% | 52.6% | 0.25 | -8.3% | 0.12% | -0.35% | -0.49% | -0.32% | -0.21% |
| mna_target, short, 5 sessions | discovery | 77 | 60 | 41 | 0.51% | -0.23% | 0.27% | -0.50% | 48.1% | 0.62 | -17.5% | 0.38% | -0.87% | -0.57% | 1.23% | 0.50% |
| mna_target, short, 5 sessions | check | 76 | 60 | 19 | 0.60% | -0.43% | -0.05% | -0.51% | 44.7% | -0.22 | -11.4% | 0.12% | -0.80% | -0.93% | -0.53% | -0.70% |
| mna_acquirer, long, same day | discovery | 294 | 235 | 62 | -0.65% | -0.46% | -0.59% | -0.39% | 39.5% | -3.07 | -25.0% | 0.18% | -0.06% | -0.19% | -0.62% | -0.38% |
| mna_acquirer, long, same day | check | 220 | 165 | 19 | -0.63% | -0.58% | -0.20% | -0.05% | 36.4% | -0.95 | -12.8% | 0.05% | 0.17% | 0.20% | 0.00% | 0.36% |
| mna_acquirer, long, 5 sessions | discovery | 294 | 235 | 62 | -1.20% | -0.93% | -0.82% | -0.68% | 42.9% | -2.43 | -53.1% | 0.18% | -0.10% | -0.13% | -1.82% | -1.30% |
| mna_acquirer, long, 5 sessions | check | 220 | 165 | 19 | -1.64% | -1.40% | -0.97% | -0.39% | 40.0% | -1.67 | -25.1% | 0.05% | 0.34% | 0.16% | -1.04% | -0.52% |
| mna_acquirer, short, same day | discovery | 282 | 228 | 62 | 0.28% | 0.26% | 0.22% | 0.19% | 55.3% | 1.13 | -11.6% | 0.17% | -0.06% | -0.01% | 0.15% | 0.17% |
| mna_acquirer, short, same day | check | 218 | 163 | 19 | 0.43% | 0.38% | 0.01% | -0.15% | 60.1% | -0.29 | -8.8% | 0.05% | -0.25% | -0.29% | -0.20% | -0.56% |
| mna_acquirer, short, 5 sessions | discovery | 282 | 228 | 62 | 0.52% | 0.62% | 0.15% | 0.42% | 54.3% | 1.35 | -32.8% | 0.17% | -0.56% | -0.40% | 0.89% | 0.95% |
| mna_acquirer, short, 5 sessions | check | 218 | 163 | 19 | 1.44% | 1.20% | 0.77% | 0.19% | 57.8% | 1.27 | -18.4% | 0.05% | -0.61% | -0.53% | 0.84% | 0.32% |
| partnership_or_product, long, same day | discovery | 1,517 | 682 | 64 | -0.21% | -0.15% | -0.18% | -0.17% | 45.8% | -2.48 | -30.4% | 0.08% | -0.07% | -0.17% | -0.22% | -0.15% |
| partnership_or_product, long, same day | check | 1,656 | 707 | 19 | -0.35% | -0.15% | 0.10% | 0.20% | 45.4% | 0.92 | -17.1% | 0.01% | 0.07% | 0.11% | -0.05% | 0.23% |
| partnership_or_product, long, 5 sessions | discovery | 1,517 | 682 | 64 | -0.39% | 0.15% | -0.03% | 0.46% | 51.2% | -1.80 | -65.9% | 0.08% | 0.26% | 0.24% | -0.80% | -0.35% |
| partnership_or_product, long, 5 sessions | check | 1,656 | 707 | 19 | -0.59% | -0.45% | 0.31% | 0.32% | 46.3% | 1.10 | -81.4% | 0.01% | 0.36% | 0.33% | -0.11% | -0.33% |
| partnership_or_product, short, same day | discovery | 1,470 | 656 | 64 | -0.06% | -0.06% | -0.08% | -0.04% | 47.7% | -0.05 | -21.1% | 0.06% | -0.13% | -0.03% | -0.07% | -0.06% |
| partnership_or_product, short, same day | check | 1,633 | 697 | 19 | 0.15% | -0.05% | -0.30% | -0.41% | 49.0% | -2.65 | -14.9% | 0.02% | -0.35% | -0.38% | -0.14% | -0.43% |
| partnership_or_product, short, 5 sessions | discovery | 1,470 | 656 | 64 | -0.14% | -0.55% | -0.50% | -0.81% | 46.3% | -0.39 | -41.2% | 0.06% | -0.51% | -0.46% | 0.13% | -0.00% |
| partnership_or_product, short, 5 sessions | check | 1,633 | 697 | 19 | 0.32% | 0.24% | -0.58% | -0.53% | 51.9% | -2.09 | -72.8% | 0.02% | -0.67% | -0.56% | -0.10% | 0.12% |
| management_change, long, same day | discovery | 333 | 277 | 62 | -0.38% | -0.20% | -0.33% | -0.19% | 44.1% | -1.74 | -17.7% | -0.43% | -0.10% | -0.18% | -0.65% | -0.47% |
| management_change, long, same day | check | 306 | 263 | 19 | -0.44% | -0.51% | 0.15% | 0.13% | 39.9% | 1.21 | -16.0% | 0.06% | 0.02% | 0.10% | 0.30% | 0.10% |
| management_change, long, 5 sessions | discovery | 333 | 277 | 62 | -0.43% | -0.33% | -0.08% | -0.25% | 48.0% | -2.16 | -35.1% | -0.43% | 0.20% | 0.20% | -1.58% | -1.23% |
| management_change, long, 5 sessions | check | 306 | 263 | 19 | -0.79% | -0.56% | -0.04% | 0.32% | 47.1% | -0.75 | -31.3% | 0.06% | 0.51% | 0.52% | -1.54% | -1.52% |
| management_change, short, same day | discovery | 321 | 266 | 62 | 0.06% | -0.02% | 0.01% | -0.06% | 48.6% | 0.39 | -23.6% | -0.42% | -0.17% | -0.04% | 0.22% | 0.19% |
| management_change, short, same day | check | 298 | 256 | 19 | 0.29% | 0.32% | -0.30% | -0.30% | 57.0% | -1.88 | -13.1% | 0.06% | -0.34% | -0.38% | -0.40% | -0.30% |
| management_change, short, 5 sessions | discovery | 321 | 266 | 62 | -0.01% | -0.04% | -0.37% | -0.06% | 49.8% | 1.08 | -30.2% | -0.42% | -0.27% | -0.18% | 1.00% | 0.88% |
| management_change, short, 5 sessions | check | 298 | 256 | 19 | 0.51% | 0.36% | -0.25% | -0.52% | 51.7% | 0.24 | -46.4% | 0.06% | -0.90% | -0.80% | 1.38% | 1.35% |
| holder_transaction, long, same day | discovery | 178 | 148 | 34 | -0.81% | -0.73% | -0.55% | -0.55% | 35.4% | -1.06 | -11.4% | -0.15% | 0.02% | -0.09% | -0.40% | 0.22% |
| holder_transaction, long, same day | check | 489 | 321 | 19 | -0.46% | -0.25% | -0.04% | 0.09% | 44.2% | -1.07 | -11.5% | 0.26% | 0.18% | 0.20% | -0.31% | -0.20% |
| holder_transaction, long, 5 sessions | discovery | 178 | 148 | 34 | -2.26% | -1.18% | -1.17% | -0.16% | 41.0% | -1.66 | -34.5% | -0.15% | 0.92% | 1.02% | -2.78% | -1.05% |
| holder_transaction, long, 5 sessions | check | 489 | 321 | 19 | -0.71% | -0.52% | 0.25% | 0.11% | 45.6% | 0.48 | -26.4% | 0.26% | 0.40% | 0.28% | 0.22% | -0.30% |
| holder_transaction, short, same day | discovery | 177 | 147 | 34 | 0.62% | 0.57% | 0.35% | 0.35% | 59.9% | 0.61 | -10.7% | -0.16% | -0.32% | -0.22% | 0.20% | -0.42% |
| holder_transaction, short, same day | check | 484 | 318 | 19 | 0.26% | 0.03% | -0.16% | -0.29% | 50.4% | -0.35 | -10.6% | 0.27% | -0.36% | -0.39% | 0.07% | 0.06% |
| holder_transaction, short, 5 sessions | discovery | 177 | 147 | 34 | 2.09% | 1.02% | 0.99% | -0.01% | 57.1% | 1.51 | -14.7% | -0.16% | -0.81% | -0.98% | 2.58% | 0.85% |
| holder_transaction, short, 5 sessions | check | 484 | 318 | 19 | 0.50% | 0.37% | -0.46% | -0.32% | 53.1% | -0.95 | -33.5% | 0.27% | -0.62% | -0.61% | -0.54% | -0.32% |
| commentary, long, same day | discovery | 5 | 5 | 5 | -3.02% | -1.25% | -2.85% | -1.71% | 0.0% | -1.98 | -9.4% | -1.75% | -0.04% | -0.18% | n/a | n/a |
| commentary, long, same day | check | 4 | 4 | 4 | 1.08% | 0.50% | 1.77% | 1.67% | 50.0% | 2.29 | -0.6% | 0.99% | 0.41% | 0.50% | n/a | n/a |
| commentary, long, 5 sessions | discovery | 5 | 5 | 5 | -3.82% | -4.50% | -2.96% | -4.14% | 40.0% | -0.97 | -16.3% | -1.75% | -0.70% | -1.84% | n/a | n/a |
| commentary, long, 5 sessions | check | 4 | 4 | 4 | -7.29% | -6.81% | -4.18% | -2.07% | 0.0% | -1.26 | -14.5% | 0.99% | -0.87% | -0.67% | n/a | n/a |
| commentary, short, same day | discovery | 5 | 5 | 5 | 2.82% | 1.05% | 2.65% | 1.51% | 100.0% | 1.84 | 0.0% | -1.75% | -0.01% | 0.10% | n/a | n/a |
| commentary, short, same day | check | 4 | 4 | 4 | -1.28% | -0.70% | -1.97% | -1.87% | 25.0% | -2.55 | -4.1% | 0.99% | -0.58% | -0.68% | n/a | n/a |
| commentary, short, 5 sessions | discovery | 5 | 5 | 5 | 3.62% | 4.30% | 2.76% | 3.94% | 60.0% | 0.90 | -5.2% | -1.75% | -0.10% | 0.10% | n/a | n/a |
| commentary, short, 5 sessions | check | 4 | 4 | 4 | 7.09% | 6.61% | 3.98% | 1.87% | 100.0% | 1.20 | 0.9% | 0.99% | 0.23% | -1.07% | n/a | n/a |
| other, long, same day | discovery | 336 | 260 | 62 | 0.08% | -0.15% | 0.15% | -0.10% | 46.7% | 0.23 | -15.2% | 0.00% | 0.01% | -0.11% | -0.19% | -0.48% |
| other, long, same day | check | 626 | 467 | 19 | -0.04% | -0.09% | 0.18% | 0.14% | 48.4% | 1.03 | -16.8% | 0.16% | 0.20% | 0.21% | 0.38% | 0.53% |
| other, long, 5 sessions | discovery | 336 | 260 | 62 | -0.10% | 0.24% | 0.40% | 0.61% | 52.1% | 0.54 | -53.6% | 0.00% | 0.51% | 0.34% | 0.36% | -0.39% |
| other, long, 5 sessions | check | 626 | 467 | 19 | -0.11% | 0.09% | 0.38% | 0.47% | 50.5% | 0.89 | -23.5% | 0.16% | 0.41% | 0.25% | 0.56% | 0.49% |
| other, short, same day | discovery | 326 | 251 | 61 | -0.26% | -0.05% | -0.33% | -0.12% | 47.5% | -0.85 | -19.7% | 0.00% | -0.24% | -0.16% | 0.08% | 0.23% |
| other, short, same day | check | 616 | 458 | 19 | -0.17% | -0.10% | -0.38% | -0.32% | 47.9% | -2.49 | -13.8% | 0.16% | -0.30% | -0.33% | -0.70% | -0.74% |
| other, short, 5 sessions | discovery | 326 | 251 | 61 | -0.09% | -0.58% | -0.61% | -1.06% | 44.8% | -1.02 | -52.0% | 0.00% | -0.58% | -0.65% | -0.53% | -0.13% |
| other, short, 5 sessions | check | 616 | 458 | 19 | -0.17% | -0.35% | -0.66% | -0.70% | 48.4% | -1.60 | -66.5% | 0.16% | -0.89% | -0.58% | -0.94% | -0.75% |

| Row | Split | Trades | Mean excess | Median excess | Winners | t (daily) |
|---|---|---|---|---|---|---|
| earnings_results, long, same day | to 10-21 | 1,280 | -0.13% | -0.06% | 49.5% | -2.14 |
| earnings_results, long, same day | from 10-22 | 1,224 | 0.46% | 0.27% | 47.2% | 1.02 |
| earnings_results, long, same day | 25-100M | 1,203 | 0.03% | 0.05% | 47.2% | -1.84 |
| earnings_results, long, same day | 100M-1B | 1,157 | 0.25% | 0.08% | 49.4% | -1.12 |
| earnings_results, long, same day | >1B | 144 | 0.38% | 0.35% | 50.7% | 0.56 |
| earnings_results, long, 5 sessions | to 10-21 | 1,280 | -0.17% | -0.17% | 50.7% | -0.31 |
| earnings_results, long, 5 sessions | from 10-22 | 1,224 | 1.65% | 1.52% | 56.1% | 2.40 |
| earnings_results, long, 5 sessions | 25-100M | 1,203 | 0.48% | 0.47% | 51.8% | -0.52 |
| earnings_results, long, 5 sessions | 100M-1B | 1,157 | 0.97% | 0.95% | 54.9% | 0.95 |
| earnings_results, long, 5 sessions | >1B | 144 | 0.72% | 0.88% | 54.2% | 0.25 |
| earnings_results, short, same day | to 10-21 | 1,250 | -0.14% | -0.18% | 48.2% | 1.23 |
| earnings_results, short, same day | from 10-22 | 1,207 | -0.67% | -0.47% | 49.5% | -1.80 |
| earnings_results, short, same day | 25-100M | 1,165 | -0.28% | -0.26% | 50.1% | 1.50 |
| earnings_results, short, same day | 100M-1B | 1,148 | -0.49% | -0.28% | 47.6% | -0.29 |
| earnings_results, short, same day | >1B | 144 | -0.58% | -0.55% | 48.6% | -0.97 |
| earnings_results, short, 5 sessions | to 10-21 | 1,250 | -0.16% | -0.09% | 47.8% | -0.73 |
| earnings_results, short, 5 sessions | from 10-22 | 1,207 | -1.88% | -1.72% | 42.8% | -2.97 |
| earnings_results, short, 5 sessions | 25-100M | 1,165 | -0.82% | -0.70% | 47.0% | -0.93 |
| earnings_results, short, 5 sessions | 100M-1B | 1,148 | -1.20% | -1.18% | 43.7% | -1.58 |
| earnings_results, short, 5 sessions | >1B | 144 | -0.92% | -1.08% | 45.1% | -0.49 |
| guidance_other, long, same day | to 10-21 | 427 | -0.17% | -0.63% | 43.6% | -0.85 |
| guidance_other, long, same day | from 10-22 | 148 | 0.15% | -0.11% | 48.0% | 0.61 |
| guidance_other, long, same day | 25-100M | 212 | -0.25% | -0.48% | 42.9% | -1.38 |
| guidance_other, long, same day | 100M-1B | 287 | -0.10% | -0.44% | 44.9% | -0.67 |
| guidance_other, long, same day | >1B | 76 | 0.39% | -0.18% | 48.7% | 0.81 |
| guidance_other, long, 5 sessions | to 10-21 | 427 | -0.35% | -0.82% | 46.1% | -1.36 |
| guidance_other, long, 5 sessions | from 10-22 | 148 | 0.75% | 1.31% | 54.7% | 1.14 |
| guidance_other, long, 5 sessions | 25-100M | 212 | -1.10% | -1.73% | 43.9% | -1.59 |
| guidance_other, long, 5 sessions | 100M-1B | 287 | 0.44% | -0.27% | 49.8% | -0.23 |
| guidance_other, long, 5 sessions | >1B | 76 | 0.90% | 1.07% | 55.3% | 0.63 |
| guidance_other, short, same day | to 10-21 | 423 | -0.01% | 0.43% | 54.8% | 0.49 |
| guidance_other, short, same day | from 10-22 | 145 | -0.39% | -0.11% | 47.6% | -1.25 |
| guidance_other, short, same day | 25-100M | 207 | 0.11% | 0.29% | 55.6% | 1.08 |
| guidance_other, short, same day | 100M-1B | 285 | -0.13% | 0.22% | 52.3% | 0.11 |
| guidance_other, short, same day | >1B | 76 | -0.59% | -0.02% | 48.7% | -1.30 |
| guidance_other, short, 5 sessions | to 10-21 | 423 | 0.23% | 0.64% | 53.2% | 1.20 |
| guidance_other, short, 5 sessions | from 10-22 | 145 | -0.95% | -1.71% | 43.4% | -1.33 |
| guidance_other, short, 5 sessions | 25-100M | 207 | 1.10% | 1.60% | 56.5% | 1.53 |
| guidance_other, short, 5 sessions | 100M-1B | 285 | -0.65% | 0.07% | 48.8% | -0.07 |
| guidance_other, short, 5 sessions | >1B | 76 | -1.10% | -1.27% | 42.1% | -0.83 |
| analyst_target_raise, long, same day | to 10-21 | 1,341 | -0.20% | -0.20% | 47.6% | -1.12 |
| analyst_target_raise, long, same day | from 10-22 | 1,192 | 0.17% | 0.20% | 47.9% | 1.46 |
| analyst_target_raise, long, same day | 25-100M | 650 | -0.30% | -0.19% | 44.9% | -1.82 |
| analyst_target_raise, long, same day | 100M-1B | 1,497 | 0.10% | 0.10% | 49.4% | 0.37 |
| analyst_target_raise, long, same day | >1B | 386 | -0.04% | -0.19% | 46.1% | -0.13 |
| analyst_target_raise, long, 5 sessions | to 10-21 | 1,341 | -0.23% | -0.35% | 49.0% | -1.32 |
| analyst_target_raise, long, 5 sessions | from 10-22 | 1,192 | 0.59% | 0.52% | 47.2% | 2.14 |
| analyst_target_raise, long, 5 sessions | 25-100M | 650 | -0.37% | -0.42% | 45.8% | -1.80 |
| analyst_target_raise, long, 5 sessions | 100M-1B | 1,497 | 0.56% | 0.42% | 49.6% | 1.07 |
| analyst_target_raise, long, 5 sessions | >1B | 386 | -0.52% | 0.15% | 46.6% | -0.03 |
| analyst_target_raise, short, same day | to 10-21 | 1,333 | -0.01% | -0.01% | 49.0% | -0.42 |
| analyst_target_raise, short, same day | from 10-22 | 1,180 | -0.38% | -0.39% | 47.7% | -2.92 |
| analyst_target_raise, short, same day | 25-100M | 634 | 0.07% | -0.01% | 52.1% | 0.41 |
| analyst_target_raise, short, same day | 100M-1B | 1,493 | -0.30% | -0.30% | 46.4% | -1.81 |
| analyst_target_raise, short, same day | >1B | 386 | -0.16% | -0.01% | 50.0% | -0.85 |
| analyst_target_raise, short, 5 sessions | to 10-21 | 1,333 | -0.01% | 0.14% | 49.4% | 0.56 |
| analyst_target_raise, short, 5 sessions | from 10-22 | 1,180 | -0.88% | -0.73% | 51.4% | -2.90 |
| analyst_target_raise, short, 5 sessions | 25-100M | 634 | -0.06% | 0.19% | 52.7% | 0.53 |
| analyst_target_raise, short, 5 sessions | 100M-1B | 1,493 | -0.76% | -0.62% | 49.2% | -1.64 |
| analyst_target_raise, short, 5 sessions | >1B | 386 | 0.32% | -0.35% | 51.0% | -0.34 |
| analyst_target_cut, long, same day | to 10-21 | 1,054 | 0.06% | -0.08% | 50.9% | 0.06 |
| analyst_target_cut, long, same day | from 10-22 | 826 | 0.13% | 0.11% | 47.6% | 0.23 |
| analyst_target_cut, long, same day | 25-100M | 580 | -0.01% | -0.04% | 48.6% | -0.02 |
| analyst_target_cut, long, same day | 100M-1B | 1,073 | 0.14% | 0.00% | 50.6% | 0.25 |
| analyst_target_cut, long, same day | >1B | 227 | 0.12% | -0.21% | 46.3% | 0.85 |
| analyst_target_cut, long, 5 sessions | to 10-21 | 1,054 | 0.25% | 0.26% | 51.3% | -0.82 |
| analyst_target_cut, long, 5 sessions | from 10-22 | 826 | 1.38% | 1.26% | 52.4% | 2.44 |
| analyst_target_cut, long, 5 sessions | 25-100M | 580 | 0.80% | 0.43% | 50.2% | 1.94 |
| analyst_target_cut, long, 5 sessions | 100M-1B | 1,073 | 0.81% | 0.65% | 52.7% | 0.22 |
| analyst_target_cut, long, 5 sessions | >1B | 227 | 0.27% | 0.35% | 51.5% | 0.74 |
| analyst_target_cut, short, same day | to 10-21 | 1,047 | -0.26% | -0.12% | 43.8% | -1.16 |
| analyst_target_cut, short, same day | from 10-22 | 813 | -0.35% | -0.32% | 49.2% | -1.37 |
| analyst_target_cut, short, same day | 25-100M | 562 | -0.19% | -0.17% | 48.0% | -0.70 |
| analyst_target_cut, short, same day | 100M-1B | 1,071 | -0.35% | -0.20% | 44.2% | -1.59 |
| analyst_target_cut, short, same day | >1B | 227 | -0.32% | 0.01% | 51.1% | -1.69 |
| analyst_target_cut, short, 5 sessions | to 10-21 | 1,047 | -0.40% | -0.42% | 47.4% | 0.43 |
| analyst_target_cut, short, 5 sessions | from 10-22 | 813 | -1.64% | -1.48% | 46.0% | -2.94 |
| analyst_target_cut, short, 5 sessions | 25-100M | 562 | -1.02% | -0.66% | 48.8% | -2.25 |
| analyst_target_cut, short, 5 sessions | 100M-1B | 1,071 | -1.00% | -0.81% | 45.8% | -0.74 |
| analyst_target_cut, short, 5 sessions | >1B | 227 | -0.47% | -0.55% | 46.7% | -1.06 |
| analyst_initiation, long, same day | to 10-21 | 618 | -0.15% | -0.27% | 40.8% | 0.34 |
| analyst_initiation, long, same day | from 10-22 | 224 | 0.22% | 0.06% | 49.1% | 0.03 |
| analyst_initiation, long, same day | 25-100M | 266 | -0.09% | -0.09% | 44.0% | -1.04 |
| analyst_initiation, long, same day | 100M-1B | 474 | -0.03% | -0.21% | 42.8% | 0.61 |
| analyst_initiation, long, same day | >1B | 102 | -0.10% | -0.45% | 41.2% | 0.24 |
| analyst_initiation, long, 5 sessions | to 10-21 | 618 | -1.16% | -1.42% | 38.7% | -3.46 |
| analyst_initiation, long, 5 sessions | from 10-22 | 224 | 1.24% | 0.29% | 49.6% | 1.75 |
| analyst_initiation, long, 5 sessions | 25-100M | 266 | -0.37% | -1.24% | 42.1% | -0.83 |
| analyst_initiation, long, 5 sessions | 100M-1B | 474 | -0.67% | -1.11% | 40.7% | -0.50 |
| analyst_initiation, long, 5 sessions | >1B | 102 | -0.24% | -0.68% | 44.1% | -0.35 |
| analyst_initiation, short, same day | to 10-21 | 613 | -0.05% | 0.07% | 53.7% | -1.60 |
| analyst_initiation, short, same day | from 10-22 | 220 | -0.42% | -0.27% | 46.4% | -0.91 |
| analyst_initiation, short, same day | 25-100M | 259 | -0.11% | -0.13% | 52.1% | -0.21 |
| analyst_initiation, short, same day | 100M-1B | 472 | -0.18% | 0.01% | 50.8% | -2.06 |
| analyst_initiation, short, same day | >1B | 102 | -0.10% | 0.25% | 54.9% | -0.85 |
| analyst_initiation, short, 5 sessions | to 10-21 | 613 | 0.94% | 1.22% | 60.2% | 2.78 |
| analyst_initiation, short, 5 sessions | from 10-22 | 220 | -1.10% | -0.49% | 48.6% | -1.92 |
| analyst_initiation, short, 5 sessions | 25-100M | 259 | 0.47% | 1.05% | 57.1% | 2.15 |
| analyst_initiation, short, 5 sessions | 100M-1B | 472 | 0.44% | 0.90% | 57.4% | -0.01 |
| analyst_initiation, short, 5 sessions | >1B | 102 | 0.04% | 0.48% | 55.9% | 0.10 |
| mna_target, long, same day | to 10-21 | 53 | -0.97% | -0.52% | 24.5% | -3.18 |
| mna_target, long, same day | from 10-22 | 104 | -0.19% | -0.03% | 39.4% | -0.79 |
| mna_target, long, same day | 25-100M | 75 | -0.35% | -0.14% | 37.3% | -1.32 |
| mna_target, long, same day | 100M-1B | 69 | -0.25% | -0.11% | 37.7% | -1.43 |
| mna_target, long, same day | >1B | 13 | -2.10% | -1.64% | 0.0% | -1.74 |
| mna_target, long, 5 sessions | to 10-21 | 53 | -2.41% | -2.27% | 39.6% | -1.91 |
| mna_target, long, 5 sessions | from 10-22 | 104 | 0.49% | 0.66% | 57.7% | 0.78 |
| mna_target, long, 5 sessions | 25-100M | 75 | -0.20% | 0.01% | 44.0% | -1.08 |
| mna_target, long, 5 sessions | 100M-1B | 69 | -0.32% | 0.22% | 60.9% | -0.47 |
| mna_target, long, 5 sessions | >1B | 13 | -3.05% | 1.57% | 46.2% | -0.55 |
| mna_target, short, same day | to 10-21 | 52 | 0.73% | 0.31% | 63.5% | 2.20 |
| mna_target, short, same day | from 10-22 | 101 | -0.04% | -0.25% | 51.5% | 0.18 |
| mna_target, short, same day | 25-100M | 73 | 0.10% | -0.09% | 53.4% | 0.59 |
| mna_target, short, same day | 100M-1B | 67 | 0.02% | -0.09% | 52.2% | 0.58 |
| mna_target, short, same day | >1B | 13 | 1.90% | 1.44% | 84.6% | 1.59 |
| mna_target, short, 5 sessions | to 10-21 | 52 | 1.94% | 1.90% | 59.6% | 1.36 |
| mna_target, short, 5 sessions | from 10-22 | 101 | -0.83% | -0.97% | 39.6% | -1.31 |
| mna_target, short, 5 sessions | 25-100M | 73 | -0.28% | -0.50% | 54.8% | 0.31 |
| mna_target, short, 5 sessions | 100M-1B | 67 | 0.01% | -0.47% | 35.8% | 0.04 |
| mna_target, short, 5 sessions | >1B | 13 | 2.85% | -1.77% | 53.8% | 0.50 |
| mna_acquirer, long, same day | to 10-21 | 228 | -0.72% | -0.51% | 39.5% | -3.14 |
| mna_acquirer, long, same day | from 10-22 | 286 | -0.19% | -0.11% | 37.1% | -0.74 |
| mna_acquirer, long, same day | 25-100M | 151 | -0.82% | -0.54% | 30.5% | -2.00 |
| mna_acquirer, long, same day | 100M-1B | 280 | -0.08% | 0.11% | 43.9% | -0.47 |
| mna_acquirer, long, same day | >1B | 83 | -0.86% | -0.65% | 32.5% | -2.98 |
| mna_acquirer, long, 5 sessions | to 10-21 | 228 | -1.42% | -1.14% | 39.9% | -2.68 |
| mna_acquirer, long, 5 sessions | from 10-22 | 286 | -0.46% | -0.15% | 43.0% | -0.81 |
| mna_acquirer, long, 5 sessions | 25-100M | 151 | -1.71% | -1.25% | 38.4% | -1.59 |
| mna_acquirer, long, 5 sessions | 100M-1B | 280 | -0.22% | -0.13% | 43.9% | -1.56 |
| mna_acquirer, long, 5 sessions | >1B | 83 | -1.63% | -1.80% | 39.8% | -1.22 |
| mna_acquirer, short, same day | to 10-21 | 218 | 0.30% | 0.28% | 55.5% | 1.29 |
| mna_acquirer, short, same day | from 10-22 | 282 | -0.01% | -0.12% | 58.9% | -0.53 |
| mna_acquirer, short, same day | 25-100M | 146 | 0.36% | 0.28% | 63.7% | 0.48 |
| mna_acquirer, short, same day | 100M-1B | 271 | -0.16% | -0.31% | 51.7% | -1.38 |
| mna_acquirer, short, same day | >1B | 83 | 0.66% | 0.45% | 65.1% | 2.26 |
| mna_acquirer, short, 5 sessions | to 10-21 | 218 | 0.59% | 0.84% | 56.0% | 1.70 |
| mna_acquirer, short, 5 sessions | from 10-22 | 282 | 0.29% | 0.02% | 55.7% | 0.44 |
| mna_acquirer, short, 5 sessions | 25-100M | 146 | 1.07% | 1.05% | 59.6% | 1.44 |
| mna_acquirer, short, 5 sessions | 100M-1B | 271 | -0.23% | -0.19% | 53.1% | 0.18 |
| mna_acquirer, short, 5 sessions | >1B | 83 | 1.43% | 1.60% | 57.8% | 0.98 |
| partnership_or_product, long, same day | to 10-21 | 928 | -0.27% | -0.20% | 44.9% | -2.47 |
| partnership_or_product, long, same day | from 10-22 | 2,245 | 0.06% | 0.14% | 45.8% | 0.67 |
| partnership_or_product, long, same day | 25-100M | 721 | -0.25% | -0.11% | 42.4% | -1.55 |
| partnership_or_product, long, same day | 100M-1B | 1,602 | 0.04% | 0.05% | 46.1% | -0.24 |
| partnership_or_product, long, same day | >1B | 850 | 0.00% | 0.06% | 47.2% | -1.41 |
| partnership_or_product, long, 5 sessions | to 10-21 | 928 | -0.91% | -0.50% | 47.6% | -2.35 |
| partnership_or_product, long, 5 sessions | from 10-22 | 2,245 | 0.59% | 0.66% | 49.0% | 2.52 |
| partnership_or_product, long, 5 sessions | 25-100M | 721 | -0.47% | -0.46% | 42.3% | -2.08 |
| partnership_or_product, long, 5 sessions | 100M-1B | 1,602 | 0.57% | 0.76% | 51.6% | 0.71 |
| partnership_or_product, long, 5 sessions | >1B | 850 | -0.14% | 0.14% | 48.2% | 0.42 |
| partnership_or_product, short, same day | to 10-21 | 891 | -0.03% | -0.01% | 47.8% | 0.07 |
| partnership_or_product, short, same day | from 10-22 | 2,212 | -0.26% | -0.34% | 48.6% | -2.78 |
| partnership_or_product, short, same day | 25-100M | 678 | -0.08% | -0.12% | 50.9% | -0.02 |
| partnership_or_product, short, same day | 100M-1B | 1,575 | -0.24% | -0.25% | 47.7% | -2.50 |
| partnership_or_product, short, same day | >1B | 850 | -0.20% | -0.26% | 47.5% | 0.20 |
| partnership_or_product, short, 5 sessions | to 10-21 | 891 | 0.23% | 0.13% | 49.5% | 0.22 |
| partnership_or_product, short, 5 sessions | from 10-22 | 2,212 | -0.85% | -0.88% | 49.1% | -3.78 |
| partnership_or_product, short, 5 sessions | 25-100M | 678 | -0.44% | 0.12% | 54.7% | 0.28 |
| partnership_or_product, short, 5 sessions | 100M-1B | 1,575 | -0.85% | -0.98% | 46.4% | -1.86 |
| partnership_or_product, short, 5 sessions | >1B | 850 | -0.06% | -0.34% | 50.0% | -0.99 |
| management_change, long, same day | to 10-21 | 230 | -0.60% | -0.48% | 40.4% | -1.89 |
| management_change, long, same day | from 10-22 | 409 | 0.17% | 0.13% | 43.0% | 1.44 |
| management_change, long, same day | 25-100M | 229 | -0.11% | 0.05% | 43.7% | -1.20 |
| management_change, long, same day | 100M-1B | 314 | -0.06% | -0.05% | 40.4% | -1.11 |
| management_change, long, same day | >1B | 96 | -0.23% | -0.44% | 43.8% | -0.18 |
| management_change, long, 5 sessions | to 10-21 | 230 | -1.42% | -1.05% | 40.0% | -3.09 |
| management_change, long, 5 sessions | from 10-22 | 409 | 0.70% | 0.86% | 51.8% | 1.07 |
| management_change, long, 5 sessions | 25-100M | 229 | -1.01% | -0.30% | 44.1% | -1.64 |
| management_change, long, 5 sessions | 100M-1B | 314 | 0.59% | 0.37% | 47.1% | -1.03 |
| management_change, long, 5 sessions | >1B | 96 | 0.07% | 0.41% | 57.3% | 0.03 |
| management_change, short, same day | to 10-21 | 220 | 0.24% | 0.19% | 52.7% | 0.63 |
| management_change, short, same day | from 10-22 | 399 | -0.34% | -0.33% | 52.6% | -2.37 |
| management_change, short, same day | 25-100M | 213 | -0.21% | -0.27% | 51.6% | 0.25 |
| management_change, short, same day | 100M-1B | 310 | -0.14% | -0.15% | 53.2% | 0.11 |
| management_change, short, same day | >1B | 96 | 0.03% | 0.24% | 53.1% | -0.57 |
| management_change, short, 5 sessions | to 10-21 | 220 | 0.94% | 0.81% | 58.2% | 2.05 |
| management_change, short, 5 sessions | from 10-22 | 399 | -1.00% | -1.06% | 46.6% | -1.60 |
| management_change, short, 5 sessions | 25-100M | 213 | 0.36% | -0.05% | 54.0% | 0.51 |
| management_change, short, 5 sessions | 100M-1B | 310 | -0.79% | -0.62% | 51.3% | 0.58 |
| management_change, short, 5 sessions | >1B | 96 | -0.27% | -0.61% | 41.7% | -0.39 |
| holder_transaction, long, same day | to 10-21 | 96 | -0.56% | -0.69% | 34.4% | -0.81 |
| holder_transaction, long, same day | from 10-22 | 571 | -0.11% | -0.05% | 43.1% | -2.23 |
| holder_transaction, long, same day | 25-100M | 169 | -0.16% | 0.09% | 44.4% | -0.79 |
| holder_transaction, long, same day | 100M-1B | 321 | -0.06% | -0.03% | 43.6% | -1.64 |
| holder_transaction, long, same day | >1B | 177 | -0.40% | -0.34% | 36.2% | -0.69 |
| holder_transaction, long, 5 sessions | to 10-21 | 96 | -1.81% | -1.04% | 36.5% | -1.64 |
| holder_transaction, long, 5 sessions | from 10-22 | 571 | 0.15% | 0.19% | 45.7% | 0.17 |
| holder_transaction, long, 5 sessions | 25-100M | 169 | -0.07% | -0.32% | 45.6% | -0.71 |
| holder_transaction, long, 5 sessions | 100M-1B | 321 | -0.00% | 0.32% | 44.9% | -1.42 |
| holder_transaction, long, 5 sessions | >1B | 177 | -0.41% | -0.19% | 42.4% | 0.28 |
| holder_transaction, short, same day | to 10-21 | 95 | 0.38% | 0.50% | 63.2% | 0.45 |
| holder_transaction, short, same day | from 10-22 | 566 | -0.09% | -0.16% | 51.2% | 0.50 |
| holder_transaction, short, same day | 25-100M | 166 | -0.06% | -0.29% | 48.8% | 0.06 |
| holder_transaction, short, same day | 100M-1B | 318 | -0.13% | -0.16% | 51.6% | 0.77 |
| holder_transaction, short, same day | >1B | 177 | 0.20% | 0.14% | 59.3% | 0.10 |
| holder_transaction, short, 5 sessions | to 10-21 | 95 | 1.66% | 0.85% | 61.1% | 1.52 |
| holder_transaction, short, 5 sessions | from 10-22 | 566 | -0.36% | -0.40% | 53.0% | -0.65 |
| holder_transaction, short, 5 sessions | 25-100M | 166 | -0.18% | 0.06% | 51.8% | 0.30 |
| holder_transaction, short, 5 sessions | 100M-1B | 318 | -0.17% | -0.49% | 54.4% | 1.23 |
| holder_transaction, short, 5 sessions | >1B | 177 | 0.21% | -0.01% | 55.9% | -0.48 |
| commentary, long, same day | to 10-21 | 3 | -1.74% | -1.71% | 0.0% | -2.24 |
| commentary, long, same day | from 10-22 | 6 | -0.32% | 0.63% | 33.3% | -0.19 |
| commentary, long, same day | 25-100M | 4 | -2.78% | -1.21% | 0.0% | -1.50 |
| commentary, long, same day | 100M-1B | 2 | 1.67% | 1.67% | 50.0% | 3.60 |
| commentary, long, same day | >1B | 3 | 0.21% | 0.05% | 33.3% | 0.11 |
| commentary, long, 5 sessions | to 10-21 | 3 | 0.72% | 1.57% | 66.7% | 0.26 |
| commentary, long, 5 sessions | from 10-22 | 6 | -5.61% | -3.50% | 0.0% | -2.20 |
| commentary, long, 5 sessions | 25-100M | 4 | -4.09% | -4.34% | 25.0% | -1.12 |
| commentary, long, 5 sessions | 100M-1B | 2 | -2.07% | -2.07% | 0.0% | -2.63 |
| commentary, long, 5 sessions | >1B | 3 | -3.67% | 1.25% | 33.3% | -0.72 |
| commentary, short, same day | to 10-21 | 3 | 1.54% | 1.51% | 100.0% | 1.99 |
| commentary, short, same day | from 10-22 | 6 | 0.12% | -0.83% | 50.0% | 0.07 |
| commentary, short, same day | 25-100M | 4 | 2.58% | 1.01% | 100.0% | 1.39 |
| commentary, short, same day | 100M-1B | 2 | -1.87% | -1.87% | 0.0% | -4.03 |
| commentary, short, same day | >1B | 3 | -0.41% | -0.25% | 66.7% | -0.21 |
| commentary, short, 5 sessions | to 10-21 | 3 | -0.92% | -1.77% | 33.3% | -0.33 |
| commentary, short, 5 sessions | from 10-22 | 6 | 5.41% | 3.30% | 100.0% | 2.12 |
| commentary, short, 5 sessions | 25-100M | 4 | 3.89% | 4.14% | 75.0% | 1.06 |
| commentary, short, 5 sessions | 100M-1B | 2 | 1.87% | 1.87% | 100.0% | 2.38 |
| commentary, short, 5 sessions | >1B | 3 | 3.47% | -1.45% | 66.7% | 0.68 |
| other, long, same day | to 10-21 | 170 | -0.21% | -0.45% | 40.6% | 0.07 |
| other, long, same day | from 10-22 | 792 | 0.25% | 0.18% | 49.4% | 1.89 |
| other, long, same day | 25-100M | 345 | 0.26% | 0.10% | 49.6% | 0.23 |
| other, long, same day | 100M-1B | 463 | 0.30% | 0.30% | 50.5% | -0.33 |
| other, long, same day | >1B | 154 | -0.46% | -0.44% | 35.7% | -1.99 |
| other, long, 5 sessions | to 10-21 | 170 | 0.18% | -0.43% | 46.5% | 0.47 |
| other, long, 5 sessions | from 10-22 | 792 | 0.44% | 0.70% | 52.0% | 1.16 |
| other, long, 5 sessions | 25-100M | 345 | 0.41% | 0.46% | 51.0% | 0.26 |
| other, long, 5 sessions | 100M-1B | 463 | 0.54% | 0.60% | 50.8% | -0.35 |
| other, long, 5 sessions | >1B | 154 | -0.10% | 0.06% | 51.9% | 0.82 |
| other, short, same day | to 10-21 | 162 | 0.08% | 0.22% | 53.7% | -0.60 |
| other, short, same day | from 10-22 | 780 | -0.46% | -0.37% | 46.5% | -3.74 |
| other, short, same day | 25-100M | 330 | -0.47% | -0.30% | 47.6% | -0.68 |
| other, short, same day | 100M-1B | 458 | -0.49% | -0.50% | 43.7% | -0.39 |
| other, short, same day | >1B | 154 | 0.26% | 0.24% | 60.4% | 1.11 |
| other, short, 5 sessions | to 10-21 | 162 | -0.35% | -0.04% | 50.6% | -0.92 |
| other, short, 5 sessions | from 10-22 | 780 | -0.70% | -0.93% | 46.4% | -1.85 |
| other, short, 5 sessions | 25-100M | 330 | -0.72% | -0.77% | 47.0% | -0.61 |
| other, short, 5 sessions | 100M-1B | 458 | -0.77% | -0.85% | 47.4% | -0.12 |
| other, short, 5 sessions | >1B | 154 | -0.10% | -0.26% | 46.8% | -1.12 |

### E6 For information: shorts on names that are not easy to borrow

| Row | Period | Trades | Names | Sessions | Mean plain | Median plain | Mean excess | Median excess | Winners | t (daily) | Worst | Median gap at entry | Random mean | Random median | Mean less 10 sessions | Median less 10 sessions |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| guidance_raise, short, same day, NOT easy to borrow | discovery | 3 | 3 | 3 | 1.25% | 0.24% | 1.29% | 0.65% | 66.7% | 0.76 | -1.2% | -2.57% | -0.78% | 0.14% | n/a | n/a |
| guidance_raise, short, same day, NOT easy to borrow | check | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| guidance_raise, short, 5 sessions, NOT easy to borrow | discovery | 3 | 3 | 3 | 0.76% | 0.91% | 0.21% | -0.25% | 66.7% | 0.06 | -4.5% | -2.57% | 0.16% | 0.14% | n/a | n/a |
| guidance_raise, short, 5 sessions, NOT easy to borrow | check | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| analyst_upgrade, short, same day, NOT easy to borrow | discovery | 4 | 3 | 4 | -0.55% | -0.75% | -0.94% | -0.99% | 25.0% | -3.89 | -1.5% | 0.92% | -0.26% | -0.59% | n/a | n/a |
| analyst_upgrade, short, same day, NOT easy to borrow | check | 1 | 1 | 1 | -0.72% | -0.72% | -0.28% | -0.28% | 0.0% | n/a | -0.7% | -1.29% | -0.40% | -0.31% | n/a | n/a |
| analyst_upgrade, short, 5 sessions, NOT easy to borrow | discovery | 4 | 3 | 4 | 3.30% | 0.89% | 2.77% | 0.67% | 100.0% | 0.79 | 0.1% | 0.92% | 0.06% | 0.15% | n/a | n/a |
| analyst_upgrade, short, 5 sessions, NOT easy to borrow | check | 1 | 1 | 1 | 1.53% | 1.53% | -1.57% | -1.57% | 100.0% | n/a | 1.5% | -1.29% | 2.60% | 2.01% | n/a | n/a |
| contract_win, short, same day, NOT easy to borrow | discovery | 18 | 9 | 16 | 1.36% | 0.10% | 1.37% | -0.12% | 50.0% | 0.62 | -13.5% | 1.57% | 0.00% | 0.14% | 4.05% | 3.28% |
| contract_win, short, same day, NOT easy to borrow | check | 6 | 5 | 6 | -2.04% | -1.54% | -1.75% | -1.48% | 0.0% | -3.99 | -4.0% | 1.40% | -0.23% | -0.12% | n/a | n/a |
| contract_win, short, 5 sessions, NOT easy to borrow | discovery | 18 | 9 | 16 | 6.72% | 7.67% | 6.77% | 7.31% | 61.1% | 2.17 | -19.9% | 1.57% | -0.39% | -0.22% | 15.54% | 10.60% |
| contract_win, short, 5 sessions, NOT easy to borrow | check | 6 | 5 | 6 | 4.58% | 4.01% | 3.58% | 1.68% | 83.3% | 1.15 | -7.6% | 1.40% | 0.47% | 0.78% | n/a | n/a |
| clinical_regulatory_positive, short, same day, NOT easy to borrow | discovery | 9 | 5 | 8 | 3.95% | 1.94% | 4.06% | 2.78% | 77.8% | 2.04 | -2.9% | 0.05% | -0.29% | -0.11% | n/a | n/a |
| clinical_regulatory_positive, short, same day, NOT easy to borrow | check | 1 | 1 | 1 | -0.41% | -0.41% | 1.37% | 1.37% | 0.0% | n/a | -0.4% | 3.85% | -0.03% | 1.18% | n/a | n/a |
| clinical_regulatory_positive, short, 5 sessions, NOT easy to borrow | discovery | 9 | 5 | 8 | 9.45% | 6.03% | 9.22% | 6.06% | 88.9% | 2.03 | -10.6% | 0.05% | 0.19% | -0.45% | n/a | n/a |
| clinical_regulatory_positive, short, 5 sessions, NOT easy to borrow | check | 1 | 1 | 1 | 4.93% | 4.93% | 5.97% | 5.97% | 100.0% | n/a | 4.9% | 3.85% | 1.02% | -0.55% | n/a | n/a |
| buyback_or_dividend_raise, short, same day, NOT easy to borrow | discovery | 9 | 7 | 8 | -0.93% | -0.23% | -0.75% | 0.18% | 44.4% | -0.05 | -13.2% | 1.23% | -0.36% | 0.07% | n/a | n/a |
| buyback_or_dividend_raise, short, same day, NOT easy to borrow | check | 8 | 6 | 7 | -0.65% | 0.25% | -0.74% | -0.25% | 50.0% | -0.59 | -8.1% | -0.10% | 0.04% | -0.17% | n/a | n/a |
| buyback_or_dividend_raise, short, 5 sessions, NOT easy to borrow | discovery | 9 | 7 | 8 | 7.42% | 3.39% | 7.41% | 3.25% | 66.7% | 1.60 | -13.2% | 1.23% | 0.06% | -0.23% | n/a | n/a |
| buyback_or_dividend_raise, short, 5 sessions, NOT easy to borrow | check | 8 | 6 | 7 | 0.24% | 2.38% | -0.89% | -0.61% | 62.5% | -0.68 | -16.5% | -0.10% | -0.40% | 0.17% | n/a | n/a |
| guidance_cut, short, same day, NOT easy to borrow | discovery | 4 | 4 | 4 | 3.01% | 2.83% | 3.20% | 3.34% | 75.0% | 1.35 | -2.6% | -7.42% | 0.20% | -0.10% | n/a | n/a |
| guidance_cut, short, same day, NOT easy to borrow | check | 4 | 2 | 4 | -1.22% | -1.59% | -1.31% | -1.05% | 50.0% | -0.55 | -6.4% | 0.22% | 0.05% | 0.34% | n/a | n/a |
| guidance_cut, short, 5 sessions, NOT easy to borrow | discovery | 4 | 4 | 4 | 0.29% | 0.31% | 0.76% | 1.13% | 50.0% | 0.45 | -2.7% | -7.42% | -0.31% | 0.01% | n/a | n/a |
| guidance_cut, short, 5 sessions, NOT easy to borrow | check | 4 | 2 | 4 | 3.29% | 3.09% | -0.02% | 1.58% | 75.0% | -0.01 | -4.3% | 0.22% | 0.03% | -0.05% | n/a | n/a |
| analyst_downgrade, short, same day, NOT easy to borrow | discovery | 4 | 2 | 4 | 4.67% | 4.15% | 4.39% | 4.11% | 100.0% | 2.48 | 1.8% | -2.01% | 0.13% | -0.09% | n/a | n/a |
| analyst_downgrade, short, same day, NOT easy to borrow | check | 1 | 1 | 1 | 4.93% | 4.93% | 3.55% | 3.55% | 100.0% | n/a | 4.9% | -6.25% | -0.66% | -0.78% | n/a | n/a |
| analyst_downgrade, short, 5 sessions, NOT easy to borrow | discovery | 4 | 2 | 4 | 11.27% | 11.41% | 10.78% | 10.43% | 100.0% | 6.45 | 5.6% | -2.01% | 0.22% | -0.73% | n/a | n/a |
| analyst_downgrade, short, 5 sessions, NOT easy to borrow | check | 1 | 1 | 1 | 6.44% | 6.44% | 3.06% | 3.06% | 100.0% | n/a | 6.4% | -6.25% | 1.24% | 1.35% | n/a | n/a |
| clinical_regulatory_negative, short, same day, NOT easy to borrow | discovery | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| clinical_regulatory_negative, short, same day, NOT easy to borrow | check | 1 | 1 | 1 | -1.81% | -1.81% | -1.79% | -1.79% | 0.0% | n/a | -1.8% | -76.94% | -0.90% | -1.02% | n/a | n/a |
| clinical_regulatory_negative, short, 5 sessions, NOT easy to borrow | discovery | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| clinical_regulatory_negative, short, 5 sessions, NOT easy to borrow | check | 1 | 1 | 1 | -15.53% | -15.53% | -13.98% | -13.98% | 0.0% | n/a | -15.5% | -76.94% | -1.14% | -0.65% | n/a | n/a |
| offering_or_dilution, short, same day, NOT easy to borrow | discovery | 15 | 13 | 12 | 2.08% | 0.71% | 2.02% | 0.15% | 53.3% | 0.84 | -15.8% | -0.70% | 0.32% | 0.28% | -0.44% | -0.44% |
| offering_or_dilution, short, same day, NOT easy to borrow | check | 1 | 1 | 1 | 1.40% | 1.40% | 1.59% | 1.59% | 100.0% | n/a | 1.4% | 0.22% | 1.03% | 0.48% | n/a | n/a |
| offering_or_dilution, short, 5 sessions, NOT easy to borrow | discovery | 15 | 13 | 12 | 16.49% | 11.16% | 16.10% | 11.33% | 73.3% | 3.21 | -5.2% | -0.70% | 0.14% | 0.27% | -5.18% | -5.18% |
| offering_or_dilution, short, 5 sessions, NOT easy to borrow | check | 1 | 1 | 1 | 5.20% | 5.20% | 3.93% | 3.93% | 100.0% | n/a | 5.2% | 0.22% | -0.63% | 0.03% | n/a | n/a |
| legal_or_investigation, short, same day, NOT easy to borrow | discovery | 8 | 6 | 7 | 1.60% | 1.40% | 1.64% | 1.19% | 75.0% | 2.06 | -0.6% | -0.47% | 0.25% | 0.04% | n/a | n/a |
| legal_or_investigation, short, same day, NOT easy to borrow | check | 4 | 2 | 4 | 0.37% | 0.14% | -0.53% | 0.14% | 50.0% | -0.51 | -0.7% | -1.21% | -0.35% | -0.30% | n/a | n/a |
| legal_or_investigation, short, 5 sessions, NOT easy to borrow | discovery | 8 | 6 | 7 | -2.02% | 0.31% | -1.68% | 0.18% | 50.0% | -0.30 | -38.5% | -0.47% | 0.19% | 1.19% | n/a | n/a |
| legal_or_investigation, short, 5 sessions, NOT easy to borrow | check | 4 | 2 | 4 | 0.22% | -1.13% | -1.51% | -2.12% | 50.0% | -0.67 | -4.7% | -1.21% | -1.58% | -2.17% | n/a | n/a |
| earnings_results, short, same day, NOT easy to borrow | discovery | 34 | 30 | 17 | 2.69% | 1.71% | 2.71% | 1.87% | 64.7% | 1.91 | -11.5% | -1.34% | 0.12% | -0.18% | 0.96% | 1.82% |
| earnings_results, short, same day, NOT easy to borrow | check | 13 | 12 | 10 | -0.33% | -1.63% | -0.65% | -1.20% | 38.5% | -0.53 | -11.1% | 0.53% | -0.04% | 0.10% | n/a | n/a |
| earnings_results, short, 5 sessions, NOT easy to borrow | discovery | 34 | 30 | 17 | 4.92% | 3.64% | 4.74% | 4.50% | 64.7% | 1.67 | -54.0% | -1.34% | 0.71% | 0.54% | 1.88% | 3.06% |
| earnings_results, short, 5 sessions, NOT easy to borrow | check | 13 | 12 | 10 | 1.38% | -0.76% | 0.73% | 2.68% | 38.5% | -0.08 | -13.9% | 0.53% | -0.56% | -0.42% | n/a | n/a |
| guidance_other, short, same day, NOT easy to borrow | discovery | 5 | 5 | 5 | -1.80% | 0.66% | -1.66% | 2.05% | 60.0% | -0.64 | -8.7% | -8.90% | -0.01% | 0.08% | n/a | n/a |
| guidance_other, short, same day, NOT easy to borrow | check | 2 | 2 | 1 | 1.19% | 1.19% | 1.43% | 1.43% | 50.0% | n/a | -0.7% | -1.96% | 0.35% | 0.88% | n/a | n/a |
| guidance_other, short, 5 sessions, NOT easy to borrow | discovery | 5 | 5 | 5 | -6.53% | -0.72% | -6.41% | -0.84% | 40.0% | -0.98 | -33.2% | -8.90% | 1.18% | 0.24% | n/a | n/a |
| guidance_other, short, 5 sessions, NOT easy to borrow | check | 2 | 2 | 1 | 0.27% | 0.27% | -0.37% | -0.37% | 50.0% | n/a | -6.9% | -1.96% | -3.85% | -2.98% | n/a | n/a |
| analyst_target_raise, short, same day, NOT easy to borrow | discovery | 9 | 7 | 9 | 1.66% | 0.45% | 1.75% | 0.37% | 55.6% | 0.93 | -2.8% | -0.14% | 0.21% | 0.31% | n/a | n/a |
| analyst_target_raise, short, same day, NOT easy to borrow | check | 11 | 8 | 8 | 0.53% | -0.87% | -0.09% | -1.36% | 45.5% | 0.02 | -4.0% | -0.09% | -0.69% | -0.55% | n/a | n/a |
| analyst_target_raise, short, 5 sessions, NOT easy to borrow | discovery | 9 | 7 | 9 | 6.55% | 1.55% | 6.27% | 1.82% | 66.7% | 2.10 | -3.0% | -0.14% | 0.56% | 0.53% | n/a | n/a |
| analyst_target_raise, short, 5 sessions, NOT easy to borrow | check | 11 | 8 | 8 | 8.61% | -0.10% | 8.58% | 2.02% | 45.5% | 1.24 | -5.1% | -0.09% | -0.80% | -0.98% | n/a | n/a |
| analyst_target_cut, short, same day, NOT easy to borrow | discovery | 8 | 7 | 7 | -0.39% | 0.80% | -0.31% | 1.04% | 62.5% | 0.36 | -8.7% | -1.43% | -0.61% | -0.46% | n/a | n/a |
| analyst_target_cut, short, same day, NOT easy to borrow | check | 12 | 8 | 10 | 0.88% | -0.04% | 0.43% | 0.69% | 50.0% | 0.19 | -2.0% | 0.05% | -0.14% | -0.11% | n/a | n/a |
| analyst_target_cut, short, 5 sessions, NOT easy to borrow | discovery | 8 | 7 | 7 | -7.23% | -3.08% | -7.03% | -2.87% | 12.5% | -1.83 | -33.2% | -1.43% | -1.39% | -0.75% | n/a | n/a |
| analyst_target_cut, short, 5 sessions, NOT easy to borrow | check | 12 | 8 | 10 | 3.55% | 4.73% | 2.82% | 3.77% | 66.7% | 1.06 | -12.1% | 0.05% | -0.23% | -0.73% | n/a | n/a |
| analyst_initiation, short, same day, NOT easy to borrow | discovery | 6 | 4 | 5 | 0.68% | 1.34% | 0.84% | 1.24% | 66.7% | 0.77 | -1.7% | 1.57% | -0.58% | 0.01% | n/a | n/a |
| analyst_initiation, short, same day, NOT easy to borrow | check | 3 | 1 | 3 | -1.58% | 7.02% | -0.82% | 7.14% | 66.7% | -0.07 | -24.2% | -2.23% | -1.09% | -0.52% | n/a | n/a |
| analyst_initiation, short, 5 sessions, NOT easy to borrow | discovery | 6 | 4 | 5 | 3.69% | 3.07% | 3.68% | 3.00% | 83.3% | 2.24 | -0.2% | 1.57% | 0.43% | 0.30% | n/a | n/a |
| analyst_initiation, short, 5 sessions, NOT easy to borrow | check | 3 | 1 | 3 | -29.40% | -45.90% | -27.66% | -42.71% | 33.3% | -1.22 | -61.4% | -2.23% | -2.25% | 0.09% | n/a | n/a |
| mna_target, short, same day, NOT easy to borrow | discovery | 3 | 3 | 2 | 1.76% | 1.16% | 1.75% | 1.24% | 100.0% | 2.10 | 0.9% | 0.58% | 0.09% | -0.11% | n/a | n/a |
| mna_target, short, same day, NOT easy to borrow | check | 1 | 1 | 1 | -0.85% | -0.85% | 0.88% | 0.88% | 0.0% | n/a | -0.9% | 1.56% | -1.15% | -0.65% | n/a | n/a |
| mna_target, short, 5 sessions, NOT easy to borrow | discovery | 3 | 3 | 2 | 7.99% | 4.10% | 7.75% | 4.30% | 100.0% | 1.56 | 2.6% | 0.58% | -0.38% | -1.01% | n/a | n/a |
| mna_target, short, 5 sessions, NOT easy to borrow | check | 1 | 1 | 1 | 0.41% | 0.41% | 4.67% | 4.67% | 100.0% | n/a | 0.4% | 1.56% | 1.67% | 3.76% | n/a | n/a |
| mna_acquirer, short, same day, NOT easy to borrow | discovery | 12 | 7 | 11 | 4.37% | 1.50% | 4.42% | 1.35% | 58.3% | 1.82 | -4.6% | 0.72% | -0.60% | -0.28% | 25.15% | 25.15% |
| mna_acquirer, short, same day, NOT easy to borrow | check | 2 | 2 | 2 | 0.70% | 0.70% | -1.16% | -1.16% | 50.0% | -0.39 | -0.2% | 0.24% | -0.16% | 0.02% | n/a | n/a |
| mna_acquirer, short, 5 sessions, NOT easy to borrow | discovery | 12 | 7 | 11 | 12.35% | 2.95% | 11.68% | 2.38% | 66.7% | 1.82 | -21.1% | 0.72% | -0.17% | -0.46% | 47.78% | 47.78% |
| mna_acquirer, short, 5 sessions, NOT easy to borrow | check | 2 | 2 | 2 | 1.11% | 1.11% | 0.05% | 0.05% | 50.0% | 0.05 | -0.3% | 0.24% | 1.44% | -0.54% | n/a | n/a |
| partnership_or_product, short, same day, NOT easy to borrow | discovery | 47 | 26 | 31 | 1.96% | 1.13% | 1.91% | 0.99% | 57.4% | 1.51 | -18.2% | 0.89% | -0.19% | -0.10% | 1.44% | 1.58% |
| partnership_or_product, short, same day, NOT easy to borrow | check | 23 | 10 | 11 | 0.65% | 0.22% | 0.15% | 0.41% | 56.5% | 0.27 | -8.0% | -0.38% | -0.32% | -0.33% | 0.41% | 0.41% |
| partnership_or_product, short, 5 sessions, NOT easy to borrow | discovery | 47 | 26 | 31 | 10.53% | 7.78% | 10.23% | 7.45% | 78.7% | 3.28 | -23.6% | 0.89% | -0.06% | -0.17% | 4.78% | 6.34% |
| partnership_or_product, short, 5 sessions, NOT easy to borrow | check | 23 | 10 | 11 | 4.84% | 1.53% | 4.39% | 1.01% | 52.2% | 1.00 | -22.6% | -0.38% | 0.08% | -0.24% | -1.10% | -1.10% |
| management_change, short, same day, NOT easy to borrow | discovery | 12 | 11 | 12 | 3.34% | 2.81% | 3.41% | 2.80% | 83.3% | 1.96 | -8.0% | -1.98% | 0.03% | 0.04% | 0.99% | 0.99% |
| management_change, short, same day, NOT easy to borrow | check | 8 | 7 | 6 | -1.43% | -0.44% | -2.24% | -1.03% | 25.0% | -1.46 | -11.1% | 0.07% | -0.44% | -0.34% | n/a | n/a |
| management_change, short, 5 sessions, NOT easy to borrow | discovery | 12 | 11 | 12 | 6.61% | 7.49% | 6.64% | 7.44% | 58.3% | 1.19 | -43.0% | -1.98% | 1.35% | 0.71% | 3.40% | 3.40% |
| management_change, short, 5 sessions, NOT easy to borrow | check | 8 | 7 | 6 | 3.69% | 0.74% | 3.02% | -0.85% | 50.0% | 0.77 | -7.4% | 0.07% | -1.68% | -1.60% | n/a | n/a |
| holder_transaction, short, same day, NOT easy to borrow | discovery | 1 | 1 | 1 | -0.57% | -0.57% | -0.96% | -0.96% | 0.0% | n/a | -0.6% | 0.77% | -0.98% | -0.81% | n/a | n/a |
| holder_transaction, short, same day, NOT easy to borrow | check | 5 | 3 | 5 | 1.07% | 0.63% | 0.15% | 0.86% | 100.0% | 0.13 | 0.0% | 0.05% | -0.44% | -0.34% | n/a | n/a |
| holder_transaction, short, 5 sessions, NOT easy to borrow | discovery | 1 | 1 | 1 | -2.20% | -2.20% | -3.67% | -3.67% | 0.0% | n/a | -2.2% | 0.77% | -2.20% | -1.08% | n/a | n/a |
| holder_transaction, short, 5 sessions, NOT easy to borrow | check | 5 | 3 | 5 | 1.72% | -0.54% | 0.73% | 1.48% | 40.0% | 0.57 | -1.7% | 0.05% | -0.27% | -0.33% | n/a | n/a |
| commentary, short, same day, NOT easy to borrow | discovery | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| commentary, short, same day, NOT easy to borrow | check | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| commentary, short, 5 sessions, NOT easy to borrow | discovery | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| commentary, short, 5 sessions, NOT easy to borrow | check | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| other, short, same day, NOT easy to borrow | discovery | 10 | 9 | 10 | -1.00% | 0.61% | -1.06% | 0.77% | 60.0% | -0.38 | -22.0% | -2.45% | 0.09% | 0.03% | n/a | n/a |
| other, short, same day, NOT easy to borrow | check | 10 | 9 | 9 | 0.32% | -1.67% | 0.08% | -1.30% | 40.0% | -0.59 | -11.1% | 0.11% | 0.14% | 0.13% | n/a | n/a |
| other, short, 5 sessions, NOT easy to borrow | discovery | 10 | 9 | 10 | -0.45% | 4.46% | -0.32% | 4.50% | 80.0% | -0.03 | -93.3% | -2.45% | -0.18% | 0.29% | n/a | n/a |
| other, short, 5 sessions, NOT easy to borrow | check | 10 | 9 | 9 | 5.08% | 4.35% | 3.85% | 3.19% | 60.0% | 1.28 | -4.9% | 0.11% | 0.50% | 0.58% | n/a | n/a |

| Row | Split | Trades | Mean excess | Median excess | Winners | t (daily) |
|---|---|---|---|---|---|---|
| guidance_raise, short, same day, NOT easy to borrow | to 10-21 | 2 | 2.58% | 2.58% | 100.0% | 1.33 |
| guidance_raise, short, same day, NOT easy to borrow | from 10-22 | 1 | -1.28% | -1.28% | 0.0% | n/a |
| guidance_raise, short, same day, NOT easy to borrow | 25-100M | 1 | 4.52% | 4.52% | 100.0% | n/a |
| guidance_raise, short, same day, NOT easy to borrow | 100M-1B | 2 | -0.32% | -0.32% | 50.0% | -0.33 |
| guidance_raise, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| guidance_raise, short, 5 sessions, NOT easy to borrow | to 10-21 | 2 | 3.10% | 3.10% | 100.0% | 0.93 |
| guidance_raise, short, 5 sessions, NOT easy to borrow | from 10-22 | 1 | -5.56% | -5.56% | 0.0% | n/a |
| guidance_raise, short, 5 sessions, NOT easy to borrow | 25-100M | 1 | 6.45% | 6.45% | 100.0% | n/a |
| guidance_raise, short, 5 sessions, NOT easy to borrow | 100M-1B | 2 | -2.90% | -2.90% | 50.0% | -1.09 |
| guidance_raise, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| analyst_upgrade, short, same day, NOT easy to borrow | to 10-21 | 3 | -1.15% | -1.01% | 0.0% | -6.85 |
| analyst_upgrade, short, same day, NOT easy to borrow | from 10-22 | 2 | -0.30% | -0.30% | 50.0% | -22.22 |
| analyst_upgrade, short, same day, NOT easy to borrow | 25-100M | 4 | -0.94% | -0.99% | 25.0% | -3.89 |
| analyst_upgrade, short, same day, NOT easy to borrow | 100M-1B | 1 | -0.28% | -0.28% | 0.0% | n/a |
| analyst_upgrade, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| analyst_upgrade, short, 5 sessions, NOT easy to borrow | to 10-21 | 3 | 4.68% | 2.74% | 100.0% | 1.12 |
| analyst_upgrade, short, 5 sessions, NOT easy to borrow | from 10-22 | 2 | -2.27% | -2.27% | 100.0% | -3.24 |
| analyst_upgrade, short, 5 sessions, NOT easy to borrow | 25-100M | 4 | 2.77% | 0.67% | 100.0% | 0.79 |
| analyst_upgrade, short, 5 sessions, NOT easy to borrow | 100M-1B | 1 | -1.57% | -1.57% | 100.0% | n/a |
| analyst_upgrade, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| contract_win, short, same day, NOT easy to borrow | to 10-21 | 17 | 1.27% | -1.01% | 47.1% | 0.50 |
| contract_win, short, same day, NOT easy to borrow | from 10-22 | 7 | -1.07% | -1.23% | 14.3% | -1.36 |
| contract_win, short, same day, NOT easy to borrow | 25-100M | 10 | 0.02% | -1.62% | 30.0% | 0.01 |
| contract_win, short, same day, NOT easy to borrow | 100M-1B | 14 | 0.99% | -1.00% | 42.9% | 0.35 |
| contract_win, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| contract_win, short, 5 sessions, NOT easy to borrow | to 10-21 | 17 | 6.52% | 7.12% | 58.8% | 1.96 |
| contract_win, short, 5 sessions, NOT easy to borrow | from 10-22 | 7 | 4.63% | 1.70% | 85.7% | 1.63 |
| contract_win, short, 5 sessions, NOT easy to borrow | 25-100M | 10 | 5.66% | 4.58% | 60.0% | 1.05 |
| contract_win, short, 5 sessions, NOT easy to borrow | 100M-1B | 14 | 6.20% | 5.85% | 71.4% | 2.99 |
| contract_win, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| clinical_regulatory_positive, short, same day, NOT easy to borrow | to 10-21 | 7 | 4.17% | 2.78% | 85.7% | 1.68 |
| clinical_regulatory_positive, short, same day, NOT easy to borrow | from 10-22 | 3 | 2.91% | 1.37% | 33.3% | 1.09 |
| clinical_regulatory_positive, short, same day, NOT easy to borrow | 25-100M | 9 | 2.98% | 1.37% | 66.7% | 1.70 |
| clinical_regulatory_positive, short, same day, NOT easy to borrow | 100M-1B | 1 | 11.11% | 11.11% | 100.0% | n/a |
| clinical_regulatory_positive, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| clinical_regulatory_positive, short, 5 sessions, NOT easy to borrow | to 10-21 | 7 | 6.93% | 5.75% | 85.7% | 1.16 |
| clinical_regulatory_positive, short, 5 sessions, NOT easy to borrow | from 10-22 | 3 | 13.47% | 13.25% | 100.0% | 3.06 |
| clinical_regulatory_positive, short, 5 sessions, NOT easy to borrow | 25-100M | 9 | 6.47% | 5.97% | 88.9% | 1.82 |
| clinical_regulatory_positive, short, 5 sessions, NOT easy to borrow | 100M-1B | 1 | 30.65% | 30.65% | 100.0% | n/a |
| clinical_regulatory_positive, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| buyback_or_dividend_raise, short, same day, NOT easy to borrow | to 10-21 | 7 | -0.33% | 1.36% | 57.1% | 0.13 |
| buyback_or_dividend_raise, short, same day, NOT easy to borrow | from 10-22 | 10 | -1.04% | -0.25% | 40.0% | -1.04 |
| buyback_or_dividend_raise, short, same day, NOT easy to borrow | 25-100M | 12 | -2.90% | -0.55% | 33.3% | -2.07 |
| buyback_or_dividend_raise, short, same day, NOT easy to borrow | 100M-1B | 5 | 4.42% | 2.34% | 80.0% | 1.26 |
| buyback_or_dividend_raise, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| buyback_or_dividend_raise, short, 5 sessions, NOT easy to borrow | to 10-21 | 7 | 9.80% | 6.87% | 71.4% | 1.74 |
| buyback_or_dividend_raise, short, 5 sessions, NOT easy to borrow | from 10-22 | 10 | -0.90% | -0.92% | 60.0% | -0.81 |
| buyback_or_dividend_raise, short, 5 sessions, NOT easy to borrow | 25-100M | 12 | 1.98% | -0.92% | 58.3% | 0.47 |
| buyback_or_dividend_raise, short, 5 sessions, NOT easy to borrow | 100M-1B | 5 | 7.16% | 6.35% | 80.0% | 1.58 |
| buyback_or_dividend_raise, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| guidance_cut, short, same day, NOT easy to borrow | to 10-21 | 4 | 3.20% | 3.34% | 75.0% | 1.35 |
| guidance_cut, short, same day, NOT easy to borrow | from 10-22 | 4 | -1.31% | -1.05% | 50.0% | -0.55 |
| guidance_cut, short, same day, NOT easy to borrow | 25-100M | 7 | 0.44% | 1.16% | 57.1% | 0.23 |
| guidance_cut, short, same day, NOT easy to borrow | 100M-1B | 1 | 4.48% | 4.48% | 100.0% | n/a |
| guidance_cut, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| guidance_cut, short, 5 sessions, NOT easy to borrow | to 10-21 | 4 | 0.76% | 1.13% | 50.0% | 0.45 |
| guidance_cut, short, 5 sessions, NOT easy to borrow | from 10-22 | 4 | -0.02% | 1.58% | 75.0% | -0.01 |
| guidance_cut, short, 5 sessions, NOT easy to borrow | 25-100M | 7 | -0.02% | 1.18% | 57.1% | -0.01 |
| guidance_cut, short, 5 sessions, NOT easy to borrow | 100M-1B | 1 | 3.06% | 3.06% | 100.0% | n/a |
| guidance_cut, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| analyst_downgrade, short, same day, NOT easy to borrow | to 10-21 | 4 | 4.39% | 4.11% | 100.0% | 2.48 |
| analyst_downgrade, short, same day, NOT easy to borrow | from 10-22 | 1 | 3.55% | 3.55% | 100.0% | n/a |
| analyst_downgrade, short, same day, NOT easy to borrow | 25-100M | 4 | 4.39% | 4.11% | 100.0% | 2.48 |
| analyst_downgrade, short, same day, NOT easy to borrow | 100M-1B | 1 | 3.55% | 3.55% | 100.0% | n/a |
| analyst_downgrade, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| analyst_downgrade, short, 5 sessions, NOT easy to borrow | to 10-21 | 4 | 10.78% | 10.43% | 100.0% | 6.45 |
| analyst_downgrade, short, 5 sessions, NOT easy to borrow | from 10-22 | 1 | 3.06% | 3.06% | 100.0% | n/a |
| analyst_downgrade, short, 5 sessions, NOT easy to borrow | 25-100M | 4 | 10.78% | 10.43% | 100.0% | 6.45 |
| analyst_downgrade, short, 5 sessions, NOT easy to borrow | 100M-1B | 1 | 3.06% | 3.06% | 100.0% | n/a |
| analyst_downgrade, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| clinical_regulatory_negative, short, same day, NOT easy to borrow | to 10-21 | 0 | n/a | n/a | n/a | n/a |
| clinical_regulatory_negative, short, same day, NOT easy to borrow | from 10-22 | 1 | -1.79% | -1.79% | 0.0% | n/a |
| clinical_regulatory_negative, short, same day, NOT easy to borrow | 25-100M | 1 | -1.79% | -1.79% | 0.0% | n/a |
| clinical_regulatory_negative, short, same day, NOT easy to borrow | 100M-1B | 0 | n/a | n/a | n/a | n/a |
| clinical_regulatory_negative, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| clinical_regulatory_negative, short, 5 sessions, NOT easy to borrow | to 10-21 | 0 | n/a | n/a | n/a | n/a |
| clinical_regulatory_negative, short, 5 sessions, NOT easy to borrow | from 10-22 | 1 | -13.98% | -13.98% | 0.0% | n/a |
| clinical_regulatory_negative, short, 5 sessions, NOT easy to borrow | 25-100M | 1 | -13.98% | -13.98% | 0.0% | n/a |
| clinical_regulatory_negative, short, 5 sessions, NOT easy to borrow | 100M-1B | 0 | n/a | n/a | n/a | n/a |
| clinical_regulatory_negative, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| offering_or_dilution, short, same day, NOT easy to borrow | to 10-21 | 13 | 2.40% | 0.48% | 53.8% | 0.88 |
| offering_or_dilution, short, same day, NOT easy to borrow | from 10-22 | 3 | 0.24% | -0.21% | 66.7% | 0.35 |
| offering_or_dilution, short, same day, NOT easy to borrow | 25-100M | 10 | 5.00% | 1.52% | 80.0% | 1.40 |
| offering_or_dilution, short, same day, NOT easy to borrow | 100M-1B | 6 | -3.02% | -2.67% | 16.7% | -1.03 |
| offering_or_dilution, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| offering_or_dilution, short, 5 sessions, NOT easy to borrow | to 10-21 | 13 | 19.37% | 12.87% | 84.6% | 4.21 |
| offering_or_dilution, short, 5 sessions, NOT easy to borrow | from 10-22 | 3 | -2.14% | -4.11% | 33.3% | -0.69 |
| offering_or_dilution, short, 5 sessions, NOT easy to borrow | 25-100M | 10 | 13.00% | 7.63% | 60.0% | 1.96 |
| offering_or_dilution, short, 5 sessions, NOT easy to borrow | 100M-1B | 6 | 19.24% | 15.97% | 100.0% | 3.69 |
| offering_or_dilution, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| legal_or_investigation, short, same day, NOT easy to borrow | to 10-21 | 8 | 1.64% | 1.19% | 75.0% | 2.06 |
| legal_or_investigation, short, same day, NOT easy to borrow | from 10-22 | 4 | -0.53% | 0.14% | 50.0% | -0.51 |
| legal_or_investigation, short, same day, NOT easy to borrow | 25-100M | 8 | 1.64% | 1.19% | 75.0% | 2.06 |
| legal_or_investigation, short, same day, NOT easy to borrow | 100M-1B | 4 | -0.53% | 0.14% | 50.0% | -0.51 |
| legal_or_investigation, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| legal_or_investigation, short, 5 sessions, NOT easy to borrow | to 10-21 | 8 | -1.68% | 0.18% | 50.0% | -0.30 |
| legal_or_investigation, short, 5 sessions, NOT easy to borrow | from 10-22 | 4 | -1.51% | -2.12% | 50.0% | -0.67 |
| legal_or_investigation, short, 5 sessions, NOT easy to borrow | 25-100M | 8 | -1.68% | 0.18% | 50.0% | -0.30 |
| legal_or_investigation, short, 5 sessions, NOT easy to borrow | 100M-1B | 4 | -1.51% | -2.12% | 50.0% | -0.67 |
| legal_or_investigation, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| earnings_results, short, same day, NOT easy to borrow | to 10-21 | 30 | 2.92% | 2.03% | 60.0% | 1.76 |
| earnings_results, short, same day, NOT easy to borrow | from 10-22 | 17 | -0.22% | -0.47% | 52.9% | -0.31 |
| earnings_results, short, same day, NOT easy to borrow | 25-100M | 38 | 1.33% | 0.47% | 55.3% | 1.00 |
| earnings_results, short, same day, NOT easy to borrow | 100M-1B | 9 | 3.69% | 3.48% | 66.7% | 1.70 |
| earnings_results, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| earnings_results, short, 5 sessions, NOT easy to borrow | to 10-21 | 30 | 5.56% | 5.03% | 70.0% | 1.90 |
| earnings_results, short, 5 sessions, NOT easy to borrow | from 10-22 | 17 | 0.22% | -1.69% | 35.3% | -0.30 |
| earnings_results, short, 5 sessions, NOT easy to borrow | 25-100M | 38 | 3.67% | 4.50% | 55.3% | 1.59 |
| earnings_results, short, 5 sessions, NOT easy to borrow | 100M-1B | 9 | 3.48% | 1.04% | 66.7% | 0.59 |
| earnings_results, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| guidance_other, short, same day, NOT easy to borrow | to 10-21 | 4 | -2.58% | -2.70% | 50.0% | -0.82 |
| guidance_other, short, same day, NOT easy to borrow | from 10-22 | 3 | 1.64% | 2.05% | 66.7% | 5.63 |
| guidance_other, short, same day, NOT easy to borrow | 25-100M | 5 | -2.45% | -0.47% | 40.0% | -1.05 |
| guidance_other, short, same day, NOT easy to borrow | 100M-1B | 2 | 3.41% | 3.41% | 100.0% | 43.88 |
| guidance_other, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| guidance_other, short, 5 sessions, NOT easy to borrow | to 10-21 | 4 | -7.80% | -1.48% | 25.0% | -0.94 |
| guidance_other, short, 5 sessions, NOT easy to borrow | from 10-22 | 3 | -0.53% | -0.84% | 66.7% | -2.56 |
| guidance_other, short, 5 sessions, NOT easy to borrow | 25-100M | 5 | -7.28% | -0.84% | 40.0% | -1.12 |
| guidance_other, short, 5 sessions, NOT easy to borrow | 100M-1B | 2 | 1.81% | 1.81% | 50.0% | 0.36 |
| guidance_other, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| analyst_target_raise, short, same day, NOT easy to borrow | to 10-21 | 8 | 2.18% | 0.42% | 62.5% | 1.06 |
| analyst_target_raise, short, same day, NOT easy to borrow | from 10-22 | 12 | -0.23% | -1.46% | 41.7% | -0.13 |
| analyst_target_raise, short, same day, NOT easy to borrow | 25-100M | 16 | 1.14% | -0.25% | 56.2% | 0.92 |
| analyst_target_raise, short, same day, NOT easy to borrow | 100M-1B | 4 | -0.87% | -1.19% | 25.0% | -2.18 |
| analyst_target_raise, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| analyst_target_raise, short, 5 sessions, NOT easy to borrow | to 10-21 | 8 | 7.00% | 4.39% | 62.5% | 2.14 |
| analyst_target_raise, short, 5 sessions, NOT easy to borrow | from 10-22 | 12 | 7.90% | 2.01% | 50.0% | 1.24 |
| analyst_target_raise, short, 5 sessions, NOT easy to borrow | 25-100M | 16 | 9.30% | 3.11% | 62.5% | 1.88 |
| analyst_target_raise, short, 5 sessions, NOT easy to borrow | 100M-1B | 4 | 0.52% | 1.22% | 25.0% | 0.01 |
| analyst_target_raise, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| analyst_target_cut, short, same day, NOT easy to borrow | to 10-21 | 7 | -1.05% | 0.65% | 57.1% | 0.03 |
| analyst_target_cut, short, same day, NOT easy to borrow | from 10-22 | 13 | 0.77% | 1.03% | 53.8% | 0.72 |
| analyst_target_cut, short, same day, NOT easy to borrow | 25-100M | 18 | -0.04% | 0.84% | 55.6% | 0.21 |
| analyst_target_cut, short, same day, NOT easy to borrow | 100M-1B | 2 | 1.73% | 1.73% | 50.0% | 0.55 |
| analyst_target_cut, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| analyst_target_cut, short, 5 sessions, NOT easy to borrow | to 10-21 | 7 | -6.65% | -2.51% | 14.3% | -1.39 |
| analyst_target_cut, short, 5 sessions, NOT easy to borrow | from 10-22 | 13 | 1.85% | 3.64% | 61.5% | 0.58 |
| analyst_target_cut, short, 5 sessions, NOT easy to borrow | 25-100M | 18 | -0.47% | 0.87% | 50.0% | 0.02 |
| analyst_target_cut, short, 5 sessions, NOT easy to borrow | 100M-1B | 2 | -6.95% | -6.95% | 0.0% | -2.51 |
| analyst_target_cut, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| analyst_initiation, short, same day, NOT easy to borrow | to 10-21 | 5 | 0.60% | 1.24% | 60.0% | 0.37 |
| analyst_initiation, short, same day, NOT easy to borrow | from 10-22 | 4 | -0.11% | 4.58% | 75.0% | -0.01 |
| analyst_initiation, short, same day, NOT easy to borrow | 25-100M | 7 | 0.11% | 1.25% | 71.4% | -0.02 |
| analyst_initiation, short, same day, NOT easy to borrow | 100M-1B | 2 | 0.91% | 0.91% | 50.0% | 0.35 |
| analyst_initiation, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| analyst_initiation, short, 5 sessions, NOT easy to borrow | to 10-21 | 5 | 3.80% | 2.94% | 80.0% | 1.87 |
| analyst_initiation, short, 5 sessions, NOT easy to borrow | from 10-22 | 4 | -19.98% | -19.83% | 50.0% | -1.12 |
| analyst_initiation, short, 5 sessions, NOT easy to borrow | 25-100M | 7 | -11.07% | 0.30% | 57.1% | -1.10 |
| analyst_initiation, short, 5 sessions, NOT easy to borrow | 100M-1B | 2 | 8.28% | 8.28% | 100.0% | 38.71 |
| analyst_initiation, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| mna_target, short, same day, NOT easy to borrow | to 10-21 | 1 | 3.07% | 3.07% | 100.0% | n/a |
| mna_target, short, same day, NOT easy to borrow | from 10-22 | 3 | 1.02% | 0.94% | 66.7% | 9.60 |
| mna_target, short, same day, NOT easy to borrow | 25-100M | 2 | 2.01% | 2.01% | 100.0% | 1.88 |
| mna_target, short, same day, NOT easy to borrow | 100M-1B | 2 | 1.06% | 1.06% | 50.0% | 5.98 |
| mna_target, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| mna_target, short, 5 sessions, NOT easy to borrow | to 10-21 | 1 | 16.17% | 16.17% | 100.0% | n/a |
| mna_target, short, 5 sessions, NOT easy to borrow | from 10-22 | 3 | 3.92% | 4.30% | 100.0% | 7.28 |
| mna_target, short, 5 sessions, NOT easy to borrow | 25-100M | 2 | 10.24% | 10.24% | 100.0% | 1.72 |
| mna_target, short, 5 sessions, NOT easy to borrow | 100M-1B | 2 | 3.72% | 3.72% | 100.0% | 3.96 |
| mna_target, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| mna_acquirer, short, same day, NOT easy to borrow | to 10-21 | 10 | 5.23% | 3.54% | 60.0% | 1.82 |
| mna_acquirer, short, same day, NOT easy to borrow | from 10-22 | 4 | -0.39% | 0.38% | 50.0% | -0.36 |
| mna_acquirer, short, same day, NOT easy to borrow | 25-100M | 5 | 7.92% | 4.94% | 100.0% | 1.78 |
| mna_acquirer, short, same day, NOT easy to borrow | 100M-1B | 9 | 1.23% | -0.35% | 33.3% | 0.59 |
| mna_acquirer, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| mna_acquirer, short, 5 sessions, NOT easy to borrow | to 10-21 | 10 | 14.88% | 4.43% | 80.0% | 1.92 |
| mna_acquirer, short, 5 sessions, NOT easy to borrow | from 10-22 | 4 | -2.12% | -1.83% | 25.0% | -0.90 |
| mna_acquirer, short, 5 sessions, NOT easy to borrow | 25-100M | 5 | 14.26% | -0.92% | 40.0% | 0.96 |
| mna_acquirer, short, 5 sessions, NOT easy to borrow | 100M-1B | 9 | 7.67% | 1.92% | 77.8% | 1.60 |
| mna_acquirer, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| partnership_or_product, short, same day, NOT easy to borrow | to 10-21 | 37 | 2.45% | 1.97% | 62.2% | 1.78 |
| partnership_or_product, short, same day, NOT easy to borrow | from 10-22 | 33 | 0.08% | 0.11% | 51.5% | -0.41 |
| partnership_or_product, short, same day, NOT easy to borrow | 25-100M | 43 | 2.19% | 0.92% | 62.8% | 1.98 |
| partnership_or_product, short, same day, NOT easy to borrow | 100M-1B | 27 | -0.03% | -0.28% | 48.1% | -0.02 |
| partnership_or_product, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| partnership_or_product, short, 5 sessions, NOT easy to borrow | to 10-21 | 37 | 12.39% | 10.95% | 81.1% | 3.30 |
| partnership_or_product, short, 5 sessions, NOT easy to borrow | from 10-22 | 33 | 3.74% | 1.01% | 57.6% | 1.22 |
| partnership_or_product, short, 5 sessions, NOT easy to borrow | 25-100M | 43 | 11.37% | 6.97% | 76.7% | 3.44 |
| partnership_or_product, short, 5 sessions, NOT easy to borrow | 100M-1B | 27 | 3.45% | 1.01% | 59.3% | 1.41 |
| partnership_or_product, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| management_change, short, same day, NOT easy to borrow | to 10-21 | 10 | 3.90% | 3.25% | 80.0% | 1.88 |
| management_change, short, same day, NOT easy to borrow | from 10-22 | 10 | -1.60% | -0.64% | 40.0% | -1.18 |
| management_change, short, same day, NOT easy to borrow | 25-100M | 16 | 1.56% | 0.81% | 62.5% | 0.96 |
| management_change, short, same day, NOT easy to borrow | 100M-1B | 4 | -0.49% | -0.26% | 50.0% | -0.33 |
| management_change, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| management_change, short, 5 sessions, NOT easy to borrow | to 10-21 | 10 | 7.29% | 8.12% | 60.0% | 1.09 |
| management_change, short, 5 sessions, NOT easy to borrow | from 10-22 | 10 | 3.10% | 0.26% | 50.0% | 1.18 |
| management_change, short, 5 sessions, NOT easy to borrow | 25-100M | 16 | 6.71% | 7.44% | 62.5% | 1.48 |
| management_change, short, 5 sessions, NOT easy to borrow | 100M-1B | 4 | -0.87% | -0.16% | 25.0% | -0.76 |
| management_change, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| holder_transaction, short, same day, NOT easy to borrow | to 10-21 | 1 | -0.96% | -0.96% | 0.0% | n/a |
| holder_transaction, short, same day, NOT easy to borrow | from 10-22 | 5 | 0.15% | 0.86% | 100.0% | 0.13 |
| holder_transaction, short, same day, NOT easy to borrow | 25-100M | 3 | 0.68% | 1.93% | 100.0% | 0.38 |
| holder_transaction, short, same day, NOT easy to borrow | 100M-1B | 3 | -0.76% | -0.96% | 66.7% | -0.86 |
| holder_transaction, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| holder_transaction, short, 5 sessions, NOT easy to borrow | to 10-21 | 1 | -3.67% | -3.67% | 0.0% | n/a |
| holder_transaction, short, 5 sessions, NOT easy to borrow | from 10-22 | 5 | 0.73% | 1.48% | 40.0% | 0.57 |
| holder_transaction, short, 5 sessions, NOT easy to borrow | 25-100M | 3 | 2.71% | 2.63% | 66.7% | 3.71 |
| holder_transaction, short, 5 sessions, NOT easy to borrow | 100M-1B | 3 | -2.71% | -2.37% | 0.0% | -5.63 |
| holder_transaction, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| commentary, short, same day, NOT easy to borrow | to 10-21 | 0 | n/a | n/a | n/a | n/a |
| commentary, short, same day, NOT easy to borrow | from 10-22 | 0 | n/a | n/a | n/a | n/a |
| commentary, short, same day, NOT easy to borrow | 25-100M | 0 | n/a | n/a | n/a | n/a |
| commentary, short, same day, NOT easy to borrow | 100M-1B | 0 | n/a | n/a | n/a | n/a |
| commentary, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| commentary, short, 5 sessions, NOT easy to borrow | to 10-21 | 0 | n/a | n/a | n/a | n/a |
| commentary, short, 5 sessions, NOT easy to borrow | from 10-22 | 0 | n/a | n/a | n/a | n/a |
| commentary, short, 5 sessions, NOT easy to borrow | 25-100M | 0 | n/a | n/a | n/a | n/a |
| commentary, short, 5 sessions, NOT easy to borrow | 100M-1B | 0 | n/a | n/a | n/a | n/a |
| commentary, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| other, short, same day, NOT easy to borrow | to 10-21 | 8 | -1.51% | 0.77% | 62.5% | -0.43 |
| other, short, same day, NOT easy to borrow | from 10-22 | 12 | 0.19% | -0.94% | 41.7% | -0.51 |
| other, short, same day, NOT easy to borrow | 25-100M | 15 | -0.26% | -0.69% | 46.7% | -0.49 |
| other, short, same day, NOT easy to borrow | 100M-1B | 5 | -1.17% | -0.60% | 60.0% | -0.62 |
| other, short, same day, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |
| other, short, 5 sessions, NOT easy to borrow | to 10-21 | 8 | -1.00% | 4.50% | 87.5% | -0.07 |
| other, short, 5 sessions, NOT easy to borrow | from 10-22 | 12 | 3.61% | 3.19% | 58.3% | 1.43 |
| other, short, 5 sessions, NOT easy to borrow | 25-100M | 15 | 1.68% | 4.43% | 66.7% | 0.13 |
| other, short, 5 sessions, NOT easy to borrow | 100M-1B | 5 | 2.02% | 2.73% | 80.0% | 1.05 |
| other, short, 5 sessions, NOT easy to borrow | >1B | 0 | n/a | n/a | n/a | n/a |

## Appendix: 10 random items for each event type

Fields after the headline: about_company, new_information. Supplier in brackets.


**guidance_raise** (922 items)

* AEIS: Advanced Energy Indus Sees Q3 GAAP EPS $2.13-$2.63 vs $1.96 Est | about True, new True [benzinga]
* CWST: Casella Waste Systems Raises FY2026 Sales Guidance from $2.060B-$2.080B to $2.090B-$2.110B vs $2.072B Est | about True, new True [benzinga]
* BMRN: BioMarin Pharmaceutical Raises FY2026 Adj EPS Guidance from $4.85-$5.05 to $4.90-$5.10 vs $3.64 Est; Raises FY2026 Sales Guidance from $3.825B-$3.925B to $3.875B-$3.925B vs $3.875B Est | about True, new True [benzinga]
* TRMB: Trimble Raises FY2026 Adj EPS Guidance from $3.47-$3.64 to $3.60-$3.70 vs $3.59 Est; Raises FY2026 Sales Guidance from $3.835B-$3.915B to $3.900B-$3.950B vs $3.896B Est | about True, new True [benzinga]
* INFQ: Infleqtion Q2 Earnings: EPS Miss, Revenue Jumps 116%, 2026 Guidance Raised | about True, new True [benzinga]
* RBRK: These Analysts Boost Their Forecasts On Rubrik Following Better-Than-Expected Q2 Results | about True, new True [benzinga]
* SUNB: Sunbelt Rentals Analysts Boost Their Forecasts After Upbeat Q1 Earnings | about True, new True [benzinga]
* AXON: Full Transcript: Axon Enterprise Q2 2026 Earnings Call | about True, new True [benzinga]
* LEVI: These Analysts Revise Their Forecasts On Levi Strauss After Q3 Results | about True, new True [benzinga]
* ELF: e.l.f. Beauty Announces Second Quarter Fiscal 2027 Results | about True, new True [fiscal.ai]

**analyst_upgrade** (449 items)

* EFX: Rothschild &amp; Co Upgrades Equifax to Buy, Raises Price Target to $235 | about True, new True [benzinga]
* FCEL: Top Wall Street Forecasters Revamp FuelCell Energy Expectations Ahead Of Q3 Earnings | about True, new False [benzinga]
* PLXS: Keybanc Upgrades Plexus to Overweight, Announces $300 Price Target | about True, new True [benzinga]
* HUM: Baird Upgrades Humana to Outperform, Raises Price Target to $596 | about True, new True [benzinga]
* BHF: JP Morgan Upgrades Brighthouse Finl to Neutral, Lowers Price Target to $55 | about True, new True [benzinga]
* PLD: Raymond James Upgrades Prologis to Outperform, Announces $163 Price Target | about True, new True [benzinga]
* GS: Goldman Sachs Upgrades CoreWeave to 'Buy' | about False, new True [fiscal.ai]
* PIPR: Piper Sandler Upgrades HF Sinclair to Buy Rating | about False, new True [fiscal.ai]
* FORM: Freedom Capital Markets Upgrades FormFactor to Buy | about True, new True [fiscal.ai]
* ABNB: Rothschild & Co Upgrades Airbnb to Neutral | about True, new True [fiscal.ai]

**contract_win** (829 items)

* CLSK: Cleanspark Reports July Bitcoin Produced Of 586, Down From 614 Month-On-Month | about True, new True [benzinga]
* NBIX: Neurocrine Receives FDA Investigational New Drug Acceptance For NBI-1117567 Phase 2 Alzheimer&#39;s Study, Triggering $10M Payment To Nxera | about True, new True [benzinga]
* AZN: AstraZeneca Announces Completion Of Exclusive License Agreement With Dizal Pharmaceutical For Worldwide Rights To ZEGFROVY For $600M Upfront, Up To $900M In Milestones, Plus Tiered Royalties; US Launc | about True, new True [benzinga]
* DPZ: Domino’s Pizza China Operator&#39;s H1 Growth Driven By Store Expansion | about False, new True [benzinga]
* FLY: Firefly Landed a $100 Million NASA Contract This Month — Here&#39;s What Else Happened | about True, new True [benzinga]
* TTE: Reported Saturday, TotalEnergies-Operated Absheron Full Field Development Reaches Final Investment Decision, Increasing Output To 6 BCMA Gas, 47,000 Barrels Per Day Condensate | about True, new True [benzinga]
* ONDS: Ondas’ Subsidiary Cyberhawk Secures New 3-Yr Agreement, With Option To Extend For Further Two Years, With SSE Plc&#39;s Economically-Regulated Networks Businesses For Provision Of Specialist Drone Ins | about True, new True [benzinga]
* LUNR: NASA Selects IX Joint Venture for Fission Surface Power System Design | about True, new True [fiscal.ai]
* TXT: Bell Textron Receives Order from Global Medical Response for Bell 407GXis | about True, new True [fiscal.ai]
* AXON: Axon Awarded NATO Counter-Drone Framework Contract | about True, new True [fiscal.ai]

**clinical_regulatory_positive** (505 items)

* HAE: Haemonetics Announces 1,623-Patient Study Of VASCADE MVP XL Closure System Showing 92.5% Same-Day Discharge Rate And 1.2% Overall Vascular Complications | about True, new True [benzinga]
* CYTK: Cytokinetics Announces Primary Results From Phase 3 Trial Of Aficamten In Non-Obstructive Hypertrophic Cardiomyopathy To Be Presented August 28 At ESC Congress | about True, new True [benzinga]
* GILD: Gilead’s Trodelvy-Keytruda Combo Gets EU Approval for Metastatic Breast Cancer | about True, new True [benzinga]
* BCRX: BioCryst Announces Approval Of ORLADEYO For Pediatric HAE Patients In Japan | about True, new True [benzinga]
* JNJ: Johnson &amp; Johnson Secures FDA Approval For First Rare Anemia Treatment | about True, new True [benzinga]
* JNJ: Johnson &amp; Johnson Announces CAPLYTA Demonstrates Reduction In Signs, Symptoms Of Acute Manic Episodes Associated With Bipolar I Disorder In Phase 3 Trial | about True, new True [benzinga]
* ABBV: AbbVie Receives European Commission Approval Of RINVOQ For Children With Active Polyarticular Juvenile Idiopathic Arthritis Aged Two And Older | about True, new True [benzinga]
* ITRI: Itron Secures Type 9 Approval for Streetlight Energy Metering in Australia | about True, new True [fiscal.ai]
* INBX: Inhibrx Biosciences Announces Updated Clinical Data for Ozekibart in Ewing Sarcoma | about True, new True [fiscal.ai]
* TSLA: Tesla Receives Regulatory Approval for Assisted Driving in Italy | about True, new True [fiscal.ai]

**buyback_or_dividend_raise** (691 items)

* ENS: EnerSys Board Approves Increase To Quarterly Cash Dividend From $0.26 To $0.2875 Per Share | about True, new True [benzinga]
* ABG: Abacus Global Management Announces $100M Stock Buyback Program | about True, new True [benzinga]
* CHTR: Charter Communications Declares Quarterly Cash Dividend on Series A Cumulative Redeemable Preferred Stock | about True, new True [fiscal.ai]
* UNH: UnitedHealth Group Authorizes Additional 50 Million Share Buyback | about True, new True [fiscal.ai]
* NWL: Newell Brands Declares Quarterly Cash Dividend | about True, new True [fiscal.ai]
* STLD: Steel Dynamics Announces Additional $3.0 Billion Share Repurchase Authorization and Fourth Quarter 2026 Cash Dividend | about True, new True [fiscal.ai]
* OR: OR Royalties Declares Fourth Quarter 2026 Dividend | about True, new True [fiscal.ai]
* BMO: BMO Announces Estimated 2026 Annual Reinvested Distributions for ETFs and Mutual Funds | about True, new True [fiscal.ai]
* COHR: Coherent Corp. Authorizes $2 Billion Share Repurchase Program | about True, new True [fiscal.ai]
* BN: Brookfield Property Partners Declares Quarterly Dividends on Listed Preferred Units | about True, new True [fiscal.ai]

**guidance_cut** (227 items)

* GPK: Graphic Packaging Holding Lowers FY2026 Adj EPS Guidance from $0.75-$1.15 to $0.65-$0.90 vs $0.82 Est; Raises FY2026 Sales Guidance from $8.400B-$8.600B to $8.600B vs $8.605B Est | about True, new True [benzinga]
* KAI: Kadant Sees Q3 GAAP EPS $2.28-$2.38 vs $2.99 Est | about True, new True [benzinga]
* GPN: Global Payments Lowers FY2026 GAAP EPS Guidance from $1.33-$1.42 to $(3.85)-$(3.77) vs $(0.18) Est; Lowers FY2026 Sales Guidance from $13.331B to $13.100B-$13.177B | about True, new True [benzinga]
* GRPN: Groupon Sees Q3 Sales $128.000M-$130.000M vs $131.900M Est | about True, new True [benzinga]
* UPWK: Upwork Lowers FY2026 Adj EPS Guidance from $1.50-$1.55 to $1.38-$1.43 vs $1.55 Est; Lowers FY2026 Sales Guidance from $760.000M-$790.000M to $730.000M-$750.000M vs $776.311M Est | about True, new True [benzinga]
* FLO: FLowers Foods Lowers FY2026 Adj EPS Guidance from $0.80-$0.90 to $0.75-$0.85 vs $0.83 Est; Lowers FY2026 Sales Guidance from $5.163B-$5.267B to $5.070B-$5.142B vs $5.161B Est | about True, new True [benzinga]
* DKS: Stock of the Day: Did the Sellers of DICK’s Sporting Goods Capitulate? | about True, new False [benzinga]
* ADSK: What&#39;s Going On With Autodesk Shares Friday? | about True, new True [benzinga]
* NKE: Nike Sees FY2027 Adj EPS $1.15-$1.35 vs $1.69 Est | about True, new True [benzinga]
* PEP: PepsiCo Admits Its Soda Business Is Falling Behind Rivals | about True, new True [benzinga]

**analyst_downgrade** (462 items)

* NKE: JP Morgan Downgrades Nike to Underweight, Lowers Price Target to $40 | about True, new True [benzinga]
* BBY: Jefferies Downgrades Best Buy Co to Hold, Lowers Price Target to $85 | about True, new True [benzinga]
* CGNX: HSBC Downgrades Cognex to Hold | about True, new True [benzinga]
* TMUS: Wolfe Research Downgrades T-Mobile US to Peer Perform | about True, new True [benzinga]
* CMG: Baird Downgrades Chipotle Mexican Grill to Neutral, Lowers Price Target to $40 | about True, new True [benzinga]
* S: Bernstein Downgrades SentinelOne to Market Perform, Raises Price Target to $25 | about True, new True [benzinga]
* ALGN: Evercore ISI Group Downgrades Align Technology to In-Line, Lowers Price Target to $155 | about True, new True [benzinga]
* COIN: Morgan Stanley Downgrades Coinbase Global to Underweight | about True, new True [fiscal.ai]
* FIVN: Evercore ISI Downgrades Five9 to In Line | about True, new True [fiscal.ai]
* TSLA: Tesla Receives Analyst Downgrade to Sell | about True, new True [fiscal.ai]

**clinical_regulatory_negative** (45 items)

* NVS: Novartis’ Pelacarsen Phase III Lp(a)HORIZON Trial Fails Primary Cardiovascular Endpoint; Lowered Lp(a) Levels But Did Not Reduce CV Events | about True, new True [benzinga]
* NVS: Novartis Reported Earlier, Its Phase III HARBOR Study Evaluating Del-Desiran In People Living With Myotonic Dystrophy Type 1 Did Not Meet Primary Endpoint | about True, new True [benzinga]
* NVO: Novo Provides Update On The Denecimig Biologics License Application  In The US; The FDA Has Informed Novo That The BLA Review Of Denecimig For The Treatment Of Haemophilia A Is Still Ongoing; The FDA  | about True, new True [benzinga]
* AZN: AstraZeneca Says Rare Disease Drug Shows Improvements in Inherited Bone Disorder Despite Missing Key Trial Goal | about True, new True [benzinga]
* SNDX: Syndax Says Phase 2 Trial Of Axatilimab In Idiopathic Pulmonary Fibrosis Missed Primary Endpoint, Halts IPF Development | about True, new True [benzinga]
* NVS: Novartis Phase III ORION-4 Trial of Pelacarsen Misses Primary Endpoint | about True, new True [fiscal.ai]
* IONS: Novartis Discontinues Development of Pelacarsen for Atherosclerotic Cardiovascular Disease | about False, new True [fiscal.ai]
* NVO: FDA Requires GLP-1 Label Updates Regarding Potential Vision Loss Risk | about True, new True [fiscal.ai]
* LLY: FDA Requires Safety Label Updates for GLP-1 Medications | about True, new True [fiscal.ai]
* NVO: Danish Health Authorities Address Patient Eye Injuries Linked to Novo Nordisk Medication | about True, new True [fiscal.ai]

**offering_or_dilution** (470 items)

* SO: Southern Company Announces Private Placements Of $650M Of Convertible Senior Notes Due 2027 And $1.5B Of Convertible Senior Notes Due 2029 | about True, new True [benzinga]
* SHO: Sunstone Hotel Investors Enters $300M Equity Distribution Agreement With Sales Agents On Aug 10, 2026 | about True, new True [benzinga]
* GME: GameStop Changes $1.4B Debt Exchange To Mix Of Stock And Cash | about True, new True [benzinga]
* IRON: Disc Medicine Announces Proposed $350M Public Offering Of Common Stock And Pre-Funded Warrants | about True, new True [benzinga]
* IBP: Installed Building Products Successfully Closes Incremental Term Loan B Facility | about True, new True [fiscal.ai]
* CM: CIBC World Markets Inc. Acts as Lead Agent for Fairfax Financial Holdings Senior Notes Offering | about False, new True [fiscal.ai]
* EPR: EPR Properties Prices $500 Million Convertible Senior Notes Offering | about True, new True [fiscal.ai]
* FCX: Freeport-McMoRan's Indonesian Joint Venture Announces Planned Notes Offering | about True, new True [fiscal.ai]
* MFC: Manulife Financial Corporation Announces Subordinated Debenture Offering | about True, new True [fiscal.ai]
* BNS: Scotiabank Co-Leads Manulife Financial Corporation $750 Million Debenture Offering | about False, new True [fiscal.ai]

**legal_or_investigation** (690 items)

* TWST: Twist Bioscience Stock Resilient Despite Scorpion Capital Short Report | about True, new True [benzinga]
* DPZ: Texas Regulatory Update Regarding Marketplace Tax Treatment | about True, new True [fiscal.ai]
* NSC: Norfolk Southern Train Derails in Altoona, Pennsylvania | about True, new True [fiscal.ai]
* DG: Shareholder Rights Law Firms Investigate Dollar General Following FTC Pricing Lawsuit | about True, new True [fiscal.ai]
* BSX: Bronstein, Gewirtz & Grossman, LLC Announces Investigation into Boston Scientific Corporation | about True, new True [fiscal.ai]
* NVDA: Reports of NVIDIA H200 Chips Found at Chinese University | about True, new True [fiscal.ai]
* UNP: NTSB Releases Preliminary Report on Union Pacific Derailment in Kansas | about True, new True [fiscal.ai]
* OLN: Olin Corporation Files Opposition to Proposed Rail Merger | about True, new True [fiscal.ai]
* CVE: Kehewin Cree Nation Opposes Pathways CO₂ Transportation Network and Storage Hub Project | about True, new True [fiscal.ai]
* JNJ: U.S. Court Grants Janssen Preliminary Injunction Against Alvotech's Biosimilar AVT05 | about True, new True [fiscal.ai]

**earnings_results** (2,956 items)

* ALB: Albemarle Q2 Adj. EPS $3.75 Beats $3.24 Estimate, Sales $1.743B Beat $1.603B Estimate | about True, new True [benzinga]
* INSM: Insmed Q2 EPS $(0.06) Beats $(0.73) Estimate, Sales $425.486M Beat $392.836M Estimate | about True, new True [benzinga]
* KSS: Kohl&#39;s Q2 Comparable Sales Decreased 0.9% | about True, new True [benzinga]
* MFC: Manulife Financial Q2 2026 Earnings Call Transcript | about True, new True [benzinga]
* SEI: Solaris Energy Q2 2026 Earnings Call Transcript | about True, new True [benzinga]
* PNC: PNC Finl Servs Gr Q3 Adj. EPS $5.09 Beats $4.92 Estimate, Sales $6.562B Miss $6.610B Estimate | about True, new True [benzinga]
* DHT: DHT Holdings, Inc. to Announce Third Quarter 2026 Results on November 9, 2026 | about True, new True [fiscal.ai]
* FMS: Fresenius Medical Care Reports Third Quarter 2026 Results and Narrows Full-Year Outlook | about True, new True [fiscal.ai]
* UTHR: United Therapeutics Reports Third Quarter 2026 Financial Results | about True, new True [fiscal.ai]
* HUT: Hut 8 Corp. Reports Third Quarter 2026 Financial Results | about True, new True [fiscal.ai]

**guidance_other** (765 items)

* CLX: Clorox Sees FY2027 GAAP EPS $5.41-$5.71 | about True, new True [benzinga]
* PTON: Peloton Interactive Sees Q1 Sales $545.000M-$565.000M vs $562.569M Est | about True, new True [benzinga]
* CRWV: CoreWeave Says Data Center Moratoriums Won’t Stop AI Expansion: ‘They Are Going to Impact Where This Infrastructure Gets Built’ | about True, new True [benzinga]
* DKS: DICK&#39;S Maintains 2026 Comp Sales Growth Outlook At 2.5%-4%, Cuts Foot Locker Forecast To Negative 2%-0% | about True, new True [benzinga]
* FPS: Conference Call:
Forgent Power Solutions Sees Q1 Sales $445.000M-$465.000M vs $456.715M Est | about True, new True [benzinga]
* GEV: GE Vernova Prepares for Q3 2026 Earnings Release | about True, new True [fiscal.ai]
* WEC: WEC Energy Group Announces $47.5 Billion Capital Investment Plan | about True, new True [fiscal.ai]
* NAT: Natac Updates 2026 Financial Guidance and Reports Growth | about True, new True [fiscal.ai]
* FOUR: 4imprint Group plc Provides Trading Update for the First Ten Months of 2026 | about True, new True [fiscal.ai]
* XEL: Xcel Energy Issues 2027 Earnings Guidance and Outlines Multi-Year Capital Plan | about True, new True [fiscal.ai]

**analyst_target_raise** (3,120 items)

* ABNB: UBS Maintains Neutral on Airbnb, Raises Price Target to $172 | about True, new True [benzinga]
* FIVN: Barclays Maintains Overweight on Five9, Raises Price Target to $34 | about True, new True [benzinga]
* SEI: Barclays Maintains Overweight on Solaris Energy Infr, Raises Price Target to $90 | about True, new True [benzinga]
* KIM: Citigroup Maintains Neutral on Kimco Realty, Raises Price Target to $26 | about True, new True [benzinga]
* NTSK: Keybanc Maintains Overweight on Netskope, Raises Price Target to $17.5 | about True, new True [benzinga]
* TWLO: BTIG Maintains Buy on Twilio, Raises Price Target to $315 | about True, new True [benzinga]
* MEDP: Barclays Maintains Medpace Holdings With Hold Rating, Raises Target Price to $675 | about True, new True [fiscal.ai]
* THRM: Gentherm Inc. 12-Month Price Target Adjusted by Analysts | about True, new True [fiscal.ai]
* COIN: Keefe, Bruyette & Woods Adjusts Price Target on Coinbase Global to $237 From $221 | about True, new True [fiscal.ai]
* EW: TD Cowen Updates Analyst Coverage on Edwards Lifesciences | about True, new True [fiscal.ai]

**analyst_target_cut** (2,164 items)

* RXO: Citigroup Maintains Neutral on RXO, Lowers Price Target to $23 | about True, new True [benzinga]
* PARR: TD Cowen Maintains Buy on Par Pacific Hldgs, Lowers Price Target to $95 | about True, new True [benzinga]
* LRCX: Mizuho Maintains Outperform on Lam Research, Lowers Price Target to $365 | about True, new True [benzinga]
* RH: Baird Maintains Neutral on RH, Lowers Price Target to $160 | about True, new True [benzinga]
* CFG: Morgan Stanley Maintains Overweight on Citizens Financial Group, Lowers Price Target to $89 | about True, new True [benzinga]
* MTN: Stifel Maintains Buy on Vail Resorts, Lowers Price Target to $157 | about True, new True [benzinga]
* MDB: Stephens &amp; Co. Maintains Equal-Weight on MongoDB, Lowers Price Target to $372 | about True, new True [benzinga]
* JBHT: Susquehanna Maintains Positive on JB Hunt Transport Servs, Lowers Price Target to $305 | about True, new True [benzinga]
* DPZ: StoneX Maintains Buy on Domino&#39;s Pizza, Lowers Price Target to $400 | about True, new True [benzinga]
* EROC: BofA Securities Adjusts Price Target on ERock, Inc. | about True, new True [fiscal.ai]

**analyst_initiation** (1,564 items)

* UBER: Rosenblatt Initiates Coverage On Uber Technologies with Buy Rating, Announces Price Target of $100 | about True, new True [benzinga]
* GTLB: Cantor Fitzgerald Reiterates Neutral on GitLab, Maintains $50 Price Target | about True, new False [benzinga]
* MDB: Evercore ISI Group Reiterates Outperform on MongoDB, Maintains $525 Price Target | about True, new False [benzinga]
* VST: Bernstein Reiterates Outperform on Vistra, Maintains $181 Price Target | about True, new False [benzinga]
* VRT: BMO Capital Initiates Coverage On Vertiv Holdings with Outperform Rating, Announces Price Target of $329 | about True, new True [benzinga]
* CNX: Scotiabank Initiates Coverage On CNX Resources with Sector Perform Rating, Announces Price Target of $34 | about True, new True [benzinga]
* EQIX: Guggenheim Reiterates Buy on Equinix, Maintains $1235 Price Target | about True, new False [benzinga]
* INCY: Piper Sandler Maintains Buy Rating and $130 Price Target on Incyte | about True, new False [fiscal.ai]
* AIR: Bernstein Research Maintains Outperform Rating on Airbus | about True, new False [fiscal.ai]
* FIS: Citizens Initiates Coverage on Fidelity National Information Services with Market Perform Rating | about True, new True [fiscal.ai]

**mna_target** (228 items)

* UUUU: Energy Fuels Announces Australian Strategic Materials Shareholders Approve Acquisition With 98.23% Of Votes Cast For Share Scheme; Closing Expected August 28 | about True, new True [benzinga]
* DJT: Trump Media &amp; Technology Group, TAE Technologies Submit Form S-4 With SEC For Proposed Business Combination | about True, new True [benzinga]
* CRWD: CrowdStrike Advises Shareholders To Not Tender Their Shares In Response To Tutanota’s $260/Share Offer For Up To 500,000 Shares | about True, new True [benzinga]
* JNJ: Johnson & Johnson Orthopedics Merger Talks with Smith & Nephew Collapse | about True, new True [fiscal.ai]
* CG: Galp Energia Terminates Downstream Merger Negotiations with Moeve | about True, new True [fiscal.ai]
* EL: Czech Billionaire Proposes Acquisition of Delfin, EssilorLuxottica's Largest Shareholder | about False, new True [fiscal.ai]
* ARES: MidCap Financial Investment Corporation Cancels Earnings Call Due to Pending Merger with Ares Capital | about False, new True [fiscal.ai]
* SHLS: Shoals Technologies Group and ARRAY Technologies Announce Definitive Merger Agreement | about True, new True [fiscal.ai]
* BX: Blackstone Submits Revised Bid for IDP Education | about False, new True [fiscal.ai]
* TRMD: TORM plc Rejects Unsolicited Combination Proposals from Hafnia Limited | about True, new True [fiscal.ai]

**mna_acquirer** (604 items)

* HTO: Reported Earlier, H2O America Receives Regulatory Approval For Texas Water Company&#39;s Acquisition Of Quadvest Assets, Closing Expected October 1, 2026 | about True, new False [benzinga]
* CRK: Comstock Resources Inks Letter Of Intent With State Oil Company Of Azerbaijan To Sell 20% Some Non-Operated Working Stake In Its Legacy Haynesville Upstream Assets, Western Haynesville Upstream Assets | about True, new True [benzinga]
* AIR: &#39;AAR to Pay $1.8 Billion for Stake in Aircraft-Maintenance Company&#39; - Wall Street Journal | about True, new True [benzinga]
* CG: Carlyle Group&#39;s AI And Data Portfolio Company Adastra Acquires Poland-Based Infinite Services, An Enterprise Data And AI Company; Terms Not Disclosed | about False, new True [benzinga]
* A: Agilent Announces Deal To Acquire Digital Pathology Software Firm Proscia For $240M Cash, Up To $30M In Milestones | about True, new True [benzinga]
* LTC: LTC Properties Announces $52 Million Acquisition of Pennsylvania Seniors Housing Community | about True, new True [fiscal.ai]
* AEM: Vizsla Copper Completes Acquisition of Delta and Helm Bay Projects from Agnico Eagle | about False, new True [fiscal.ai]
* BMI: Badger Meter Acquires 37South | about True, new True [fiscal.ai]
* FLS: FLSmidth to Acquire Crushing Equipment Africa (CE Africa) | about True, new True [fiscal.ai]
* FIVN: Five9 Completes Acquisition of Level AI | about True, new True [fiscal.ai]

**partnership_or_product** (3,890 items)

* TOST: Toast Expands Integration With Google To Enable Agentic Food Ordering Via Ask Maps, Bringing Restaurant Menus And Ordering Directly Into Conversational AI On Google Maps | about True, new True [benzinga]
* MCHP: Microchip Technology Expands Its 10BASE-T1S Portfolio With Roll Out Of LAN8679, LAN8680 10BASE‑T1S PMD Transceivers | about True, new True [benzinga]
* ADSK: Autodesk Integrates CrowdStrike Falcon Guardian for AI Agent Security | about True, new True [fiscal.ai]
* NOK: Nokia Showcases Connected Mobility Technologies at 5GAA Event | about True, new True [fiscal.ai]
* UNH: UnitedHealth Group Files Trademark Application for "HPN" | about True, new True [fiscal.ai]
* KLAR: Klarna Expands Partnership With Mollie to Bring Enhanced Capabilities to European Merchants | about True, new True [fiscal.ai]
* FITB: NFS Capital Closes $250 Million Warehouse Credit Facility with Fifth Third Bank | about False, new True [fiscal.ai]
* SOLS: Solstice Advanced Materials Reaches Key Development Milestone for Next-Generation Foam Blowing Agent | about True, new True [fiscal.ai]
* BR: Broadridge Releases 'AI in the Real World 2026' Report | about True, new True [fiscal.ai]
* FISV: Fiserv Releases Research on Small Business Banking Trends | about True, new True [fiscal.ai]

**management_change** (714 items)

* CTAS: Cintas Separates President, CEO Role; Appoints COO Jim Rozakis As President, Effective Aug. 1; Todd Schneider To Remain CEO | about True, new True [benzinga]
* CRM: &#39;Marc Benioff Gets A New Operating Chief, As Salesforce Promotes Miguel Milano&#39; - CNBC | about True, new True [benzinga]
* COP: ConocoPhillips Appoints Andy O’Brien As CEO, Effective September 1; Ryan Lance To Become Executive Chair | about True, new True [benzinga]
* EBAY: eBay Announces Workforce Reduction of 1,000 Employees | about True, new True [fiscal.ai]
* DINO: HF Sinclair Appoints Steve Ledbetter as CEO and President | about False, new True [fiscal.ai]
* QDEL: QuidelOrtho Launches Restructuring Program and Eliminates COO Role | about True, new True [fiscal.ai]
* MSTR: Strategy Inc CFO Andrew Kang to Step Down | about True, new True [fiscal.ai]
* FSK: Barbara Adams, Director of FS KKR Capital Corp., Elected to FHLBank Pittsburgh Board | about True, new True [fiscal.ai]
* SPGI: Ari Davies Departs S&P Global Market Intelligence to Join Rose & Company | about True, new True [fiscal.ai]
* INVH: Invitation Homes Announces Addition of M. Colin Connolly to Board of Directors | about True, new True [fiscal.ai]

**holder_transaction** (784 items)

* SPCX: Elon Musk Reports 48.4% Passive Stake In Spacex As Of June 30 | about True, new True [benzinga]
* CIFR: Cipher Digital (CIFR) Stock Trending After Hours: Here&#39;s Why | about True, new True [benzinga]
* QCOM: Alphabet Discloses $548 Million Stake in Qualcomm | about False, new True [fiscal.ai]
* MORN: Morningstar Insider Sells Shares Worth $5.39 Million | about True, new True [fiscal.ai]
* LYV: Live Nation Entertainment CEO Michael Rapino Sells $35.4 Million in Shares | about True, new True [fiscal.ai]
* BSY: Director Keith A. Bentley Sells 100,000 Shares of Bentley Systems | about True, new True [fiscal.ai]
* GD: Hancock Prospecting Acquires Stake in General Dynamics | about True, new True [fiscal.ai]
* GM: GM Officer Paul Jacobson Files Notice to Sell 75,000 Shares | about True, new True [fiscal.ai]
* SNDK: SanDisk Chief Accounting Officer Discloses Stock Sale in SEC Filing | about True, new True [fiscal.ai]
* GOLD: 10% Shareholder of Gold.com, Inc. Acquires $5.75 Million in Common Stock | about True, new True [fiscal.ai]

**commentary** (2,419 items)

* SPCX: SpaceX Bulls Pile Into $111 Calls Ahead of 911 Million-Share Unlock: Here&#39;s What to Know | about True, new False [benzinga]
* AEM: Here&#39;s How Much $1000 Invested In Agnico Eagle Mines 5 Years Ago Would Be Worth Today | about True, new False [benzinga]
* OVV: Here&#39;s How Much $1000 Invested In Ovintiv 5 Years Ago Would Be Worth Today | about True, new False [benzinga]
* F: US-Canada Talks Fell Through After Howard Lutnick Intervention: Report | about False, new True [benzinga]
* TTWO: &#39;Grand Theft Auto 6 preview signals blockbuster demand, analysts say&#39; - CNBC | about True, new False [benzinga]
* NVDA: Nvidia in Focus as Musk, Altman and Amodei Call for AI Slowdown | about True, new False [benzinga]
* NVDA: NVIDIA CEO Huang Says We Have To Build Technologies Safely And Responsibly; All Companies Are AI Companies | about True, new False [benzinga]
* COGT: $1000 Invested In Cogent Biosciences 5 Years Ago Would Be Worth This Much Today | about True, new False [benzinga]
* ADI: Exploring The Competitive Space: Analog Devices Versus Industry Peers In Semiconductors &amp; Semiconductor Equipment | about True, new False [benzinga]
* SBUX: Starbucks CEO Discusses Potential Multi-Brand Strategy | about True, new False [fiscal.ai]

**other** (1,324 items)

* SPY: &#39;Trump Administration Considers Order on Autism and Vaccines&#39; - Bloomberg | about False, new True [benzinga]
* FISV: Fiserv Announces Participation in Citi's 15th Annual FinTech Conference | about True, new True [fiscal.ai]
* AMZN: Amazon Arranges $80 Billion Supplier Financing Credit Line | about True, new True [fiscal.ai]
* KR: Kroger Announces Third Quarter 2026 Earnings Conference Call | about True, new True [fiscal.ai]
* VYX: NCR Voyix to Present at Upcoming Investor Conferences | about True, new True [fiscal.ai]
* AIR: Clean Air Metals Inc. Executes 1-for-10 Reverse Stock Split | about True, new True [fiscal.ai]
* MGM: MGM Resorts and BetMGM Sever Ties with National Council on Problem Gambling | about True, new True [fiscal.ai]
* AJG: Arthur J. Gallagher & Co. Announces Investor Meeting | about True, new True [fiscal.ai]
* MPC: Marathon Petroleum Joins Coalition Opposing Union Pacific-Norfolk Southern Merger | about True, new True [fiscal.ai]
* CF: Canaccord Genuity Capital Markets Corp. Acts as Lead Agent for Brunswick Exploration Private Placement | about False, new True [fiscal.ai]

**invalid** (0 items)


## Limits

From section 8 of the spec:

* Four months of news from two suppliers.
* The check period is the new supplier (fiscal.ai) only.
* The new supplier's items arrive in half hourly batches, so some items stamped before 09:25 were published much earlier.
* Today's names and today's easy to borrow flag.
* No dividends in the returns.
* Labels come from one model at one prompt.

Further points:

* The gate for cut forecasts passed narrowly (85.4 percent against 85 needed, 82 of 96). The misses are headlines that raise one figure and lower another, which the model mostly labelled `guidance_other`.
* fiscal.ai sometimes attaches a ticker to a different company with similar letters (for example ADP on an item about Adelphi Metals). The `about_company` field is the only guard against this, and it cannot catch every case.
* The suppliers differ in what they carry: fiscal.ai has far more partnership, legal, holder and dividend items and far fewer cut forecasts (42 against 185). The same label is therefore not the same mix of events in the two periods.
* Reading choices: markup is removed from the summary as well as the body, the headline is shown as stored; an item received at exactly 16:00:00 or 09:25:00 New York is outside the window, and on the early close day the window still starts at 16:00; the short reference draws random names from easy to borrow names only; random names are drawn with replacement from names liquid on the session that have both prices.
* The part of the run in market hours on 2026-12-08 was outside the spec's window, by Ian's permission (see the labelling run).
