# Current state 2026-12-07, fourth note of the day (Monday, 20:30 CT, market closed)

This file is the newest state note. It adds to `claude_current-state-2026-12-07v3.md` (news supplier change, news timing study), through it to `claude_current-state-2026-12-07v2.md` and `claude_current-state-2026-12-05.md`, which holds the account, performance, defects and rollback sections. Account and performance figures were not refreshed.

## Version live

`v0.32.2` (tag), unchanged. `main` is past the tag by documents, research scripts, fixtures and tests only. No service was restarted, no config or migration changed, no order placed, no model server started.

## Filings index study H1, 2026-12-07: no cell passes

Full write up: `claude_filings-index-review-2026-12-07.md`. Spec from the design chat: `design_filings-index-spec-2026-12-07.md` (branch `design/filings-index`, merged). Script `ops/tools/research/h1.py`, tests `tests/unit/test_h1.py`, results in `/home/trader/research/sec/h1/`.

* Download: the SEC filing index of all 2,505 names that had a liquid day between 2016-03-01 and 2024-12-31. 4,503 requests between 18:27 and 19:46 CT, at most one per second, no refusal, no name skipped. Ian allowed the start before 21:00 Central for this one evening. Kept: 504,010 8-K filings and 13,514 amended ones, back to 1994, in `8k_index.jsonl` (84 MB). This index is now on the machine for later studies.
* Checks: the acceptance time in the index is UTC (200 of 200 filings agree with the journal's EDGAR feed). Item codes are present in every year. 2016 and 2017 are as complete as 2022 and 2023 (11.3 against 11.0 filings per name a year).
* Part A: twelve filing types by item code, hold 5 and 20 sessions, long and short, 48 cells. All fail. No cell has a train t of 3.0; the highest is 2.67 and that cell loses in validation. Seven short cells fail on the t line alone, with t between 0.01 and 2.10; random easy to borrow names shorted on the same days were also positive in validation, so this is a weak general drift and not an item code effect.
* Part B: a liquid name closes 5 percent or more away from SPY, with an 8-K (follow) or without one (fade), hold 5 and 10 sessions, long and short, 8 cells. All fail. In no cell does having an 8-K or not separate the outcome.
* List of passed cells frozen as empty in `ops/tools/research/h1_passed.json`.
* Found on the way: the price file `/home/trader/research/combo/daily.pkl` holds a few faulty bars (SLND early 2023, ASTI August 2022). They distort some means and worst trade figures, not medians and not any verdict. Not repaired.
* Nothing from 2025-01-01 on was computed. The holdout stays locked.
* Nothing was built in `src/`.

## What has now been tested and failed (addition)

Trading the 8-K item code alone (items 1.01, 1.02, 2.01, 2.03, 2.05, 2.06, 3.02, 4.01, 4.02, 5.02, 7.01 alone, 8.01 alone), entry at the next open, hold 5 or 20 sessions, long or short, 2016 to 2024. Following a 5 percent daily move that has an 8-K and fading one that has none, hold 5 or 10 sessions, 2016 to 2024.

## Open items

* Everything open in the earlier notes stands, including the news supplier change and the three 23/5 data checks before the open.
* New, small: faulty bars in the research price file (see above), for whoever next uses means from it.

## Rollback

Nothing to roll back: no running code, config or data changed.
