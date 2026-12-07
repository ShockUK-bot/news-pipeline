# Rotation test, two arms: review 2026-12-07

Spec: `docs/design_rotation-test-spec-2026-12-07.md` (brought into `main` from branch `design/rotation-test`, commit 8875d69). Research only: nothing in `src/`, no lane, no shadow journal, no config change, no migration, no service restart, no orders. The holdout from 2025-01-01 was not computed.

## Does either idea beat simply holding?

**Arm A, buying the strongest funds: no on return, yes on risk.** Neither list beat holding SPY over 2017 to 2021 (sectors +11.7 a year, asset classes +14.6, SPY +18.1). Over 2022 to 2024 the sector list edged SPY (+9.4 against +8.9) and the asset class list did not (+6.6). What both did deliver is a much shallower worst fall: about 26 and 16 percent against SPY's 34 in the first period, 15 and 11 against 24 in the second. The asset class ranking also clearly beat its own list held at equal weight and beat 60/40 in both periods, so the ranking does something; it just does not out earn a market led by large US companies. Both fail the pass mark, which requires a higher return than SPY in both periods.

**Arm B, rotating toward the laggard in a basket of volatile stocks: no.** Across 2,400 random baskets per period, honest rotation ends level with leaving the basket alone: the typical basket is +0.8 points ahead in the first period and -0.6 in the second, about half the baskets are ahead, and the worst fall is 3 to 5 points deeper. It is not reliably better than plain monthly rebalancing either. Baskets of recent winners look better (rotation +23.1 and +16.7 points ahead of holding on average with the projected line), but that is 12 baskets a period with overlapping lives, the average is carried by a few baskets, and no variant reaches the required t of 2. All four variants fail.

**What the vendor's hindsight is worth: all of it.** On the vendor's own example basket (TSLA, MSTR, PLTR, NVDA, HIMS, February 2023 to the end of 2024) holding made +481.7 percent. Rotation with a line that only knows the past made +388.4, which is less than holding. Rotation with a line fitted to the same window, as the vendor shows it, made +1054.1. On the recent winner baskets the hindsight line adds 647 points in the first period and 178 in the second, and wins in every basket. None of that can be traded.

## Verdict per variant

| Variant | Verdict |
|---|---|
| `A1` sectors | **FAIL** at stage 1: return below SPY in train. Drawdown shallower in both periods. Beats its own equal weight list in validation only |
| `A2` asset classes | **FAIL** at stage 1: return below SPY in both periods. Drawdown less than half of SPY's. Beats its own equal weight list and 60/40 in both periods |
| `B_rand_roll` | **FAIL** at stage 1: level with holding |
| `B_rand_proj` | **FAIL** at stage 1: level with holding in train, behind in validation |
| `B_lead_roll` | **FAIL** at stage 1: half the train baskets ahead, t 1.0 |
| `B_lead_proj` | **FAIL** at stage 1: meets eight of nine conditions, train t 1.6 where 2 is required |

Variants that passed stage 1: none. Frozen in commit `612f8153cba29ec3e6c3772804f69aeb8f47f0b9` (`ops/tools/research/rotation_passed.json`, empty list). The holdout stays locked and remains available.

Both results are what the design chat wrote down in spec section 5 before the run.

## 1. What was built, and the readings fixed before any result

* `ops/tools/research/rotation.py`, `tests/unit/test_rotation.py`, and a small mode `adjdaily` in `ops/tools/research/atr_trend_fetch.py`.
* Tests: each arm equals a slow day by day simulation written from the spec's words; fills are at the next open; a full switch pays 0.05 percent twice; both trend lines are fitted one day at a time in the tests and shown to use no later price; changing every price from 2025-01-01 on changes no result. Whole unit suite: 1,133 pass.
* Readings (the full list is at the top of the script):
  * Cost is 0.05 percent of every dollar bought or sold. Rotation and every comparison pay to get in; nothing is sold at the end.
  * Arm A: a 252 session return needs 253 closes, so the first score is 2017-01-31 and the first rebalance 2017-02-01. The three slots are reset to one third each month; BIL can take one, two or three slots. One continuous portfolio; drawdown starts fresh in each period.
  * Arm B: the volatile third is taken among all liquid names, then the 504 session rule is applied. The first formation date is 2018-01-02 (12 train dates, 12 validation dates, pools of 292 to 393 names). Train baskets run their full 504 sessions, so the last end in October 2022; validation baskets stop at the last close of 2024. 200 random baskets per date, seed 20261207 with the date. Residual deviation divides by n minus 2. A sale that would breach the 20 percent floor is cut to the floor; with nothing to sell there is no rotation that week. `rebal` trades at the open of the first session of each month.

