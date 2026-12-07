# Movers and news timing (study M) and scorecard (study S): review, 2026-12-07

Spec: `design_news-timing-and-scorecard-spec-2026-12-07.md`. Script `ops/tools/research/newsm.py`, tests `tests/unit/test_newsm.py`, results in `/home/trader/research/newsm/`. Research only: SELECT on a read only connection, price files on disk, 35 small requests to the Alpaca news API for the feed check. Nothing in `src/` or `config/`, no migration, no service touched, no order, no model call. Run on 2026-12-07 between 17:15 and 17:27 CT (the build itself took about one minute), detached, lowest priority.

## Read this first: the news feed changed supplier on 2026-10-21

This was not known before the study and it changes how every news figure after that date must be read.

* The feed the journal calls `alpaca_benzinga` delivered Benzinga items until 2026-10-21. From 2026-10-22 on, every item comes from a supplier named `fiscal.ai`. Benzinga items stopped completely (last one 2026-10-21).
* Benzinga items reached us a fraction of a second after publication. The `fiscal.ai` items arrive in batches about every 30 minutes, at 2 to 5 minutes past the hour and half hour. Their own publication time is also on the half hour, so the true time of the news is not known.
* The content is different. The new items are mostly company press releases and analyst rating notes. Benzinga's "why is the stock moving" headlines are gone: 989 in October, 6 in November.
* The silence table shows it: a silence is recorded when nothing arrives for 5 minutes, so since the change almost the whole session counts as silent (7,135 minutes inside market hours in November against 735 in August).
* Consequence for this study: discovery is 56 sessions of Benzinga and 8 of the new supplier; the check period is entirely the new supplier. The two periods do not measure the same feed.
* Consequence for the live system: since 2026-10-22 the news lane and triage receive news up to 30 minutes late, in batches. Nothing in the repo or the notes records this change. It should go to the design chat as a finding of its own.

## Feed check (section 1.2 of the spec)

Wednesday 2026-11-18, whole New York day. The API lists 1,699 items; the journal holds all 1,699. In the API only: 0. In the journal only: 0. So nothing is missing (0 percent, against the 5 percent alarm level). All 1,699 carry the source name `fiscal.ai`; none is Benzinga. 11 silences were recorded that day, 339 minutes in all, which is the batch pattern above and not a loss of items.

Housekeeping: the SEC study files were copied (not moved) to `/home/trader/research/sec/` (659 MB, identical to the source).

## Verdict per cell (study M, part 2)

No cell passes. The list of passed cells is frozen as empty in `ops/tools/research/newsm_passed.json` (commit b2924df).

| Cell | Verdict in plain words |
|---|---|
| 1. Buy a stock that is up 4 percent with news, sell near the close | Fail. Level with zero in discovery (mean 0.00 percent, median below zero) and no better than the same trade without news. |
| 2. Short a stock that is down 4 percent with news, cover near the close | Fail. Slightly negative in discovery and in check. |
| 3. Buy an up move with news, hold five sessions | Fail. Loses about 0.9 percent against SPY in discovery, the same as without news. |
| 4. Short a down move with news, hold five sessions | Fail. Small gain in discovery with no statistical weight (t 0.04), worse than the same trade without news, and a loss of 1.9 percent in check. |
| 5. Buy a stock that is down 4 percent without news, sell near the close | Fail. Loses about 0.25 percent in discovery. |
| 6. Short a stock that is up 4 percent without news, cover near the close | Fail. Loses about 0.25 percent in discovery and 0.35 in check. |
| 7. Buy a down move without news, hold five sessions | Fail. Loses 1.26 percent in discovery. The gain in check (2.2 percent) is the November rebound and the same trade with news gained too. |
| 8. Short an up move without news, hold five sessions | Fail. Gain of about 0.5 percent in discovery but t of 1.9 against the 3.0 required, no better than the same trade with news, and a loss in check. |

The plain reading: on these five months, whether a 4 percent move came with a news item or without one makes no measurable difference to what the stock does next, the same day or over five sessions. Line 4 of the pass mark (the news group must beat the other group) fails in all eight cells, with t between -1.5 and +0.7.

The short legs on names that are not easy to borrow show the usual large paper gains on a few hundred trades. They cannot be shorted, as in every earlier study.

## What part 1 says (description)

* 11,255 liquid stock days closed 5 percent or more away from SPY (7,535 discovery, 3,720 check).
* On 27 percent of them in discovery and 31 percent in check a real news item had arrived before the open (class A). On about 1 to 2 percent it arrived in the session before the move (class B). So news that comes in the session ahead of the move is rare: 167 days in four months.
* On 46 percent of days in discovery and 59 percent in check there was no item at all for the stock (class E). In the larger stocks (above 1 billion a day) that falls to 17 percent in discovery.
* 58 percent of these moves had reached half their size by the close of the first 30 minute bar. On class A days the median stock had done 39 percent of its move at the open.
* On class A and B days triage escalated the earliest item on about a third of days, discarded it on 44 to 50 percent, and no order followed in any case. An analyst thesis exists for about 11 percent.
* With SEC 8-K and 6-K filings in place of the news feed, 14 percent of days have a filing before the open and almost none have one in the session before the move.
* The appendix shows what the class B "news first" days look like when read by a person: most of the items are analyst price target notes, routine press releases or, in a few cases, mover headlines that the spec's patterns do not catch (for example "Moderna Stock Climbs Tuesday: What's Going On?"). Very few are news that explains the move.

## What the scorecard says (description, nothing selected)

* **S1 recall.** Triage escalates the earliest item on 52 percent of the large move days when the headline is an earnings headline, 68 percent for M&A, 74 percent for offerings, but 18 percent for "other" and 21 percent for analyst ratings. It escalates less in the largest stocks (19 percent).
* **S1 precision.** 19.6 percent of escalated items on liquid names were followed by a 5 percent move against SPY by the close of the next session, against 11.0 percent of discarded items. Triage does sort: the best rows are earnings (36.7 percent against 16.6), offerings, guidance (29.4 against 8.6), items received after the close (28.1 against 11.1) and the smallest liquidity tier (28.3 against 14.4). It tells nothing about direction.
* **S2 analyst direction.** No period shows the analyst right on both sides. In each of the two middle periods one side looks good and the other bad, and the sides swap between the periods (up calls wrong and down calls right from 08-22 to 10-04, the opposite from 10-05 to 11-01), which is what the market's own direction would produce. From 11-02 both sides are near 50 percent.
* **S3 vetoes.** Almost every veto reason has a mean and median near zero after cost at 30 minutes, 2 hours and the close. The would trade rows of the extended hours shadow are negative at all three (680 rows). The only row that is positive throughout is the fade shadow's would trade (57 rows, about +0.6 to +0.8 percent), too few to mean anything. These figures are not against SPY, because the table does not hold SPY.

**Candidates for forward scoring (at most three, as the spec allows, each with its row):**

1. Escalated earnings headlines on liquid names: 36.7 percent followed by a 5 percent move against 16.6 for discarded ones (S1 precision, "Headline class: earnings").
2. Escalated items received between 16:00 and 20:00: 28.1 percent against 11.1 (S1 precision, "Session part: 16:00-20:00").
3. Escalated items on the 25 to 100 million tier: 28.3 percent against 14.4 (S1 precision, "Tier: 25-100M").

All three are about the size of the move, not its direction, and all three must be scored on the new supplier's feed, which is the only one we now receive.

## How the spec was read where it left room

Every one of these was fixed before any result was looked at. None changes a threshold, window, exit or pass mark.

* **Early close on 2026-11-27.** The session ended at 13:00 New York. The files hold after hours prints up to 15:30 on that day; they were removed. So no 15:30 bar exists and the `day` exit cannot be made on that session: the day cells have 18 check sessions, the 5d cells 19. 231 check signals have no day exit for this reason.
* **Silences never closed.** Four rows of the silence table have no end time. They are treated as ending when they were detected.
* **Day's move in part 1.** The population is chosen on the move against SPY. Gap share, the move bar and the share still to come use the stock's own move from its previous close, as the spec words them. If no bar close reaches half the move, the last bar is the move bar.
* **Class D** is "no real news and at least one mover headline"; class E is "no item".
* **Triage outcome** is the first triage decision for the item. Analyst thesis, gate decision and order are matched on item and ticker.
* **Part 2 entry.** The next bar of the same session in the name's file. 45 signals had no later bar that session and were dropped.
* **"Winners"** is the share of trades with a plain return above zero after cost.
* **S1 precision.** The move is measured from the last price before receipt (the previous close for items outside the session; the close of the last completed 30 minute bar, or the open if none, for items in the session) to the close of the first session that opens after receipt, against SPY over the same span, either direction. Items from the session of 2026-08-03 to 2026-11-27, escalated or discarded, not mover headlines.
* **S2.** Entries from 2026-08-03 only (section 0 of the spec forbids earlier prices). "Right" is before cost; mean excess is after 0.10 percent. Periods by the date of the thesis.
* **S3.** Rows with a recorded price at the veto; direction as recorded.
* **Added description, not in the spec:** the count of day classes before and after the supplier change (below). No trade figure was split this way.

| Sessions | Days | A | B | C | D | E |
|---|---|---|---|---|---|---|
| Discovery to 10-20, Benzinga (56 sessions) | 6,135 | 26.1% | 0.8% | 12.4% | 17.0% | 43.7% |
| Discovery 10-21 to 10-30, new supplier (8 sessions) | 1,400 | 30.0% | 2.7% | 9.3% | 0.0% | 58.0% |
| Check, new supplier (19 sessions) | 3,720 | 30.6% | 2.2% | 8.2% | 0.0% | 59.0% |

## Limits

