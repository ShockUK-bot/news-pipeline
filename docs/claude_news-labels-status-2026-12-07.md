# News labels study (L and E): status note, 2026-12-07, 21:20 CT

Short note written while the labelling job runs. The review will follow as `claude_news-labels-review-2026-12-XX.md` when the whole study is finished.

Spec: `design_news-labels-spec-2026-12-07.md` (branch `design/news-labels`, merged).

## Where it stands

* Items to label: 25,822 (limit 80,000). 13,107 from Benzinga, 12,715 from fiscal.ai. How the count came about: 110,283 first revisions in the date range; 10,510 did not have exactly one ticker; 32,399 fell outside the window (after 16:00 New York to before 09:25 on the next session); 40,662 were on a ticker not liquid that session; 890 were mover headlines.
* The labelling job started at 21:06 CT. It started `llama-heavy` itself (no batch agent was running), and the server was ready after 80 seconds.
* Measured speed after the first 300 items: about 2,500 items an hour, 3 requests in flight. No invalid reply in the first 300.
* Expected finish of the labelling: about 07:30 CT on Tuesday 2026-12-08 if nothing interrupts it. The live batch agents come first, and A4 runs from 06:00 CT (the late pass every 10 minutes until 09:00), so the job will probably pause often from 06:00 and may not finish before 08:00. In that case it stops sending at 08:00, resumes by itself at 16:00 and should finish by about 17:30 CT on Tuesday.
* When the labelling is complete, a second detached step runs by itself: the label checks, the freeze (hash of the label file, committed), then the event study, then the list of passed cells (committed). If a check fails (more than 2 percent invalid replies, or a keyword gate), it stops before any price is read and writes the reason to its log.

## How to see progress

All files are in `/home/trader/research/newsl/`.

* `label.log`: one line every 100 items, every pause for a batch agent, every start and stop of the server. The last line reads `LABELLING COMPLETE` when done.
* `labels.jsonl`: one line per labelled item. The number of lines is the number done.
* `post.log`: the step after the labelling. `POST: ALL DONE` means the checks, the freeze and the event study have finished; `POST: CHECKS STOPPED` means a label check failed.
* `runstats.json`: counts of pauses, server starts and stops.

## If the machine restarts

Both steps are gone after a restart and nothing starts them again by itself. To carry on, in this order: `/home/trader/research/newsl/run.sh` (it resumes from `labels.jsonl`; no item is sent twice) and `/home/trader/research/newsl/post.sh`, each started detached. `llama-heavy` does not start at boot; the job starts it inside the window when no batch agent is running.

## What was done as written, and three small reading choices

* The membership list is a separate step (`ops/tools/research/newsl_members.py`) that writes ticker and session pairs only. The labelling script (`newsl_label.py`) reads that list, the news table and its own files. A unit test fails if it imports or names a price file, and another records every file it opens.
* The model sees the ticker, the headline, the summary and the body cut to 1,500 characters. No date, time, price, source or item number.
* Reading choices: (1) markup is removed from the summary as well as the body; the headline is shown as stored. (2) An item received at exactly 16:00:00 or 09:25:00 New York is outside the window. On the early close day (2026-11-27) the window still starts at 16:00. (3) When every item is labelled, the job stops `llama-heavy` only if the job itself started it and no batch agent is running.
* Service actions so far: one start of `llama-heavy.service`. Nothing else touched.

## Scripts and tests

`ops/tools/research/newsl_members.py`, `newsl_label.py`, `newsl.py`; `tests/unit/test_newsl_label.py` (42 tests), `tests/unit/test_newsl.py` (9 tests). Unit tests: 1,227 passed, 1 skipped.