## 2. Data

* Arm A: daily bars with `adjustment=all` for the 22 funds (SPY and BIL are among them), 2016-01-04 to 2026-12-04, in `/home/trader/research/rotation/funds_all.pkl`, apart from the split adjusted file. Alpaca has nothing earlier than 2016. Ian allowed the fetch during market hours on 2026-12-07 (two requests of a few pages).
* Check: SPY's total return from this file is +31.1 percent for 2019 and -18.2 for 2022, TLT's is -31.2 for 2022, all equal to the published figures. TLT's total return exceeds its price return by 1.5 to 3.6 percent in each year 2017 to 2024, which is its yield.
* Arm B: `/home/trader/research/combo/daily.pkl`, split adjusted only, names listed today only.
* Before the freeze every bar from 2025-01-01 on is dropped when a file is loaded.

## 3. Arm A: fund rotation

Train 2017-02-01 to 2021-12-31 (59 rebalances), validation 2022-01-03 to 2024-12-31 (36). Percent. Turnover is one way.

### 3.1 `A1`, ten sector funds

| Period | Portfolio | Annual return | Volatility | (Return minus BIL) / volatility | Deepest drawdown | Worst year | Monthly excess over SPY: mean, median | Months ahead of SPY | t | Turnover a year |
|---|---|---|---|---|---|---|---|---|---|---|
| Train | **A1 rotation** | +11.68 | 16.8 | +0.64 | -25.5 | -0.4 (2018) | -0.49, -0.01 | 49 | -1.3 | 3.87 |
| Train | SPY | +18.06 | 18.5 | +0.93 | -33.8 | -5.0 (2018) |  |  |  | 0.10 |
| Train | equal weight | +14.83 | 18.8 | +0.74 | -37.2 | -6.1 (2018) | -0.23, -0.28 | 39 | -1.8 | 0.25 |
| Validation | **A1 rotation** | +9.44 | 15.1 | +0.37 | -14.8 | +7.9 (2023) | +0.00, -0.17 | 47 | +0.0 | 4.50 |
| Validation | SPY | +8.88 | 17.5 | +0.29 | -24.5 | -18.2 (2022) |  |  |  | 0.00 |
| Validation | equal weight | +6.43 | 15.4 | +0.17 | -17.9 | -7.5 (2022) | -0.20, -0.06 | 47 | -0.8 | 0.16 |

| Period | Months held (of the rebalances in the period) | BIL slots |
|---|---|---|
| Train, 59 rebalances | XLK 45, XLY 24, XLF 18, XLU 16, XLI 14, XLB 14, XLE 12, XLV 11, VNQ 10, XLP 7, BIL 3 | 6 of 177 |
| Validation, 36 rebalances | XLE 20, XLK 17, XLI 15, XLU 12, XLF 11, XLY 8, XLV 6, XLP 6, VNQ 5, BIL 5, XLB 2 | 6 of 108 |

Calendar years:

| Year | rotation | SPY | equal weight |
|---|---|---|---|
| 2017 (from February) | +15.0 | +19.2 | +15.6 |
| 2018 | -0.4 | -5.0 | -6.1 |
| 2019 | +13.8 | +31.1 | +28.0 |
| 2020 | +16.6 | +18.5 | +8.7 |
| 2021 | +13.3 | +28.6 | +30.7 |
| 2022 | +9.3 | -18.2 | -7.5 |
| 2023 | +7.9 | +26.2 | +13.7 |
| 2024 | +11.1 | +24.9 | +14.6 |

![A1 equity curves](claude_rotation-test-A1-2026-12-07.svg)

* Train: 6.4 points a year behind SPY and about 3 behind its own equal weight list. The ranking held XLK in 45 of 59 months, which was right, but the other two slots cost more than that earned.
* Validation: slightly ahead of SPY (+0.6 a year) and 3 points ahead of equal weight, almost entirely because it held XLE through 2022 and was not down that year.
* A pass in one period of two, with a monthly t of -1.3 and 0.0, is not evidence of skill.

### 3.2 `A2`, eleven asset class funds