* Five months of news, four of them used, and two different suppliers inside them.
* Today's names only: stocks delisted since August are missing.
* Today's easy to borrow flag, not the flag on the day.
* Entry on 30 minute bars: the earliest entry is up to 30 minutes after the signal, and receipt times of the new supplier are themselves up to 30 minutes late.
* No dividends in the returns. Bars are regular session only.
* 5,781 of 118,952 feed items in the window were removed as mover headlines. The patterns are the spec's and miss some mover headlines (see the appendix).
* The mover headline count in check is zero because the new supplier does not write them, so class D is empty there.
* Triage and the analyst changed prompt and model during the period (facts document, section B4).
* All of this lies inside 2025 and 2026. Under the forward lock approved with the spec, proof can only come from news received after today.

## How it was run

    cd /opt/pipeline; set -a; source /etc/pipeline/pipeline.env; set +a; O=/home/trader/research/newsm
    .venv/bin/python ops/tools/research/newsm.py feedcheck $O
    nohup setsid nice -n 19 .venv/bin/python ops/tools/research/newsm.py build $O > $O/build.log 2>&1 &
    nice -n 19 .venv/bin/python ops/tools/research/newsm.py scorecard $O
    nice -n 19 .venv/bin/python ops/tools/research/newsm.py report $O ops/tools/research/newsm_passed.json

Unit tests: 15 in `tests/unit/test_newsm.py` (30 headlines, class rule, part 2 against a slow bar by bar simulation, no bar after the exit, no trade outside discovery and check, early close). Whole unit set: 1,165 pass.

## The tables

Excess is the trade's return after 0.10 percent cost minus SPY over the same span, signed by the side. t is on one mean per session. Tiers are by 20 day average dollar volume.

### Build counts

| Item | Count |
|---|---|
| news_items | 118,952 |
| mover_items | 5,781 |
| liquid_days | 143,553 |
| liquid_names | 1,986 |
| days in the part 1 population | 11,255 |
| part 2 signals | 26,104 |


### M1.1 Class of the day (Benzinga)

| Group | Days | A | B | C | D | E |
|---|---|---|---|---|---|---|
| Discovery, all | 7,535 | 2,024 (26.9%) | 86 (1.1%) | 890 (11.8%) | 1,044 (13.9%) | 3,491 (46.3%) |
| Discovery, up | 3,906 | 1,061 (27.2%) | 56 (1.4%) | 493 (12.6%) | 533 (13.6%) | 1,763 (45.1%) |
| Discovery, down | 3,629 | 963 (26.5%) | 30 (0.8%) | 397 (10.9%) | 511 (14.1%) | 1,728 (47.6%) |
| Discovery, 25-100M | 3,697 | 777 (21.0%) | 28 (0.8%) | 234 (6.3%) | 468 (12.7%) | 2,190 (59.2%) |
| Discovery, 100M-1B | 3,265 | 951 (29.1%) | 50 (1.5%) | 528 (16.2%) | 534 (16.4%) | 1,202 (36.8%) |
| Discovery, >1B | 573 | 296 (51.7%) | 8 (1.4%) | 128 (22.3%) | 42 (7.3%) | 99 (17.3%) |
| Discovery, up, 25-100M | 1,875 | 398 (21.2%) | 19 (1.0%) | 131 (7.0%) | 247 (13.2%) | 1,080 (57.6%) |
| Discovery, up, 100M-1B | 1,740 | 510 (29.3%) | 30 (1.7%) | 287 (16.5%) | 270 (15.5%) | 643 (37.0%) |
| Discovery, up, >1B | 291 | 153 (52.6%) | 7 (2.4%) | 75 (25.8%) | 16 (5.5%) | 40 (13.7%) |
| Discovery, down, 25-100M | 1,822 | 379 (20.8%) | 9 (0.5%) | 103 (5.7%) | 221 (12.1%) | 1,110 (60.9%) |
| Discovery, down, 100M-1B | 1,525 | 441 (28.9%) | 20 (1.3%) | 241 (15.8%) | 264 (17.3%) | 559 (36.7%) |
| Discovery, down, >1B | 282 | 143 (50.7%) | 1 (0.4%) | 53 (18.8%) | 26 (9.2%) | 59 (20.9%) |
| Check, all | 3,720 | 1,139 (30.6%) | 81 (2.2%) | 304 (8.2%) | 0 (0.0%) | 2,196 (59.0%) |
| Check, up | 1,894 | 586 (30.9%) | 38 (2.0%) | 159 (8.4%) | 0 (0.0%) | 1,111 (58.7%) |
| Check, down | 1,826 | 553 (30.3%) | 43 (2.4%) | 145 (7.9%) | 0 (0.0%) | 1,085 (59.4%) |
| Check, 25-100M | 1,762 | 484 (27.5%) | 26 (1.5%) | 103 (5.8%) | 0 (0.0%) | 1,149 (65.2%) |
| Check, 100M-1B | 1,628 | 493 (30.3%) | 52 (3.2%) | 154 (9.5%) | 0 (0.0%) | 929 (57.1%) |
| Check, >1B | 330 | 162 (49.1%) | 3 (0.9%) | 47 (14.2%) | 0 (0.0%) | 118 (35.8%) |
| Check, up, 25-100M | 943 | 249 (26.4%) | 15 (1.6%) | 67 (7.1%) | 0 (0.0%) | 612 (64.9%) |
| Check, up, 100M-1B | 814 | 263 (32.3%) | 22 (2.7%) | 71 (8.7%) | 0 (0.0%) | 458 (56.3%) |
| Check, up, >1B | 137 | 74 (54.0%) | 1 (0.7%) | 21 (15.3%) | 0 (0.0%) | 41 (29.9%) |
| Check, down, 25-100M | 819 | 235 (28.7%) | 11 (1.3%) | 36 (4.4%) | 0 (0.0%) | 537 (65.6%) |
| Check, down, 100M-1B | 814 | 230 (28.3%) | 30 (3.7%) | 83 (10.2%) | 0 (0.0%) | 471 (57.9%) |
| Check, down, >1B | 193 | 88 (45.6%) | 2 (1.0%) | 26 (13.5%) | 0 (0.0%) | 77 (39.9%) |


### M1.2 Classes A and B: what triage did with the earliest item

| Group | Days | ESCALATE | DISCARD | SUPPRESS | never sent | analyst thesis | gate decision | order |
|---|---|---|---|---|---|---|---|---|
| Discovery, all | 2,110 | 31.5% | 43.7% | 15.7% | 9.1% | 231 (10.9%) | 231 (10.9%) | 0 (0.0%) |
| Discovery, up | 1,117 | 31.7% | 44.4% | 15.9% | 8.0% | 118 (10.6%) | 118 (10.6%) | 0 (0.0%) |
| Discovery, down | 993 | 31.2% | 43.0% | 15.5% | 10.3% | 113 (11.4%) | 113 (11.4%) | 0 (0.0%) |
| Discovery, 25-100M | 805 | 37.0% | 34.9% | 20.1% | 8.0% | 103 (12.8%) | 103 (12.8%) | 0 (0.0%) |
| Discovery, 100M-1B | 1,001 | 31.7% | 44.8% | 14.8% | 8.8% | 114 (11.4%) | 114 (11.4%) | 0 (0.0%) |
| Discovery, >1B | 304 | 16.1% | 63.8% | 7.2% | 12.8% | 14 (4.6%) | 14 (4.6%) | 0 (0.0%) |
| Discovery, up, 25-100M | 417 | 36.5% | 35.0% | 22.1% | 6.5% | 48 (11.5%) | 48 (11.5%) | 0 (0.0%) |
| Discovery, up, 100M-1B | 540 | 33.1% | 45.0% | 13.7% | 8.1% | 66 (12.2%) | 66 (12.2%) | 0 (0.0%) |
| Discovery, up, >1B | 160 | 14.4% | 66.9% | 7.5% | 11.2% | 4 (2.5%) | 4 (2.5%) | 0 (0.0%) |
| Discovery, down, 25-100M | 388 | 37.6% | 34.8% | 18.0% | 9.5% | 55 (14.2%) | 55 (14.2%) | 0 (0.0%) |
| Discovery, down, 100M-1B | 461 | 29.9% | 44.5% | 16.1% | 9.5% | 48 (10.4%) | 48 (10.4%) | 0 (0.0%) |
| Discovery, down, >1B | 144 | 18.1% | 60.4% | 6.9% | 14.6% | 10 (6.9%) | 10 (6.9%) | 0 (0.0%) |
| Check, all | 1,220 | 37.6% | 50.4% | 7.0% | 4.9% | 141 (11.6%) | 128 (10.5%) | 0 (0.0%) |
| Check, up | 624 | 38.5% | 51.0% | 5.9% | 4.6% | 68 (10.9%) | 62 (9.9%) | 0 (0.0%) |
| Check, down | 596 | 36.7% | 49.8% | 8.2% | 5.2% | 73 (12.2%) | 66 (11.1%) | 0 (0.0%) |
| Check, 25-100M | 510 | 44.5% | 43.3% | 7.8% | 4.3% | 78 (15.3%) | 73 (14.3%) | 0 (0.0%) |
| Check, 100M-1B | 545 | 34.9% | 53.2% | 7.2% | 4.8% | 54 (9.9%) | 46 (8.4%) | 0 (0.0%) |
| Check, >1B | 165 | 25.5% | 63.0% | 4.2% | 7.3% | 9 (5.5%) | 9 (5.5%) | 0 (0.0%) |
| Check, up, 25-100M | 264 | 44.7% | 42.8% | 8.0% | 4.5% | 38 (14.4%) | 36 (13.6%) | 0 (0.0%) |
| Check, up, 100M-1B | 285 | 36.1% | 55.4% | 4.9% | 3.5% | 26 (9.1%) | 22 (7.7%) | 0 (0.0%) |
| Check, up, >1B | 75 | 25.3% | 62.7% | 2.7% | 9.3% | 4 (5.3%) | 4 (5.3%) | 0 (0.0%) |
| Check, down, 25-100M | 246 | 44.3% | 43.9% | 7.7% | 4.1% | 40 (16.3%) | 37 (15.0%) | 0 (0.0%) |
| Check, down, 100M-1B | 260 | 33.5% | 50.8% | 9.6% | 6.2% | 28 (10.8%) | 24 (9.2%) | 0 (0.0%) |
| Check, down, >1B | 90 | 25.6% | 63.3% | 5.6% | 5.6% | 5 (5.6%) | 5 (5.6%) | 0 (0.0%) |


