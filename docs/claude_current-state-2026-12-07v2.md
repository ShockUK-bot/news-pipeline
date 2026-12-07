# Current state 2026-12-07, second note of the day (Monday, 16:40 CT, market closed)

This file replaces `claude_current-state-2026-12-07.md` as the newest state note. It is that file in full plus the Confluence test.

Adds to `claude_current-state-2026-12-05.md`, which still holds the account, performance, defects and rollback sections. The only changes since that file are five pieces of research: the signal combination search on 4 hour bars, the ATR signal setup with four fixed rules, the exit study on that setup, the rotation test (fund rotation and basket rotation), and the Confluence confirmed buy. Account and performance figures were not refreshed in this session: the market session of 2026-12-07 is still running.

## Version live

`v0.32.2` (tag), unchanged. `main` is past the tag by documents, research scripts, fixtures and tests only; nothing running reads them. No service was restarted, no config or migration changed, no order placed.

## Signal combination search on 4 hour bars 2026-12-07, analyses A and B: FAIL on both sides in both

Full write up: `claude_combo-search-4h-review-2026-12-07.md`. How to reproduce: `claude_combo-search-4h-status.md`.

* Ian asked for the 4 hour phase of the combination search spec because he trades the indicators on the 4 hour chart. He allowed the fetch and the search to run during the market session. No rate limit error appeared in the live services.
* 30 minute bars from 2016-01-04 to 2026-12-04 were fetched for all 2,959 names with at least one liquid day, plus SPY (3.9 GB in `/home/trader/research/combo4h/m30/`). The 4 hour bars built from them match Ian's two TSLA 4 hour exports (median close difference about 0.01 percent).
* Analysis A: the same 5,568 rules per side, windows 6, 10, 20, 40 bars, mean reversion window 100. Train 2017-03-14 to 2022-05-24, validation 2022-05-25 to 2024-12-31. 2,768 names.
* Adaptive trend: the task asked for lengths from daily bars. The vendor's 4 hour export follows the formula on the 4 hour closes (98.2 percent state agreement against 91.2). Ian chose the formula on the 4 hour closes before any result.
* Long: 0 rules pass the train filter. No rule has a median excess over SPY above zero in train or validation (best -1.5 percent). 185 of 200 shuffled searches did better than the real one.
* Short, easy to borrow: 8 rules pass the train filter, all fail validation (median about -2 percent). No rule has a positive validation median.
* No finalists on either side (frozen as empty lists in commits 3c4c24e and 392f7d6). The holdout from 2025-01-01 was never computed and is still untouched.
* Analysis B (Ian's addition, defined after A's results were reported): the only Stretch event is a neutral dot whose line value is at or below -1.5 (short side at or above +1.5). 896 rules per side, minimum counts 150 and 50. Long and short: 0 rules pass the train filter, no rule has a positive median in train or validation. Finalists frozen as empty lists in commit b40de96. On the same rule shapes B has a quarter to a third of A's trades with the same median excess (about -2 percent long, -1.5 short) and the same share of trades more than 15 percent against the position.
* Reference rule, selects nothing: the ATR model's displayed Buy (wait 20) with a buy dot in the prior 20 bars, exit at the next displayed Sell. The design chat's TSLA figures are reproduced (16 trades, median +9.0; deep dot 7 trades, +8.6). On the 2,768 name volatile universe before 2025 the same rule has a median excess over SPY of -0.2 percent in train and -0.4 in validation on 7,824 and 4,892 trades, a mean excess of -0.3 and -0.9, and monthly t below 1. It beats random entries on the median only. The deep dot version is no better.

## ATR signal setup on 4 hour bars, four fixed rules, 2026-12-07: FAIL

Full write up: `claude_atr-signal-setup-review-2026-12-07.md`. Spec from the design chat: `design_atr-signal-setup-spec-2026-12-07.md` (brought into `main` from branch `design/atr-signal-setup` as commit 671bdd3).