| Period | Portfolio | Annual return | Volatility | (Return minus BIL) / volatility | Deepest drawdown | Worst year | Monthly excess over SPY: mean, median | Months ahead of SPY | t | Turnover a year |
|---|---|---|---|---|---|---|---|---|---|---|
| Train | **A2 rotation** | +14.55 | 13.5 | +1.01 | -15.9 | -3.1 (2018) | -0.31, -0.49 | 37 | -0.6 | 3.34 |
| Train | SPY | +18.06 | 18.5 | +0.93 | -33.8 | -5.0 (2018) |  |  |  | 0.10 |
| Train | equal weight | +10.58 | 10.2 | +0.94 | -20.7 | -5.4 (2018) | -0.62, -0.79 | 36 | -2.0 | 0.25 |
| Train | 60/40 | +12.61 | 10.2 | +1.14 | -18.9 | -2.2 (2018) | -0.47, -0.68 | 32 | -1.7 | 0.22 |
| Validation | **A2 rotation** | +6.58 | 11.9 | +0.23 | -11.3 | -3.7 (2022) | -0.26, -0.42 | 42 | -0.4 | 3.06 |
| Validation | SPY | +8.88 | 17.5 | +0.29 | -24.5 | -18.2 (2022) |  |  |  | 0.00 |
| Validation | equal weight | +1.87 | 11.1 | -0.18 | -20.1 | -15.1 (2022) | -0.62, -0.38 | 42 | -1.7 | 0.14 |
| Validation | 60/40 | +3.62 | 11.5 | -0.02 | -20.9 | -16.6 (2022) | -0.47, -0.32 | 42 | -1.8 | 0.10 |

| Period | Months held (of the rebalances in the period) | BIL slots |
|---|---|---|
| Train, 59 rebalances | QQQ 50, IWM 23, SPY 22, EEM 17, GLD 17, TLT 15, DBC 15, IEF 6, EFA 5, LQD 3, BIL 2, HYG 1 | 3 of 177 |
| Validation, 36 rebalances | SPY 22, QQQ 21, GLD 18, DBC 14, EFA 9, BIL 9, IWM 6, EEM 1, TLT 0, IEF 0, LQD 0, HYG 0 | 17 of 108 |

Calendar years:

| Year | rotation | SPY | equal weight | 60/40 |
|---|---|---|---|---|
| 2017 (from February) | +18.0 | +19.2 | +12.8 | +12.3 |
| 2018 | -3.1 | -5.0 | -5.4 | -2.2 |
| 2019 | +3.1 | +31.1 | +20.3 | +21.9 |
| 2020 | +32.3 | +18.5 | +16.7 | +16.5 |
| 2021 | +25.1 | +28.6 | +9.5 | +15.0 |
| 2022 | -3.7 | -18.2 | -15.1 | -16.6 |
| 2023 | +8.5 | +26.2 | +14.1 | +16.8 |
| 2024 | +15.8 | +24.9 | +9.1 | +14.1 |

![A2 equity curves](claude_rotation-test-A2-2026-12-07.svg)

* Behind SPY by 3.5 points a year in train and 2.3 in validation.
* Ahead of its own equal weight list by 4.0 and 4.7 points a year and ahead of 60/40 by 1.9 and 3.0, with a shallower drawdown than either. Here the ranking, not the list, is doing the work: it kept QQQ and SPY in good years and went to gold, commodities and BIL in 2022 (no bond fund was held in validation at all).
* Risk adjusted it is level with SPY: 1.01 against 0.93 in train, 0.23 against 0.29 in validation.
* So `A2` is a lower return, lower risk portfolio, not a better one. With money in cash on the side, holding less SPY gets to the same place.

### 3.3 Stage 1

| Variant | Train: return above SPY | Train: drawdown no deeper | Validation: return above SPY | Validation: drawdown no deeper | Above its own equal weight list (train, validation) | Stage 1 |
|---|---|---|---|---|---|---|
| `A1` | no | yes | yes | yes | no, yes | **FAIL** |
| `A2` | no | yes | no | yes | yes, yes | **FAIL** |

## 4. Arm B: laggard rotation inside stock baskets

Final value differences in percent of the starting value (points). t has one vote per formation date. Baskets live up to 504 sessions.

### 4.1 Rotation against hold and against rebal

