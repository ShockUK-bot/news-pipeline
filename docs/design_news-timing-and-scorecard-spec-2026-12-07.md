# Specification: movers and news timing (study M) and scorecard (study S)

Date: 2026-12-07. Written by the design chat. For Claude Code on the trading machine. Status: APPROVED by Ian 2026-12-07, including the forward lock for journal studies (discovery, check, then proof only from news received after the finalists are frozen). Facts used: `docs/claude_research-facts-2026-12-07.md`. Programme: `docs/design_overnight-research-programme-draft-2026-12-07.md`.

## 0. Limits

* Research only. Nothing in `src/` or `config/`, no migration, no service start, stop or restart, no orders, no model call. Database access is SELECT on a read only connection.
* Scripts go in `ops/tools/research/` with unit tests. Results go outside the repo in `/home/trader/research/newsm/`.
* Run outside 08:30 to 15:00 Central, detached, lowest priority.
* The pass marks and the number of cells below are fixed. If something in this document cannot be done as written, stop and report; do not choose a replacement.
* No bar after 2026-12-04 is used. No price before 2026-08-03 is used for any outcome.

## 1. Housekeeping first (no results involved)

1. Copy the folder of SEC study files from the temporary location named in section H of the facts document to `/home/trader/research/sec/`. Copy, do not move.
2. Feed check, read only. For Wednesday 2026-11-18, page the Alpaca news REST API for the whole New York day and compare with `news.news_items` where `source = 'alpaca_benzinga'`: items in both, in the API only, in the journal only, and how many of the API only items were created inside a recorded silence. Report the source names the API gives. If more than 5 percent of the API's items for that day are missing from the journal, say so at the top of the review, and carry on.

## 2. Definitions

| Term | Meaning |
|---|---|
| Liquid | Previous close 5 dollars or more and 20 day average dollar volume 25 million or more, point in time, from `/home/trader/research/combo/daily.pkl`, and the name has a 30 minute file in `/home/trader/research/combo4h/m30/` |
| News item | First revision of an item with `source = 'alpaca_benzinga'`, matched through `symbols`. Time used is `received_ts` |
| Mover headline | A news item whose lower cased headline matches any of: `shares are trading`, `stock is trading`, `shares of .* are`, `why .* (shares|stock) (is|are)`, `what's going on with`, `what's happening with`, `movers`, `gainers`, `losers`, `moving (higher|lower)`, `trading (higher|lower)`, `stocks? (to watch|moving)`, `52.week (high|low)`, `hits? new (high|low)`. These describe a move and are NOT news for this study. Report how many were removed |
| Real news | A news item that is not a mover headline |
| Discovery | Sessions 2026-08-03 to 2026-10-30 |
| Check | Sessions 2026-11-02 to 2026-11-27 |
| Easy to borrow | Today's flag in `assets.json`. Stated as a limit |
| Excess | Trade return after 0.10 percent round trip cost, minus SPY's return from the same entry time to the same exit time on the 30 minute bars, with the sign of the trade's side |

## 3. Study M, part 1: where the news was (description, no pass mark)

Population: every liquid stock and session in discovery or check on which the close is 5 percent or more away from the previous close after subtracting SPY's move.

For each, find:

* `gap_share`: the share of the day's move already present at the 09:30 open.
* `move_bar`: the first 30 minute bar whose close is at least half of the day's final move away from the previous close, in the day's direction.
* The earliest real news item received from 16:00 New York on the previous session to 16:00 on the day.

Class of the day:

| Class | Rule |
|---|---|
| A, before the open | Earliest real news received before 09:30 |
| B, before the move | Received in the session and before the start of `move_bar` |
| C, after the move | Received at or after the start of `move_bar` |
| D, mover headline only | No real news, at least one mover headline |
| E, nothing | No Benzinga item at all |

Tables, each split by discovery and check, up and down moves, and three liquidity tiers (25 to 100 million, 100 million to 1 billion, above 1 billion):

1. Count and share of days in each class.
2. For classes A and B: what triage did with the earliest item (ESCALATE, DISCARD, SUPPRESS, never sent), and whether an analyst thesis, a gate decision and an order exist for it.
3. For classes C, D and E: the share where a recorded Benzinga silence covers the start of `move_bar`.
4. For classes A and B: median `gap_share`, and the median share of the day's move still to come from the achievable entry (the 09:30 open for class A; the open of the first bar that starts after `received_ts` for class B) to the close. This figure is signed by the day's final direction, so it uses hindsight. Label it "description only, not a trading result".
5. The same counts with an SEC item (`source = 'edgar'`, forms 8-K and 6-K only) in place of Benzinga, as a second view.

