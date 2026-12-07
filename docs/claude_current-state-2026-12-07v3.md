# Current state 2026-12-07, third note of the day (Monday, 17:30 CT, market closed)

This file is the newest state note. It adds to `claude_current-state-2026-12-07v2.md`, which still holds the five research results of today, and through it to `claude_current-state-2026-12-05.md`, which holds the account, performance, defects and rollback sections. Account and performance figures were not refreshed.

## Version live

`v0.32.2` (tag), unchanged. `main` is past the tag by documents, research scripts, fixtures and tests only. No service was restarted, no config or migration changed, no order placed, no model server started.

## New finding that concerns the live system: the news feed changed supplier on 2026-10-21

Found during the news timing study. Details at the top of `claude_news-timing-review-2026-12-07.md`.

* The Alpaca news feed (journal source `alpaca_benzinga`) delivered Benzinga items until 2026-10-21. Since 2026-10-22 every item is from a supplier named `fiscal.ai`.
* The new items arrive in batches about every 30 minutes instead of within a second, and are mostly press releases and analyst rating notes.
* The live news lane and triage have therefore worked on late, batched news for about six weeks. Nothing in the repo recorded this. No change was made today; it is a question for the design chat and Ian (what the Alpaca subscription now includes, and whether the news lane's timing assumptions still hold).
* The rise in recorded feed silences from October (facts document, section G) is this batch pattern.

## Facts document for the design chat, 2026-12-07

`claude_research-facts-2026-12-07.md` (commit d97ffc2): what news, decisions, counterfactuals, price data, SEC files and models exist on the machine. Read only.

## Movers and news timing (study M) and scorecard (study S), 2026-12-07: no cell passes

Full write up: `claude_news-timing-review-2026-12-07.md`. Spec and programme from the design chat: `design_news-timing-and-scorecard-spec-2026-12-07.md`, `design_overnight-research-programme-draft-2026-12-07.md` (branch `design/news-timing`, merged as commit ed97436). Script `ops/tools/research/newsm.py`, tests `tests/unit/test_newsm.py`, results in `/home/trader/research/newsm/`.

* Housekeeping: the SEC study files of 12-03 are now also in `/home/trader/research/sec/` (659 MB), safe from a reboot. Feed check for 2026-11-18: the journal holds all 1,699 items the Alpaca API lists, none missing.
* Part 1 (description): of 11,255 liquid stock days that closed 5 percent or more away from SPY between 2026-08-03 and 2026-11-27, about 27 to 31 percent had a real news item before the open, 1 to 2 percent had one in the session before the move, and 46 to 59 percent had no item at all. 58 percent of the moves were half done by 10:00 New York.
* Part 2 (the test): a 4 percent move in the session on a liquid name, with news (follow it) or without news (fade it), exit near the close or after five sessions, long and short. 26,104 signals. All eight cells fail; none has a discovery t near 3, and in no cell does the news group beat the group without news. List of passed cells frozen as empty in `ops/tools/research/newsm_passed.json` (commit b2924df).
* Scorecard: triage does sort items by the size of the later move (19.6 percent of escalated items followed by a 5 percent move against 11.0 percent of discarded ones; earnings headlines 36.7 against 16.6). The analyst's direction is not reliable in any period. Veto reasons are near zero after cost.
* Three candidates named for forward scoring only (escalated earnings headlines, escalated items after the close, escalated items on the smallest liquidity tier). All concern the size of a move, not its direction.
* The check period (November) lies wholly on the new supplier's feed and discovery mostly on Benzinga, so the two periods are not the same feed.
* Nothing was built in `src/`.

## What has now been tested and failed (addition)

Following a 4 percent session move that has a news item, and fading one that has none, on liquid names, exit the same day or after five sessions, long and short, August to November 2026 (no difference between moves with and without news).

## Open items

* Everything open in `claude_current-state-2026-12-07v2.md` and `claude_current-state-2026-12-05.md` stands, including the three 23/5 data checks before the open that were not done on 2026-12-07.
* New: decide what to do about the news supplier change.

## Rollback

Nothing to roll back: no running code, config or data changed.
