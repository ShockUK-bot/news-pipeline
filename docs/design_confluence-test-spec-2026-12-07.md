# Specification: the Confluence confirmed buy on 4 hour bars (one fixed rule, three holds)

Date: 2026-12-07. Author: design chat, for Claude Code on the trading machine.
Status: research only. The rule is fixed here before any result. Nothing goes live from this document.
Origin tag: `confluence`. This is the last test in the vendor indicator series.

## 1. Why this exists

Every earlier test of the vendor's indicators failed (ATR trend, daily and 4 hour combination searches, the ATR signal setup, seven exits, rotation). One indicator was never decoded or tested: the Confluence Model, whose green "confirmed buy" triangle looked promising on a first look at Tesla (15 signals, median plus 10.9 percent after 20 sessions against plus 2.0 for any bar). One name proves nothing. This document tests the same signal on the whole volatile universe, once.

## 2. The decoded rule

Decoded by the design chat from nine exported charts. Reference code: `ops/tools/research/confluence_ref.py`. Fixtures: `tests/fixtures/confluence/` (nine files). All on closes, all backward looking.

* **Bands:** simple average of the last 100 closes, plus and minus 2.0 population standard deviations of the same 100 closes.
* **RSI:** Wilder RSI, length 14.
* **Unconfirmed buy:** close below the lower band, close above the previous close, and the RSI of the previous bar below 25. Only the first bar of a run of such bars counts.
* **Unconfirmed sell:** close above the upper band, close below the previous close, and the RSI of the previous bar above 75. First bar of a run only.
* **Confirmed buy:** the MACD (12, 26, 9) histogram crosses above zero (above zero now, at or below zero on the previous bar) on a bar that is 0 to 9 bars after an unconfirmed buy.
* **Confirmed sell:** the histogram crosses below zero on a bar 0 to 9 bars after an unconfirmed sell.

Match against the vendor's own markers, from prices alone, nine files, after a 300 bar warm up, as signals, missed, extra:

| Signal | Signals | Missed | Extra |
|---|---|---|---|
| Unconfirmed buy | 200 | 0 | 0 |
| Unconfirmed sell | 484 | 0 | 2 |
| Confirmed buy | 93 | 0 | 1 |
| Confirmed sell | 202 | 0 | 4 |

Bands match to rounding. The vendor's "Bias" setting (bullish: upper 2.5, lower 1.0, buy RSI 30; bearish: upper 1.0, lower 3.0, sell RSI 70) is decoded in the reference code but is NOT part of this test. Neutral only.

## 3. First job: reproduce the match

Port `confluence()` into the research code. Run it on the nine fixtures and reproduce the table above exactly (the script prints it). Then build it on 4 hour bars exactly as in the 4 hour search (regular session, anchored 09:30 ET, two bars a session, from the 30 minute files already on disk; do not fetch again). Use 300 bars of warm up before the first signal counts.

## 4. The rules

Signal bar `i` is a bar with the signal on which the name is eligible. Entry at the open of bar `i + 1`. Long only. No stop. One open trade per name per rule: a signal while a trade of that rule is open is ignored.

| Rule | Entry signal | Exit | Role |
|---|---|---|---|
| `C1-20` | Confirmed buy | Open of bar `i + 1 + 20` (10 sessions) | Tested |
| `C1-40` | Confirmed buy | Open of bar `i + 1 + 40` (20 sessions) | Tested, the primary rule |
| `C1-80` | Confirmed buy | Open of bar `i + 1 + 80` (40 sessions) | Tested |
| `C1-X` | Confirmed buy | Open of the bar after the next confirmed sell, or after 240 bars if none | Reported only, no pass mark |
| `C0-40` | Unconfirmed buy | Open of bar `i + 1 + 40` | Control: what the confirmation adds |

No other rule, window, threshold, exit or filter may be added after results are seen.

## 5. Universe, periods, costs

All as in the ATR signal setup test (`design_atr-signal-setup-spec-2026-12-07.md` section 4).