## 4. Study M, part 2: moves with news against moves without (the test)

Signal, no hindsight: on a liquid name, the first 30 minute bar of the session, ending 10:00 to 15:00 New York, whose close is 4 percent or more above or below the previous close. One signal per name per session.

Group N: at least one real news item for the ticker received from 16:00 New York on the previous session up to the close of the signal bar. Group X: none (mover headlines do not count, in either direction).

Entry at the open of the next bar. Two exits: `day`, the open of the 15:30 bar the same session; `5d`, the 09:30 open five sessions later.

The eight cells:

| Cell | Group | Trade | Exit | Side that is tested |
|---|---|---|---|---|
| 1, 2 | N | follow the move | `day` | up moves bought; down moves shorted, easy to borrow only |
| 3, 4 | N | follow the move | `5d` | same |
| 5, 6 | X | fade the move | `day` | down moves bought; up moves shorted, easy to borrow only |
| 7, 8 | X | fade the move | `5d` | same |

Odd numbers are the long leg, even numbers the short leg. Also report, for information, the four mirror trades (fade N, follow X) and the short legs on names that are not easy to borrow. No other variant, threshold, time window or exit may be run.

Pass mark for a cell, every line must hold:

1. Discovery: at least 300 trades on at least 40 sessions. Check: at least 100 trades on at least 12 sessions.
2. Discovery: mean excess and median excess both above zero.
3. Discovery: t of 3.0 or more on daily mean excess (one value per session). The bar is 3 and not 2 because eight cells are tested.
4. Discovery: mean excess higher than the same trade in the other group (for example follow N against follow X), with t of 2.0 or more on the daily differences.
5. Discovery: median excess still above zero after removing the ten sessions with the most trades.
6. Check: mean excess and median excess both above zero, and mean excess higher than the same trade in the other group.

A cell that passes is a candidate for forward scoring only. It is not a lane.

Also report for every cell: trades, names, sessions, mean and median plain return, winners, worst trade, share of trades more than 5 percent against the position at any bar, results by liquidity tier, and by month.

After the tables are complete, write the list of passed cells to `ops/tools/research/newsm_passed.json` and commit it, even if it is empty.

## 5. Study S: scorecard (three tables, no pass mark)

Nothing is selected in this study. At most three filters may be named at the end as candidates for forward scoring, each with the table row that suggested it.

**S1, triage around large moves.** Uses the population and classes of section 3.

* Recall: for class A and B days, the share whose earliest real news item was escalated, discarded, suppressed or never sent, split by headline class (the `CLASSES` patterns in `news_study.py`), by session part, by liquidity tier, and by triage prompt period (before 2026-09-22, from 2026-09-22).
* Precision: of all real news items on liquid names that triage escalated, the share followed by a move of 5 percent or more against SPY by the close of the next session after receipt. The same for discarded items. Same splits.

**S2, analyst direction by period.** The selection of `news_study.py` (THESIS rows, origin `news` or `eh_shadow`, liquid names, one per ticker, session and direction). Share right and mean excess at 1 and 5 sessions, up calls and down calls apart, for four periods: to 2026-08-21, 2026-08-22 to 2026-10-04, 2026-10-05 to 2026-11-01, from 2026-11-02. Entry as in that study.

**S3, vetoes.** `journal.gate_counterfactuals`, complete rows only. By kind and by veto reason: rows, and the mean and median move in the direction of the vetoed trade at 30 minutes, 2 hours and the close, as recorded in the table, less 0.10 percent. These figures are not against SPY because the table does not hold it; say so. Show only reasons with 50 rows or more.

## 6. Tests and checks

* Unit tests: the mover headline patterns on 30 hand written headlines; the class rule on built examples; part 2 against a slow bar by bar simulation; no bar after the exit is read; no trade enters outside discovery and check.
* Print 20 random class B days and 20 random group N signals with their headlines and times in an appendix, so a person can read whether "news first" is true.

## 7. Output

`docs/claude_news-timing-review-2026-12-XX.md`: a one line verdict per cell, the tables above, the feed check, the limits (five months, today's names only, today's borrow flag, 30 minute entry, no dividends), and how it was run. Then a new current state note.
