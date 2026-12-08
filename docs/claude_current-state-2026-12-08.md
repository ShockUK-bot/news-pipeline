# Current state 2026-12-08 (Tuesday, 10:50 CT, market open)

This file is the newest state note. It adds to `claude_current-state-2026-12-07v4.md` (filings index study), `claude_current-state-2026-12-07v3.md` (news supplier change, news timing study), `claude_current-state-2026-12-07v2.md` and `claude_current-state-2026-12-05.md`, which holds the account, performance, defects and rollback sections. Account and performance figures were not refreshed.

## Version live

`v0.32.2` (tag), unchanged. `main` is past the tag by documents, research scripts, fixtures and tests only. No pipeline service was restarted, no config or migration changed, no order placed.

## Service actions since the last note

Only `llama-heavy.service`, by the labelling job: started 2026-12-07 21:06 CT, stopped by the morning guard at 08:15 CT, started again 2026-12-08 08:53 CT, stopped by the job at 10:28 CT. It is not running now. `llama-a1` and `llama-a2` were not touched and are active.

The second start was in market hours, outside the spec's window, on Ian's word. While the heavy model ran next to the live models in the session (08:55 to 10:28 CT), the machine had under 1 GB of memory available and about 5 GB in swap. Both live models passed every health check (173 checks, one every 30 seconds). Memory is back to normal (about 76 GB available). Worth knowing for the future: the heavy model beside both live models leaves almost no memory, at night as well (about 4 GB available on 2026-12-07 at 21:15).

## News labels study (L and E), 2026-12-08: no cell passes

Full write up: `claude_news-labels-review-2026-12-08.md`. Spec from the design chat: `design_news-labels-spec-2026-12-07.md` (branch `design/news-labels`, merged). Status note of the night: `claude_news-labels-status-2026-12-07.md`. Scripts `ops/tools/research/newsl_members.py`, `newsl_label.py`, `newsl.py`; tests `tests/unit/test_newsl_label.py`, `tests/unit/test_newsl.py`. Results in `/home/trader/research/newsl/`.

* The heavy model labelled 25,822 news items received before the open (August to November 2026, one liquid ticker each) with one of 22 kinds of news, seeing only the text. 12.3 hours of sending. Not one invalid reply. All five keyword gates passed (the gate for cut forecasts narrowly, 85.4 percent against 85).
* The label file is frozen by hash in `ops/tools/research/newsl_labels_frozen.json` (commit 965ba0d). The labels are on disk in `/home/trader/research/newsl/labels.jsonl` and can be used again.
* Event study: ten kinds of news with the side fixed in advance, entry at the 09:30 open, exit the same day or after five sessions, 20 cells. All fail. The highest discovery t is 1.40 where 3.0 was needed. Buying after a contract win or an analyst upgrade lost clearly in discovery. Good and bad news had mostly already moved the stock before the open.
* The closest to a positive result is buying after a raised forecast for five sessions (plus 0.58 percent in discovery, plus 0.92 in check), but the t is 0.32 and it rests on a few crowded days.
* List of passed cells frozen as empty in `ops/tools/research/newsl_passed.json` (commit cb386be).
* Nothing was built in `src/`.

## What has now been tested and failed (addition)

Buying or shorting at the 09:30 open on the kind of news the heavy model reads from an item received before the open (raised or cut forecast, analyst upgrade or downgrade, contract win, trial or regulatory news, buyback or dividend raise, offering, legal trouble), exit the same day or after five sessions, August to November 2026.

## Open items

* Everything open in the earlier notes stands, including the news supplier change and the three 23/5 data checks before the open.
* The dated permissions in the research scripts (`H1_EARLY_DATE`, `NEWSL_EARLY_DATE`) only act on the one date named when a job is started; nothing is set now.

## Rollback

Nothing to roll back: no running code, config or data changed.