### M1.2a Class A alone

| Group | Days | ESCALATE | DISCARD | SUPPRESS | never sent | analyst thesis | gate decision | order |
|---|---|---|---|---|---|---|---|---|
| Discovery, all | 2,024 | 32.1% | 42.6% | 16.1% | 9.2% | 227 | 227 | 0 |
| Discovery, up | 1,061 | 32.4% | 43.2% | 16.2% | 8.2% | 115 | 115 | 0 |
| Discovery, down | 963 | 31.7% | 42.1% | 15.9% | 10.4% | 112 | 112 | 0 |
| Discovery, 25-100M | 777 | 37.2% | 34.4% | 20.2% | 8.2% | 101 | 101 | 0 |
| Discovery, 100M-1B | 951 | 32.8% | 43.0% | 15.4% | 8.8% | 112 | 112 | 0 |
| Discovery, >1B | 296 | 16.2% | 63.2% | 7.4% | 13.2% | 14 | 14 | 0 |
| Discovery, up, 25-100M | 398 | 36.7% | 34.4% | 22.1% | 6.8% | 46 | 46 | 0 |
| Discovery, up, 100M-1B | 510 | 34.3% | 43.3% | 14.1% | 8.2% | 65 | 65 | 0 |
| Discovery, up, >1B | 153 | 15.0% | 65.4% | 7.8% | 11.8% | 4 | 4 | 0 |
| Discovery, down, 25-100M | 379 | 37.7% | 34.3% | 18.2% | 9.8% | 55 | 55 | 0 |
| Discovery, down, 100M-1B | 441 | 31.1% | 42.6% | 16.8% | 9.5% | 47 | 47 | 0 |
| Discovery, down, >1B | 143 | 17.5% | 60.8% | 7.0% | 14.7% | 10 | 10 | 0 |
| Check, all | 1,139 | 38.7% | 49.3% | 7.2% | 4.8% | 130 | 125 | 0 |
| Check, up | 586 | 39.8% | 49.5% | 6.1% | 4.6% | 64 | 61 | 0 |
| Check, down | 553 | 37.6% | 49.0% | 8.3% | 5.1% | 66 | 64 | 0 |
| Check, 25-100M | 484 | 45.5% | 42.1% | 8.3% | 4.1% | 73 | 72 | 0 |
| Check, 100M-1B | 493 | 36.3% | 51.7% | 7.3% | 4.7% | 48 | 44 | 0 |
| Check, >1B | 162 | 25.9% | 63.0% | 3.7% | 7.4% | 9 | 9 | 0 |
| Check, up, 25-100M | 249 | 45.8% | 41.4% | 8.4% | 4.4% | 36 | 36 | 0 |
| Check, up, 100M-1B | 263 | 38.0% | 53.6% | 4.9% | 3.4% | 24 | 21 | 0 |
| Check, up, >1B | 74 | 25.7% | 62.2% | 2.7% | 9.5% | 4 | 4 | 0 |
| Check, down, 25-100M | 235 | 45.1% | 43.0% | 8.1% | 3.8% | 37 | 36 | 0 |
| Check, down, 100M-1B | 230 | 34.3% | 49.6% | 10.0% | 6.1% | 24 | 23 | 0 |
| Check, down, >1B | 88 | 26.1% | 63.6% | 4.5% | 5.7% | 5 | 5 | 0 |


### M1.2b Class B alone

| Group | Days | ESCALATE | DISCARD | SUPPRESS | never sent | analyst thesis | gate decision | order |
|---|---|---|---|---|---|---|---|---|
| Discovery, all | 86 | 17.4% | 69.8% | 8.1% | 4.7% | 4 | 4 | 0 |
| Discovery, up | 56 | 17.9% | 67.9% | 10.7% | 3.6% | 3 | 3 | 0 |
| Discovery, down | 30 | 16.7% | 73.3% | 3.3% | 6.7% | 1 | 1 | 0 |
| Discovery, 25-100M | 28 | 32.1% | 50.0% | 17.9% | 0.0% | 2 | 2 | 0 |
| Discovery, 100M-1B | 50 | 10.0% | 78.0% | 4.0% | 8.0% | 2 | 2 | 0 |
| Discovery, >1B | 8 | 12.5% | 87.5% | 0.0% | 0.0% | 0 | 0 | 0 |
| Discovery, up, 25-100M | 19 | 31.6% | 47.4% | 21.1% | 0.0% | 2 | 2 | 0 |
| Discovery, up, 100M-1B | 30 | 13.3% | 73.3% | 6.7% | 6.7% | 1 | 1 | 0 |
| Discovery, up, >1B | 7 | 0.0% | 100.0% | 0.0% | 0.0% | 0 | 0 | 0 |
| Discovery, down, 25-100M | 9 | 33.3% | 55.6% | 11.1% | 0.0% | 0 | 0 | 0 |
| Discovery, down, 100M-1B | 20 | 5.0% | 85.0% | 0.0% | 10.0% | 1 | 1 | 0 |
| Discovery, down, >1B | 1 | 100.0% | 0.0% | 0.0% | 0.0% | 0 | 0 | 0 |
| Check, all | 81 | 22.2% | 66.7% | 4.9% | 6.2% | 11 | 3 | 0 |
| Check, up | 38 | 18.4% | 73.7% | 2.6% | 5.3% | 4 | 1 | 0 |
| Check, down | 43 | 25.6% | 60.5% | 7.0% | 7.0% | 7 | 2 | 0 |
| Check, 25-100M | 26 | 26.9% | 65.4% | 0.0% | 7.7% | 5 | 1 | 0 |
| Check, 100M-1B | 52 | 21.2% | 67.3% | 5.8% | 5.8% | 6 | 2 | 0 |
| Check, >1B | 3 | 0.0% | 66.7% | 33.3% | 0.0% | 0 | 0 | 0 |
| Check, up, 25-100M | 15 | 26.7% | 66.7% | 0.0% | 6.7% | 2 | 0 | 0 |
| Check, up, 100M-1B | 22 | 13.6% | 77.3% | 4.5% | 4.5% | 2 | 1 | 0 |
| Check, up, >1B | 1 | 0.0% | 100.0% | 0.0% | 0.0% | 0 | 0 | 0 |
| Check, down, 25-100M | 11 | 27.3% | 63.6% | 0.0% | 9.1% | 3 | 1 | 0 |
| Check, down, 100M-1B | 30 | 26.7% | 60.0% | 6.7% | 6.7% | 4 | 1 | 0 |
| Check, down, >1B | 2 | 0.0% | 50.0% | 50.0% | 0.0% | 0 | 0 | 0 |


### M1.3 Classes C, D, E: a recorded Benzinga silence covers the start of the move bar

| Group | C | D | E |
|---|---|---|---|
| Discovery, all | 135 of 890 (15.2%) | 18 of 1,044 (1.7%) | 860 of 3,491 (24.6%) |
| Discovery, up | 78 of 493 (15.8%) | 3 of 533 (0.6%) | 481 of 1,763 (27.3%) |
| Discovery, down | 57 of 397 (14.4%) | 15 of 511 (2.9%) | 379 of 1,728 (21.9%) |
| Discovery, 25-100M | 39 of 234 (16.7%) | 9 of 468 (1.9%) | 452 of 2,190 (20.6%) |
| Discovery, 100M-1B | 79 of 528 (15.0%) | 7 of 534 (1.3%) | 360 of 1,202 (30.0%) |
| Discovery, >1B | 17 of 128 (13.3%) | 2 of 42 (4.8%) | 48 of 99 (48.5%) |
| Discovery, up, 25-100M | 25 of 131 (19.1%) | 2 of 247 (0.8%) | 271 of 1,080 (25.1%) |
| Discovery, up, 100M-1B | 48 of 287 (16.7%) | 1 of 270 (0.4%) | 192 of 643 (29.9%) |
| Discovery, up, >1B | 5 of 75 (6.7%) | 0 of 16 (0.0%) | 18 of 40 (45.0%) |
| Discovery, down, 25-100M | 14 of 103 (13.6%) | 7 of 221 (3.2%) | 181 of 1,110 (16.3%) |
| Discovery, down, 100M-1B | 31 of 241 (12.9%) | 6 of 264 (2.3%) | 168 of 559 (30.1%) |
| Discovery, down, >1B | 12 of 53 (22.6%) | 2 of 26 (7.7%) | 30 of 59 (50.8%) |
| Check, all | 304 of 304 (100.0%) | 0 of 0 (n/a) | 2,195 of 2,196 (100.0%) |
| Check, up | 159 of 159 (100.0%) | 0 of 0 (n/a) | 1,110 of 1,111 (99.9%) |
| Check, down | 145 of 145 (100.0%) | 0 of 0 (n/a) | 1,085 of 1,085 (100.0%) |
| Check, 25-100M | 103 of 103 (100.0%) | 0 of 0 (n/a) | 1,149 of 1,149 (100.0%) |
| Check, 100M-1B | 154 of 154 (100.0%) | 0 of 0 (n/a) | 928 of 929 (99.9%) |
| Check, >1B | 47 of 47 (100.0%) | 0 of 0 (n/a) | 118 of 118 (100.0%) |
| Check, up, 25-100M | 67 of 67 (100.0%) | 0 of 0 (n/a) | 612 of 612 (100.0%) |
| Check, up, 100M-1B | 71 of 71 (100.0%) | 0 of 0 (n/a) | 457 of 458 (99.8%) |
| Check, up, >1B | 21 of 21 (100.0%) | 0 of 0 (n/a) | 41 of 41 (100.0%) |
| Check, down, 25-100M | 36 of 36 (100.0%) | 0 of 0 (n/a) | 537 of 537 (100.0%) |
| Check, down, 100M-1B | 83 of 83 (100.0%) | 0 of 0 (n/a) | 471 of 471 (100.0%) |
| Check, down, >1B | 26 of 26 (100.0%) | 0 of 0 (n/a) | 77 of 77 (100.0%) |


