# Patch notes v0.31.7 (2026-12-03): scanner early window leak fixed, scanner fades to shadow

## 1. Early window leak: what was wrong

v0.31.6 (2026-11-13) set the scanner start back to 10:00 ET, with 09:33 to 10:00 kept as a shadow window (journal `CAPPED / EARLY_WINDOW`, emit nothing). That only worked for falling stocks.

In `src/c10_scanner/service.py` `scan_once` the decision function `emission_disposition` is called twice. The first call runs for every candidate and did not pass the `early` flag. The second call, the borrow re-check, runs only for down movers and did pass it. So an up mover inside the early window went straight to EMIT.

Evidence from `journal.scanner_candidates`, 2026-11-16 to 2026-12-03: 37 `EMITTED` rows before 10:00 ET on 11 of 13 sessions, first emit at about 09:45 ET each day. Four became trades, all shorts against an up mover (the analyst faded the move at confidence 0.45), all losers:

| Position | Ticker | Opened ET | Scanner move | Result |
|---|---|---|---|---|
| 123 | CRWV | 11-23 09:50 | +20.1% | -167 |
| 124 | IREN | 11-23 09:56 | +27.3% | -444 |
| 125 | SKHY | 11-23 09:56 | +18.3% | -338 |
| 127 | IONQ | 12-03 09:51 | +7.4% | -493 |

Total -1,442. Scanner trades opened after 10:00 ET in the same period: 6 trades, +760 (AVGO +1,652 and five others summing to -892).

The v0.31.6 tests checked the window functions (`in_scan_window`, `in_early_window`) and the config values, not the call in the service, which is why it passed.

## 2. What changed

- `src/c10_scanner/service.py` `scan_once`: the early flag is computed once per candidate and passed to both `emission_disposition` calls. A down mover still gets its borrow verdict first, so its journal row (`SHORT_UNAVAILABLE` or `EARLY_WINDOW`) is the same as before. A final guard turns any remaining EMIT inside the early window into `CAPPED / EARLY_WINDOW`.
- `tests/unit/test_v0_31_7.py` (new, three tests): every `emission_disposition` call in `scan_once` carries `early`; the final guard sits before the emit; with the live config both an up and a down mover are capped in the early window and emit after it.
- `pyproject.toml` 0.31.6 to 0.31.7.


## 2b. Scanner fades to shadow (approved by Ian 2026-12-03)

A fade is a scanner thesis against the move the scanner detected: short an up mover, or long a down mover. The analyst chooses the direction, usually at confidence 0.45. Record of closed scanner trades on 2026-12-03: fades 9 trades, 3 winners, -1,750; with the move 55 trades, 30 winners, +1,551.

- `src/c3_gate/rules.py`: new `scanner_fade_filter`. A fade that passes every scanner check becomes `GATE VETO SCANNER_FADE_SHADOW`, with `shadow: true` and `scanner_move_pct` in the numbers. Trades with the move, existing vetoes and an unknown move are untouched.
- `src/c3_gate/service.py` `_handle_scanner`: the filter runs after `evaluate_scanner` and the trend day filter, before the veto branch, so the existing `record_veto` call writes the counterfactual row (`journal.gate_counterfactuals`) with no new code. The move is the scanner's `move_pct`, falling back to the move against the previous close at gate time.
- `config/gate.yaml` `scanner.fade_shadow: true`. Set to false and restart `c3-gate` to trade fades again.
- Four more tests in `tests/unit/test_v0_31_7.py`.

This is the same pattern as `LANE_SHADOW` for news longs in v0.31.6. Only fades that would have traded are labelled, so the shadow sample is the real counterfactual. Fades vetoed earlier for structure keep `SCANNER_STRUCTURE` as before.

No migration (`veto_reason` is free text).

## 3. Tests

Full suite on `main`: 967 passed, 1 skipped.

## 4. Deploy and verification

Deployed 2026-12-03 at 15:27 CT, after the close and after the 15:20 CT A11 run. All positions were flat.

- Committed on `main`, tagged `v0.31.7`, `git diff v0.31.7 --stat` empty, suite 967 passed.
- `c7-watchdog.timer` stopped, `c3-gate` and `c10-scanner` restarted, watchdog timer started again. Nothing else restarted.
- Both active. Logs: `C10 up window=10:00-15:15 ET caps=2/scan 15/day`, `C3 up`. No errors or tracebacks after the restart.
- Heartbeats `gate` and `scanner` fresh (about 60 seconds) and OK.
- systemd printed "unit file changed on disk, run daemon-reload" for these units. The unit files themselves are unchanged (dated July and August); snap package refreshes wrote new mount units into `/etc/systemd/system`, which sets that flag for everything. Harmless. A `sudo systemctl daemon-reload` clears it; it is outside the scoped sudo, so it is Ian's to run if he wants the message gone.

Not yet observed live (first chance is Friday 2026-12-04): no `EMITTED` row in `journal.scanner_candidates` before 10:00 ET, up movers journaled `CAPPED / EARLY_WINDOW` between 09:33 and 10:00 ET, and the first `GATE VETO SCANNER_FADE_SHADOW` row in `journal.decisions` with its `journal.gate_counterfactuals` row.

Check query for the first item:
`select count(*) from journal.scanner_candidates where status='EMITTED' and scan_date=current_date and (ts at time zone 'America/New_York')::time < '10:00';` (want 0)

## 5. Rollback

`git revert` the v0.31.7 commit on `main`, then with `c7-watchdog.timer` stopped `sudo -n systemctl restart c3-gate c10-scanner`. Evening only. Rolling back restores the leak. To undo only the fade shadow, set `scanner.fade_shadow: false` in `config/gate.yaml` and restart `c3-gate`.
