# Patch notes v0.32.0 (2026-12-03): scanner lane to shadow, gap up shadow journal

Approved by Ian on 2026-12-03 ("complete your recommended next steps"). Built and deployed after the close, positions flat.

## 1. Scanner lane to shadow

Why: the two year test of the scanner entry found no edge to follow or to fade (`claude_mover-backtest-2026-11-13.md`); the live record on 2026-12-03 was 64 trades, 33 winners, -198, and -1,080 on the day.

- `src/c3_gate/rules.py`: new `scanner_lane_shadow`. A scanner thesis that passes every gate check becomes `GATE VETO SCANNER_LANE_SHADOW` (`shadow: true` in the numbers). It runs after `scanner_fade_filter`, so fades keep `SCANNER_FADE_SHADOW` and the two samples stay separate.
- `src/c3_gate/service.py` `_handle_scanner`: one line; the existing veto branch writes the `journal.gate_counterfactuals` row.
- `config/gate.yaml` `scanner.lane_shadow: true`. To trade the lane again set false and restart `c3-gate`.

After this release NO lane places orders. Everything is measured in shadow: scanner (with the move and fades), news longs, news shorts, thesis, earnings continuation, gap fade, early window, and the new gap up journal. The scanner still scans and emits, the analyst still judges, A11 still replays the funnel both ways.

## 2. Gap up shadow journal

Why: the three year event study found a multi day short edge after large gap ups (8 percent or more on 3x volume: +2.46 percent against the market over 10 sessions, 1,796 events), but with today's borrow flag the edge sits entirely in names that are hard to borrow now (+17.66 percent on 180 events) and is absent in easy to borrow names (-0.26 percent on 1,631). Today's flag is not point in time, so the back test cannot settle it. This journal can.

- Migration `schema/migrations/024-gap-shadow.sql`: table `journal.gap_shadow`, additive, applied 2026-12-03 16:00 CT. `dash_reader` has SELECT.
- `src/a11_metrics/gapshadow.py` (new), called from `a11_metrics.service.run` after the rollups, so it runs with the 15:20 CT A11 timer. No new unit or timer.
  - Detect: all active common stocks on NYSE, NASDAQ and AMEX from the broker's assets list (about 4,500), snapshots in batches of 200, keep those whose open is 8 percent or more above the previous close with a previous close of 5 or more; then relative volume 3x or more and ADV20 25 million dollars or more from the 20 sessions before. Each row stores the gap, the day's return, where it closed in the day's range, and the broker's `shortable` and `easy_to_borrow` flags at that moment.
  - Outcome: 10 sessions later the row is completed with what a short from the event close returned after 1, 3, 5 and 10 sessions, the 10 session return against SPY, and the worst move against the short on daily highs.
  - It places no orders and cannot raise: it runs inside a savepoint and logs `gap shadow pass failed` on any error, so A11's other passes are not at risk. The A11 heartbeat detail now ends with `gap_shadow N`.
- First run by hand at 16:00 CT wrote three rows for 2026-12-03: LSCC (+13.9 percent gap), NTSK (+11.3), QNT (+9.6), all flagged easy to borrow.

Review query, once rows complete (first on about 2026-12-17):
`select easy_to_borrow, count(*), round(avg(short_r10)*100,2) avg_pct, round(avg((short_r10>0)::int)*100) win_pct from journal.gap_shadow where complete group by 1;`

About 50 events a month are expected. A fair read needs roughly 150 completed rows, so about three months.

## 3. Research script

`ops/tools/research/news_study.py`: every analyst thesis on a news item since July, measured over 1, 3, 5 and 10 sessions against SPY. Result in `claude_current-state-2026-12-03.md`.

## 4. Files

`config/gate.yaml`, `src/c3_gate/rules.py`, `src/c3_gate/service.py`, `src/a11_metrics/gapshadow.py` (new), `src/a11_metrics/service.py`, `schema/migrations/024-gap-shadow.sql` (new), `tests/unit/test_v0_32_0.py` (new, nine tests), `ops/tools/research/news_study.py` (new), `pyproject.toml` 0.31.7 to 0.32.0.

## 5. Tests, deploy, verification

- Full suite on `main`: 976 passed, 1 skipped. Tagged `v0.32.0`, `git diff v0.32.0 --stat` empty.
- `c7-watchdog.timer` stopped, `c3-gate` restarted at 16:00 CT, watchdog timer started again. Nothing else restarted (`c10-scanner` was restarted at 15:27 CT for v0.31.7; A11 reads the tree at each run).
- `C3 up` in the log, no errors, `gate` heartbeat fresh and OK.

Not yet observed live: the first `SCANNER_LANE_SHADOW` row (first chance Friday 2026-12-04 after 10:00 ET), and the gap shadow pass running under the A11 timer (Friday 15:20 CT; check the `metrics` heartbeat detail for `gap_shadow`).

## 6. Rollback

- Scanner lane back to live: `config/gate.yaml` `scanner.lane_shadow: false`, then `sudo -n systemctl restart c3-gate` (evening only).
- Whole release: `git revert` the v0.32.0 commit, same restart. The table can stay; nothing else reads it.