### M1.4 Classes A and B: gap share and share of the move still to come (description only, not a trading result)

| Group | A days | A median gap share | A median share still to come from the 09:30 open | B days | B median gap share | B median share still to come from the first bar after receipt |
|---|---|---|---|---|---|---|
| Discovery, all | 2,024 | 38.7% | 61.3% | 86 | 4.4% | 68.0% |
| Discovery, up | 1,061 | 37.5% | 62.5% | 56 | 4.4% | 63.2% |
| Discovery, down | 963 | 40.3% | 59.7% | 30 | 4.8% | 71.3% |
| Discovery, 25-100M | 777 | 37.3% | 62.7% | 28 | 0.9% | 65.8% |
| Discovery, 100M-1B | 951 | 38.8% | 61.2% | 50 | 9.6% | 71.0% |
| Discovery, >1B | 296 | 43.1% | 56.9% | 8 | 9.5% | 58.6% |
| Discovery, up, 25-100M | 398 | 37.5% | 62.5% | 19 | 0.8% | 63.2% |
| Discovery, up, 100M-1B | 510 | 38.1% | 61.9% | 30 | 11.9% | 65.1% |
| Discovery, up, >1B | 153 | 37.1% | 62.9% | 7 | -0.2% | 59.2% |
| Discovery, down, 25-100M | 379 | 36.8% | 63.2% | 9 | 7.1% | 70.7% |
| Discovery, down, 100M-1B | 441 | 40.2% | 59.8% | 20 | 1.3% | 73.3% |
| Discovery, down, >1B | 143 | 51.4% | 48.6% | 1 | 20.5% | 57.2% |
| Check, all | 1,139 | 39.1% | 60.9% | 81 | 7.4% | 73.0% |
| Check, up | 586 | 44.9% | 55.1% | 38 | 6.7% | 73.0% |
| Check, down | 553 | 33.3% | 66.7% | 43 | 8.2% | 70.0% |
| Check, 25-100M | 484 | 32.4% | 67.6% | 26 | 5.2% | 73.6% |
| Check, 100M-1B | 493 | 39.6% | 60.4% | 52 | 7.8% | 73.3% |
| Check, >1B | 162 | 48.3% | 51.7% | 3 | 24.2% | 65.7% |
| Check, up, 25-100M | 249 | 35.2% | 64.8% | 15 | 8.1% | 69.2% |
| Check, up, 100M-1B | 263 | 47.6% | 52.4% | 22 | 5.7% | 81.2% |
| Check, up, >1B | 74 | 65.7% | 34.3% | 1 | 24.2% | 65.7% |
| Check, down, 25-100M | 235 | 28.0% | 72.0% | 11 | -1.4% | 78.2% |
| Check, down, 100M-1B | 230 | 35.2% | 64.8% | 30 | 10.0% | 68.0% |
| Check, down, >1B | 88 | 39.9% | 60.1% | 2 | 9.3% | 63.6% |


### M1.5 Class of the day with an SEC 8-K or 6-K in place of Benzinga (no mover headlines exist there, so no class D)

| Group | Days | A | B | C | E |
|---|---|---|---|---|---|
| Discovery, all | 7,535 | 1,037 (13.8%) | 4 (0.1%) | 29 (0.4%) | 6,465 (85.8%) |
| Discovery, up | 3,906 | 500 (12.8%) | 2 (0.1%) | 10 (0.3%) | 3,394 (86.9%) |
| Discovery, down | 3,629 | 537 (14.8%) | 2 (0.1%) | 19 (0.5%) | 3,071 (84.6%) |
| Discovery, 25-100M | 3,697 | 495 (13.4%) | 1 (0.0%) | 19 (0.5%) | 3,182 (86.1%) |
| Discovery, 100M-1B | 3,265 | 470 (14.4%) | 2 (0.1%) | 9 (0.3%) | 2,784 (85.3%) |
| Discovery, >1B | 573 | 72 (12.6%) | 1 (0.2%) | 1 (0.2%) | 499 (87.1%) |
| Discovery, up, 25-100M | 1,875 | 239 (12.7%) | 1 (0.1%) | 6 (0.3%) | 1,629 (86.9%) |
| Discovery, up, 100M-1B | 1,740 | 232 (13.3%) | 1 (0.1%) | 3 (0.2%) | 1,504 (86.4%) |
| Discovery, up, >1B | 291 | 29 (10.0%) | 0 (0.0%) | 1 (0.3%) | 261 (89.7%) |
| Discovery, down, 25-100M | 1,822 | 256 (14.1%) | 0 (0.0%) | 13 (0.7%) | 1,553 (85.2%) |
| Discovery, down, 100M-1B | 1,525 | 238 (15.6%) | 1 (0.1%) | 6 (0.4%) | 1,280 (83.9%) |
| Discovery, down, >1B | 282 | 43 (15.2%) | 1 (0.4%) | 0 (0.0%) | 238 (84.4%) |
| Check, all | 3,720 | 550 (14.8%) | 1 (0.0%) | 11 (0.3%) | 3,158 (84.9%) |
| Check, up | 1,894 | 272 (14.4%) | 1 (0.1%) | 5 (0.3%) | 1,616 (85.3%) |
| Check, down | 1,826 | 278 (15.2%) | 0 (0.0%) | 6 (0.3%) | 1,542 (84.4%) |
| Check, 25-100M | 1,762 | 276 (15.7%) | 0 (0.0%) | 5 (0.3%) | 1,481 (84.1%) |
| Check, 100M-1B | 1,628 | 245 (15.0%) | 1 (0.1%) | 6 (0.4%) | 1,376 (84.5%) |
| Check, >1B | 330 | 29 (8.8%) | 0 (0.0%) | 0 (0.0%) | 301 (91.2%) |
| Check, up, 25-100M | 943 | 136 (14.4%) | 0 (0.0%) | 1 (0.1%) | 806 (85.5%) |
| Check, up, 100M-1B | 814 | 122 (15.0%) | 1 (0.1%) | 4 (0.5%) | 687 (84.4%) |
| Check, up, >1B | 137 | 14 (10.2%) | 0 (0.0%) | 0 (0.0%) | 123 (89.8%) |
| Check, down, 25-100M | 819 | 140 (17.1%) | 0 (0.0%) | 4 (0.5%) | 675 (82.4%) |
| Check, down, 100M-1B | 814 | 123 (15.1%) | 0 (0.0%) | 2 (0.2%) | 689 (84.6%) |
| Check, down, >1B | 193 | 15 (7.8%) | 0 (0.0%) | 0 (0.0%) | 178 (92.2%) |


### M1.6 Start of the move bar, all days

| Bar start (New York) | Days | Share |
|---|---|---|
| 09:30 | 6,553 | 58.2% |
| 10:00 | 1,747 | 15.5% |
| 10:30 | 948 | 8.4% |
| 11:00 | 557 | 4.9% |
| 11:30 | 357 | 3.2% |
| 12:00 | 264 | 2.3% |
| 12:30 | 232 | 2.1% |
| 13:00 | 152 | 1.4% |
| 13:30 | 121 | 1.1% |
| 14:00 | 98 | 0.9% |
| 14:30 | 107 | 1.0% |
| 15:00 | 73 | 0.6% |
| 15:30 | 46 | 0.4% |


### M2.0 Signals

| Period | Signals | Group N | Group X | Up | Down | Easy to borrow | With a day exit | With a 5d exit |
|---|---|---|---|---|---|---|---|---|
| Discovery | 17,259 | 4,516 | 12,743 | 8,687 | 8,572 | 16,295 | 17,258 | 17,258 |
| Check | 8,845 | 2,846 | 5,999 | 4,548 | 4,297 | 8,665 | 8,614 | 8,845 |


### M2.1 The eight cells and the same trade in the other group

