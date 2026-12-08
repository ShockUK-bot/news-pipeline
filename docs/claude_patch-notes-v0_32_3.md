# Patch notes v0.32.3 (2026-12-08): whole scanner lane to shadow, no paper orders

Ian, 2026-12-08: "stop all paper orders. Put the whole scanner lane into shadow."

Background: since v0.32.1 (2026-12-03) the only thing that placed orders was the scanner lane trading WITH the detected move from 10:00 ET. Every other lane was already shadow. With this release nothing in the pipeline places a new order.

## 1. What changed

- `config/gate.yaml` `scanner.lane_shadow: true` (was false). No other setting changed; the comment beside the setting was rewritten to match. `scanner.fade_shadow: true` is unchanged.
- `tests/unit/test_v0_32_0.py`: the config test now pins `lane_shadow` true and `fade_shadow` true (test renamed `test_live_config_shadows_the_whole_scanner_lane`).
- `pyproject.toml` 0.32.2 to 0.32.3.
- No code change. The behaviour is the v0.32.0 code path `scanner_lane_shadow` in `src/c3_gate/rules.py`, called from `src/c3_gate/service.py` after the fade filter.

## 2. What it does

Every scanner thesis that passes the gate is journalled as `GATE VETO` with reason `SCANNER_LANE_SHADOW` and a counterfactual, and places no order. Fades keep their own reason `SCANNER_FADE_SHADOW`. The scanner, the models and the journals keep running, so shadow results keep accumulating.

## 3. Tests

Unit suite: 1,228 passed, 1 skipped.

## 4. Services

`c3-gate` reads `gate.yaml` once at start, so the change takes effect at its next restart. Plan at the time of the tag: restart `c3-gate` only, after 15:00 CT on 2026-12-08 (after the close), and only if `journal.positions` and the broker show no open position. No other service is restarted. The record of the restart is in section 6.

State at the tag (14:28 CT): no open position, no order submitted today.

## 5. Rollback

To put the scanner trades with the move back on paper (v0.32.1 behaviour):

1. In `config/gate.yaml` set `scanner.lane_shadow: false`.
2. In `tests/unit/test_v0_32_0.py` change the pinned value back to `False`, run the unit suite.
3. `sudo -n systemctl restart c3-gate`, after the close only, never in market hours.

Or the whole release: `git revert` the v0.32.3 commit, then the same restart.

## 6. Restart record

Added in a later commit than the tag, so the tag and the tree differ by this section only.

- 15:03 CT, before the restart: `journal.positions` 0 open, broker 0 positions, broker 0 open orders, no order submitted today.
- 15:03:34 CT: `sudo -n systemctl restart c3-gate`. Nothing else was restarted or paused; the restart was timed between two watchdog checks (15:02 and 15:07).
- 15:03:38 CT: started, `config version active` `7309a53c3859` (the v0.32.3 commit), `C3 up`.
- 15:06 CT: `c3-gate` active, no restarts, heartbeat `gate` `OK` (`consuming signal.gate`) 6 seconds old, no error, traceback or exception line in its log since the restart.
