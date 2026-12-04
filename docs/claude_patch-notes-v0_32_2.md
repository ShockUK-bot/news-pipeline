# Patch notes v0.32.2 (2026-12-04): sector refresh heartbeat status

Ian, 2026-12-04 midday: "yes apply the sectors fix".

What happened: the 04:40 CT `sector-map.service` run on 2026-12-04 could not reach the SEC (19 connect timeouts, 0 fetched). On a run with failures the code recorded the health status `WARN`. `journal.health` accepts only `OK`, `DEGRADED` and `DOWN`, so the write was rejected, the `sectors` heartbeat stayed at 2026-12-03 04:40 CT, and the watchdog reported one critical finding (stale `sectors`) with repeat emails through the morning. Trading was not affected. The defect has been there since the sector refresh was written; it only shows on a night with fetch failures.

- `src/common/sectors.py`: a refresh with failures now records `DEGRADED` (was `WARN`).
- `tests/unit/test_v0_32_2.py`: pins the two statuses the refresh can write.
- `pyproject.toml` 0.32.1 to 0.32.2.

Services: none restarted. `sector-map.service` is a oneshot fired by its timer and loads the code fresh each run; it was run once by hand after the tag. `a2-analyst` and `a3-risk` import `common.sectors` for `lookup` only, which is unchanged, so they keep running the v0.32.1 code until their next restart.

Rollback: `git checkout v0.32.1 -- src/common/sectors.py`. No restart needed.
