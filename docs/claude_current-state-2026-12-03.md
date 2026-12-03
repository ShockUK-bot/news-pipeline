# Current state 2026-12-03 (Thursday)

Supersedes `claude_current-state-2026-11-13-evening.md`. First session since 2026-11-13. Full review, read only during market hours, then v0.31.7 (scanner early window leak fixed, scanner fades to shadow).

## Version live

`v0.32.0`. Two releases today: `v0.31.7` at 15:27 CT (`c3-gate`, `c10-scanner` restarted) and `v0.32.0` at 16:00 CT (`c3-gate` restarted, migration 024 applied). Everything else has run since the host reset of 2026-11-19 10:04 CT. Tree matches the tag.

## Account and positions

- Equity 95,661 (start 100,075, so -4.4 percent since 2026-07-14). On 2026-11-13 it was 96,937.
- No open positions. Kill switches off, all heartbeats fresh, no failed units.
- From v0.32.0 NO lane places orders. The scanner lane is shadow (`SCANNER_LANE_SHADOW`, fades `SCANNER_FADE_SHADOW`), as are news longs, news shorts, thesis, trend day, earnings continuation, gap fade and the early window. New: the gap up shadow journal (`journal.gap_shadow`, written by A11). See `claude_patch-notes-v0_32_0.md`.

## Performance

Lifetime realized, closed positions:

| Lane | Trades | Winners | Profit and loss |
|---|---|---|---|
| Scanner | 64 | 33 | -198 |
| News | 52 | 23 | -2,284 |
| Thesis | 12 | 3 | -1,562 |
| Total | 128 | 59 | -4,044 |

Scanner since 2026-11-16: 10 trades, 3 winners, -681. Before 10:00 ET: 4 trades, 0 winners, -1,442 (the leak, see `claude_patch-notes-v0_31_7.md`). After 10:00 ET: 6 trades, 3 winners, +760, of which AVGO on 11-20 is +1,652.

Today (12-03): IONQ short -493 (09:51 ET, leak), SNOW short -587 (stop, -1.24 R).

Fades against trades with the move, scanner lifetime: trades against the scanner move 9, 3 winners, -1,750; with the move 55 trades, +1,551. Small sample; the two year back test (`claude_mover-backtest-2026-11-13.md`) found no edge either way.

Breakeven ratchet decision that was due after 11-21: keep it. Replay over 61 trades: live ladder `v27` +3,850, `v27_be1.5` and `v27_nobe` both +3,410.

Shadow lanes since 11-14: `LANE_SHADOW` news longs 3 rows, 1 right; earnings continuation 15 rows, +0.4 R; gap fade 20 rows, +7.4 R at 30 percent winners (outlier driven). Nothing earns promotion.

## Defects and open items

1. Scanner early window leak: fixed in v0.31.7.
2. `nasdaq-halts` RSS returns 403 Forbidden most of the time: about 2,600 failed polls since 11-14, 454 on 12-03. Watchdog reports all clear. Needs a fix or a replacement source, and a watchdog rule for repeating poll failures on a component with a fresh heartbeat (same gap as item 6 of the 11-13 list).
3. Hard reset of the host on 2026-11-19 at 10:03 CT, market hours, no shutdown in the log (looks like power). Back in one minute; open UNH position reconciled. Second market hours reset after 2026-10-05. A UPS is recommended.
4. Exit cancel race (`src/c4_exec/mechanics.py execute_exit`) recurred 11-16 (MSTR) and 11-23 (IREN): "insufficient qty available". Fix designed in `claude_month-review-2026-10.md` 1.3, not built.
5. `backup_offsite` DEGRADED since September (Google Drive token). Backups exist only as 16 local dumps on the same disk.
6. Analyst fades of scanner signals: moved to shadow in v0.31.7 (`SCANNER_FADE_SHADOW`). Review the shadow rows after a month.
7. Alpaca news stream shows repeated silences of about five minutes (189 "gap opened" warnings since 11-14), each recovered.
8. Analyst latency 23 to 27 s, about 80 "data unavailable" rejects a day (tickers with no US snapshot or daily bars). Unchanged.
9. `CLAUDE.md` version text still says v0.26.4. A9 proposals 4, 5, 6 from 11-14 were not examined this session.