| Trade | Trades | Names | Sessions | Mean excess | Median excess | t (daily means) | Mean plain | Median plain | Winners (plain above zero) | Worst trade | More than 5% against |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Cell 1: N follow long day, discovery | 2,335 | 1074 | 64 | 0.00% | -0.11% | -0.58 | 0.04% | -0.06% | 48.4% | -35.8% | 6.8% |
| same trade in group X, discovery | 6,352 | 1335 | 64 | 0.02% | -0.07% | -1.15 | 0.07% | -0.03% | 49.0% | -31.2% | 3.4% |
| Cell 1: N follow long day, check | 1,452 | 878 | 18 | 0.21% | 0.05% | -0.45 | 0.05% | -0.02% | 49.7% | -15.4% | 8.5% |
| same trade in group X, check | 2,876 | 1202 | 18 | 0.15% | 0.07% | -1.50 | 0.12% | 0.14% | 53.5% | -12.7% | 6.1% |
| Cell 2: N follow short day, discovery | 2,082 | 960 | 64 | -0.07% | -0.10% | -1.21 | -0.01% | -0.06% | 48.8% | -26.3% | 7.0% |
| same trade in group X, discovery | 5,897 | 1234 | 64 | 0.00% | -0.06% | -1.20 | 0.07% | -0.01% | 49.6% | -22.3% | 3.9% |
| Cell 2: N follow short day, check | 1,312 | 746 | 18 | -0.15% | -0.17% | -0.52 | 0.39% | 0.32% | 57.2% | -14.9% | 9.8% |
| same trade in group X, check | 2,868 | 1014 | 18 | -0.22% | -0.20% | -1.10 | 0.23% | 0.30% | 56.7% | -17.3% | 8.8% |
| Cell 3: N follow long 5d, discovery | 2,335 | 1074 | 64 | -0.93% | -0.68% | -3.35 | -1.03% | -0.76% | 46.0% | -87.5% | 46.9% |
| same trade in group X, discovery | 6,351 | 1335 | 64 | -0.91% | -1.05% | -3.34 | -0.92% | -1.04% | 43.9% | -96.3% | 48.2% |
| Cell 3: N follow long 5d, check | 1,499 | 884 | 19 | -0.20% | -0.43% | -0.71 | -0.53% | -0.74% | 46.0% | -39.3% | 52.4% |
| same trade in group X, check | 3,049 | 1212 | 19 | 0.04% | -0.31% | -1.43 | -0.03% | -0.34% | 48.2% | -79.3% | 52.0% |
| Cell 4: N follow short 5d, discovery | 2,082 | 960 | 64 | 0.25% | 0.48% | 0.04 | 0.51% | 0.66% | 53.7% | -54.7% | 45.7% |
| same trade in group X, discovery | 5,897 | 1234 | 64 | 0.58% | 0.54% | 0.89 | 0.76% | 0.57% | 53.1% | -210.7% | 43.3% |
| Cell 4: N follow short 5d, check | 1,317 | 747 | 19 | -1.90% | -1.33% | -0.97 | -1.68% | -1.22% | 43.6% | -69.5% | 52.8% |
| same trade in group X, check | 2,872 | 1014 | 19 | -2.56% | -2.00% | -1.18 | -2.72% | -2.32% | 40.4% | -195.9% | 59.6% |
| Cell 5: X fade long day, discovery | 6,390 | 1294 | 64 | -0.25% | -0.15% | -1.63 | -0.32% | -0.20% | 44.3% | -40.0% | 7.7% |
| same trade in group N, discovery | 2,181 | 1006 | 64 | -0.28% | -0.14% | -1.96 | -0.34% | -0.16% | 46.1% | -71.8% | 9.8% |
| Cell 5: X fade long day, check | 2,945 | 1036 | 18 | 0.04% | -0.00% | 0.34 | -0.42% | -0.49% | 39.3% | -14.2% | 13.4% |
| same trade in group N, check | 1,341 | 760 | 18 | -0.08% | -0.04% | -0.43 | -0.63% | -0.54% | 37.7% | -21.9% | 16.3% |
| Cell 6: X fade short day, discovery | 6,051 | 1278 | 64 | -0.25% | -0.14% | -2.85 | -0.30% | -0.18% | 44.7% | -20.5% | 4.9% |
| same trade in group N, discovery | 2,265 | 1033 | 64 | -0.24% | -0.09% | -1.16 | -0.27% | -0.14% | 46.4% | -19.3% | 8.2% |
| Cell 6: X fade short day, check | 2,826 | 1186 | 18 | -0.35% | -0.27% | 0.53 | -0.33% | -0.34% | 41.9% | -15.7% | 5.8% |
| same trade in group N, check | 1,434 | 867 | 18 | -0.41% | -0.24% | -0.35 | -0.24% | -0.17% | 45.0% | -20.9% | 9.0% |
| Cell 7: X fade long 5d, discovery | 6,391 | 1294 | 64 | -1.26% | -1.05% | -3.52 | -1.44% | -1.05% | 44.3% | -89.6% | 52.1% |
| same trade in group N, discovery | 2,181 | 1006 | 64 | -1.00% | -0.93% | -2.07 | -1.25% | -1.08% | 44.1% | -79.6% | 50.5% |
| Cell 7: X fade long 5d, check | 2,950 | 1036 | 19 | 2.22% | 1.72% | 0.87 | 2.36% | 2.04% | 58.2% | -47.4% | 59.5% |
| same trade in group N, check | 1,347 | 762 | 19 | 1.57% | 0.93% | 0.56 | 1.32% | 0.85% | 54.0% | -80.7% | 61.5% |
| Cell 8: X fade short 5d, discovery | 6,051 | 1278 | 64 | 0.48% | 0.77% | 1.92 | 0.49% | 0.72% | 54.3% | -82.2% | 43.2% |
| same trade in group N, discovery | 2,265 | 1033 | 64 | 0.37% | 0.34% | 1.71 | 0.46% | 0.39% | 52.3% | -50.8% | 45.0% |
| Cell 8: X fade short 5d, check | 2,995 | 1194 | 19 | -0.42% | 0.04% | 0.67 | -0.34% | 0.13% | 50.6% | -123.0% | 48.0% |
| same trade in group N, check | 1,481 | 873 | 19 | 0.00% | 0.23% | 0.49 | 0.33% | 0.48% | 52.9% | -74.0% | 44.0% |


### M2.2 Pass mark, line by line

| Cell | 1 counts | 2 mean and median above zero | 3 t of 3.0 | 4 beats other group, t of 2.0 | 5 median without top ten sessions | 6 check | Other group mean (discovery) | t of daily differences | Median without top ten sessions | Other group mean (check) | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Cell 1: N follow long day | pass | FAIL | FAIL | FAIL | FAIL | pass | 0.02% | -0.11 (64 days) | -0.21% | 0.15% | fail |
| Cell 2: N follow short day | pass | FAIL | FAIL | FAIL | FAIL | FAIL | 0.00% | -0.27 (64 days) | -0.18% | -0.22% | fail |
| Cell 3: N follow long 5d | pass | FAIL | FAIL | FAIL | FAIL | FAIL | -0.91% | -0.44 (64 days) | -1.40% | 0.04% | fail |
| Cell 4: N follow short 5d | pass | pass | FAIL | FAIL | pass | FAIL | 0.58% | -1.22 (64 days) | 0.50% | -2.56% | fail |
| Cell 5: X fade long day | pass | FAIL | FAIL | FAIL | pass | FAIL | -0.28% | 0.73 (64 days) | 0.01% | -0.08% | fail |
| Cell 6: X fade short day | pass | FAIL | FAIL | FAIL | FAIL | FAIL | -0.24% | -0.51 (64 days) | -0.10% | -0.41% | fail |
| Cell 7: X fade long 5d | pass | FAIL | FAIL | FAIL | FAIL | pass | -1.00% | -1.54 (64 days) | -1.20% | 1.57% | fail |
| Cell 8: X fade short 5d | pass | pass | FAIL | FAIL | pass | FAIL | 0.37% | -0.12 (64 days) | 1.19% | 0.00% | fail |


### M2.3 For information: the short legs on names that are not easy to borrow

| Trade | Trades | Names | Sessions | Mean excess | Median excess | t (daily means) | Mean plain | Median plain | Winners (plain above zero) | Worst trade | More than 5% against |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Cell 2 trade on names NOT easy to borrow, discovery | 99 | 46 | 46 | 3.27% | 1.22% | 2.19 | 3.34% | 1.03% | 60.6% | -10.9% | 26.3% |
| Cell 2 trade on names NOT easy to borrow, check | 29 | 14 | 13 | 1.46% | 0.90% | 1.21 | 1.91% | 1.50% | 72.4% | -7.6% | 13.8% |
| Cell 4 trade on names NOT easy to borrow, discovery | 99 | 46 | 46 | 12.35% | 8.34% | 4.44 | 12.53% | 8.59% | 77.8% | -54.5% | 55.6% |
| Cell 4 trade on names NOT easy to borrow, check | 30 | 15 | 14 | 3.96% | 3.78% | -0.28 | 5.22% | 6.07% | 73.3% | -51.9% | 53.3% |
| Cell 6 trade on names NOT easy to borrow, discovery | 301 | 57 | 61 | 0.41% | 0.43% | 1.71 | 0.37% | 0.41% | 54.5% | -29.0% | 24.9% |
| Cell 6 trade on names NOT easy to borrow, check | 50 | 16 | 13 | -0.42% | -0.27% | -0.05 | -0.17% | -0.08% | 50.0% | -10.1% | 34.0% |
| Cell 8 trade on names NOT easy to borrow, discovery | 300 | 57 | 61 | 5.21% | 5.06% | 4.85 | 5.22% | 4.96% | 65.0% | -75.6% | 59.3% |
| Cell 8 trade on names NOT easy to borrow, check | 54 | 18 | 14 | 9.66% | 4.08% | 2.65 | 9.76% | 2.80% | 57.4% | -30.0% | 61.1% |


### M2.4 The eight cells by liquidity tier

