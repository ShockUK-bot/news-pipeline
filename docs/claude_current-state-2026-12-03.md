# Current state 2026-12-03 (Thursday)

Supersedes `claude_current-state-2026-11-13-evening.md`. First session since 2026-11-13. Full review, read only during market hours, then v0.31.7 (scanner early window leak fixed, scanner fades to shadow).

## Version live

`v0.32.1`. Three releases today: `v0.31.7` at 15:27 CT (`c3-gate`, `c10-scanner` restarted), `v0.32.0` at 16:00 CT and `v0.32.1` at 16:05 CT (`c3-gate` restarted each time; migration 024 applied). Everything else has run since the host reset of 2026-11-19 10:04 CT. Tree matches the tag.

## Account and positions

- Equity 95,661 (start 100,075, so -4.4 percent since 2026-07-14). On 2026-11-13 it was 96,937.
- No open positions. Kill switches off, all heartbeats fresh, no failed units.
- What places orders from 2026-12-04: the scanner, WITH the detected move only, 10:00 to 15:15 ET (`claude_patch-notes-v0_32_1.md`). Shadow: scanner fades (`SCANNER_FADE_SHADOW`), news longs, news shorts, thesis, trend day, earnings continuation, gap fade, the early window, and the gap up journal (`journal.gap_shadow`, written by A11, `claude_patch-notes-v0_32_0.md`). The switch `scanner.lane_shadow` in `config/gate.yaml` puts the whole scanner lane in shadow if wanted.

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

## Earnings test 2026-12-03 (`ops/tools/research/earn_fetch.py`, `earn_an.py`, `edgar_earn.py`, `edgar_an.py`)

No model needed: Benzinga earnings headlines are structured ("Q2 Adj. EPS $0.65 Beats $0.58 Estimate, Sales ... Beat ...", "Raises FY2026 EPS Guidance from ... to ... vs ... Est") and parse exactly with regular expressions. Limit found: the Alpaca news API returns nothing before 2026-04-29, so headline facts cover seven months only.

Part 1, headline facts, 2026-04-29 to 2026-12-03, 1,843 liquid events, against SPY:
- EPS beat and sales beat, long from the reaction day close (716): +0.95 percent at 5 sessions (t 1.3), gone by 20 sessions (-0.34). From the reaction day open: -0.29 on the day.
- Shorting misses loses at every horizon (EPS miss and sales miss, 113 events: -1.5 to -2.9 percent). Sales miss of 5 percent or more bought at the open: +2.7 percent at 3 sessions, 65 percent winners, 95 events.
- Guidance raised or above estimate (943): +0.3 percent at 3 to 5 sessions, not significant. Guidance lowered, short: negative.
- Nothing here is significant on daily means, and the bounce after bad results does not hold in the longer history below.

Part 2, three years: 27,427 earnings 8-Ks (item 2.02) from SEC EDGAR for 2,509 names, 17,377 liquid events, sorted by the stock's own reaction on the day (close to close against SPY), entry at the reaction day close:
- No drift after good reactions. Up 5 percent or more (3,813): +0.18 percent next day, negative from 3 sessions on, in all three years by 10 sessions except year 1 (+0.26). Top of range close and 3x volume variants are no better.
- Bad reactions keep lagging, weakly. Down 5 percent or more, short (4,022): +0.60 percent at 10 sessions, +0.75 at 20 (t 4.1); by year at 20 sessions +1.49, +0.58, +0.27. But the baseline for ALL earnings events is -0.48 percent at 20 sessions (equal weighted liquid stocks lagged SPY), so the net is about 0.3 percent before costs and borrow. Not tradeable.
- Buying earnings selloffs loses in years 1 and 2 and is flat in year 3; the seven month bounce in Part 1 is the recent regime.
- Conclusion: no earnings drift worth a lane in liquid US names over three years, on the day's reaction or on the headline facts.

## Insider and 13D study 2026-12-03 (`ops/tools/research/insider_build.py`, `insider_an.py`, `insider_robust.py`, `edgar_13d.py`, `d13_an.py`, `d13_short.py`)