## Models (no change made, none recommended)

- Triage Qwen3.5 9B and analyst Qwen3.8 27B: nothing newer in open weights. Qwen 4 (Max, 16 Nov) is API only.
- Heavy slot: Qwen3.8 Flash Next exists (125B, since late August) but is 111 GB at comparable quality, has a restrictive licence, and needs a newer llama.cpp than the heavy slot runs. Not recommended.
- Unsloth Dynamic v3.1 republish of the 27B file (11 Nov): quantisation quality only, slight gain above Q4. Optional.
- Inkling 2 Mini (Thinking Machines, 20 Nov, 26B): vendor numbers show more hallucination than Qwen3.8 27B and it needs llama.cpp b12600 or later. Not benched.
- llama.cpp: stay on b10970. Upstream issue 31220, filed from a DGX Spark, reports about 9 percent slower speculative decoding from b11870 on (last good b11869), open with no fix. This matches the b12050 bench of 11-02.

## 23/5 trading from Sunday 2026-12-06

Facts (Alpaca docs and the UTP SIP FAQ): Nasdaq, NYSE Arca, Cboe EDGX, MEMX and 24X open a night session 21:00 to 04:00 ET, Sunday 21:00 to Friday 20:00, limit orders only. Night trades carry the next trade date. The official close stays the 16:00 print. Alpaca says no API change is required; new `/v3/clock` returns a `phase` that can be `overnight`. Stops, trailing stops and brackets do not work outside regular hours. Whether Alpaca paper simulates night fills is not confirmed.

Effect on this system as configured: none on orders. Entries and exits are day limit orders without `extended_hours`, the C4 engine loop runs only 09:30 to 16:00 ET, the scanner is flat by 15:50 ET, lanes that hold overnight are paused, the router queues night news to `signal.overnight` as now. Timers place no orders.

To verify Monday 2026-12-07 before 09:30 ET (read only, compare with Friday 12-04):
1. `common/marketdata.py` `prev_close` and `daily_bars`: does a new daily bar appear for Monday before the open, and does Friday's close still match the 16:00 print. This feeds move percent, ATR14 and stop distances.
2. Screener movers and most actives: whether the lists and `prevDailyBar` look as they did before the open on earlier days.
3. C3 pre news price and five day volume baseline, which already read extended hours minute bars and will now include night prints.

Recommendations: do not trade the night session. Before any lane that holds overnight is switched back on, replace or supplement the catastrophe stop, which is a GTC stop that triggers in regular hours only (`common/broker.py`), since a held position would be unprotected 17.5 hours a day. Low priority: `trades_today` (`a3_risk/service.py`) and `day_pnl` (`c4_exec/breaker.py`) roll on UTC dates; `common/clock.py extended_session` has no night value.

## Event study started 2026-12-03 (research only, nothing live)

Scripts `ops/tools/research/event_fetch.py`, `event_an.py`, `event_robust.py`. Three years of daily bars, 2,511 liquid names point in time (previous close 5 or more, ADV20 25 million or more), entry at the event day close, returns against SPY, three yearly folds.

