# Current state 2026-12-08, second note (Tuesday, 17:30 CT, market closed)

This file is the newest state note. It adds to `claude_current-state-2026-12-08.md` (news labels study), `claude_current-state-2026-12-07v4.md`, `claude_current-state-2026-12-07v3.md`, `claude_current-state-2026-12-07v2.md` and `claude_current-state-2026-12-05.md`, which holds the account, performance, defects and rollback sections. Account and performance figures were not refreshed.

**Correction to the earlier note of today:** it says the scanner lane trades. That stopped this afternoon, see below.

## Version live

`v0.32.3` (tag, commit 7309a53), released 2026-12-08. `main` is past the tag by documents, research scripts and tests only.

* `config/gate.yaml` `scanner.lane_shadow: true`. Ian, 2026-12-08: "stop all paper orders. Put the whole scanner lane into shadow." Every scanner thesis that passes the gate is journalled as `GATE VETO` `SCANNER_LANE_SHADOW` with a counterfactual and places no order. Every other lane was already shadow, so **nothing in the pipeline places a new order**.
* Patch notes with rollback and restart record: `claude_patch-notes-v0_32_3.md`.

## Service actions since the last note

* `c3-gate` restarted 2026-12-08 15:03:34 CT (after the close), nothing else. Before it: no open position in the journal or at the broker, no open order at the broker, no order submitted today. After it: `C3 up` on config version `7309a53c3859`, heartbeat fresh, no error in its log, and every watchdog check since has passed with no finding.
* No other service was started, stopped or restarted. `llama-heavy` is not running; `llama-a1` and `llama-a2` are active.

## Still to confirm

After the close on 2026-12-09: that the session shows `SCANNER_LANE_SHADOW` rows and no new order. This is to go into the next state note. A check is scheduled in the Claude Code session for 15:20 CT; it runs only if that session is still open.

## Change of direction

Ian decided on 2026-12-08 that intraday trading does not win and that the search moves to trades held for months. Two pieces of work followed the same day.

### Facts for the long horizon research

`claude_long-horizon-facts-2026-12-08.md`: what Alpaca and the SEC hold (delisted bars, dividend adjusted bars, reported figures, earnings releases), industry codes, disk and heavy model speed. Counts only.

### Long horizon data and study A: no cell passes

Spec: `design_long-horizon-data-and-fundamentals-spec-2026-12-08.md` (branch `design/long-horizon`, merged). Interim report with the three points that could not be done as written: `claude_long-horizon-data-report-2026-12-08.md`. Full write up: `claude_long-horizon-study-a-review-2026-12-08.md`.

* **Data built.** In `/home/trader/research/lh/`: a price store of 6,604 companies and SPY, 2016-01-04 to 2024-12-31, split adjusted and dividend adjusted, including 2,173 companies that stopped trading before the end of 2024; and quarterly sales, operating profit and earnings per share as first reported, with the date each became public, for 11,813 companies. Both can be used again without a new download.
* **The lock held.** No bar after 2024-12-31 was asked for or stored, and every figure filed in 2025 or later is dropped at loading. Unit tests check both, on built examples and on the real store.
* **Gate:** 18 of 20, exactly the number needed. MON and FRC fail for reasons explained in the review.
* **Three departures from the spec, on Ian's word** ("use your recommendations for all three"), not reviewed by the design chat: December 2024 is marked at the close of 2024-12-31; the momentum control starts in 2017 because Alpaca has no bar before 2016-01-04; and a piece of bars claimed by several companies goes to the one in the SEC's current ticker file, with an earlier SEC number of the same company joined to it. As written, that last rule dropped about 100 liquid tickers a year.
* **Study A:** the top tenth of liquid companies on each of five signals of an improving business (sales speeding up, sales growth, margin widening, profit above its own pattern, and the three combined), held 3, 6 or 12 months, 15 cells, long only. All fail. Four signals did not beat the average liquid stock in train at all. Plain sales growth was ahead in train with a t of 1.17 to 1.31 where 2.0 was needed, and fell behind SPY in validation. No cell beat SPY in validation.
* List of passed cells committed empty: `ops/tools/research/lh_a_passed.json` (commit 9b98acd). The years 2025 and 2026 stay locked.
* Scripts `ops/tools/research/lh_fetch.py`, `lh_build.py`, `lh_a.py`; tests `tests/unit/test_lh_build.py`, `tests/unit/test_lh_a.py`. Unit suite 1,269 passed, 1 skipped.

## What has now been tested and failed (addition)

Buying the tenth of liquid US stocks with the most improved reported figures (five definitions) at each month end and holding 3, 6 or 12 months, 2016 to 2024, against SPY and against the average liquid stock.

## Open items

* Everything open in the earlier notes stands.
* The check of 2026-12-09 named above.
* For the design chat: the rule for several claimants of one ticker, and the MON kind of defect (a reused ticker with no gap in its bars), should be settled before the price store is used for another study.
* Nothing is running: no download, no build, no model server.

## Rollback

`v0.32.3`: in `config/gate.yaml` set `scanner.lane_shadow: false`, put the pinned value in `tests/unit/test_v0_32_0.py` back to `False`, then `sudo -n systemctl restart c3-gate` after the close only. Details in `claude_patch-notes-v0_32_3.md` section 5. The research changed no running code, config or data.
