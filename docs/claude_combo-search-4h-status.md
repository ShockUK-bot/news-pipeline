# Combination search on 4 hour bars: status and how to resume

Started 2026-12-07 09:40 CT. Follow on to `claude_combo-search-review-2026-12-05.md`. Spec: `design_signal-combination-search-spec-2026-12-04.md` sections 6 to 9 with the seven changes of Ian's task of 2026-12-07 (4 hour bars, mean reversion window 100, windows 6, 10, 20, 40 bars, periods from the history Alpaca has). Research only: nothing in `src/`, no config, no migration, no service, no orders. Ian allowed the fetch and the search to run in market hours on 2026-12-07.

## What is in the repo

| Commit | Contents |
|---|---|
| 57cc87d | `atr_trend_fetch.py m30all` (30 minute bars for every name with a liquid day, dates as arguments, resumable), `signal_blocks.py` 4 hour mode, `combo_search.py events4h` and the periods file, `tests/unit/test_combo_search_4h.py` |

The grid is the same 5,568 rules per side. Only the windows differ (6, 10, 20, 40 bars).

## Where the data is (outside the repo, survives a reboot)

Folder `/home/trader/research/combo4h/`. The daily search in `/home/trader/research/combo/` is not touched; its `daily.pkl` and `assets.json` are read for eligibility and the borrow flag.

| File | What it is |
|---|---|
| `m30/m30_SYM.pkl`, `m30.log` | 30 minute bars, regular session, split adjusted, 2016-01-01 to 2026-12-04, one file per name |
| `store.pkl`, `store.pkl.meta.json`, `events.log` | 4 hour bars, every block, event and eligibility flag per name; the meta file holds the windows, the shuffle offsets and the train and validation dates |
| `long/`, `short/` | Search results, same files as the daily search (`progress.log`, `runs/`, `stats.npz`, `trades.npz`, `select.txt`, `near.txt`, `holdout.json`) |

A copy of the 300 name 30 minute files of the ATR study (2022-09 to 2026-12-03) is in `/home/trader/research/atr/m30/`. It is not used by this search.

## How to resume

Every step is safe to repeat.

    cd /opt/pipeline
    D=/home/trader/research/combo4h; C=/home/trader/research/combo
    # 1. bars (needs the Alpaca keys in the environment; skips names already saved)
    nohup setsid nice -n 10 .venv/bin/python ops/tools/research/atr_trend_fetch.py m30all $C/daily.pkl $D/m30 2016-01-01 2026-12-04 24 >> $D/m30.log 2>&1 &
    # 2. event store (only if store.pkl is missing)
    .venv/bin/python ops/tools/research/combo_search.py events4h $C/daily.pkl $C/assets.json $D/m30 $D/store.pkl > $D/events.log
    # 3. search (the same line restarts it after a stop)
    nohup setsid nice -n 19 .venv/bin/python ops/tools/research/combo_search.py search $D/store.pkl $D/long long 200 8 >> $D/long/nohup.log 2>&1 &
    # 4. selection
    .venv/bin/python ops/tools/research/combo_search.py select $D/store.pkl $D/long long ops/tools/research/combo4h_finalists_long.json > $D/long/select.txt
    # 5. freeze: commit and push ops/tools/research/combo4h_finalists_long.json
    # 6. holdout, ONCE, only after step 5
    .venv/bin/python ops/tools/research/combo_search.py holdout $D/store.pkl $D/long long ops/tools/research/combo4h_finalists_long.json
    # 7. the short side: steps 3 to 6 with `short`
    # 8. docs/claude_combo-search-4h-review-YYYY-MM-DD.md

The rules of the daily status note stand: the search never reads an entry on or after 2025-01-01, the holdout runs once and only on a committed finalists file, no constant is tuned and no rule is added after results are seen, and a rebuilt store means new result folders.

## Analysis B (deep pullback), added 2026-12-07

Ian's addition of 2026-12-07: a second search in which the only Stretch event is `mr_dot_deep` (a neutral dot whose line value on the dot bar is at or below -1.5; short side at or above +1.5). 896 rules per side, minimum counts 150 train and 50 validation trades. The first search is Analysis A. The definition of B arrived after A's results were reported; it was fixed in full before any B result.

    # B store from the A store (seconds), then the same commands with store_b.pkl, b_long, b_short
    .venv/bin/python ops/tools/research/combo_search.py deep4h $D/store.pkl $D/store_b.pkl
    nohup setsid nice -n 19 .venv/bin/python ops/tools/research/combo_search.py search $D/store_b.pkl $D/b_long long 200 6 >> $D/b_long/nohup.log 2>&1 &
    .venv/bin/python ops/tools/research/combo_search.py select $D/store_b.pkl $D/b_long long ops/tools/research/combo4h_b_finalists_long.json > $D/b_long/select.txt
    # reference rule (displayed ATR Buy with a buy dot in the prior 20 bars), selects nothing
    .venv/bin/python ops/tools/research/combo_search.py atrdot $D/store.pkl [TSLA]

Extra files in `/home/trader/research/combo4h/`: `store_b.pkl` with its meta file, `events_b.log`, `b_long/`, `b_short/`, `atrdot.txt`.

## What is running

Nothing. **The task is finished** (2026-12-07 13:10 CT). All four searches ran to the end, 201 of 201 runs each. No finalists in Analysis A or Analysis B on either side, so the holdout was never computed. Review: `claude_combo-search-4h-review-2026-12-07.md`.

Commits: 57cc87d (4 hour mode), f8f8e3c (early close days), 3c4c24e (A long frozen: none), 392f7d6 (A short frozen: none), 9d02ca5 (Analysis B and reference rule), b40de96 (B long and short frozen: none).

## Progress list

* [x] Fetch script, 4 hour blocks, store builder, tests (commit 57cc87d)
* [x] Fetch of 30 minute bars: 2,960 files, 2016-01-04 to 2026-12-04, no failures
* [x] Bars checked against the two TSLA 4 hour fixture files
* [x] Event store (2,768 names) and periods: train 2017-03-14 to 2022-05-24, validation 2022-05-25 to 2024-12-31
* [x] A long: 0 of 5,568 rules pass the train filter; frozen: none, commit 3c4c24e; holdout not computed
* [x] A short: 8 rules pass the train filter, none survives validation; frozen: none, commit 392f7d6; holdout not computed
* [x] B long and short: 0 of 896 rules pass the train filter on either side; frozen: none, commit b40de96; holdout not computed
* [x] A against B comparison and the reference rule
* [x] Review written: `claude_combo-search-4h-review-2026-12-07.md`
