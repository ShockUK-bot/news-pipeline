-- 024 (v0.32.0, 2026-12-03): journal.gap_shadow. One row per liquid stock that
-- gapped up 8 percent or more on 3x volume, written by A11 after the close
-- with the broker's borrow flags AT THAT MOMENT, and completed 10 sessions
-- later with the outcome of a short from the event close. Shadow only: no
-- order is ever placed from this table. Evidence and purpose:
-- docs/claude_current-state-2026-12-03.md (the back test could not tell
-- borrowable from unborrowable names point in time). Additive.
CREATE TABLE IF NOT EXISTS journal.gap_shadow (
    event_date      date          NOT NULL,
    ticker          text          NOT NULL,
    gap_pct         numeric(8,5)  NOT NULL,
    day_ret_pct     numeric(8,5)  NOT NULL,
    rel_volume      numeric(8,2)  NOT NULL,
    clv             numeric(6,4),
    prev_close      numeric(14,4) NOT NULL,
    close           numeric(14,4) NOT NULL,
    adv20_dollars   numeric(16,0) NOT NULL,
    shortable       boolean,
    easy_to_borrow  boolean,
    spy_close       numeric(14,4),
    short_r1        numeric(8,5),
    short_r3        numeric(8,5),
    short_r5        numeric(8,5),
    short_r10       numeric(8,5),
    short_x10       numeric(8,5),
    mae10           numeric(8,5),
    complete        boolean       NOT NULL DEFAULT false,
    created_ts      timestamptz   NOT NULL DEFAULT now(),
    computed_ts     timestamptz,
    schema_version  smallint      NOT NULL DEFAULT 1,
    PRIMARY KEY (event_date, ticker)
);
CREATE INDEX IF NOT EXISTS idx_gap_shadow_incomplete ON journal.gap_shadow (event_date) WHERE NOT complete;
GRANT SELECT ON journal.gap_shadow TO dash_reader;
