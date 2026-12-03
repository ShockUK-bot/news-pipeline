# Patch notes v0.32.1 (2026-12-03): scanner trades with the move back on paper

Ian, 2026-12-03 evening: "put a lane back on paper". The choice of lane was mine: the scanner's trades WITH the detected move (long an up mover, short a down mover) from 10:00 ET. Reason: it is the least bad live record (55 trades, 30 winners, +1,551; after 10:00 ET the lane is positive in both periods measured), and it is the lane the exits, caps and replay variants were built around. It has no measured edge (two year test), so expect results near zero before costs; it is on to keep live fills, exits and reconciliation exercised while research continues.

- `config/gate.yaml` `scanner.lane_shadow: false` (was true for 5 minutes in v0.32.0; no session traded under it). `scanner.fade_shadow: true` unchanged, so fades stay shadow (`SCANNER_FADE_SHADOW`).
- `tests/unit/test_v0_32_0.py`: the config test now pins `lane_shadow` false and `fade_shadow` true.
- `pyproject.toml` 0.32.0 to 0.32.1. Also in the commit: `ops/tools/research/earn_fetch.py`.

What places orders from Friday 2026-12-04: the scanner, with the move only, 10:00 to 15:15 ET, caps 2 concurrent, 2 per scan, 6 per hour, gross short 0.30, flat by 15:50 ET. Everything else is shadow.

Suite 976 passed, 1 skipped. Tagged `v0.32.1`, tree matches. `c3-gate` restarted 16:05 CT with the watchdog timer paused; `C3 up`, no errors, heartbeat fresh.

Rollback to full shadow: `scanner.lane_shadow: true`, `sudo -n systemctl restart c3-gate` (evening only).