Data: SEC Insider Transactions Data Sets, ten quarters (2023 Q4 to 2026 Q1; later quarters are not published yet): 30,115 Form 4 filings with open market purchases and 94,493 with sales, officers and directors only. Schedule 13D filings for 4,550 listed names from EDGAR submissions: 11,201, of which 1,992 initial. Entry at the open after the filing; holds 1 to 60 sessions.

Insider purchases, long:
- Against other small stocks they look good: small tier (previous close 2 or more, ADV20 1 to 25 million), 2,548 events, +2.27 percent at 20 sessions over the tier's own baseline, positive in all three periods. That comparison misleads: the tier baseline (trimmed, equal weighted) is -1.42 percent per 20 sessions against SPY.
- Plain numbers, after a 0.50 percent round trip cost: against SPY +0.72 percent mean, -0.90 percent median, 46 percent winners, t -0.3 at 20 sessions; negative by 40 and 60 sessions. Against IWM +0.39 mean, -1.08 median; against IWC -0.34 mean. CEO and CFO purchases, clusters of two or three insiders, purchases over 100,000 or 500,000 dollars, and purchases after a 20 percent fall are no better. Only names under 5 dollars show a large mean (+5.5 percent, 320 events), which is where missing delisted stocks flatter the result most.
- Liquid tier: +0.21 percent mean at 20 sessions, median -0.76. Nothing.
- Read: insider buying carries a little relative information inside small caps and not enough to pay for owning them.

Insider sales (not under a 10b5-1 plan), short: nothing in either tier (3,748 liquid events of 1 million dollars or more: -0.38 percent at 20 sessions).

New 13D stakes: the opposite of the textbook. Long loses in every year: liquid tier 278 events, -5.0 percent against SPY at 20 sessions and -9.8 at 60 (t -5.3). Amendments also lag. As a short (`d13_short.py`, raw, 0.20 percent cost): +3.96 percent at 20 sessions on all names, but +0.74 percent on the 243 names that are easy to borrow today (year 1 -2.4), and about zero with any stop from 15 to 40 percent. The 28 names not easy to borrow today carry the result. Same wall as the gap up short and the dilution short. Many of these filings follow financings, spin offs and recent listings, not activist campaigns.

Conclusion: no lane from insider or 13D filings.

## What has now been tested and failed (do not rebuild without new evidence)

Scanner entry follow and fade, intraday (two years). Trend day rule (510 sessions). Dilution shorts. Analyst direction on news, intraday and to 10 sessions. Daily gap, big day, new high and selloff patterns to 10 sessions (three years). Gap up shorts (real, but in names that are hard to borrow; `journal.gap_shadow` is collecting point in time flags). Earnings drift by reaction and by headline facts. Insider purchases and sales (Form 4) and new 13D stakes, to 60 sessions.

The one recurring real effect: small, illiquid, speculative names fall after spikes and after bad news, and are mostly not borrowable.

## Next steps

1. Friday 2026-12-04: confirm no `EMITTED` scanner row before 10:00 ET, the first `SCANNER_FADE_SHADOW` or `SCANNER_LANE_SHADOW` row, and `gap_shadow` in the 15:20 CT `metrics` heartbeat.
2. Monday 2026-12-07 before 09:30 ET: the three 23/5 data checks above.
3. Research direction is open; see the failed list above. Method note for any future study: report plain returns against SPY after costs with medians, never against a constructed peer baseline, and always split by the borrow flag for shorts. Not yet tried: a plain systematic portfolio (trend or momentum across liquid ETFs) with no prediction by the model; reaching the small stock decay without borrowing (for example bought puts, which needs options data and is likely expensive).
4. Before any lane that holds overnight goes live: catastrophe stop protection outside regular hours.
5. Ian: Google Drive token for `backup-offsite`; UPS for the host; optional `sudo systemctl daemon-reload` to clear the systemd "changed on disk" notice.
6. Open defects 2, 4, 7, 8, 9 above (halts feed and watchdog rule first).

## Rollback

See `claude_patch-notes-v0_31_7.md` section 5 and `claude_patch-notes-v0_32_0.md` section 6.