| Variant | Period | Baskets | Formation dates | Rotation minus hold: mean, median | Ahead of hold | t | Rotation minus rebal: mean, median | Ahead of rebal | t | Drawdown (median basket): rotation, hold, rebal | Rotations a year |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `B_rand_roll` | train | 2,400 | 12 | +6.7, +0.8 | 51 | +1.7 | +1.9, -1.6 | 48 | +1.2 | -48.5, -45.5, -47.1 | 31.4 |
| `B_rand_roll` | validation | 2,400 | 12 | +0.3, -0.6 | 49 | +0.3 | +4.4, +2.6 | 55 | +6.7 | -40.9, -35.8, -37.2 | 33.8 |
| `B_rand_proj` | train | 2,400 | 12 | +6.8, +0.3 | 50 | +1.9 | +2.0, -3.4 | 45 | +0.9 | -47.6, -45.5, -47.1 | 9.8 |
| `B_rand_proj` | validation | 2,400 | 12 | -2.9, -2.6 | 45 | -1.3 | +1.2, -2.4 | 45 | +0.6 | -40.0, -35.8, -37.2 | 9.8 |
| `B_lead_roll` | train | 12 | 12 | +33.8, +4.2 | 50 | +1.0 | +41.1, +4.5 | 58 | +1.3 | -52.6, -54.7, -52.0 | 31.9 |
| `B_lead_roll` | validation | 12 | 12 | +11.2, +8.7 | 67 | +1.3 | -1.6, +5.2 | 75 | -0.1 | -47.5, -50.4, -42.7 | 34.4 |
| `B_lead_proj` | train | 12 | 12 | +23.1, +13.3 | 75 | +1.6 | +30.4, +9.0 | 58 | +1.4 | -55.3, -54.7, -52.0 | 8.2 |
| `B_lead_proj` | validation | 12 | 12 | +16.7, +2.1 | 58 | +1.6 | +3.8, +1.2 | 58 | +0.3 | -51.0, -50.4, -42.7 | 9.4 |

### 4.2 Final returns

| Variant | Period | Rotation: mean, median | Hold: mean, median | Rebal: mean, median | SPY: mean, median |
|---|---|---|---|---|---|
| `B_rand_roll` | train | +57.3, +38.1 | +50.6, +38.4 | +55.4, +41.2 | +32.4, +29.9 |
| `B_rand_roll` | validation | +6.7, -2.8 | +6.4, -0.7 | +2.2, -3.0 | +23.8, +23.5 |
| `B_rand_proj` | train | +57.4, +37.1 | +50.6, +38.4 | +55.4, +41.2 | +32.4, +29.9 |
| `B_rand_proj` | validation | +3.5, -5.0 | +6.4, -0.7 | +2.2, -3.0 | +23.8, +23.5 |
| `B_lead_roll` | train | +100.9, +36.8 | +67.1, +55.2 | +59.8, +44.0 | +32.4, +29.9 |
| `B_lead_roll` | validation | +12.9, +2.9 | +1.7, +16.6 | +14.5, +7.2 | +23.8, +23.5 |
| `B_lead_proj` | train | +90.2, +75.3 | +67.1, +55.2 | +59.8, +44.0 | +32.4, +29.9 |
| `B_lead_proj` | validation | +18.4, +14.0 | +1.7, +16.6 | +14.5, +7.2 | +23.8, +23.5 |

### 4.3 Reading it

* **Random baskets.** The median difference to holding is +0.8 and -0.6 points with the rolling line and +0.3 and -2.6 with the projected line. Half the baskets are ahead. The train mean of about +6.7 points comes from a minority of baskets and has a t of 1.7 to 1.9; in validation it is +0.3 and -2.9.
* **Against rebalancing** the sign flips between periods for the rolling line (median -1.7 in train, +2.6 in validation) and is negative in both for the projected line. The trend line adds nothing dependable beyond resetting the weights.
* **Risk.** Rotation deepens the typical basket's worst fall by 2 to 5 points. It adds to the stock that is falling.
* **The rolling line trades about 32 times a year, the projected line about 10.** A fixed line drifts away from prices, so the same stocks stay highest and lowest and hit the 20 percent floor.
* **Volatile baskets against SPY.** In validation the typical random basket lost money held or rotated (-0.7 and -2.8 percent) while SPY made +23.5. The choice of basket matters far more than rotating inside it.
* **Recent winner baskets**, one per formation date:

