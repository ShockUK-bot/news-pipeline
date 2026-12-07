# Specification: rotation test, two arms (buy strength in funds, buy weakness in stock baskets)

Date: 2026-12-07. Author: design chat, for Claude Code on the trading machine.
Status: research only. Six variants, fixed here before any result. Nothing goes live from this document.
Origin tag: `rotation`.

## 1. Why this exists

Five tests of the vendor's price indicators on single stocks found no edge (reviews of 2026-12-04, 12-05 and 12-07). This document leaves single stock timing and tests two portfolio ideas. They are a different family, so a variant that passes may use the locked period from 2025-01-01 for its final check.

* **Arm A, buy strength.** Rank a fixed list of broad funds by trend and hold the strongest. The untried item from `claude_current-state-2026-12-03.md`. Holds for weeks, no shorts, no borrow question.
* **Arm B, buy weakness.** The idea under the vendor's "Rotation Model": inside a basket of volatile stocks, keep moving money toward the stock that is furthest below its own trend. The vendor's tables (rotation 483 percent against holding 174 percent) are not evidence: the basket is chosen with hindsight and the trend line appears to be fitted to the whole test window. Here both are made honest.

Ian holds positions for days to weeks and does not want day trading. Both arms fit that.

## 2. Common rules

* Daily bars. Signals use closes up to day `t`; orders fill at the open of day `t + 1`.
* Cost 0.05 percent of traded value on each side.
* Periods are stated per arm. Nothing from 2025-01-01 on is computed, printed or plotted for any variant until section 6.
* No constant, list, lookback or threshold may be changed or added after results are seen.

## 3. Arm A: fund rotation

**3.1 Data.** A new fetch is needed, and it is small. The daily file on disk is split adjusted only, which understates bond and dividend funds. Fetch daily bars with Alpaca `adjustment=all` (splits and dividends) from the earliest date available for the funds below plus SPY and BIL. Outside market hours.

**3.2 Lists (fixed).**

* `A1` sectors: XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB, VNQ.
* `A2` asset classes: SPY, QQQ, IWM, EFA, EEM, TLT, IEF, LQD, HYG, GLD, DBC.
* Cash: BIL.

**3.3 Rule (the same for A1 and A2).**

* Score on the last session of each month: the average of the fund's total return over the past 21, 63, 126 and 252 sessions.
* Hold the three funds with the highest score, one third each. A fund in the top three whose score is zero or below is replaced by BIL for that month.
* Rebalance at the open of the first session of the next month. First rebalance once every fund has 252 sessions of history.

**3.4 Comparisons.** SPY held throughout. The same list held at equal weight and rebalanced monthly. For A2 also 60 percent SPY with 40 percent IEF, rebalanced monthly.

**3.5 Periods.** Train: first rebalance to 2021-12-31. Validation: 2022-01-01 to 2024-12-31. Holdout from 2025-01-01.

**3.6 Report, each period.** Annual return, annual volatility, return divided by volatility after subtracting BIL, deepest drawdown, worst calendar year, monthly excess over SPY (mean, median, share of months ahead, t), turnover per year, and how many months each fund and BIL was held. One equity curve chart per variant against its comparisons, train and validation only.

**3.7 Stage 1 pass mark, each of A1 and A2.** In train and in validation separately: annual return after costs above SPY's, and deepest drawdown no deeper than SPY's. Also report whether it beats the equal weight version of its own list; a variant that beats SPY but not its own equal weight list is carried by the list, not the ranking, and that must be said plainly.

## 4. Arm B: laggard rotation inside stock baskets

**4.1 Data.** The daily file already on disk (`/home/trader/research/combo/daily.pkl`). No fetch. Split adjusted only; state this as a limit.

**4.2 Baskets without hindsight.** Formation dates are the first session of each calendar quarter. On a formation date the candidate pool is the point in time volatile third used in the earlier searches (previous close 5 dollars or more, ADV20 25 million dollars or more, top third by 60 session volatility), restricted to names with at least 504 sessions of history.

* `rand`: 200 baskets of 5 names drawn at random from the pool (fixed seed, recorded).
* `lead`: one basket, the 5 names in the pool with the highest return over the past 252 sessions. This stands for an investor who picks recent winners, which is how the vendor's examples were chosen, but decided on the day and not with today's knowledge.