| Trade | Trades | Names | Sessions | Mean excess | Median excess | t (daily means) | Mean plain | Median plain | Winners (plain above zero) | Worst trade | More than 5% against |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Cell 1, 25-100M | 1,370 | 664 | 82 | 0.19% | 0.04% | 0.16 | 0.11% | -0.02% | 49.5% | -35.8% | 10.3% |
| Cell 1, 100M-1B | 1,804 | 670 | 82 | 0.08% | -0.03% | -2.16 | 0.04% | -0.02% | 49.5% | -23.9% | 6.1% |
| Cell 1, >1B | 613 | 115 | 77 | -0.16% | -0.26% | -1.21 | -0.11% | -0.18% | 45.5% | -9.5% | 5.2% |
| Cell 2, 25-100M | 1,205 | 601 | 82 | -0.12% | -0.18% | -2.16 | 0.16% | 0.09% | 51.4% | -14.0% | 10.3% |
| Cell 2, 100M-1B | 1,582 | 592 | 82 | -0.08% | -0.07% | -0.22 | 0.16% | 0.10% | 52.8% | -26.3% | 7.3% |
| Cell 2, >1B | 607 | 102 | 74 | -0.14% | -0.19% | -1.63 | 0.10% | 0.04% | 51.4% | -14.6% | 5.6% |
| Cell 3, 25-100M | 1,380 | 666 | 83 | -0.39% | -0.26% | -1.67 | -0.60% | -0.48% | 48.2% | -87.5% | 49.6% |
| Cell 3, 100M-1B | 1,830 | 674 | 83 | -0.62% | -0.60% | -3.71 | -0.84% | -0.78% | 45.1% | -49.7% | 46.8% |
| Cell 3, >1B | 624 | 115 | 78 | -1.29% | -1.39% | -1.55 | -1.34% | -1.31% | 43.9% | -28.6% | 54.5% |
| Cell 4, 25-100M | 1,207 | 601 | 83 | -0.70% | -0.21% | -0.02 | -0.49% | -0.13% | 48.9% | -69.5% | 50.1% |
| Cell 4, 100M-1B | 1,585 | 593 | 83 | -0.41% | -0.09% | 0.18 | -0.15% | -0.05% | 49.7% | -57.5% | 46.6% |
| Cell 4, >1B | 607 | 102 | 74 | -0.81% | -0.09% | -0.34 | -0.52% | 0.32% | 51.7% | -36.5% | 50.2% |
| Cell 5, 25-100M | 4,910 | 846 | 82 | -0.16% | -0.09% | -1.58 | -0.32% | -0.22% | 43.9% | -40.0% | 8.7% |
| Cell 5, 100M-1B | 3,968 | 690 | 82 | -0.14% | -0.12% | -0.10 | -0.35% | -0.34% | 41.5% | -16.7% | 9.5% |
| Cell 5, >1B | 457 | 84 | 58 | -0.39% | -0.24% | 0.05 | -0.69% | -0.53% | 39.8% | -10.8% | 17.9% |
| Cell 6, 25-100M | 4,543 | 837 | 82 | -0.30% | -0.18% | -1.51 | -0.33% | -0.21% | 44.7% | -20.5% | 5.7% |
| Cell 6, 100M-1B | 3,927 | 756 | 82 | -0.28% | -0.20% | -1.49 | -0.32% | -0.25% | 42.7% | -12.0% | 4.4% |
| Cell 6, >1B | 407 | 88 | 67 | -0.07% | -0.16% | 0.34 | -0.10% | -0.24% | 44.7% | -8.5% | 6.9% |
| Cell 7, 25-100M | 4,915 | 846 | 83 | -0.34% | -0.41% | -2.13 | -0.38% | -0.28% | 48.3% | -89.6% | 53.3% |
| Cell 7, 100M-1B | 3,969 | 690 | 83 | 0.04% | -0.08% | -0.79 | -0.07% | -0.13% | 49.3% | -53.1% | 54.4% |
| Cell 7, >1B | 457 | 84 | 58 | 0.04% | -0.06% | -0.81 | -0.13% | -0.28% | 48.1% | -38.2% | 66.3% |
| Cell 8, 25-100M | 4,621 | 837 | 83 | 0.04% | 0.43% | 1.73 | 0.06% | 0.45% | 52.8% | -123.0% | 45.2% |
| Cell 8, 100M-1B | 4,008 | 756 | 83 | 0.22% | 0.44% | 1.42 | 0.24% | 0.48% | 52.9% | -82.2% | 43.7% |
| Cell 8, >1B | 417 | 89 | 68 | 1.53% | 1.42% | 1.82 | 1.68% | 1.48% | 57.6% | -62.9% | 51.1% |


### M2.5 The eight cells by month

| Trade | Trades | Names | Sessions | Mean excess | Median excess | t (daily means) | Mean plain | Median plain | Winners (plain above zero) | Worst trade | More than 5% against |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Cell 1, 2026-08 | 921 | 633 | 21 | 0.12% | -0.01% | 0.34 | 0.18% | 0.08% | 51.1% | -28.9% | 8.5% |
| Cell 1, 2026-09 | 525 | 338 | 21 | -0.14% | -0.26% | -0.53 | -0.09% | -0.20% | 45.5% | -35.8% | 5.7% |
| Cell 1, 2026-10 | 889 | 631 | 22 | -0.03% | -0.11% | -1.41 | -0.04% | -0.09% | 47.1% | -14.9% | 5.7% |
| Cell 1, 2026-11 | 1,452 | 878 | 18 | 0.21% | 0.05% | -0.45 | 0.05% | -0.02% | 49.7% | -15.4% | 8.5% |
| Cell 2, 2026-08 | 683 | 486 | 21 | 0.03% | -0.04% | -0.27 | 0.07% | 0.00% | 50.1% | -12.7% | 8.1% |
| Cell 2, 2026-09 | 496 | 353 | 21 | -0.25% | -0.10% | -1.25 | -0.23% | -0.12% | 46.8% | -26.3% | 5.0% |
| Cell 2, 2026-10 | 903 | 568 | 22 | -0.05% | -0.16% | -0.69 | 0.06% | -0.08% | 49.1% | -14.6% | 7.2% |
| Cell 2, 2026-11 | 1,312 | 746 | 18 | -0.15% | -0.17% | -0.52 | 0.39% | 0.32% | 57.2% | -14.9% | 9.8% |
| Cell 3, 2026-08 | 921 | 633 | 21 | -0.60% | -0.54% | -1.17 | -0.34% | -0.17% | 49.2% | -87.5% | 45.2% |
| Cell 3, 2026-09 | 525 | 338 | 21 | -1.11% | -1.35% | -2.03 | -1.07% | -1.35% | 40.6% | -64.4% | 50.5% |
| Cell 3, 2026-10 | 889 | 631 | 22 | -1.17% | -0.25% | -2.81 | -1.71% | -0.78% | 46.0% | -48.6% | 46.7% |
| Cell 3, 2026-11 | 1,499 | 884 | 19 | -0.20% | -0.43% | -0.71 | -0.53% | -0.74% | 46.0% | -39.3% | 52.4% |
| Cell 4, 2026-08 | 683 | 486 | 21 | -0.05% | 0.60% | 0.06 | -0.13% | 0.53% | 53.4% | -54.7% | 45.1% |
| Cell 4, 2026-09 | 496 | 353 | 21 | -1.04% | -0.10% | -1.98 | -1.23% | -0.16% | 48.2% | -35.1% | 45.8% |
| Cell 4, 2026-10 | 903 | 568 | 22 | 1.18% | 0.91% | 1.27 | 1.95% | 1.48% | 56.9% | -33.3% | 46.2% |
| Cell 4, 2026-11 | 1,317 | 747 | 19 | -1.90% | -1.33% | -0.97 | -1.68% | -1.22% | 43.6% | -69.5% | 52.8% |
| Cell 5, 2026-08 | 1,806 | 772 | 21 | -0.29% | -0.15% | -0.79 | -0.35% | -0.20% | 43.9% | -26.9% | 6.1% |
| Cell 5, 2026-09 | 1,927 | 907 | 21 | -0.23% | -0.11% | -1.43 | -0.24% | -0.13% | 45.8% | -40.0% | 4.5% |
| Cell 5, 2026-10 | 2,657 | 918 | 22 | -0.24% | -0.20% | -0.76 | -0.35% | -0.27% | 43.5% | -14.5% | 11.0% |
| Cell 5, 2026-11 | 2,945 | 1036 | 18 | 0.04% | -0.00% | 0.34 | -0.42% | -0.49% | 39.3% | -14.2% | 13.4% |
| Cell 6, 2026-08 | 2,323 | 943 | 21 | -0.27% | -0.19% | -1.06 | -0.37% | -0.26% | 43.0% | -12.0% | 4.8% |
| Cell 6, 2026-09 | 1,619 | 759 | 21 | -0.16% | -0.02% | -0.94 | -0.15% | -0.01% | 49.4% | -14.6% | 5.9% |
| Cell 6, 2026-10 | 2,109 | 962 | 22 | -0.30% | -0.18% | -3.09 | -0.34% | -0.22% | 42.9% | -20.5% | 4.2% |
| Cell 6, 2026-11 | 2,826 | 1186 | 18 | -0.35% | -0.27% | 0.53 | -0.33% | -0.34% | 41.9% | -15.7% | 5.8% |
| Cell 7, 2026-08 | 1,806 | 772 | 21 | -1.33% | -1.27% | -2.14 | -1.33% | -1.25% | 42.4% | -89.6% | 53.0% |
| Cell 7, 2026-09 | 1,928 | 907 | 21 | 0.25% | 0.04% | -0.85 | 0.54% | 0.26% | 51.6% | -60.7% | 44.1% |
| Cell 7, 2026-10 | 2,657 | 918 | 22 | -2.31% | -1.71% | -2.88 | -2.94% | -2.23% | 40.4% | -46.4% | 57.2% |
| Cell 7, 2026-11 | 2,950 | 1036 | 19 | 2.22% | 1.72% | 0.87 | 2.36% | 2.04% | 58.2% | -47.4% | 59.5% |
| Cell 8, 2026-08 | 2,323 | 943 | 21 | -0.16% | 0.30% | 0.48 | -0.42% | 0.05% | 50.4% | -82.2% | 46.4% |
| Cell 8, 2026-09 | 1,619 | 759 | 21 | 1.32% | 1.88% | 2.66 | 1.31% | 1.90% | 61.3% | -39.3% | 39.2% |
| Cell 8, 2026-10 | 2,109 | 962 | 22 | 0.56% | 0.33% | 0.61 | 0.87% | 0.61% | 53.3% | -55.2% | 42.7% |
| Cell 8, 2026-11 | 2,995 | 1194 | 19 | -0.42% | 0.04% | 0.67 | -0.34% | 0.13% | 50.6% | -123.0% | 48.0% |