| Formed | Names | Hold | Rebal | Rotation, roll | Rotation, proj | SPY |
|---|---|---|---|---|---|---|
| 2018-01-02 | RIOT MDGL NKTR NXH ALNY | -54.4 | -56.1 | -41.9 | -5.0 | +19.8 |
| 2018-04-02 | MDGL NKTR SEDG CBIO PTCT | -20.2 | -31.9 | -32.9 | -46.9 | -5.0 |
| 2018-07-02 | MDGL VKTX ARWR ENPH TBCH | +131.9 | +90.0 | +211.2 | +250.7 | +14.4 |
| 2018-10-01 | VKTX TBCH MDGL CRC AMRN | -56.6 | -56.3 | -60.8 | -50.3 | +15.5 |
| 2019-01-02 | TWLO ARWR AMRN TTD TKO | +260.4 | +184.6 | +185.6 | +280.6 | +50.7 |
| 2019-04-01 | AMRN EHTH TTD CDNA TWLO | +90.1 | +118.2 | +26.2 | +90.5 | +38.5 |
| 2019-07-01 | AXSM AMRN EHTH IIPR VCYT | +25.2 | +48.1 | +47.4 | +60.0 | +44.7 |
| 2019-10-01 | ENPH EHTH LSCC AU SEDG | +208.2 | +172.8 | +298.8 | +311.3 | +47.1 |
| 2020-01-02 | AXSM FLNA ENPH MBOT ARWR | +198.1 | +260.5 | +583.8 | +191.2 | +47.8 |
| 2020-04-01 | CODX APT AXSM ENPH TNK | +85.2 | +39.8 | +75.3 | +111.4 | +84.1 |
| 2020-07-01 | CODX NVAX IBRX UONE WKHS | -64.1 | -34.9 | -27.0 | -59.5 | +21.3 |
| 2020-10-01 | NVAX ALTO CODX CRDF FLNA | +1.3 | -16.8 | -54.9 | -51.6 | +10.5 |
| 2021-01-04 | NVAX BLNK CRDF RIOT MARA | -77.1 | -63.9 | -67.0 | -77.1 | +4.2 |
| 2021-04-01 | MARA MVIS RIOT GME AMTX | -76.8 | -70.3 | -69.5 | -79.4 | +1.8 |
| 2021-07-01 | GME OCGN MARA FLNA CRC | -44.6 | -35.4 | -19.8 | -44.3 | +2.6 |
| 2021-10-01 | CRC OCGN SM GME MARA | -36.8 | -43.7 | -37.2 | -48.9 | -2.0 |
| 2022-01-03 | AMC AEHR GME FLNA CAR | -46.2 | -45.3 | -18.4 | -0.6 | -2.4 |
| 2022-04-01 | AMR BTU CNR CAR INDO | +17.3 | -5.6 | +10.8 | +8.0 | +14.4 |
| 2022-07-01 | AMR CNR BTU SD LNTH | +58.8 | +62.5 | +93.8 | +122.2 | +47.5 |
| 2022-10-03 | LNTH PBF AMR CNR VET | +16.0 | +19.9 | +21.2 | +19.9 | +53.8 |
| 2023-01-03 | MDGL PBF CNR BTU AMR | +19.7 | +29.2 | +33.1 | +31.6 | +52.9 |
| 2023-04-03 | VKTX ELF AEHR SMCI TMDX | +56.0 | +128.7 | +19.9 | +19.9 | +42.3 |
| 2023-07-03 | SMCI AEHR TGTX VKTX SYM | +21.9 | +64.4 | -5.0 | +94.8 | +32.6 |
| 2023-10-02 | SN IMVT SMCI VRT VKTX | +112.3 | +134.0 | +193.2 | +174.2 | +37.8 |

  The averages are carried by a few baskets; the train mean of `B_lead_roll` is +33.8 points with a median of +4.2 and half the baskets behind. `B_lead_proj` is ahead in 9 of 12 train baskets and 7 of 12 validation baskets and misses only the t condition (1.6). Twelve baskets with lives of two years formed three months apart are far fewer than twelve independent results, so that t is, if anything, flattering. It is the closest any of the six variants came, and it does not pass. The rule was fixed beforehand and is not relaxed.

### 4.4 Stage 1

