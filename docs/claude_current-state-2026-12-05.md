# Current state 2026-12-05 (Saturday, early morning)

Supersedes `claude_current-state-2026-12-04.md`. The only change since that file is the signal combination search (research only). There has been no market session since, so the account, performance and checks sections are as of the close of Friday 2026-12-04. `claude_current-state-2026-12-03.md` keeps the detail of the studies run on 2026-12-03 and of the 23/5 analysis.

## Version live

`v0.32.2` (tag). `main` is past the tag by documents, research scripts, fixtures and tests only; nothing running reads them.

* `v0.32.2` (2026-12-04 midday): the sector refresh recorded the health status `WARN`, which `journal.health` rejects, so on a night with fetch failures its heartbeat went stale and the watchdog raised a critical finding with repeat emails. Now records `DEGRADED`. No service restarted. `claude_patch-notes-v0_32_2.md`.
* No trading service has been restarted since the `c3-gate` restart of 2026-12-03 16:05 CT.

## Account and positions

* Equity 96,062 (start 100,075, so -4.0 percent since 2026-07-14). Yesterday 95,661.
* No open positions. Kill switches off, all heartbeats fresh, watchdog all clear (56 units), no failed units.
* What places orders: the scanner, with the detected move only, 10:00 to 15:15 ET. Everything else is shadow: scanner fades (`SCANNER_FADE_SHADOW`), news longs, news shorts, thesis, trend day, earnings continuation, gap fade, the early window, the gap up journal (`journal.gap_shadow`).

## Performance

Lifetime realized, closed positions:

| Lane | Trades | Winners | Profit and loss |
|---|---|---|---|
| Scanner | 65 | 34 | +399 |
| News | 52 | 23 | -2,284 |
| Thesis | 12 | 3 | -1,562 |
| Total | 129 | 60 | -3,447 |

Friday 2026-12-04: one trade. MSTR short, scanner, with the move, entered 10:13 ET at 66.49, closed 15:52 ET, +596.

## Checks that were due on 2026-12-04: all passed

| Check | Result |
|---|---|
| No `EMITTED` scanner row before 10:00 ET | 0. First emission 10:03 ET. Five emissions in the day |
| First `SCANNER_FADE_SHADOW` row | One, 10:03 ET (DOCU) |
| `gap_shadow` in the 15:20 CT `metrics` heartbeat | `gap_shadow 2`, status OK. Journal now has 5 rows (3 from 12-03, 2 from 12-04: DOCU, S). Outcomes fill in after 10 sessions |

## ATR trend flip study 2026-12-04: FAIL

Full write up: `claude_atr-trend-review-2026-12-04.md`. Spec from the design chat: `design_atr-trend-lane-spec-2026-12-04.md`.

* A private TradingView indicator of Ian's was decoded by the design chat (a Supertrend style band, Wilder ATR 85, multiple 1.26, a wait of 0, 10, 20 or 40 bars between signals). The decode reproduces 551 of 551 signals in eight chart exports, and so does the independent implementation here. Run on Alpaca bars it gives the same signals as TradingView on TSLA, NVDA and AAPL.
* The indicator's own back test fills at the open of the bar whose close creates the signal (look ahead). With the fill at the next bar's open, on 2,339 liquid names over three years:
  * Primary (daily, wait 20, long, buy to next sell): 17,860 trades, +1.97 percent mean per trade after costs, but -1.04 percent against SPY over the same windows (t -3.4), median -0.92, negative in two of three years and in every liquidity tier. Holding any stock in the universe for the same 54 sessions lags SPY by 1.28 percent, so the signal selects nothing.
  * Shorts lose in plain terms and only pay in names that are not easy to borrow (+16 percent on 315 trades; -0.26 percent on 19,300 borrowable ones).
  * Unfiltered flips lose on both sides (38 and 34 percent winners).
  * The 1 hour and 4 hour long rows look positive (+0.15 and +0.61 percent against SPY) on the 300 most liquid names. That list was chosen with hindsight, and the same 300 names bought on any day made +0.20 and +0.64 percent. Not evidence.
* Nothing was built in `src/`. No lane, no shadow journal.

## Signal combination search 2026-12-05: FAIL on both sides

Full write up: `claude_combo-search-review-2026-12-05.md`. Spec: `design_signal-combination-search-spec-2026-12-04.md`. How to reproduce: `claude_combo-search-status.md`.

* Six blocks decoded by the design chat (ATR trend, trend model, envelope, mean reversion line and dots, adaptive trend) were built in `ops/tools/research/signal_blocks.py` and reproduce the eight chart exports (950 dots, 1 missed, 4 extra).
* 5,568 rules per side: 2 to 4 events with at least one stretch and one turn event inside 3 to 20 sessions, exit on a trend flip, stop on or off. Volatile third of liquid names chosen point in time, 2,616 names, train 2018-07 to 2022, validation 2023 to 2024.
* Long: 0 rules pass the train filter (no rule reaches a monthly t of 2; best 1.68). No rule has a median excess over SPY above zero in train or in validation (best -1.9 and -1.6 percent). Every rule is worse than random entries on the median. The real search sits in the middle of 200 shuffled searches.
* Short, easy to borrow: 0 rules pass the train filter. No rule has a positive median in validation. Names that are not easy to borrow show the usual large positive means on a few dozen trades.
* No finalists on either side (frozen as empty lists in commits d545223 and d1332ee). The holdout from 2025-01-01 was never computed and is still untouched.
* Nothing was built in `src/`. No lane, no shadow journal.
* The earlier session's unpushed work was recovered from its scratch folder. The fetch and the search are now resumable and the data is kept in `/home/trader/research/combo/` (1.6 GB, outside the repo).