* The setup Ian trades: the ATR indicator's displayed Buy and Sell signals (wait 20) for entry and exit. `S0` the signal alone, `S1` with a buy dot in the prior 20 bars, `S2` with a deep dot, `S3` `S1` with the adaptive trend up. Script `ops/tools/research/atr_setup.py`, tests `tests/unit/test_atr_setup.py`. No fetch; the 4 hour store was reused.
* Cross check: `S1` on TSLA before 2025 gives the spec's six trades from August 2023 with the same dates and prices, `S2` the first four.
* Long, 2,768 names, entries before 2025: all four rules fail stage 1. Every rule lags SPY on mean and median in train and in validation (`S1`: -0.34 and -0.13 percent on 5,993 train trades, -0.92 and -0.47 on 3,512 validation trades, monthly t +0.4 and -1.0). The rules beat random entries on the median only. The dot adds nothing to the ATR signal alone, and a dot moved months later does as well. About 30 percent of trades go more than 15 percent against the position before the exit.
* Short, easy to borrow: all four fail stage 1. Plain mean return negative in every row; names that are not easy to borrow show the usual +6 to +14 percent on a few hundred trades.
* Lists of passed rules frozen as empty in commits a2b89ce (long) and 3524ea1 (short). The holdout from 2025-01-01 was not computed and is still untouched.
* Nothing was built in `src/`.

## ATR setup exit study 2026-12-07: it is not the exit

Full write up: `claude_atr-setup-exit-study-2026-12-07.md`. Ian's question after the setup failed: is the exit to blame. Entry fixed at `S1`, long side, same universe and periods; code added to `ops/tools/research/atr_setup.py` with tests.

* Part 1, no exit at all: at 10, 20, 40, 80 and 120 bars after entry, `S0` and `S1` entries lag SPY on mean and median in train and validation and are no better than random entries (monthly t between -1.6 and +0.9). The entry has no edge to keep.
* Part 2, the baseline exit: the typical trade is up about 8 percent at its best close, down about 7 percent at its worst, and ends about 1 percent up. 42 to 46 percent of trades were up 10 percent at some close; about one in eight or nine of those closed at a loss.
* Part 3, seven exits (ATR sell, adaptive trend down, both, first sell dot, 40 bars, 120 bars, ATR sell with a 10 percent stop): none passes stage 1. Mean excess is negative for every exit in both periods (-0.17 to -0.36 train, -0.18 to -1.36 validation). The sell dot exit lifts winners to 63 percent and the median to about +1 percent with a mean still behind SPY and behind random. The stop cuts deep drawdowns from 30 percent of trades to 8 percent and worsens the median.
* List of passed exits frozen as empty in commit d25a681. The holdout from 2025-01-01 is still untouched.

## Rotation test, two arms, 2026-12-07: FAIL, with one thing worth knowing

Full write up: `claude_rotation-test-review-2026-12-07.md`, charts `claude_rotation-test-A1-2026-12-07.svg` and `claude_rotation-test-A2-2026-12-07.svg`. Spec: `design_rotation-test-spec-2026-12-07.md` (commit 8875d69). Script `ops/tools/research/rotation.py`, tests `tests/unit/test_rotation.py`, fund bars with dividends in `/home/trader/research/rotation/funds_all.pkl` (22 funds, 2016-01-04 on; Alpaca has nothing earlier).

* Arm A, top three funds by trend, monthly. `A1` sectors: 11.7 percent a year against SPY 18.1 in 2017 to 2021, 9.4 against 8.9 in 2022 to 2024. `A2` asset classes: 14.6 and 6.6. Both fail on return. Both have a much shallower worst fall (`A2` 16 and 11 percent against SPY 34 and 25). `A2` beats its own list at equal weight by 4 to 5 points a year and 60/40 by 2 to 3 in both periods, so the ranking works as risk control, not as a way to out earn SPY.
* Arm B, selling 20 percent of the most stretched stock in a basket of five volatile stocks into the least stretched, weekly, with trend lines that use past prices only. 2,400 random baskets a period: level with holding on the median, half ahead, drawdown 2 to 5 points deeper. Recent winner baskets (12 a period) look better on average but no variant reaches t of 2; `B_lead_proj` meets eight of nine conditions.
* Hindsight reference: on the vendor's example basket holding made +482 percent, honest rotation +388, rotation with the vendor's style of line fitted to the whole window +1,054. The vendor's rotation edge is entirely the hindsight line.
* List of passed variants frozen as empty in commit 612f815. The holdout from 2025-01-01 is still untouched.
* Nothing was built in `src/`.

