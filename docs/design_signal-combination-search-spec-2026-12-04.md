# Specification: signal blocks and combination search

Date: 2026-12-04. Author: design chat, for Claude Code on the trading machine.
Status: research only. Build the blocks and the offline search. Nothing goes live from this document.
Origin tag for everything built from it: `combo`.

## 1. What Ian wants

Ian uses several private TradingView indicators together, not one at a time, and not for day trading. A trade is taken when several of them turn positive within a few days of each other (for example a mean reversion signal on day 1, the ATR trend on day 2, the trend model on day 3). The position is held for days to weeks and closed when a trend indicator turns back. He trades this on volatile stocks that swing often.

He does not know which indicators, how many, what window or which exit work best. The goal is to code each indicator as a building block and let an offline search find the best combination, with enough discipline that the answer means something.

The ATR trend flip tested alone failed on 2,339 names (`claude_atr-trend-review-2026-12-04.md`). This document tests a different claim: that agreement between blocks selects better trades than any one block.

## 2. The blocks

All are pure functions of a bar series and look backwards only. Daily bars, regular session, split adjusted only.

**2.1 ATR trend** (exact). Section 2 of `design_atr-trend-lane-spec-2026-12-04.md`. Already built in `ops/tools/research/atr_trend.py`.

**2.2 Trend model** (exact). Two exponential averages of the close, `alpha = 2 / (length + 1)`. Up when fast is above slow. Lengths by setting:

| Setting | Fast | Slow |
|---|---|---|
| very tight | 2 | 9 |
| tight | 4 | 16 |
| loose | 6 | 28 |
| very loose | 13 | 35 |

**2.3 Envelope** (exact). Bollinger band on the close: 100 bar simple average, plus and minus 2.0 population standard deviations. The vendor's "unconfirmed" triangles sit only on bars whose close is outside the band (buys below the lower band, sells above the upper). Not every such bar gets a triangle.

**2.4 Mean reversion line** (exact).
`mr = (SMA(close, 5) - SMA(close, 50)) / population_stdev(close, 250)`
On 4 hour bars the last window is 100 instead of 250.

**2.5 Mean reversion dots** (exact for neutral and aggressive). Let `v = mr` for sell dots and `v = -mr` for buy dots.
* A dot is due on bar `i` when `v[i-1] > threshold`, `v[i] < v[i-1]` and `v[i-1] >= v[i-2]`. That is the bar after a local extreme beyond the threshold.
* Threshold: aggressive 0.20, neutral 0.25, conservative about 0.30.
* Suppression `N` (vendor default 30): the dot is hidden if a dot of the same side that was shown within the previous `N` bars had `v` at its own bar greater than or equal to `v[i]`.

**2.6 Adaptive trend** (APPROXIMATE, not vendor exact). Two exponential averages whose length changes each bar.
* `ret = close / close[252] - 1`, `vol = stdev(daily percent returns, 252) * sqrt(252)`
* `fast = clip(7.83964 + 4.84157 * ret / vol - 0.19929 / vol, 2, 15)`
* `slow = clip(1.16042 * fast + 5.94875, 9, 35)` (this line is exact)
* Each bar uses `alpha = 2 / (length + 1)` with that bar's length.
* The trend state agrees with the vendor on 96 to 99 percent of days; 57 to 92 percent of flips fall on the same bar. Treat it as our own block.

**2.7 Not decoded.** The vendor's "confirmed" triangles and the ATR model's "Deviation" mode. Not used.

## 3. How well the decode matches

`ops/tools/research/signal_blocks_ref.py tests/fixtures/signal_blocks` on eight export files (TSLA, NVDA, AAPL, SPY daily; TSLA 4 hour; three TSLA setting variations):

| Block | Result |
|---|---|
| Trend model lines, four settings | Relative error about 1e-16 |
| Envelope | About 1e-14 |
| Mean reversion line, daily and 4 hour | About 1e-13 |
| Mean reversion dots | 950 dots: 1 missed, 4 extra (2 of the extra are the conservative setting, 2 are at the start of the 4 hour file) |
| Unconfirmed triangles outside the band | 204 of 204 |

## 4. Why the vendor's own results are not evidence

Same finding as the ATR model: the built in back tests use "Order Trigger: Bar Open" and fill at the open of the bar whose close creates the signal. See section 5 of the ATR spec. Fees are zero.

## 5. First look (context only, not evidence)

On TSLA, NVDA and AAPL, 2019 to 2026, using the vendor's own plotted outputs: mean reversion buy dot, ATR up flip and trend model up cross all within 10 sessions, entry at the next open, exit at the next open after the trend model crosses down. 54 trades, 30 percent winners, median return minus 2.7 percent, mean plus 2.3 percent, mean against SPY plus 0.7 percent. Four trades carry the whole result. Three of the best performing stocks of the period decide nothing.

## 6. The strategy family to search

**6.1 Events.** Each is true on a single bar.