Each basket starts with equal dollar weights at the open after the formation date and runs for 504 sessions, or to the end of its period if that comes first.

**4.3 Trend line, past data only.** Two definitions:

* `roll`: on day `t`, an ordinary least squares line of log close on time over the 252 sessions ending at `t`. `z[t]` is the last residual divided by the residual standard deviation of that fit.
* `proj`: one line per stock per basket, fitted to the 252 sessions ending the day before formation, then extended forward unchanged. `z[t]` is (log close minus the extended line) divided by the residual standard deviation of the original fit. This is the nearest honest version of the vendor's "price projection".

**4.4 Rotation rule (fixed).** On the last session of each week, find the basket's highest `z` and lowest `z`. If highest minus lowest is 1.5 or more, sell 20 percent of the shares held in the highest `z` stock and put the proceeds into the lowest `z` stock, at the next open. Never take a stock below 20 percent of its starting share count. (Sell 20 and retention 20 are the vendor's defaults.)

**4.5 Comparisons, per basket.** `hold`: the same starting basket left alone. `rebal`: the same basket reset to equal weights on the first session of each month. SPY over the same dates.

**4.6 Variants.** `B_rand_roll`, `B_rand_proj`, `B_lead_roll`, `B_lead_proj`.

**4.7 Periods.** Train: formation dates from the first quarter with a full pool to 2020-Q4. Validation: formation dates 2021-Q1 to 2023-Q4, every basket cut off at 2024-12-31. Holdout: formation dates from 2025-Q1.

**4.8 Report, each variant and period.** Number of baskets and formation dates. For final value of rotation minus `hold`, and rotation minus `rebal`, in percent of starting value: mean, median, share of baskets ahead, and t with one vote per formation date. Deepest drawdown of rotation, `hold` and `rebal` (median across baskets). Rotations per basket per year. Mean and median final return of rotation, `hold`, `rebal` and SPY.

**4.9 Stage 1 pass mark, each variant.** In train and in validation separately:

* rotation minus `hold`: mean above zero, median above zero, more than 55 percent of baskets ahead (for `lead`, more than 55 percent of formation dates);
* rotation minus `rebal`: median above zero. Without this the trend line adds nothing beyond ordinary rebalancing; report it as "rebalancing only" and it does not pass;
* train t (one vote per formation date) of 2 or more on rotation minus `hold`.

**4.10 What the hindsight is worth (reference only, selects nothing).**

1. `lead` baskets with the trend line of 4.3 `proj` fitted instead to the basket's own 504 session window (the future). Train and validation. This measures how much a line that knows the future adds.
2. The vendor's example basket TSLA, MSTR, PLTR, NVDA, HIMS from 2023-02-15 to 2024-12-31 with the honest `proj` line and with the hindsight line, against holding it.

Label both clearly as not tradable.

## 5. What the design chat expects

Stated so the result can be read against it, not to steer it. Arm A: fund rotation has lagged SPY in most of the years since 2016 because US large companies led; a fail on return with a shallower drawdown would not be surprising. Arm B: honest rotation should land close to plain rebalancing, with the hindsight versions far ahead.

## 6. Stage 2, the holdout, once

Freeze the list of variants that passed stage 1 in a commit (it may be empty) and record the hash. For those only, compute the holdout period. A variant passes if it meets the same conditions as its stage 1 pass mark on the holdout (for Arm B without the t condition, since there are few formation dates). Report Arm B with and without TSLA and NVDA in the pool, because the design chat has seen 2025 and 2026 prices for those two.

## 7. What to hand back

`docs/claude_rotation-test-review-YYYY-MM-DD.md`: a plain language answer first (does either idea beat simply holding, and by how much), then the tables of 3.6 and 4.8, the hindsight reference of 4.10, the stage 1 verdict per variant, the freeze commit hash, the holdout if earned, and a one line verdict per variant.

## 8. If a variant passes (not to be built yet)

Arm A would be a monthly lane of at most three fund positions: the simplest thing in the system, long only, held overnight by design. Arm B would be a portfolio overlay, not a signal lane. Either needs the out of hours stop question settled first and a separate decision by Ian.