## The Confluence confirmed buy on 4 hour bars, 2026-12-07: FAIL

Full write up: `claude_confluence-test-review-2026-12-07.md`. Spec, reference decode and nine fixtures from the design chat: `design_confluence-test-spec-2026-12-07.md`, `ops/tools/research/confluence_ref.py`, `tests/fixtures/confluence/` (commit c3ac820). Our code: `ops/tools/research/confluence.py`, tests `tests/unit/test_confluence.py`. No fetch; the 4 hour store and `atr_setup.py` were reused.

* The signal: close below the lower 100 bar band with the previous bar's RSI under 25 and an up close (unconfirmed buy), confirmed by the MACD histogram crossing above zero within 9 bars.
* Fixture match reproduced exactly (confirmed buy 93 signals, 0 missed, 1 extra). TSLA cross check: all ten trades of the spec's table with the same signal bars, plus four earlier ones our longer history has.
* Universe, entries before 2025: `C1-20`, `C1-40`, `C1-80` all fail stage 1. `C1-40`: 2,501 train trades, excess over SPY -0.24 mean and -0.70 median, monthly t +0.6; 1,203 validation trades, -0.26 and -0.64. About level with random entries on the same bar.
* A third of all trades fall in ten weeks of market wide selling. The positive train average of the longer holds is March 2020 and turns negative without those weeks.
* The unconfirmed buy held 40 bars gives the same result, so the confirmation adds nothing.
* Short mirror (information only): nothing on easy to borrow names.
* List of passed rules frozen as empty in commit f87caa2. The holdout from 2025-01-01 is still untouched. Daily bars not run.
* This was the last test in the vendor indicator series. Seven tests, no edge.

## Other notes from this session

* The 300 name 30 minute files of the ATR study were copied from a temporary folder to `/home/trader/research/atr/m30/`.
* Next step 1 of the 12-05 file (the three 23/5 data checks before 09:30 ET on Monday 2026-12-07) was NOT done in this session. It is still open and now needs the next session before the open.
* All other defects, open items and next steps of `claude_current-state-2026-12-05.md` stand unchanged.

## What has now been tested and failed (addition)

Combinations of the decoded TradingView blocks on 4 hour bars (mean reversion dots with window 100, also with the deep dot at 1.5 alone as the stretch event, envelope breach, raw ATR flip, trend model crosses, adaptive trend) within 3 to 20 sessions with a trend flip exit, 5,568 rules per side, volatile liquid names, 2017 to 2024.

The displayed ATR Buy and Sell signals (wait 20) on 4 hour bars as entry and exit, alone and with a mean reversion dot, a deep dot or the adaptive trend, long and short, volatile liquid names, 2017 to 2024 (works on TSLA, not on the universe); the same entry with seven different exits and at fixed horizons of 10 to 120 bars.

Monthly rotation into the three strongest of ten sector funds or eleven asset class funds, 2017 to 2024 (lower return than SPY, about half the drawdown). Weekly rotation toward the laggard inside baskets of five volatile stocks with honest trend lines, 2018 to 2024 (level with holding).

The vendor's Confluence confirmed buy (band, RSI and MACD) on 4 hour bars held 10, 20 or 40 sessions or to the next confirmed sell, and the unconfirmed buy, volatile liquid names, 2017 to 2024 (works on TSLA, level with random entries on the universe, a third of signals in ten sell off weeks).

## Rollback

Nothing to roll back: no running code, config or data changed.