| Group | Event | Definition |
|---|---|---|
| Stretch | `mr_dot_n30` | Mean reversion buy dot, neutral, suppression 30 |
| Stretch | `mr_dot_a0` | Mean reversion buy dot, aggressive, suppression 0 |
| Stretch | `env_breach` | Close below the lower envelope |
| Turn | `atr_up` | ATR trend flips up (no wait) |
| Turn | `tm_tight_up` | Trend model, tight, crosses up |
| Turn | `tm_loose_up` | Trend model, loose, crosses up |
| Turn | `ad_up` | Adaptive trend crosses up |

**6.2 Entry rule.** Choose a set `S` of 2 to 4 events containing at least one Stretch and one Turn event, a count `K` (from 2 up to the size of `S`) and a window `W`. On bar `i` the rule is armed when at least `K` different events of `S` occurred within bars `i - W + 1` to `i`, and the exit indicator (6.3) is in its up state at bar `i`. Enter at the open of bar `i + 1` on the first armed bar. No second entry in a name while a trade from the same rule is open.

**6.3 Exit rule.** One of: ATR trend flips down; trend model tight crosses down; trend model loose crosses down; adaptive trend crosses down. Exit at the open of the bar after the flip. Also a hard stop, tested on and off: close below `entry price - 2 * W_atr`, where `W_atr` is the ATR band half width at entry (1.26 times ATR 85); exit at the next open.

**6.4 Grid.** `W` in 3, 5, 10, 20. Every valid `S`, `K`, exit and stop setting. Enumerate, report the exact number of rules (expected several thousand), and do not add rules after results are seen.

**6.5 Shorts.** The mirror image (sell dots, close above the upper envelope, down flips, exit on up flips) is a separate search with its own report, every row split by `easy_to_borrow`. Run it second.

## 7. Universe: volatile stocks, chosen point in time

On each signal bar a name is eligible when previous close is 5 dollars or more, ADV20 is 25 million dollars or more, and its 60 session realised volatility (standard deviation of daily returns) is in the top third of all names meeting the first two conditions on that date. No list of names chosen with today's knowledge. The ATR review showed how a list picked with hindsight produces positive numbers that mean nothing.

Report the winning rules on the full liquid universe as well, for reference.

## 8. Data and the three periods

* Daily bars from Alpaca from the earliest date available (2016) to today, split adjusted only, plus SPY. 600 bars of warm up per name.
* **Train:** entries from 2018-07-01 to 2022-12-31.
* **Validation:** entries from 2023-01-01 to 2024-12-31.
* **Holdout:** entries from 2025-01-01 on. Not computed, printed or plotted for any rule until the finalists are frozen in a commit. The holdout run happens once.

## 9. Scoring and selection

**9.1 Per rule, per period.** Number of trades, mean and median return after 0.10 percent round trip, mean and median excess over SPY across the identical holding window, winners, t statistic with one vote per entry month, mean hold, worst trade, share of trades more than 15 percent against the position.

**9.2 Reference.** For each rule, the same universe entered at random with the same distribution of holding lengths (as the ATR review did). A rule that does not beat this selects nothing.

**9.3 Selection on train.** Keep rules with at least 300 train trades, mean excess above zero and monthly t of 2 or more. Rank by median excess. Take the top 20.

**9.4 Confirmation on validation.** A rule survives if it has at least 100 validation trades, mean and median excess above zero, and beats its random reference on both. From the survivors choose at most 3 finalists, preferring fewer events and a wider spread between them. Freeze them in a commit and record the hash in the review.

**9.5 Guard against a lucky winner.** Searching thousands of rules always produces a good looking best. Run the whole search again 200 times on shuffled data: for each name, shift every event series by one random offset between 60 and 250 bars (prices unchanged). Record the best validation median excess of each shuffled run. The real finalists must beat the 95th percentile of those 200 values. Report the distribution.

**9.6 Pass and fail on the holdout, fixed in advance.** A finalist passes only if, on the holdout: mean excess over SPY after costs is above zero, median excess is above zero, monthly t is 2 or more, and it beats its random reference on mean and median. If no finalist passes, the family joins the tested and failed list.

## 10. Practical notes

* Reuse `atr_trend.py` for the ATR block and the fetch script for bars. Compute every event once per name and store it; the search then only combines stored events, so thousands of rules run in minutes to hours.
* Acceptance test: `signal_blocks.py`, fed the OHLC columns of the eight fixture files, must reproduce the plotted lines and dots as in section 3.
* Fetch outside market hours and inside the Alpaca rate limit. The search itself is offline and may run at any time, at low priority.
* Daily bars only in this phase. 4 hour bars are a later phase and only if a daily finalist passes.
* Known limits to state in the review: no delisted names, no dividends, no borrow fees, today's borrow flag.

## 11. What to hand back

`docs/claude_combo-search-review-YYYY-MM-DD.md` with: acceptance test results; the number of rules searched; the top 20 on train with their validation figures; the shuffled data distribution; the finalists and the commit hash that froze them; the holdout table; a one line verdict against 9.6. Then the short side in the same form.

## 12. If a finalist passes (not to be built yet)

A shadow journal first, as with `journal.gap_shadow`. Signals are final only at the close, so orders go in for the next open. The lane holds overnight for days or weeks, so the catastrophe stop must protect outside regular hours before anything is live.