| Variant | Stage 1 | Conditions not met |
|---|---|---|
| `B_rand_roll` | **FAIL** | 5 of 9: train more than 55 percent ahead of hold, train median above rebal, valid median above hold, valid more than 55 percent ahead of hold, train t of 2 against hold |
| `B_rand_proj` | **FAIL** | 7 of 9: train more than 55 percent ahead of hold, train median above rebal, valid mean above hold, valid median above hold, valid more than 55 percent ahead of hold, valid median above rebal, train t of 2 against hold |
| `B_lead_roll` | **FAIL** | 2 of 9: train more than 55 percent ahead of hold, train t of 2 against hold |
| `B_lead_proj` | **FAIL** | 1 of 9: train t of 2 against hold |

No variant is "rebalancing only" in the spec's sense (meeting the hold conditions and missing only the rebal one).

## 5. What the hindsight is worth (spec 4.10). NOT TRADABLE, selects nothing

**Recent winner baskets, the projected line against a line fitted to the basket's own future window:**

| Line | Period | Rotation: mean, median | Hold: mean, median | Rotation minus hold: mean, median | Baskets ahead |
|---|---|---|---|---|---|
| honest `proj` | train | +90.2, +75.3 | +67.1, +55.2 | +23.1, +13.3 | 75 percent |
| honest `proj` | validation | +18.4, +14.0 | +1.7, +16.6 | +16.7, +2.1 | 58 percent |
| **hindsight, not tradable** | train | +713.8, +450.7 | +67.1, +55.2 | +646.7, +402.3 | 100 percent |
| **hindsight, not tradable** | validation | +179.3, +110.4 | +1.7, +16.6 | +177.6, +124.0 | 100 percent |

**The vendor's example basket**, TSLA, MSTR, PLTR, NVDA, HIMS, open of 2023-02-15 to close of 2024-12-31:

| | Rotation | Hold | Rebal | SPY | Rotations | Deepest drawdown, rotation |
|---|---|---|---|---|---|---|
| Honest `proj` line | +388.4 | +481.7 | +538.0 | +42.8 | 16 | -31.7 |
| **Hindsight line, not tradable** | +1054.1 | +481.7 | +538.0 | +42.8 | 59 | -24.6 |

A line fitted to the whole window knows where each stock will end up, so "below the line" means "will rise from here". That is the entire effect in the vendor's tables. With the honest line the same basket did worse rotated than held, because the line fitted to 2022 sat far below the 2023 and 2024 prices of the stocks that ran. The basket itself is also chosen with hindsight: it made +482 percent held, where the typical recent winner basket of the validation period made +17.

## 6. Holdout

Not computed for any variant in either arm.

## 7. Known limits

* Arm A has under eight years of history before 2025, one market regime dominated by large US companies. Rotation of this kind is usually judged over decades that Alpaca does not have.
* Arm B: names listed today only, so stocks that were delisted are missing and holding a volatile basket is flattered; split adjusted only, no dividends; a missing day keeps the last close.
* Arm B baskets overlap in time and, for the random ones, in names. The t with one vote per formation date still overstates independence.
* Train baskets formed in 2019 and 2020 run into 2021 and 2022, the same calendar as early validation baskets.
* Charts: drawn by the script as SVG because the box has no chart library. The colours are a standard colour blind safe set, but the checker script needs a program that is not installed here, and I could not render the files on the box to look at them; the label positions were checked from the file. Please open both and tell me if anything overlaps.

## 8. How it was run

* 2026-12-07 CT, about 14:10 to 14:30. Fetch, then Arm B and the reference at lowest priority (a few minutes), then Arm A (seconds). Arm B's output appeared before Arm A's because Arm A's first run stopped on a file writing error before printing anything; the two arms share no rule or data.
* Commits on `main`: 8875d69 (spec), ac9f830 (script, fetch mode, tests), 612f815 (list frozen: none).
* Results outside the repo: `/home/trader/research/rotation/` (`funds_all.pkl`, `check_split.pkl`, `a.txt`, `a.json`, `a_curves.json`, `b.txt`, `b.json`, `b_baskets.pkl`, `ref.txt`, `ref.json`, `holdout.json`).
* To reproduce: `rotation.py a FUNDS OUT_DIR`, `rotation.py b DAILY OUT_DIR`, `rotation.py ref DAILY OUT_DIR`, `rotation.py freeze OUT_DIR PASSED.json`, `rotation.py charts OUT_DIR docs 2026-12-07` (usage in the file header).