## Defects and open items

1. `nasdaq-halts` RSS returns 403 Forbidden most of the time while its health row says "polled". Needs a fix or a replacement source, and a watchdog rule for repeating poll failures on a component with a fresh heartbeat.
2. Alpaca Benzinga news stream silences are longer than the 12-03 document said. `news.ingestion_gaps` shows about 10 or 11 silences per trading day in market hours averaging 31 minutes, up to 59 (11 today, average 31). Not yet investigated: it may be a quiet feed, or headlines may be missing. Worth a comparison against the Alpaca news REST history for one day.
3. Exit cancel race (`src/c4_exec/mechanics.py execute_exit`), "insufficient qty available", last seen 11-16 and 11-23. Fix designed in `claude_month-review-2026-10.md` 1.3, not built.
4. `backup_offsite` DEGRADED since September (Google Drive token). Backups exist only as 16 local dumps on the same disk.
5. Host hard resets in market hours on 2026-10-05 and 2026-11-19 (looks like power). A UPS is recommended.
6. The sector refresh could not reach the SEC at 04:40 CT on 12-04 (19 connect timeouts); a rerun at 12:51 CT worked. If it repeats on following nights, the SEC may be limiting this address after the heavy EDGAR downloads of 12-03.
7. Analyst latency 23 to 27 s, about 80 "data unavailable" rejects a day. Unchanged.
8. `CLAUDE.md` version text still says v0.26.4. A9 proposals 4, 5, 6 from 11-14 not examined.
9. Analyst fades of scanner signals are in shadow since v0.31.7. Review the shadow rows in early January.
10. Research note for intraday history: Alpaca pages intraday bars by the underlying minute bars, about 90 requests per liquid name for four years. Budget for it.

## What has now been tested and failed (do not rebuild without new evidence)

Scanner entry follow and fade, intraday (two years). Trend day rule (510 sessions). Dilution shorts. Analyst direction on news, intraday and to 10 sessions. Daily gap, big day, new high and selloff patterns to 10 sessions (three years). Gap up shorts (real, but in names that are hard to borrow; `journal.gap_shadow` is collecting point in time flags). Earnings drift by reaction and by headline facts. Insider purchases and sales (Form 4) and new 13D stakes, to 60 sessions. ATR trailing band trend flips on single stocks (the decoded TradingView indicator), daily, 4 hour and 1 hour, long and short, three years. **New 2026-12-05: combinations of the decoded TradingView blocks (mean reversion dots, envelope breach, ATR flip, trend model crosses, adaptive trend) within 3 to 20 sessions with a trend flip exit, 5,568 rules per side, daily, volatile liquid names, 2018 to 2024.**

The one recurring real effect: small, illiquid, speculative names fall after spikes and after bad news, and are mostly not borrowable.

## Next steps

1. Monday 2026-12-07 before 09:30 ET, read only, the three 23/5 data checks from the 12-03 document: (a) `common/marketdata.py` `prev_close` and `daily_bars`: a new daily bar for Monday before the open, and Friday's close still the 16:00 print; (b) screener movers and most actives lists and `prevDailyBar`; (c) C3 pre news price and five day volume baseline, which will now include night prints.
2. Further TradingView strategies from Ian go through the same route: the design chat decodes and writes a spec with a pass mark fixed in advance, Claude Code tests it here. The harness in `ops/tools/research/atr_trend.py` (next bar fills, SPY over the identical window, folds, tiers, borrow split) can be reused, and so can `combo_search.py` (stored events, train, validation, shuffled runs, a holdout that only opens after a freeze commit). The 2025 onward holdout is unused.
3. Research direction otherwise open. Method note stands: plain returns against SPY after costs with medians, never against a constructed peer baseline, a borrow split for every short, and any list of names must be fixed in advance, not chosen by later liquidity. Not yet tried: a plain systematic portfolio (trend or momentum across liquid ETFs) with no prediction by the model.
4. Before any lane that holds overnight goes live: catastrophe stop protection outside regular hours.
5. Ian: Google Drive token for `backup-offsite`; UPS for the host; optional `sudo systemctl daemon-reload` to clear the systemd "changed on disk" notice.
6. Open defects 1, 2 and 3 above, in that order.

## Rollback

`v0.32.2`: `git checkout v0.32.1 -- src/common/sectors.py`, no restart. Earlier releases: `claude_patch-notes-v0_31_7.md` section 5 and `claude_patch-notes-v0_32_0.md` section 6.
