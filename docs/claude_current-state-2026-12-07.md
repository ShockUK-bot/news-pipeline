# Current state 2026-12-07 (Monday, 12:50 CT, market open)

Adds to `claude_current-state-2026-12-05.md`, which still holds the account, performance, defects and rollback sections. The only change since that file is the signal combination search on 4 hour bars (research only). Account and performance figures were not refreshed in this session: the market session of 2026-12-07 is still running.

## Version live

`v0.32.2` (tag), unchanged. `main` is past the tag by documents, research scripts, fixtures and tests only; nothing running reads them. No service was restarted, no config or migration changed, no order placed.

## Signal combination search on 4 hour bars 2026-12-07: FAIL on both sides

Full write up: `claude_combo-search-4h-review-2026-12-07.md`. How to reproduce: `claude_combo-search-4h-status.md`.

* Ian asked for the 4 hour phase of the combination search spec because he trades the indicators on the 4 hour chart. He allowed the fetch and the search to run during the market session. No rate limit error appeared in the live services.
* 30 minute bars from 2016-01-04 to 2026-12-04 were fetched for all 2,959 names with at least one liquid day, plus SPY (3.9 GB in `/home/trader/research/combo4h/m30/`). The 4 hour bars built from them match Ian's two TSLA 4 hour exports (median close difference about 0.01 percent).
* The same 5,568 rules per side, windows 6, 10, 20, 40 bars, mean reversion window 100. Train 2017-03-14 to 2022-05-24, validation 2022-05-25 to 2024-12-31. 2,768 names.
* Adaptive trend: the task asked for lengths from daily bars. The vendor's 4 hour export follows the formula on the 4 hour closes (98.2 percent state agreement against 91.2). Ian chose the formula on the 4 hour closes before any result.
* Long: 0 rules pass the train filter. No rule has a median excess over SPY above zero in train or validation (best -1.5 percent). 185 of 200 shuffled searches did better than the real one.
* Short, easy to borrow: 8 rules pass the train filter, all fail validation (median about -2 percent). No rule has a positive validation median.
* No finalists on either side (frozen as empty lists in commits 3c4c24e and 392f7d6). The holdout from 2025-01-01 was never computed and is still untouched.
* Open point for the design chat: the TSLA example in the task (16 trades, median +9.0 percent) most likely uses the ATR indicator's displayed signals with the wait of 20 bars. The spec grid uses the raw flip with no wait, so the example itself was not tested and was not added after the fact. If it is wanted, it is a single rule to specify with a pass mark in advance; the bars are on disk.

## Other notes from this session

* The 300 name 30 minute files of the ATR study were copied from a temporary folder to `/home/trader/research/atr/m30/`.
* Next step 1 of the 12-05 file (the three 23/5 data checks before 09:30 ET on Monday 2026-12-07) was NOT done in this session. It is still open and now needs the next session before the open.
* All other defects, open items and next steps of `claude_current-state-2026-12-05.md` stand unchanged.

## What has now been tested and failed (addition)

Combinations of the decoded TradingView blocks on 4 hour bars (mean reversion dots with window 100, envelope breach, raw ATR flip, trend model crosses, adaptive trend) within 3 to 20 sessions with a trend flip exit, 5,568 rules per side, volatile liquid names, 2017 to 2024.

## Rollback

Nothing to roll back: no running code, config or data changed.