### S1 recall: triage outcome of the earliest real news item on class A and B days

| Split | Days | ESCALATE | DISCARD | SUPPRESS | never sent |
|---|---|---|---|---|---|
| All | 3,330 | 33.7% | 46.2% | 12.6% | 7.5% |
| Class: A | 3,163 | 34.5% | 45.0% | 12.9% | 7.7% |
| Class: B | 167 | 19.8% | 68.3% | 6.6% | 5.4% |
| Headline class: other | 1,183 | 17.6% | 67.4% | 5.4% | 9.6% |
| Headline class: earnings | 898 | 52.2% | 13.5% | 27.3% | 7.0% |
| Headline class: rating | 515 | 20.6% | 72.4% | 5.2% | 1.7% |
| Headline class: guidance | 310 | 41.6% | 33.9% | 19.4% | 5.2% |
| Headline class: clinical | 101 | 45.5% | 40.6% | 4.0% | 9.9% |
| Headline class: contract | 94 | 38.3% | 45.7% | 5.3% | 10.6% |
| Headline class: m&a | 90 | 67.8% | 14.4% | 5.6% | 12.2% |
| Headline class: buyback | 58 | 51.7% | 29.3% | 1.7% | 17.2% |
| Headline class: offering | 42 | 73.8% | 0.0% | 11.9% | 14.3% |
| Headline class: insider | 39 | 17.9% | 71.8% | 5.1% | 5.1% |
| Session part: 04:00-09:30 | 1,467 | 35.8% | 46.2% | 11.5% | 6.5% |
| Session part: 16:00-20:00 | 1,301 | 37.7% | 38.1% | 16.8% | 7.5% |
| Session part: overnight | 207 | 12.1% | 57.5% | 10.1% | 20.3% |
| Session part: weekend | 184 | 25.5% | 70.7% | 0.0% | 3.8% |
| Session part: 09:30-16:00 | 171 | 21.1% | 67.3% | 6.4% | 5.3% |
| Tier: 100M-1B | 1,546 | 32.8% | 47.7% | 12.1% | 7.4% |
| Tier: 25-100M | 1,315 | 39.9% | 38.2% | 15.4% | 6.5% |
| Tier: >1B | 469 | 19.4% | 63.5% | 6.2% | 10.9% |
| Prompt period: from 2026-09-22 | 2,126 | 37.6% | 49.1% | 6.8% | 6.4% |
| Prompt period: before 2026-09-22 | 1,204 | 26.8% | 41.0% | 22.7% | 9.5% |
| Period: D | 2,110 | 31.5% | 43.7% | 15.7% | 9.1% |
| Period: C | 1,220 | 37.6% | 50.4% | 7.0% | 4.9% |


### S1 precision: share of items followed by a move of 5 percent or more against SPY by the close of the next session

| Split | Escalated item and ticker pairs | Share followed by a move | Discarded pairs | Share followed by a move |
|---|---|---|---|---|
| All | 9,773 | 19.6% | 42,709 | 11.0% |
| Headline class: other | 3,372 | 14.5% | 25,266 | 10.5% |
| Headline class: rating | 1,690 | 14.0% | 8,372 | 12.8% |
| Headline class: guidance | 717 | 29.4% | 3,478 | 8.6% |
| Headline class: earnings | 1,702 | 36.7% | 2,427 | 16.6% |
| Headline class: contract | 460 | 13.5% | 1,086 | 8.9% |
| Headline class: m&a | 743 | 14.8% | 337 | 7.4% |
| Headline class: clinical | 498 | 14.9% | 581 | 13.4% |
| Headline class: insider | 157 | 8.9% | 648 | 8.8% |
| Headline class: buyback | 311 | 17.4% | 490 | 7.1% |
| Headline class: offering | 123 | 32.5% | 24 | 16.7% |
| Session part: 09:30-16:00 | 2,921 | 14.5% | 20,287 | 11.1% |
| Session part: 04:00-09:30 | 3,935 | 20.4% | 12,320 | 11.1% |
| Session part: 16:00-20:00 | 2,057 | 28.1% | 5,621 | 11.1% |
| Session part: overnight | 522 | 9.0% | 2,650 | 10.7% |
| Session part: weekend | 338 | 18.3% | 1,831 | 10.3% |
| Tier: 100M-1B | 4,865 | 17.7% | 19,433 | 10.6% |
| Tier: >1B | 2,170 | 12.7% | 15,684 | 9.9% |
| Tier: 25-100M | 2,738 | 28.3% | 7,592 | 14.4% |
| Prompt period: from 2026-09-22 | 6,699 | 19.0% | 27,237 | 9.9% |
| Prompt period: before 2026-09-22 | 3,074 | 20.9% | 15,472 | 13.0% |


### S2 analyst direction by period (liquid names, one per ticker, session and direction; entries from 2026-08-03)

| Period | Call | Theses | With 1 session | Right at 1 | Mean excess at 1 | t at 1 | With 5 sessions | Right at 5 | Mean excess at 5 | t at 5 |
|---|---|---|---|---|---|---|---|---|---|---|
| to 2026-08-21 | up | 624 | 624 | 47.9% | -0.08% | -0.01 | 624 | 46.5% | -0.61% | -1.44 |
| to 2026-08-21 | down | 83 | 83 | 48.2% | -0.27% | -1.05 | 83 | 53.0% | -0.08% | -0.19 |
| 2026-08-22 to 2026-10-04 | up | 277 | 277 | 37.2% | -1.17% | -4.27 | 277 | 32.9% | -2.19% | -6.14 |
| 2026-08-22 to 2026-10-04 | down | 277 | 277 | 56.3% | 0.75% | 2.39 | 277 | 59.6% | 1.51% | 3.49 |
| 2026-10-05 to 2026-11-01 | up | 399 | 399 | 55.9% | 0.33% | -0.10 | 399 | 63.9% | 1.20% | 0.95 |
| 2026-10-05 to 2026-11-01 | down | 391 | 391 | 40.7% | -1.17% | -1.53 | 391 | 33.8% | -2.48% | -0.90 |
| from 2026-11-02 | up | 343 | 337 | 52.5% | 0.38% | 0.85 | 282 | 50.7% | -0.37% | -0.08 |
| from 2026-11-02 | down | 514 | 501 | 45.1% | -0.91% | -1.40 | 456 | 48.2% | -0.48% | -0.63 |


### S3 vetoes: move in the direction of the vetoed trade after the veto, less 0.10 percent (NOT against SPY)

| Kind | Veto reason | Rows | Mean 30 min | Median 30 min | Mean 2 h | Median 2 h | Mean close | Median close |
|---|---|---|---|---|---|---|---|---|
| drift_short | LONG_ONLY | 146 | 0.60% | -0.16% | 0.81% | -0.14% | 1.07% | 0.26% |
| eh_shadow | EH_LIQUIDITY | 1,422 | 0.40% | -0.03% | 0.54% | 0.05% | 0.31% | 0.14% |
| eh_shadow | LONG_ONLY | 1,019 | -0.09% | -0.13% | 0.02% | -0.14% | 0.09% | 0.14% |
| eh_shadow | CREDIBILITY | 826 | 0.19% | -0.10% | 0.22% | -0.10% | -0.19% | -0.26% |
| eh_shadow | WOULD_TRADE | 680 | -0.30% | -0.22% | -0.24% | -0.25% | -0.64% | -0.50% |
| eh_shadow | SHORT_UNAVAILABLE | 418 | -5.47% | -0.08% | -4.51% | 0.49% | -3.34% | 2.15% |
| eh_shadow | GATE_WINDOW | 242 | -0.03% | -0.07% | 0.01% | -0.08% | 0.05% | -0.09% |
| eh_shadow | SSR_RESTRICTED | 99 | -0.19% | -0.11% | -0.80% | -0.24% | -1.60% | 0.34% |
| eh_shadow | GATE_EXTENDED | 93 | 0.55% | -0.18% | -0.09% | -0.55% | -1.74% | -0.63% |
| fade | WOULD_TRADE | 57 | 0.64% | 0.35% | 0.55% | 0.44% | 0.79% | 0.76% |
| intraday | GATE_NO_CONFIRM | 676 | -0.15% | -0.12% | -0.17% | -0.15% | -0.09% | -0.15% |
| intraday | CREDIBILITY | 128 | -0.60% | -0.18% | -0.64% | -0.25% | -0.50% | -0.15% |
| intraday | LONG_ONLY | 125 | 0.48% | 0.19% | 0.60% | 0.24% | 0.68% | 0.26% |
| intraday | SHORT_UNAVAILABLE | 106 | 1.51% | -0.02% | -0.50% | -0.09% | -0.03% | 0.36% |
| intraday | GATE_WINDOW | 92 | -0.12% | -0.02% | -0.05% | -0.01% | -0.37% | -0.30% |
| open_handoff | GATE_EXTENDED | 217 | -0.79% | -0.55% | -0.47% | -0.51% | -0.16% | -0.10% |
| open_handoff | PRICED_IN | 178 | -0.14% | -0.19% | -0.23% | -0.14% | -0.16% | 0.04% |
| open_handoff | SHORT_UNAVAILABLE | 79 | -0.25% | -0.10% | -0.65% | 0.12% | -0.45% | 0.19% |
| open_handoff | LONG_ONLY | 74 | 0.97% | -0.10% | 1.72% | 0.35% | 1.92% | -0.04% |
| scanner | SCANNER_STRUCTURE | 151 | 0.18% | -0.26% | 0.39% | 0.04% | 0.50% | 0.03% |
| scanner_reject | ANALYST_REJECT | 53 | -1.74% | -0.10% | -0.77% | 0.62% | 4.15% | 1.43% |
| eh_shadow | (all reasons) | 4,799 | -0.38% | -0.10% | -0.24% | -0.10% | -0.37% | -0.03% |
| intraday | (all reasons) | 1,219 | 0.11% | -0.10% | 0.02% | -0.12% | 0.17% | -0.11% |
| open_handoff | (all reasons) | 652 | -0.30% | -0.19% | -0.25% | -0.14% | -0.09% | -0.16% |
| scanner | (all reasons) | 250 | 0.16% | -0.02% | 0.24% | 0.06% | 0.78% | 0.13% |
| drift_short | (all reasons) | 146 | 0.60% | -0.16% | 0.81% | -0.14% | 1.07% | 0.26% |
| fade | (all reasons) | 64 | 0.13% | 0.35% | -0.34% | 0.16% | 0.19% | 0.16% |
| scanner_reject | (all reasons) | 53 | -1.74% | -0.10% | -0.77% | 0.62% | 4.15% | 1.43% |
| shadow_short | (all reasons) | 14 | -0.23% | -0.59% | 0.52% | 0.36% | 1.34% | 1.84% |


