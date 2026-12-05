# Combination search: status and how to resume

Written 2026-12-05 00:25 CT, before the long run was started. Updated 00:40 CT when the task finished. Spec: `design_signal-combination-search-spec-2026-12-04.md`. Research only: nothing in `src/`, no config, no migration, no service, no orders.

## What is in the repo (all pushed to GitHub `main`)

| Commit | Contents |
|---|---|
| 630247c | The design branch: spec, `signal_blocks_ref.py`, eight fixture files |
| c6514bf | `ops/tools/research/signal_blocks.py`, `tests/unit/test_signal_blocks.py` |
| e23cdfb | `ops/tools/research/atr_trend_fetch.py`: start and end dates, resumable |
| 4372f48 | `ops/tools/research/combo_search.py`, `tests/unit/test_combo_search.py` |
| d545223, d1332ee | Frozen finalists files (both empty) and the `near` context report mode |

Unit tests: 1059 pass. Decode check: `TOTAL dots 950 missed 1 extra 4`. Grid: 5,568 rules per side.

## Where the data is (outside the repo, survives a reboot)

Folder `/home/trader/research/combo/`.

| File | What it is |
|---|---|
| `daily.pkl`, `assets.json` | Daily bars 2016-01-04 to 2026-12-04 for 4,561 names, and the borrow flags. Fetched 2026-12-04 after the close. Do not fetch again unless a later end date is wanted |
| `store.pkl`, `events.log` | Every block, event and eligibility flag per name (2,616 names), built from commit 4372f48 |
| `long/` | Long side search results |
| `short/` | Short side search results (run second) |

Inside `long/` and `short/`:

| File | What it is |
|---|---|
| `progress.log` | One line per finished run, with date and time. Ends with `ALL DONE` |
| `nohup.log` | Anything the program printed, including errors |
| `runs/run_NNN.json` | One file per finished run. Run 0 is the real data, runs 1 to 200 are shuffled |
| `trades.npz`, `stats.npz` | Trades and per rule figures of the real run (train and validation only) |
| `runs.json` | All runs together, written at the end |
| `select.txt`, `select.json` | Top 20 on train, validation, shuffle guard, finalists |
| `holdout.json`, `holdout.txt` | The holdout result. Exists only after the one holdout run |

## What is running

Nothing. **The task is finished** (2026-12-05 00:40 CT). Both searches ran to the end, 201 of 201 runs each. No rule passed the train filter on either side, so there are no finalists and the holdout was never computed. Review: `claude_combo-search-review-2026-12-05.md`.

Check that nothing is running and see the logs:

    tail -3 /home/trader/research/combo/long/progress.log /home/trader/research/combo/short/progress.log; pgrep -af combo_search.py

## How to resume

Every step is safe to repeat. The search skips runs that are already saved, and a second search in the same folder is refused while one is running.

    cd /opt/pipeline
    D=/home/trader/research/combo
    # 1. data (only if daily.pkl is missing; outside market hours; needs the Alpaca keys in the environment)
    .venv/bin/python ops/tools/research/atr_trend_fetch.py daily $D/daily.pkl $D/assets.json 2016-01-01 2026-12-04
    # 2. event store (only if store.pkl is missing; about 30 seconds)
    .venv/bin/python ops/tools/research/combo_search.py events $D/daily.pkl $D/assets.json $D/store.pkl > $D/events.log
    # 3. search, long side (the same line restarts it after a stop)
    nohup setsid nice -n 19 .venv/bin/python ops/tools/research/combo_search.py search $D/store.pkl $D/long long 200 8 >> $D/long/nohup.log 2>&1 &
    # 4. selection: top 20, validation, shuffle guard, finalists (and `near` in place of `select`, without the file name, for the context table)
    .venv/bin/python ops/tools/research/combo_search.py select $D/store.pkl $D/long long ops/tools/research/combo_finalists_long.json > $D/long/select.txt
    # 5. freeze: commit and push ops/tools/research/combo_finalists_long.json, note the hash
    # 6. holdout, ONCE, only after step 5
    .venv/bin/python ops/tools/research/combo_search.py holdout $D/store.pkl $D/long long ops/tools/research/combo_finalists_long.json
    # 7. the short side: the same steps 3 to 6 with `short` in place of `long` (folder, word and finalists file name)
    # 8. docs/claude_combo-search-review-YYYY-MM-DD.md as set out in spec section 11

Rules that must not be broken on a resume:

* Step 3 never reads an entry on or after 2025-01-01. Step 6 refuses to run unless the finalists file is committed and unchanged, and refuses to run twice (it looks for `holdout.json`). Do not delete `holdout.json` and do not compute holdout figures any other way.
* No tuning of constants and no rules added after results are seen. If the event store is rebuilt, `long/` and `short/` must be started again in new folders (the search refuses a changed store).
* Do not build a lane, a shadow journal or anything in `src/` from this, whatever the result.

## Progress list

* [x] Merge, blocks, fetch script, search script, event store
* [x] Long search (201 of 201 runs), 0 rules pass the train filter
* [x] Long finalists frozen: none, commit d545223
* [x] Long holdout: not computed (no finalist)
* [x] Short search (201 of 201 runs), 0 rules pass the train filter; finalists frozen: none, commit d1332ee; holdout not computed
* [x] Review written: `claude_combo-search-review-2026-12-05.md`