* Point in time: previous close 5 dollars or more, ADV20 25 million dollars or more, 60 session volatility in the top third on that date.
* Train: entries 2017-03-14 to 2022-05-24. Validation: entries 2022-05-25 to 2024-12-31.
* Holdout: entries from 2025-01-01. Locked: not computed, printed or plotted for any rule until section 7.
* 0.10 percent round trip. Excess is over SPY from the same entry open to the same exit open.
* A trade entered before 2025-01-01 that would exit later is truncated at the last bar of 2024. Say how many.

## 6. What to report for each rule, train and validation separately

1. Trades, names, trades per name per year, mean and median return, mean and median excess over SPY, winners, monthly t (one vote per entry month), worst trade, share of trades more than 15 percent against the position at any bar.
2. The random entry reference: 10 random eligible names on the same signal bar, held the same number of bars.
3. Clustering. These signals arrive together in market sell offs, so: the share of trades in the ten busiest entry weeks, and every figure in item 1 again with those ten weeks removed.
4. `C1-40` beside `C0-40`.
5. By liquidity tier (ADV20 25 to 100 million, 100 million to 1 billion, above 1 billion), and with TSLA removed.
6. For information only, no pass mark: the mirror image on the short side (confirmed sell, 40 bar hold), easy to borrow names beside the others.

## 7. Pass mark, fixed in advance

**Stage 1, on data before 2025.** `C1-20`, `C1-40` and `C1-80` are judged separately. A rule goes forward only if all hold:

* Train: mean excess above zero, median excess above zero, monthly t of 2 or more, and better than its random reference on mean and on median.
* Validation: mean excess above zero, median excess above zero, and better than its random reference on mean and on median.
* At least 300 train trades and 100 validation trades.
* With the ten busiest entry weeks removed, train and validation median excess both still above zero.

**Stage 2, the holdout, once.** Freeze the list of rules that passed stage 1 in a commit (the list may be empty) and record the hash. Then, for those rules only, compute entries from 2025-01-01. A rule passes if mean excess is above zero, median excess is above zero, monthly t is 2 or more, and it beats its random reference on mean and median. Report with and without TSLA: the design chat has seen TSLA signals from 2025 and 2026.

If no rule passes stage 1 the holdout stays locked and the Confluence signal joins the tested and failed list.

**Daily bars:** only if a rule passes stage 2 on 4 hour bars. Not before.

## 8. Cross check with the design chat

On the vendor's own TSLA 4 hour file, `C1-40` before 2025 with the one open trade rule gives these (signal bar in New York time, vendor prices, splits adjusted; Alpaca prices may differ slightly):

| Signal bar | Entry | Exit date | Exit | Return |
|---|---|---|---|---|
| 2019-05-02 13:30 | 16.3 | 2019-06-03 | 12.4 | minus 23.9 percent |
| 2020-03-23 09:30 | 28.8 | 2020-04-21 | 47.2 | plus 64.0 percent |
| 2021-05-20 09:30 | 193.1 | 2021-06-18 | 208.3 | plus 7.9 percent |
| 2022-10-13 13:30 | 223.9 | 2022-11-11 | 185.9 | minus 17.0 percent |
| 2022-12-29 13:30 | 120.0 | 2023-01-31 | 164.6 | plus 37.2 percent |
| 2023-04-28 13:30 | 163.2 | 2023-05-30 | 200.1 | plus 22.6 percent |
| 2023-08-21 13:30 | 240.3 | 2023-09-20 | 267.0 | plus 11.1 percent |
| 2023-11-01 09:30 | 201.1 | 2023-12-01 | 233.1 | plus 15.9 percent |
| 2024-01-30 13:30 | 187.0 | 2024-02-29 | 204.2 | plus 9.2 percent |
| 2024-04-24 09:30 | 160.8 | 2024-05-22 | 179.7 | plus 11.7 percent |

The vendor also shows confirmed buys on 2019-05-30 and 2022-10-17; both fall inside an open trade and are skipped. If your TSLA signal bars differ, find out why before running the universe and report it. TSLA may be ineligible on some of these dates; that is not a mismatch.

## 9. What to hand back

`docs/claude_confluence-test-review-YYYY-MM-DD.md`: the fixture match, the cross check, the table of rules, the clustering figures, the stage 1 verdict for each rule, the freeze commit hash, the holdout table if any rule earned it, and a one line verdict per rule in plain language for Ian.