### Appendix 1: 20 random class B days

| Stock | Day | Move against SPY | Move bar starts | News received | Triage | Headline |
|---|---|---|---|---|---|---|
| ADBE | 2026-10-22 | 7.3% | 10:30 | 10-22 09:32:18 | DISCARD | Adobe and BWT Alpine Formula One Team Announce Global Partnership |
| ARES | 2026-08-03 | 6.8% | 10:00 | 08-03 09:53:44 | SUPPRESS | BMO Capital Maintains Market Perform on Ares Management, Raises Price Target to $134 |
| CHTR | 2026-11-10 | 11.0% | 12:00 | 11-10 09:33:20 | ESCALATE | Charter Communications Announces Tender Offers for Eight Series of Notes |
| DVA | 2026-10-29 | 5.5% | 10:00 | 10-29 09:33:08 | DISCARD | DaVita Recognized as a 2026 Freedom-Centered Organization by WorldBlu |
| DXC | 2026-11-19 | -5.3% | 10:30 | 11-19 09:33:35 | never sent | DXC Technology Announces Innovation Initiative with Cisco |
| FDS | 2026-09-10 | -5.2% | 14:00 | 09-10 13:29:43 | DISCARD | OpenAI Launches ChatGPT For Financial Services With GPT-6 Astra Reasoning; ChatGPT For Financial Services Developed With Morgan Stanley & Evercore Partnership; Working With Factset, S&P Global, Preqin & Datasite On Shared Sign-In & Entitlement Integrations For ChatGPT For Financial Services |
| FLY | 2026-11-20 | -5.7% | 10:30 | 11-20 09:33:34 | DISCARD | J.P. Morgan Maintains Firefly Aerospace Buy Rating, Adjusts Price Target |
| GRAL | 2026-10-01 | -5.6% | 13:00 | 10-01 09:55:12 | DISCARD | Guggenheim Maintains Buy on GRAIL, Raises Price Target to $155 |
| HRL | 2026-10-22 | 5.7% | 10:00 | 10-22 09:33:18 | DISCARD | Hormel Foods Launches HORMEL® BLACK LABEL® Portion Pack Bacon |
| HURN | 2026-11-09 | -5.5% | 15:00 | 11-09 09:35:20 | DISCARD | Barrington Research Adjusts Huron Consulting Price Target to $217 |
| ICUI | 2026-10-22 | 5.8% | 10:00 | 10-22 09:33:18 | DISCARD | ICU Medical Announces Time of Third Quarter 2026 Earnings Conference Call |
| IOVA | 2026-09-24 | 6.1% | 14:00 | 09-24 09:55:24 | ESCALATE | Goldman Sachs Reinstates Buy on Iovance Biotherapeutics, Announces $15 Price Target |
| IPST | 2026-08-18 | 113.9% | 10:30 | 08-18 09:50:28 | DISCARD | Why Is IP Strategy Stock Falling Today? |
| KTOS | 2026-11-09 | 5.0% | 10:00 | 11-09 09:34:20 | DISCARD | UBS Adjusts Price Target for Kratos Defense & Security Solutions |
| MRNA | 2026-09-01 | 10.6% | 11:30 | 09-01 11:27:33 | DISCARD | Moderna Stock Climbs Tuesday: What's Going On? |
| SITM | 2026-11-03 | 6.2% | 15:30 | 11-03 14:03:20 | DISCARD | Rosenblatt Maintains Buy Rating and Raises Price Target for SiTime |
| SOFI | 2026-08-28 | -5.6% | 11:30 | 08-28 10:51:22 | never sent | SoFi Stock Edges Lower Friday: What's Going On? |
| TEM | 2026-11-20 | -5.7% | 10:00 | 11-20 09:33:34 | DISCARD | Tempus AI CEO Eric Lefkofsky Sells $1.08 Million in Shares |
| VSAT | 2026-10-28 | 11.0% | 13:00 | 10-28 09:33:08 | DISCARD | Viasat and Space42 Sign MoU with Terrestar Solutions for Satellite Interoperability |
| WSO | 2026-10-22 | 8.4% | 10:30 | 10-22 09:33:18 | DISCARD | Watsco, Inc. Signs $750 Million Unsecured Senior Revolving Credit Facility |


### Appendix 2: 20 random group N signals

| Stock | Day | Signal bar ends | Move at the signal | Earliest real news received | Real items | Headline |
|---|---|---|---|---|---|---|
| APO | 2026-08-11 | 10:30 | 4.9% | 08-10 18:00:22 | 3 | Here's How Much $1000 Invested In Apollo Global Management 15 Years Ago Would Be Worth Today |
| AVPT | 2026-10-06 | 10:00 | 4.8% | 10-06 05:19:09 | 2 | BMO Capital Initiates Coverage On AvePoint with Outperform Rating, Announces Price Target of $17 |
| BMRN | 2026-11-03 | 10:30 | -5.9% | 11-02 18:02:20 | 3 | BioMarin Pharmaceutical Inc. Reports Third Quarter 2026 Financial Results |
| BP | 2026-11-02 | 11:30 | -4.2% | 11-02 04:32:20 | 2 | BP Sells 65% Stake in Castrol to Stonepeak for $6 Billion |
| CAPR | 2026-11-16 | 10:00 | -5.5% | 11-13 17:33:36 | 3 | Analysts Update Ratings and Price Targets for Capricor Therapeutics |
| CAT | 2026-11-11 | 13:30 | 4.1% | 11-10 16:32:20 | 1 | Coastal Construction Equipment Launches as Authorized Cat Compact Dealer in South Florida |
| CPAY | 2026-11-05 | 10:00 | 12.5% | 11-04 18:02:20 | 3 | Corpay Reports Third Quarter 2026 Financial Results |
| CVNA | 2026-11-02 | 10:00 | 6.7% | 11-02 07:33:20 | 1 | Carvana Announces Jersey Patch Partnership with Arizona Athletics |
| DXYZ | 2026-08-12 | 10:30 | -4.3% | 08-12 09:43:26 | 1 | 'Lightspeed Seeks $600 Million for Anthropic, OpenAI Wagers' - Bloomberg |
| ENOV | 2026-08-07 | 12:00 | -5.7% | 08-07 09:53:35 | 1 | Wells Fargo Maintains Overweight on Enovis, Lowers Price Target to $39 |
| EQX | 2026-08-06 | 11:00 | 4.4% | 08-05 17:20:03 | 3 | Equinox Gold Raises Dividend From $0.06 To $0.09 Per Share |
| HP | 2026-11-24 | 10:00 | 4.4% | 11-24 09:34:35 | 1 | Morgan Stanley Raises Helmerich & Payne Price Target |
| MDLN | 2026-08-06 | 11:00 | -4.1% | 08-06 10:22:13 | 1 | Stifel Maintains Buy on Medline, Lowers Price Target to $45 |
| MOH | 2026-08-14 | 15:00 | 4.2% | 08-13 19:30:33 | 1 | Here’s How Much You Would Have Made Owning Molina Healthcare Stock In The Last 15 Years |
| MTZ | 2026-11-02 | 10:30 | 6.8% | 11-02 07:33:21 | 1 | Truist Securities Adjusts Price Target on MasTec to $332 From $380, Keeps Buy Rating |
| POWI | 2026-11-13 | 10:30 | -4.8% | 11-13 07:33:21 | 1 | Roth Capital Partners Initiates Coverage of Power Integrations with Buy Rating |
| S | 2026-09-15 | 13:00 | 4.3% | 09-15 07:49:46 | 2 | Jim Cramer: Buy This Energy Stock, It Is ‘Terrific’ |
| SNDX | 2026-10-13 | 10:00 | -17.7% | 10-12 16:01:58 | 2 | Syndax Says Phase 2 Trial Of Axatilimab In Idiopathic Pulmonary Fibrosis Missed Primary Endpoint, Halts IPF Development |
| TER | 2026-09-01 | 10:00 | -5.0% | 09-01 08:02:37 | 1 | Jim Cramer: This Industrial Stock Goes Down When Crude Oil Goes Higher |
| TXG | 2026-11-02 | 11:00 | -7.1% | 11-02 09:33:20 | 1 | 10x Genomics Launches Sentira Single Cell AI Analysis Application |
