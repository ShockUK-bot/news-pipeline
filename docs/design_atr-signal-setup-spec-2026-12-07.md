# Specification: the ATR signal setup on 4 hour bars (four fixed rules)

Date: 2026-12-07. Author: design chat, for Claude Code on the trading machine.
Status: research only. Four rules, fixed here before any result. Nothing goes live from this document.
Origin tag: `atrsetup`.

## 1. Why this exists

The 4 hour combination search (`claude_combo-search-4h-review-2026-12-07.md`) failed, but its section 4.3 is right: the grid did not contain the setup Ian actually trades. That was a gap in the design chat's specification, not in the build.

* The grid used the raw ATR flip with no wait, for entry and for exit. Trades lasted about 11 bars.
* Ian trades the ATR indicator's displayed Buy and Sell signals (Noise Suppression Medium, a wait of 20 bars). Those hold for weeks: about 60 bars on TSLA.

On TSLA alone before 2025 the raw rule gives 96 trades with a median of minus 1.5 percent. The displayed signal version gives a handful of trades with a clearly positive median. They are different strategies. This document tests the displayed signal version, and nothing else.

## 2. Definitions

4 hour bars exactly as built for the 4 hour search (regular session, anchored 09:30 ET, from the 30 minute files on disk). Reuse the store inputs; do not fetch again.

* **ATR buy signal, ATR sell signal:** an accepted up flip, an accepted down flip, per section 2.4 of `design_atr-trend-lane-spec-2026-12-04.md` with a wait of 20 bars (`accept(flip, WAIT["medium"])` in `atr_trend.py`). The chain of accepted flips starts at the first bar after the warm up.
* **Buy dot:** mean reversion buy dot, neutral threshold 0.25, suppression 30, on the 4 hour line (last window 100), as in `signal_blocks.py`.
* **Deep buy dot:** a buy dot whose line value on the dot bar is at or below minus 1.5.
* **Adaptive trend up:** the approximate adaptive trend block on 4 hour closes, fast above slow, as used in the 4 hour search.

## 3. The four rules (long side)

Signal bar `i` is a bar with an ATR buy signal on which the name is eligible. Entry at the open of bar `i + 1`. Exit at the open of the bar after the next ATR sell signal. One open trade per name per rule: an ATR buy signal while a trade of that rule is open is ignored. No stop.

| Rule | Extra condition on the signal bar | Role |
|---|---|---|
| `S0` | None | Control: the ATR signal alone |
| `S1` | A buy dot on any of bars `i - 20` to `i` | Ian's setup |
| `S2` | A deep buy dot on any of bars `i - 20` to `i` | Fewer trades, bigger pullback |
| `S3` | `S1`, and adaptive trend up on bar `i` | The setup with the third indicator |

No other rule, window, threshold or exit may be added after results are seen. The value minus 1.5 and the window of 20 bars are fixed.

## 4. Universe, periods, costs

All as in the 4 hour search.

* Point in time: previous close 5 dollars or more, ADV20 25 million dollars or more, 60 session volatility in the top third on that date.
* Train: entries 2017-03-14 to 2022-05-24. Validation: entries 2022-05-25 to 2024-12-31.
* Holdout: entries from 2025-01-01. Locked: not computed, printed or plotted for any rule until section 6.
* 0.10 percent round trip. Excess is over SPY from the same entry open to the same exit open.
* A trade entered before 2025-01-01 that exits later is truncated at the last bar of 2024 for train and validation figures. Say how many trades this affects.

## 5. What to report for each rule, train and validation separately

1. Trades, trades per name per year, mean and median return, mean and median excess over SPY, winners, monthly t (one vote per entry month), mean hold in bars, worst trade, share of trades more than 15 percent against the position.
2. The random entry reference of spec 9.2: 10 random eligible names on the same signal bar, held the same number of bars.
3. For `S1`, `S2` and `S3`, a shuffle test of what the dot adds: move each name's dot series later by one offset of 120 to 500 bars, ATR signals unchanged, 200 runs. Report where the real median excess sits in that distribution.
4. A side by side table of `S0`, `S1`, `S2`, `S3`.
5. By liquidity tier (ADV20 25 to 100 million, 100 million to 1 billion, above 1 billion), and with TSLA removed.

## 6. Pass mark, fixed in advance

**Stage 1, on data before 2025.** A rule goes forward only if all hold:

* Train: mean excess above zero, median excess above zero, monthly t of 2 or more, and better than its random reference on mean and on median.
* Validation: mean excess above zero, median excess above zero, and better than its random reference on mean and on median.
* At least 300 train trades and 100 validation trades (`S2`: 150 and 50).
* `S1`, `S2`, `S3` only: the real validation median excess is above the 95th percentile of the 200 shuffled runs.

**Stage 2, the holdout, once.** Freeze the list of rules that passed stage 1 in a commit (the list may be empty) and record the hash. Then, for those rules only, compute entries from 2025-01-01. A rule passes if mean excess is above zero, median excess is above zero, monthly t is 2 or more, and it beats its random reference on mean and median.

If no rule passes stage 1 the holdout stays locked and the setup joins the tested and failed list.

## 7. Cross check with the design chat

The design chat checked TSLA on the vendor's own exported signals. With the one open trade rule of section 3 and entry and exit at the next bar open, `S1` on TSLA before 2025 should give six trades:

| Buy signal | Entry | Sell signal | Exit | Return |
|---|---|---|---|---|
| 2023-08-21 | 228.1 | 2023-09-08 | 247.3 | plus 8.4 percent |
| 2023-11-01 | 212.9 | 2023-11-16 | 233.8 | plus 9.8 percent |
| 2024-01-29 | 195.4 | 2024-02-13 | 184.3 | minus 5.6 percent |
| 2024-04-24 | 160.8 | 2024-07-11 | 248.1 | plus 54.3 percent |
| 2024-07-29 | 231.2 | 2024-10-01 | 253.1 | plus 9.5 percent |
| 2024-10-24 | 256.9 | 2024-11-12 | 325.1 | plus 26.6 percent |

`S2` on TSLA before 2025 should give the first four of these. Dates are signal bar dates; prices are from the vendor's bars and may differ slightly from Alpaca's. The vendor file starts in July 2023, so earlier TSLA trades in your run are expected and are not a mismatch. If the trades from August 2023 on differ in date, find out why before running the universe (the wait chain phase is the likely cause) and report it.

The design chat has seen TSLA trades from 2025 and 2026 in the vendor files. Report the holdout with and without TSLA for that reason.

## 8. Short side

Run second, only after the long side is reported: the mirror image (ATR sell signal to the next ATR buy signal, sell dots, deep sell dot at or above plus 1.5, adaptive trend down), selection on easy to borrow names, the others shown beside them. Same pass mark.

## 9. What to hand back

`docs/claude_atr-signal-setup-review-YYYY-MM-DD.md`: the cross check, the side by side table, the shuffle result, the stage 1 verdict for each rule, the freeze commit hash, the holdout table if any rule earned it, and a one line verdict per rule.

## 10. If a rule passes (not to be built yet)

A shadow journal first. Signals are final only at the close of a 4 hour bar. The lane holds overnight for weeks, so the catastrophe stop must protect outside regular hours before anything is live. The worst trade and the adverse share in section 5 decide what stop the lane needs.