- Nothing on the long side: gap ups that close strong, big up days, new 252 day highs on volume and buying 15 percent weekly selloffs all lag the market over 10 sessions.
- Lead: short large gap ups and hold for days. Gap up 8 percent or more on 3x volume, one trade per name per 10 sessions, 1,796 trades: +2.46 percent against the market over 10 sessions (raw +1.75), 57 percent winners, t 5.0, by year +0.93, +2.89, +3.50. With a close in the bottom 30 percent of the day's range: 564 trades, +4.11. Gap 15 percent or more: 792 trades, +4.17. It builds with the hold (1 day +0.3, 5 days +1.8, 10 days +2.5) and sits in names with ADV 25 to 100 million (+3.45); nothing above 1 billion.
- Borrow and stop test, same day (`ops/tools/research/event_short.py`, raw returns, 0.10 percent cost, borrow judged by Alpaca's easy to borrow flag TODAY): the lead does not survive as a tradeable short. Gap up 8 percent or more on 3x volume, 1,811 events: names easy to borrow today (1,631) average -0.26 percent with no stop (by year -2.03, +0.05, +1.24); names not easy to borrow today (180) average +17.66 percent. Any stop from 10 to 30 percent takes the all names result from +1.53 to about zero. Worst single trades -113 to -156 percent. The same holds for the weak close and 15 percent variants. Caveat: today's borrow flag is not point in time (names that collapsed since are more likely hard to borrow now), so the split overstates the gap, but the direction matches the dilution short finding of 2026-11-13.
- Built in v0.32.0: `journal.gap_shadow` records each such gap with the borrow flags at that moment and the 10 session outcome. First three rows 2026-12-03. Read it after about 150 completed rows (about three months).
- Still untested: borrow availability (the dilution short lane died on this), sizing and stops against the tail (23 percent of trades go more than 15 percent against the short within the hold, 9 percent more than 30 percent), earnings against non earnings gaps, costs and borrow fees. Delisted names are missing from the data.
- Ian's direction (2026-12-03): the account is paper, so several styles can run live side by side, each with its own origin tag. The study picks candidates; live lanes then test them in parallel. A multi day short lane needs the overnight stop gap closed first.
- Analyst direction on scanner signals: "down" on 247 of 272 judged signals whichever way the stock moved, confidence 0.45 on most. The scanner prompt (`src/a2_analyst/prompt.py`) frames the task as finding exhaustion before mean reversion. The model's direction call should not be used as a signal.

## News content study 2026-12-03 (`ops/tools/research/news_study.py`)

Every analyst thesis on a news item since 2026-07-15 (8,113, of which 5,653 after one per ticker, session and direction with prices), entered at that day's close if judged in regular hours, else at the next open, held 1, 3, 5 and 10 sessions, signed by the analyst's direction, against SPY.

- Liquid names (previous close 5 or more, ADV20 25 million or more), 3,233 theses: no skill at any horizon. Up calls right 50 to 51 percent, mean -0.3 percent at 10 sessions; down calls right 46 to 47 percent, mean -0.1 percent.
- Confidence does not rank the calls (0.65 is no better than 0.45). By month the sign flips (September up calls 28 percent right at 10 sessions, October 68 percent), which is market and sector direction, not skill.
- By headline class nothing is significant on daily means. Up calls on earnings headlines: +1.28 percent at 10 sessions, 61 percent right, 293 theses, t 0.1. Down calls on earnings headlines were wrong 58 percent of the time. Worth a longer history test, not a lane.
- Illiquid names: down calls +7.68 percent at 10 sessions, 67 percent right (1,436 theses); up calls -3.08 percent. This is the same small speculative stock effect as the gap up short and is mostly not borrowable.
- Conclusion: as prompted today, the model's direction call on news carries no information in tradeable names, intraday or over days. The next test of content should be classification only (event type and facts such as guidance raised or cut, beat or miss), with direction taken from measured base rates over a multi year history, not from the model.

## Next steps

1. Friday 2026-12-04: confirm no `EMITTED` scanner row before 10:00 ET, the first `SCANNER_FADE_SHADOW` or `SCANNER_LANE_SHADOW` row, and `gap_shadow` in the 15:20 CT `metrics` heartbeat.
2. Monday 2026-12-07 before 09:30 ET: the three 23/5 data checks above.
3. Research: multi year earnings event study with the model as classifier only (needs historical earnings headlines from the Alpaca news API and a labelled sample from the heavy slot overnight).
4. Before any lane that holds overnight goes live: catastrophe stop protection outside regular hours.
5. Ian: Google Drive token for `backup-offsite`; UPS for the host; optional `sudo systemctl daemon-reload` to clear the systemd "changed on disk" notice.
6. Open defects 2, 4, 7, 8, 9 above (halts feed and watchdog rule first).

## Rollback

See `claude_patch-notes-v0_31_7.md` section 5 and `claude_patch-notes-v0_32_0.md` section 6.
