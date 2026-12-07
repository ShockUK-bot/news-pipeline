# Research facts for the design chat, 2026-12-07

Collected 2026-12-07 between 16:50 and 17:30 CT (market closed). Read only: SELECT statements on a read only connection, existing logs, unit files and files on disk. No lane, config change, migration, service start, stop or restart, no orders, no model server started. No return, win rate or outcome figure was computed; everything below is a count, a date, a size or a name.

Three things to know before reading:

* **News items are not in the `journal` schema.** They are in a separate schema called `news` (`news.news_items` and friends). Decisions, orders, positions and counterfactuals are in `journal`. Every table below is written with its real schema.
* **The journal starts in July 2026.** First news item received 2026-07-07, first triage decision 2026-07-14. Everything about news therefore lies inside the locked period (2025-01-01 on).
* **The SEC study files of 12-03 are in a temporary folder** under `/tmp` that a reboot or a cleanup can remove (section H).

## A. News in the journal

### A1. Tables

| Table | What it holds | Columns (type) |
|---|---|---|
| `news.news_items` | One row per item and revision | `item_id` text, `revision` smallint, `is_correction` boolean, `supersedes` smallint, `source` text, `source_tier` smallint, `source_url` text, `author` text, `headline` text, `summary` text, `content_hash` text, `raw` jsonb (the item as received), `body_ref` text, `symbols` text array, `channels` text array, `lang` text, `published_ts` timestamptz, `received_ts` timestamptz, `schema_version` smallint |
| `news.news_items_latest` | View: the newest revision of each item | same columns |
| `news.clusters` | One row per story | `cluster_id` bigint, `created_ts` timestamptz, `canonical_item` text, `schema_version` |
| `news.cluster_members` | Which items belong to which story | `cluster_id`, `item_id`, `revision`, `source`, `similarity` real, `added_ts` timestamptz, `schema_version` |
| `news.cluster_corroboration` | View: per story, number of independent outlets, items, first and last seen | `cluster_id`, `independent_outlets`, `total_items`, `first_seen`, `last_seen` |
| `news.quarantine` | Items that could not be parsed, kept raw | `quarantine_id`, `received_ts`, `source`, `reason_code`, `detail`, `raw` jsonb, `raw_text`, `reviewed` boolean, `schema_version` |
| `news.ingestion_gaps` | Feed silences | `gap_id`, `source`, `gap_start`, `gap_end`, `detected_ts`, `detail`, `schema_version` |

Also in `news`: `symbol_map`, `corporate_actions`, `earnings_calendar`, `macro_series` (not news items).

### A2. Range and volume

| | |
|---|---|
| First item received | 2026-07-07 10:00 CT |
| Last item received (at the time of the query) | 2026-12-07 16:50 CT |
| Rows in `news.news_items` | 541,339 |
| Distinct items | 534,891 |
| Earliest publisher time on any item | 2019-02-21 (35 items carry a publisher time before July 2026; they are old stories that a feed re-sent) |

Items by calendar month of receipt (New York time):

| Month | Rows | Distinct items |
|---|---|---|
| 2026-07 (from the 7th) | 38,704 | 38,503 |
| 2026-08 | 133,739 | 132,642 |
| 2026-09 | 102,190 | 100,677 |
| 2026-10 | 109,324 | 107,860 |
| 2026-11 | 129,570 | 128,001 |
| 2026-12 (to the 7th) | 27,812 | 27,242 |

### A3. Timestamps and delay

Each row has two timestamps of its own: `published_ts` (the publisher's time) and `received_ts` (when we stored it). The raw item as received is kept in `raw`, and it holds the publisher's own fields:

| Source | Publisher fields inside `raw` |
|---|---|
| `alpaca_benzinga` | `created_at` and `updated_at` (64,735 of 130,339 items have an `updated_at` different from `created_at`) |
| RSS wires (`rss:...`) | `published` |
| `edgar` | `updated` (the SEC feed's time for the entry) |
| `rss:nasdaq-halts` | halt date and time, resumption date and times |

Delay from published to received, first revision of every item: median 42.8 seconds, 95th percentile 189.7 seconds (534,891 items; 302 items have a received time before the published time). By source in A5.

### A4. Body text

| | Items | Share |
|---|---|---|
| Headline only (no summary and no body) | 11,481 | 2.1 percent |
| Headline and a summary, no body | 404,517 | 75.6 percent |
| Body text present (`raw.content`) | 118,893 | 22.2 percent |

* Body text exists only for `alpaca_benzinga` (118,893 of its 130,340 items). Median length 498 characters, so it is a short text, not a full article.
* The wires store the RSS summary only (median about 300 characters). `edgar` stores the feed entry only (form type, company, filing date, accession number, size); no filing text.
* `body_ref` is empty on every row: no full article or filing document is stored anywhere.
* Median summary length over all items is 79 characters (dominated by the short `edgar` line).

### A5. By source and by number of tickers

First revision of each item. Delay in seconds.

| Source | Tier | Items | No ticker | One ticker | More than one | With summary | With body | Median summary length | Median delay | 95th percentile delay | First received |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `edgar` | 1 | 302,127 | 118,407 | 111,668 | 72,052 | 302,127 | 0 | 78 | 40.6 | 120.0 | 2026-07-14 |
| `alpaca_benzinga` | 2 | 130,340 | 0 | 117,987 | 12,353 | 118,891 | 118,893 | 145 | 14.1 | 83.5 | 2026-07-07 |
| `rss:prnewswire-bustech` | 3 | 26,673 | 26,673 | 0 | 0 | 26,673 | 0 | 296 | 144.1 | 536.7 | 2026-08-15 |
| `rss:globenewswire-public` | 3 | 17,335 | 17,335 | 0 | 0 | 17,303 | 0 | 210 | 136.4 | 241.2 | 2026-07-18 |
| `rss:newsfile-global` | 3 | 16,564 | 16,564 | 0 | 0 | 16,564 | 0 | 644 | 49.0 | 91.8 | 2026-08-15 |
| `rss:prnewswire-financial` | 3 | 13,695 | 13,695 | 0 | 0 | 13,695 | 0 | 296 | 135.0 | 317.0 | 2026-08-15 |
| `rss:prnewswire-news` | 3 | 12,565 | 12,565 | 0 | 0 | 12,565 | 0 | 296 | 149.9 | 1,249.7 | 2026-07-18 |
| `rss:gnw-classaction` | 3 | 5,950 | 5,950 | 0 | 0 | 5,950 | 0 | 361 | 108.4 | 178.0 | 2026-08-15 |
| `rss:nasdaq-halts` | 1 | 5,827 | 0 | 5,827 | 0 | 5,827 | 0 | 63 | 0.0 | 116,548 | 2026-08-15 |
| `rss:gnw-manda` | 3 | 1,300 | 1,300 | 0 | 0 | 1,300 | 0 | 47 | 110.2 | 198.6 | 2026-08-15 |
| `rss:gnw-earnings` | 3 | 879 | 879 | 0 | 0 | 879 | 0 | 153 | 103.2 | 205.3 | 2026-08-15 |
| `rss:gnw-clinical` | 3 | 466 | 466 | 0 | 0 | 466 | 0 | 228 | 110.4 | 6,517 | 2026-08-15 |
| `scanner` | 1 | 454 | 0 | 454 | 0 | 454 | 0 | 196 | 0.0 | 0.0 | 2026-07-24 |
| `rss:gnw-management` | 3 | 306 | 306 | 0 | 0 | 306 | 0 | 226 | 114.3 | 300,105 | 2026-08-15 |
| `rss:gnw-insider` | 3 | 264 | 264 | 0 | 0 | 262 | 0 | 91 | 105.0 | 138,854 | 2026-08-15 |
| `rss:gnw-ipo` | 3 | 64 | 64 | 0 | 0 | 64 | 0 | 640 | 147.8 | 944,044 | 2026-08-15 |
| `rss:eia-today` | 2 | 56 | 56 | 0 | 0 | 56 | 0 | 340 | 87.1 | 2,303,918 | 2026-08-10 |
| `rss:fed-monetary` | 1 | 25 | 25 | 0 | 0 | 25 | 0 | 67 | 2,782,709 | 14,067,269 | 2026-08-10 |
| `rss:bls-latest` | 1 | 1 | 1 | 0 | 0 | 1 | 0 | 4,640 | 308,038 | 308,038 | 2026-08-10 |

All sources together: no ticker 214,550, one ticker 235,936, more than one 84,405.

Points that matter for research:

* **No wire item has a ticker.** All 96,143 RSS wire items are stored with an empty `symbols` field. Only `alpaca_benzinga`, `edgar` (when the filer maps to a ticker), halts and the scanner carry tickers.
* **`scanner` items are not news.** They are written by our own scanner when a stock moves. `rss:nasdaq-halts` items are also caused by price action.
* The most common `edgar` forms are Form 4 (48,629), 424B2 (46,040), 8-K (23,995), NPORT-P (20,701), 13F-HR (14,658), 144 (12,949), D (12,917), 6-K (9,922).

### A6. Duplicates and updated versions

| Mechanism | How it is stored | Count |
|---|---|---|
| Updated version of the same item | A new row with the same `item_id`, a higher `revision`, `is_correction` true and `supersedes` pointing at the earlier revision | 6,448 extra rows on 6,125 items (up to 12 revisions) |
| Same story from several outlets or re-sent | `news.clusters` and `news.cluster_members` (similarity score per member) | 175,126 stories covering 285,173 items; 133,563 stories have one item, 41,563 have more than one (27,228 with two, 6,512 with three, 3,201 with four, 4,622 with five or more) |
| Identical text | `content_hash` | 534,892 first revisions carry 521,535 distinct hashes, so 13,357 share a hash with an earlier item |

About 249,700 items belong to no story cluster (not every source goes through clustering). Triage also suppresses repeats of a story it has already judged (34,922 `SUPPRESS` decisions, section B1).

### A7. Session part, New York time

By publisher time, first revision.

| Session part | Items | Share |
|---|---|---|
| Weekday 04:00 to 09:30 | 128,255 | 24.0 percent |
| Weekday 09:30 to 16:00 | 216,707 | 40.5 percent |
| Weekday 16:00 to 20:00 | 151,762 | 28.4 percent |
| Weekday overnight (20:00 to 04:00) | 28,673 | 5.4 percent |
| Saturday and Sunday | 9,494 | 1.8 percent |

### A8. Is every received item stored, with its text?

* **Yes for storage.** Ingestion writes the item to `news.news_items` before triage sees it. 534,891 items are stored and 228,895 of them have a triage decision; the rest were stored and not sent to triage (for example only 36,328 of the 302,127 `edgar` items went to triage).
* **Items that triage discarded are kept.** 156,087 distinct items have a `DISCARD` decision and 156,085 of them are found in `news.news_items`.
* **Text: whatever the feed delivered at that moment** (section A4), plus the whole raw item in `raw`. No article or filing was fetched afterwards.
* **Not stored as items:** entries that failed parsing. They are in `news.quarantine` with their raw text: 155,518 with a bad timestamp (two RSS feeds, 2026-07-14 to 07-18, before the parser was fixed), 14,313 unparseable halt entries (2026-08-16 on), 82 `edgar` entries (2026-11-16 to 11-19) and a few dozen others.

## B. Triage and analyst outputs

Both write to `journal.decisions`: `decision_id`, `ts`, `signal_id`, `item_id`, `item_revision`, `derived_from`, `ticker`, `stage`, `agent`, `action`, `veto_reason`, `payload` jsonb, `reason`, `confidence`, `model_id`, `latency_ms`, `config_version`, `regime_id`, `schema_version`.

### B1. Triage (`stage = 'TRIAGE'`, agent A1)

Output fields, inside `payload.triage`: `material` (true or false), `urgency` (low, medium, high), `direction_hint` (up, down, unclear), `novelty_score`, `confidence`, `tickers`, `reason` (free text). Beside it: `payload.cluster` (story id, new story or not, independent outlets), `payload.routing` (market open, extended hours session, priority score, thesis matches, position ids) and `payload.routes` (queues the item was sent to).

Counts by outcome and month (New York time):

| Month | DISCARD | ESCALATE | SUPPRESS | REJECT |
|---|---|---|---|---|
| 2026-07 (from the 14th) | 7,090 | 3,273 | 6,354 | 19 |
| 2026-08 | 28,006 | 7,129 | 12,971 | 0 |
| 2026-09 | 28,933 | 5,995 | 7,071 | 0 |
| 2026-10 | 36,386 | 8,355 | 4,771 | 0 |
| 2026-11 | 46,146 | 11,880 | 3,178 | 0 |
| 2026-12 (to the 7th) | 9,758 | 2,394 | 577 | 0 |
| Total | 156,319 | 39,026 | 34,922 | 19 |

`SUPPRESS` is not a model output: the story had already been triaged within two hours. `REJECT` is a model output that failed validation.

Values of the fields the model fills (194,898 rows): `urgency` low 156,376, high 25,916, medium 12,606. `material` false 156,319, true 38,579. `direction_hint` unclear 162,669, up 18,447, down 13,782.

**Is there an event type or category field? No.** There is no structured category. The triage prompt asks the model to name the catalyst class inside the free text `reason`, and 42,921 of 195,348 model rows contain the words "catalyst class". The label in front of those words is not a fixed vocabulary:

| Text before "catalyst class" | Rows |
|---|---|
| (the words appear mid sentence, no label at the start) | 13,585 |
| earnings/guidance | 5,158 |
| earnings | 3,920 |
| m&a/strategic | 3,668 |
| regulatory/clinical | 3,637 |
| operations | 2,951 |
| m&a | 2,847 |
| capital structure & credit | 2,321 |
| capital structure | 2,169 |
| leadership | 643 |
| regulatory/operations | 393 |
| many other mixed labels | under 300 each |

### B2. Analyst (`stage = 'ANALYST'`, agent A2)

Output fields, inside `payload.thesis`: `ticker`, `direction` (up, down), `horizon` (SHORT, LONG), `confidence`, `magnitude_est`, `expected_move_window`, `priced_in_assessment`, `source_risk`, `invalidation` (machine checkable and news checkable lists), `related_opportunities`, `reason`. Beside it: `payload.origin`, `payload.queue_wait_secs`, `payload.context` (the price context given to the model), and on rejects `payload.no_trade`, `payload.precheck` or `payload.data_error`.

| Month | THESIS | REJECT |
|---|---|---|
| 2026-07 (from the 15th) | 1,067 | 3 |
| 2026-08 | 2,122 | 4,595 |
| 2026-09 | 1,251 | 4,960 |
| 2026-10 | 1,812 | 6,343 |
| 2026-11 | 2,008 | 8,380 |
| 2026-12 (to the 7th) | 336 | 1,746 |
| Total | 8,596 | 26,027 |

Direction: `THESIS` rows down 4,412, up 4,184. `REJECT` rows up 11,394, down 9,572, no thesis 5,061 (4,328 of those never reached the model: 3,635 data errors and 693 stopped by the pre check). Horizon: SHORT 29,415, LONG 147.

By origin tag (`payload.origin`):

| Origin | THESIS | REJECT |
|---|---|---|
| `eh_shadow` (extended hours, shadow only) | 4,805 | 16,754 |
| `news` | 2,465 | 8,483 |
| none (rows before the tag existed) | 963 | 733 |
| `scanner` | 363 | 57 |

Separate from these, `journal.theses` (11 rows) and `journal.thesis_evidence` (1,959 rows) hold the long running thematic theses of agent A5, not the per item analyst theses.

### B3. The headline class in `news_study.py`

Produced by regular expressions on the lower cased headline, tried in a fixed order, first match wins, otherwise "other". No model is involved. The classes and patterns are in `CLASSES` at the top of `ops/tools/research/news_study.py`: offering, guidance, earnings, m&a, rating, clinical, contract, buyback, insider, other.

| Class | Analyst theses the study used (8,233) | All stored items (534,898) | of which `alpaca_benzinga` | `edgar` | wires |
|---|---|---|---|---|---|
| other | 3,478 | 430,395 | 58,267 | 286,982 | 79,111 |
| earnings | 1,696 | 22,322 | 18,309 | 21 | 3,992 |
| m&a | 637 | 12,962 | 4,447 | 5,259 | 3,019 |
| clinical | 571 | 6,604 | 3,650 | 519 | 2,431 |
| guidance | 558 | 12,399 | 11,595 | 93 | 711 |
| contract | 360 | 9,179 | 4,881 | 363 | 3,932 |
| rating | 352 | 23,070 | 22,782 | 0 | 288 |
| offering | 334 | 2,840 | 1,709 | 21 | 1,110 |
| insider | 131 | 10,633 | 1,750 | 8,724 | 159 |
| buyback | 116 | 4,494 | 2,950 | 147 | 1,395 |

The first column is the study's own selection: `THESIS` rows with origin `news` or `eh_shadow` and a direction. The patterns were written for Benzinga headlines; `edgar` headlines are form names, which is why almost all of them fall in "other".

### B4. Model, prompt and config changes

What the journal tracks: `journal.config_versions` has one row per version with the time it was first registered and a one line summary, and every decision carries `config_version` and `model_id`. **The version is the git commit of the repo when the service started.** So it changes with any commit, including documents and research scripts, and it does not say what changed. The table has 134 rows; the list below keeps the versions that appear on triage or analyst rows, and adds from git which triage or analyst files differ from the version before. Dates are the first decision with that version, Chicago time.

**Model changes (from `model_id` on the rows):**

| Stage | Model label | First row | Last row | Rows |
|---|---|---|---|---|
| Triage | `qwen3-8b-q6_k` | 2026-07-14 | 2026-07-17 | 2,391 |
| Triage | `qwen3.5-9b-q6_k` | 2026-07-17 | today | 192,518 |
| Analyst | `qwen3-32b-q5_k_m` | 2026-07-15 | 2026-07-17 | 594 |
| Analyst | `qwen3.6-27b-q5_k_m` | 2026-07-20 | 2026-09-14 | 8,316 |
| Analyst | `qwen3.8-27b-q5_k_m` | 2026-08-24 to 08-27, then 2026-09-14 | today | 21,385 |

CLAUDE.md records that the analyst server actually ran the 3.8 model from 2026-08-22 and that the journal label went on saying 3.6 until the restart of 2026-09-14. So the true analyst model change is 2026-08-22, not 2026-09-14.

**Triage: versions seen on rows and what changed in `src/a1_triage` or `config/a1.yaml`:**

| First row | Version | Triage files changed since the version before |
|---|---|---|
| 2026-07-14 | 15a4afd6ea9e, 8af41ff47aa8 | start |
| 2026-07-15 | 124c2a62be75 | `a1.yaml`, prompt, schema, backends, service, suppression |
| 2026-07-17 | 63045b6649a8 | `a1.yaml` (the model change) |
| 2026-07-20 | 14ba083514b9 | schema |
| 2026-07-20 | 818e1612ffd9 | service |
| 2026-07-23 | d7b75f294988 | backends, service |
| 2026-08-02 | 329bb2d26ee8 | backends |
| 2026-08-02 | 1a29da9e3c51 | `a1.yaml`, service |
| 2026-08-04 | ba4a1a9df5a4 | `a1.yaml`, service |
| 2026-08-07 | 11f843156195 | `a1.yaml`, **prompt**, service, suppression |
| 2026-08-09 | f12252fc2a03 | service |
| 2026-08-20 | 483e02488199 | `a1.yaml`, service |
| 2026-08-22 to 08-31 | dev-98d271e371, dev-3a56ee3c9a, dev-eb1f998623 | not available: these are not commits in the repo, so they cannot be compared |
| 2026-08-31 | 1463cee6aa4d | none against 483e02488199 |
| 2026-09-11 | e1845efdfeb2 | none |
| 2026-09-15 | 944a1e3cba1f | `a1.yaml`, service |
| 2026-09-22 | f701a72d1f77 | **prompt** |
| 2026-10-05 | ce5fc7e39532 | none |
| 2026-11-19 | 10849d704fd4 | none |

**Analyst: versions seen on rows and what changed in `src/a2_analyst` or `config/a2.yaml`:**

| First row | Version | Analyst files changed since the version before |
|---|---|---|
| 2026-07-15 | 99262437173f | start |
| 2026-07-20 | 04805aedab5f | `a2.yaml` (the model change to 3.6) |
| 2026-07-20 | ea7ac7480cc5 | context, service |
| 2026-07-24 | d7b75f294988 | context, **prompt**, schema, service |
| 2026-07-28 | 329bb2d26ee8 | none |
| 2026-08-03 | 1a29da9e3c51 | **prompt**, schema, service |
| 2026-08-04 | ba4a1a9df5a4 | service |
| 2026-08-05 | 207aedaeae47 | service |
| 2026-08-10 | f12252fc2a03 | service |
| 2026-08-13 | 90ca7a812976 | service |
| 2026-08-17 | 266222cb73cf | **prompt** |
| 2026-08-20 | 483e02488199 | **prompt**, schema, service |
| 2026-08-24, 2026-08-28 | dev-3a56ee3c9a, dev-eb1f998623 | not available (not commits) |
| 2026-08-31 | 1463cee6aa4d | none against 483e02488199 |
| 2026-09-03 | e1845efdfeb2 | `a2.yaml`, service |
| 2026-09-14 | 272536273a34 | `a2.yaml` (the label change to 3.8) |
| 2026-09-17 | ba3f1d010f1f | none |
| 2026-10-05 | ce5fc7e39532 | context |
| 2026-11-02 | b42c8d033d7e | `a2.yaml`, precheck, service (proposal 1 applied) |
| 2026-11-19 | 10849d704fd4 | none |

So, leaving aside the dev versions that cannot be compared, the last triage prompt change is 2026-09-22 and the last analyst prompt change is 2026-08-20; the analyst's inputs and pre check changed again on 2026-10-05 and 2026-11-02.

## C. Decisions, orders, positions, counterfactuals

### C1. Row counts

`journal.decisions` by stage (all actions):

| Stage | Rows | Main actions |
|---|---|---|
| TRIAGE | 230,286 | DISCARD 156,319, ESCALATE 39,026, SUPPRESS 34,922 |
| ANALYST | 34,623 | REJECT 26,027, THESIS 8,596 |
| PREMARKET | 24,306 | IGNORE 21,522, LATE_CANDIDATE 2,026, OPEN_CANDIDATE 583 |
| GATE | 8,528 | VETO 7,479, WOULD_TRADE 737, PASS 312 |
| THEMATIC | 4,899 | EVIDENCE 2,176, IGNORE 1,912, THESIS_UPDATE 645 |
| RISK | 830 | THESIS_SKIP 378, VETO 167, SIZE 131, THESIS_PLAN 117 |
| SYSTEM | 538 | refresh, report and review runs |
| POSITION_REVIEW | 523 | HOLD 154, EXIT_EOD_RECO 63, EXIT_RECO 60 |
| GUARD | 310 | HOLD 229, EXPIRED 61, EXIT 15 |
| ORDER | 132 | FILLED 125, VETO 4, ADOPTED 3 |
| CHAT | 1 | |

By origin tag (`payload.origin`, where a stage writes one):

| Origin | TRIAGE | ANALYST | GATE | RISK |
|---|---|---|---|---|
| `news` | | 10,948 | | 80 |
| `eh_shadow` | | 21,559 | 4,804 | |
| `scanner` | 447 | 420 | 363 | 113 |
| `drift_short` | | | 146 | |
| `fade` | | | 64 | |
| none | 229,839 | 1,696 | 3,151 | 637 |

Orders, positions and metrics:

| Table | Rows | Detail |
|---|---|---|
| `journal.orders` | 594 | First 2026-07-23, last 2026-12-04. ENTRY filled 125, cancelled 6. EXIT filled 123, cancelled 50, accepted 5. SCALE_OUT filled 45, cancelled 10. CATASTROPHE_STOP accepted 230 |
| `journal.intents` | 150 | |
| `journal.fills` | 125 | |
| `journal.positions` | 129, all closed | By `origin` and side: scanner short 38, scanner long 27, news long 31, news short 21, thesis long 12. First opened 2026-07-14, last 2026-12-04 |
| `journal.exits` | 169 | |
| `journal.position_events` | 3,024 | |
| `journal.trade_metrics` | 129 | One row per position: holding seconds, MAE, MFE, realized R, exit efficiency, predicted and realized magnitude, window hit |

### C2. Counterfactual tables

| Table | What a row records | Since | Rows by kind |
|---|---|---|---|
| `journal.gate_counterfactuals` | One row per gate veto or shadow verdict: ticker, direction, rule, veto reason, price at the veto and before the news, move and volume at the veto, then the price 30 minutes later, 2 hours later and at the close, and the largest move up and down | 2026-08-04 | `eh_shadow` 4,804, `intraday` 1,221, `open_handoff` 652, `scanner` 250, `drift_short` 146, `fade` 64, `scanner_reject` 53, `shadow_short` 14. Total 7,204 (7 not yet complete) |
| `journal.counterfactuals` | What a closed position would have done if held longer: anchor price at the exit and the price path over the next 2 sessions | 2026-08-03 | `POST_EXIT` 121 |
| `journal.scanner_counterfactuals` | Each closed scanner position replayed under a different exit rule (P and L, R, exits, bars) | 2026-09-17 | 13 variants, 64 positions each (`asrun` 58): base, noscale, notime, nobe, be1.5, trail2.5, trail3.0, stop3.0, runner_hold, v27, v27_nobe, v27_be1.5. Total 826 |
| `journal.scanner_funnel_cf` | Each scanner candidate that did not become a trade, with the reason, and the result of a long and of a short taken at detection | 2026-09-04 | GATE_VETO 215, CAPPED_PER_SCAN 93, CAPPED_PER_HOUR 74, CAPPED_EARLY_WINDOW 72, SHADOW_EARNINGS_CONTINUATION 39, RISK_VETO 38, SHADOW_GAP_FADE 25, ANALYST_REJECT 23, CAPPED_CONCURRENT 17, SHADOW_SHORT 8, NO_DECISION 2. Total 606 |

### C3. Shadow rows

| Kind | Where | Rows | First date |
|---|---|---|---|
| Extended hours shadow, analyst | `journal.decisions`, ANALYST, origin `eh_shadow` | 21,559 (THESIS 4,805, REJECT 16,754) | 2026-08-04 |
| Extended hours shadow, gate | `journal.decisions`, GATE, origin `eh_shadow` | 4,804 (WOULD_TRADE 680, VETO 4,124) | 2026-08-04 |
| Drift short shadow | GATE, origin `drift_short`, `shadow` true | 146 | 2026-09-23 |
| Fade shadow | GATE, origin `fade`, `shadow` true | 64 (WOULD_TRADE 57, VETO 7) | 2026-09-18 |
| Shadow short | RISK, action `SHADOW_SHORT` | 14 (scanner 8, news 6) | 2026-09-04 |
| Other gate rows marked shadow | GATE, `shadow` true | 6 | 2026-11-30 |
| Earnings continuation shadow | `journal.scanner_funnel_cf` | 39 | 2026-11-09 |
| Gap fade shadow | `journal.scanner_funnel_cf` | 25 | 2026-11-09 |
| Gap shadow journal | `journal.gap_shadow` (event date, ticker, gap, relative volume, later closes) | 6, none complete yet | 2026-12-03 |

Also: `journal.scanner_candidates` 33,870 rows from 2026-07-24, `journal.burst_events` 1,008 rows from 2026-09-16.

## D. Overlap with tradeable stocks

Liquid rule as in the research scripts: previous close 5 dollars or more and ADV20 25 million dollars or more, from `/home/trader/research/combo/daily.pkl`, point in time. The file ends on 2026-12-04, so the last session counted is that day. An item is matched to a stock through its `symbols` field, so the wires (no tickers) cannot be matched at all.

Size of the liquid set from 2026-07-07 to 2026-12-04: 186,114 stock and day pairs, 2,063 names, 107 sessions. 1,992 of those names have at least one item.

### D1. Items on liquid names per month

Month of the publisher time, New York. A pair is one stock on one calendar day.

| Month | Item and ticker rows, all tickers | On liquid names | Distinct items on liquid names | Distinct stock and day pairs | Pairs with a Benzinga item | Pairs with an SEC item |
|---|---|---|---|---|---|---|
| 2026-07 (from the 7th) | 67,137 | 16,365 | 12,518 | 5,211 | 4,050 | 2,016 |
| 2026-08 | 205,047 | 43,989 | 36,503 | 14,033 | 8,735 | 8,226 |
| 2026-09 | 177,839 | 34,960 | 27,939 | 11,310 | 7,856 | 5,085 |
| 2026-10 | 189,355 | 40,383 | 34,299 | 14,435 | 11,575 | 5,452 |
| 2026-11 | 199,487 | 38,264 | 37,931 | 15,224 | 11,345 | 7,340 |
| 2026-12 (to the 7th) | 36,486 | 7,197 | 7,158 | 2,779 | 1,925 | 1,470 |
| Total | 875,379 | 181,163 | 156,350 | 62,997 | 45,491 | 29,589 |

The first two columns count an item once per ticker it names. The SEC feed started on 2026-07-14.

### D2. Large daily moves and news

Liquid stock and day pairs from 2026-07-08 to 2026-12-04 on which the close was 5 percent or more away from the previous close: **16,840**, on 1,700 names. "With an item" means at least one item naming that stock, published after 16:00 New York on the previous session (so the evening, the night and any weekend before) or at any time on the day itself.

| Month | Moves | With any Benzinga or SEC item | With a Benzinga item | With an SEC item | With a Benzinga or SEC item before 09:30 that day (evening before included) | With a Benzinga item before 09:30 (evening before included) |
|---|---|---|---|---|---|---|
| 2026-07 (from the 8th) | 3,102 | 858 | 719 | 403 | 454 | 333 |
| 2026-08 | 3,071 | 2,197 | 1,793 | 1,379 | 1,281 | 927 |
| 2026-09 | 2,102 | 1,375 | 1,152 | 661 | 737 | 501 |
| 2026-10 | 3,053 | 1,890 | 1,603 | 973 | 1,088 | 793 |
| 2026-11 | 4,973 | 2,927 | 2,233 | 1,910 | 1,979 | 1,381 |
| 2026-12 (to the 4th) | 539 | 311 | 199 | 228 | 211 | 128 |
| Total | 16,840 | 9,558 | 7,699 | 5,554 | 5,750 | 4,063 |

* Scanner and halt items are left out of every column because they are caused by the move. 359 of the moves have one.
* July is low: the SEC feed started on the 14th and the monthly item volume was lower then (section A2).
* An item on the day itself may have been published after the move (for example a headline about the move). The last two columns keep only items that came before the open.
* These counts needed 2026 closes, which are in the locked period. Only the number of moves was formed (section I).

## E. Price data on disk

### E1. `/home/trader/research/combo/daily.pkl`

| | |
|---|---|
| Names | 4,561 (4,560 stocks and SPY) |
| Rows | 9,235,629 |
| First and last date | 2016-01-04 to 2026-12-04 |
| Size | 488 MB |
| Delisted names | **No.** The list is the stocks that Alpaca marked active and tradable on 2026-12-04 (NYSE, NASDAQ, AMEX common stocks; funds and similar excluded by name). 119 names have their last bar before the last day and 3 of them before November 2026; these are thinly traded names, not a set of delisted ones |
| Adjusted for splits | Yes |
| Adjusted for dividends | No |
| Beside it | `assets.json` (today's shortable and easy to borrow flags for the 4,560 names) |

Dividend adjusted daily bars exist only for the 22 funds of the rotation test: `/home/trader/research/rotation/funds_all.pkl` (2016-01-04 to 2026-12-04, 3 MB).

### E2. `/home/trader/research/combo4h/`

| | |
|---|---|
| 30 minute bar files, `m30/` | 2,960 names, one file each, 3.9 GB |
| First and last bar | 2016-01-04 09:30 to 2026-12-04 15:30 New York time |
| Extended hours | **Not included.** Regular session only, 09:30 to 16:00 |
| Adjustment | Splits only |
| Which names | Every name with at least one liquid day in the daily file, plus SPY |
| 4 hour store, `store.pkl` | 2,768 names, two bars a session built from the 30 minute bars, with the indicator blocks and the eligibility flags; 1.1 GB. `store_b.pkl` is the variant of Analysis B |
| Whole folder | 9.3 GB with the search results |

An older set of 30 minute files for 300 names (2022-09 to 2026-12-03, 196 MB) is in `/home/trader/research/atr/m30/`.

### E3. One minute or five minute bars

**None on disk.** `mover_bt.py` and `trend_bt.py` fetched 5 minute bars from Alpaca into memory and wrote only their event rows; the bars were not saved. The finest bars on disk are the 30 minute files above.

### E4. Free disk space

3.3 TB free of 3.7 TB (7 percent used). `/home/trader/research` holds 17 GB.

## F. Alpaca news history

One request to the news REST API at 16:55 CT (start 2000-01-01, oldest first, five items, body requested).

| | |
|---|---|
| Earliest item returned | **2026-04-29 02:31 UTC** |
| Body text returned | Yes, when `include_content=true`: the five items had bodies of 490 to 671 characters, summaries of 154 to 234 |
| Fields returned | `id`, `headline`, `summary`, `content`, `author`, `created_at`, `updated_at`, `source`, `symbols`, `url`, `images` |
| Source named on those five items | `fiscal.ai` (not Benzinga), with tickers such as HDB, IBN, INFY and two that are not US tickers |

So the API offers about ten weeks of history before the journal starts, not years.

Count of items between that date and the journal start (2026-07-07): **not available from one small request.** The API returns no total; counting means paging at 50 items a request. A partial figure exists from the log of the 12-03 earnings study, which paged the same API: 12,773 items in April (from the 29th), 55,143 in May and 27,521 in June up to about the 21st, 95,437 in all. The days from about 2026-06-22 to 2026-07-06 were not counted.

## G. Feed silences

`news.ingestion_gaps` records a silence when a source delivers nothing for 300 seconds. 885 rows: `alpaca_benzinga` 880 (first 2026-07-15), `edgar` 4, a test source 1. Silences that begin in market hours (weekdays 09:30 to 16:00 New York), all sources:

| Month | Silences | Trading days in the month | Silences per trading day | Trading days with at least one | Average length, minutes | Longest, minutes |
|---|---|---|---|---|---|---|
| 2026-07 (from the 15th) | 38 | 13 | 2.9 | 9 | 7.4 | 11.2 |
| 2026-08 | 101 | 21 | 4.8 | 17 | 7.5 | 21.2 |
| 2026-09 | 132 | 21 | 6.3 | 22 | 9.0 | 88.2 |
| 2026-10 | 138 | 22 | 6.3 | 22 | 21.4 | 59.0 |
| 2026-11 | 234 | 20 | 11.7 | 21 | 30.9 | 60.0 |
| 2026-12 (to the 7th) | 55 | 5 | 11.0 | 5 | 30.9 | 59.0 |

* All but four of these are the Benzinga feed. The `edgar` silences in market hours: one in August (19 minutes) and three in November (longest 41 minutes).
* The count of days with a silence can exceed the trading days (September, November) because the query counts weekdays, and a market holiday is a weekday.
* Both the number and the average length rise from October. Whether that is the feed or a change in how silences are recorded is not available from the table.

## H. SEC filings already on disk

**Location: `/tmp/claude-1001/-home-trader/1fec8781-1304-4f33-8e92-654a3a6db7c1/scratchpad/study/`, 561 MB. This is a temporary session folder. It is not backed up and a reboot or a cleanup of `/tmp` removes it.**

| File | Forms | Filings | Names | Years | Fields stored | Size |
|---|---|---|---|---|---|---|
| `edgar_13d.jsonl` | Schedule 13D and amendments (SCHEDULE 13D/A 5,905, SC 13D/A 3,304, SCHEDULE 13D 1,362, SC 13D 630) | 11,201 | 2,065 | 2023 (from October) 735, 2024 3,371, 2025 3,557, 2026 3,538 | ticker, form, **acceptance time** | 0.8 MB |
| `edgar_earn.jsonl` | 8-K with item 2.02 (results of operations) | 27,427 | 2,227 | 2023 (from November) 1,271, 2024 8,412, 2025 8,697, 2026 9,047 | ticker and **acceptance time** only. The item code was used as the filter and is not stored; other 8-K items were not kept | 1.4 MB |
| `sec345/` | The SEC's quarterly "Insider Transactions Data Sets": every Form 3, 4 and 5 | 10 quarterly zips, 2023 Q4 to 2026 Q1 | all filers | 2023-10 to 2026-03 | The SEC's own tables (submission, transactions, reporting owner). Filing **date**, no acceptance time | 98 MB |
| `insider.pkl` | Built from the above: Form 4 open market purchases and sales | 124,228 rows (one per ticker, filing date and owner) | 5,353 | 2023-10-02 to 2026-03-31 | ticker, filing date, owner, role, dollars bought and sold, 10b5-1 plan flag | 8.9 MB |
| `earn_hist.jsonl` | Not SEC: Benzinga earnings and guidance headlines from the Alpaca news API | 3,396 | | 2026-04-29 to 2026-06-21 | time, tickers, headline | 0.4 MB |

* **Item codes:** not stored (see `edgar_earn.jsonl`).
* **Press release exhibits (EX-99):** not saved. No filing document of any kind was downloaded; the studies used the SEC's per company index only.
* The same folder holds the studies' price files and result files (`daily.pkl` for 2023-10 to 2026-12-03, `daily_events.pkl`, `edgar_events.pkl`, `earn_events.pkl`, `insider_small.pkl`, `news_theses.pkl`, text outputs).
* In the journal: the live SEC feed has stored 302,127 entries since 2026-07-14 (form type, company, CIK, accession number, filing date, feed time). No item codes and no exhibits there either.

**Has the SEC refused or timed out since 12-04?** No. The research scripts have not called the SEC since 12-03. The live feed's log from 2026-12-04 to now shows 2,470 successful polls with new entries and 20 failed polls (14 on 12-04, 6 on 12-07), all of them a failure of this machine to resolve the host name, not a refusal (no 403, no 429) and not a timeout. Daily SEC entries stored: 2,404 on 12-04 and 2,544 on 12-07, against about 3,000 on the days before.

## I. The locked period: scripts that have read prices from 2025-01-01 on

| Script | Study | What it did with prices from 2025 on |
|---|---|---|
| `mover_bt.py`, `mover_an.py` | Two year test of the scanner entry, follow and fade (2026-11-13) | Fetched 5 minute bars and computed trade outcomes |
| `trend_bt.py` | Back test of the trend day trigger | Fetched intraday bars for QQQ and SPY and computed outcomes |
| `event_fetch.py`, `event_an.py`, `event_robust.py`, `event_short.py` | Event study, multi day returns after daily events (2026-12-03) | Daily bars 2023-10 to 2026-12-03, outcomes computed |
| `earn_fetch.py`, `earn_an.py`, `edgar_earn.py`, `edgar_an.py` | Earnings drift tests (2026-12-03) | Outcomes computed on 2023-11 to 2026-12 |
| `edgar_13d.py`, `insider_build.py`, `insider_an.py`, `insider_robust.py`, `d13_an.py`, `d13_short.py` | Insider and 13D study (2026-12-03) | Outcomes computed on 2023-10 to 2026-12 |
| `news_study.py` | News content study, analyst theses since July 2026 (2026-12-03) | Outcomes computed on 2026-07 to 2026-12 |
| `atr_trend_fetch.py` | Data step for the ATR study and both combination searches | Fetched daily bars (2016 to 2026-12-04) and 30 minute bars; no outcomes |
| `atr_trend.py`, `atr_trend_ref.py` | ATR trend flip study (2026-12-04) | Test window 2023-12-01 to 2026-12-03: outcomes computed on 2025 and 2026 |
| `combo_search.py`, `signal_blocks.py` | Daily and 4 hour combination searches (2026-12-05, 12-07) | Indicator values, events and eligibility flags were built on every bar including 2025 and 2026 and are in the store files. No trade or return from 2025 on was formed; the holdout was never run |
| `atr_setup.py` | ATR signal setup and exit study (2026-12-07) | Uses the same store. No entry from 2025 on was formed |
| `confluence.py`, `confluence_ref.py` | Confluence test (2026-12-07) | Signals were computed on every bar, and matched against the vendor's markers in nine fixture files that run to December 2026. No trade or return from 2025 on was formed |
| `signal_blocks_ref.py` and its fixtures | Decode of the vendor indicators | Indicator values matched on vendor files that run into 2026; no outcomes |
| `rotation.py` | Rotation test (2026-12-07) | Drops every bar from 2025 on when a file is loaded. The fund file on disk and the fetch do include 2025 and 2026 |
| (no script, this document) | Section D2 | Counted 2026 daily moves of 5 percent or more; no outcome |

In short: the studies of 11-13, 12-03 and 12-04 measured outcomes on 2025 and 2026. The four fixed rule families tested on 12-05 and 12-07 did not, and their holdout from 2025-01-01 is still unused for those rules. The design chat has also seen vendor charts of 2025 and 2026 for TSLA, NVDA, AAPL, AMD, META and SPY.

## J. Models, from logs and unit files only

### J1. Unit files

| Unit | Model file | Quantisation | Context | Port | Other |
|---|---|---|---|---|---|
| `llama-a1` (triage) | `/opt/models/qwen3.5-9b-q6_k.gguf` (Qwen3.5-9B, 7.5 GB) | Q6_K | 8,192 tokens shared by 2 parallel slots | 8080 | thinking off, JSON grammar, always restarts |
| `llama-a2` (analyst, risk) | `/opt/models/qwen3.8-27b-q5_k_m.gguf` (Qwen3.8-27B-UD, 19.8 GB) | Q5_K_M | 32,768 tokens, one slot | 8081 | reasoning effort low, speculative decoding (draft-mtp), always restarts |
| `llama-heavy` (off hours batch) | `/opt/models/qwen3.5-122b/Q4_K_M/Qwen3.5-122B-A10B-Q4_K_M-00001-of-00003.gguf` (three parts, 76.5 GB) | Q4_K_M | 32,768 tokens; the log shows 4 slots sharing it | 8084 | thinking off, JSON grammar, no automatic restart, not enabled at boot |
| `llama-a2b` (shadow analyst, bench only) | same file as `llama-a2` | Q5_K_M | 32,768 | 8082 | disabled, normally stopped |

### J2. Speed, from existing logs since 2026-11-01

| Unit | Calls in the log | Prompt tokens per second (median) | Median prompt tokens processed | Generated tokens per second (median) | Median tokens generated |
|---|---|---|---|---|---|
| `llama-a1` | 70,037 | 1,068 | 127 | 31.4 | 81 |
| `llama-a2` | 9,562 | 594 | 1,094 | 20.4 | 328 |
| `llama-heavy` | 109 | 490 | 2,735 | 20.7 | 1,688 |

"Prompt tokens processed" is what the server had to read on that call after its cache; the full prompt can be longer.

Seconds per call as the pipeline measured them (`latency_ms` in `journal.decisions`, since 2026-11-01): analyst median 18.7 seconds for a reject and 19.8 for a thesis, 90th percentile 37 to 40 seconds (9,504 calls). Triage median 3.0 seconds, 90th percentile about 6 (70,045 calls).

### J3. Memory, and how the heavy model has been run

* The machine has 119 GB of memory shared between processor and graphics (NVIDIA GB10). The three model files add up to 103.8 GB. With `llama-a1` and `llama-a2` loaded and the heavy model not loaded, 45 GB was in use at the time of writing.
* **The heavy model has been loaded while both others stayed loaded.** In the three runs I checked (2026-11-18 20:30, 2026-12-04 15:35, 2026-12-07 15:35) `llama-a1` went on answering during the run, `llama-a2` answered during two of them, and neither has restarted since at least 2026-11-01. Nothing in the logs shows either being stopped for a heavy run.
* **How it is started and stopped:** by the batch agents themselves, with `sudo systemctl start llama-heavy.service` and `sudo systemctl stop llama-heavy.service` (set in `config/a4.yaml`, `a5.yaml`, `a6.yaml`, `a7.yaml`, `a9.yaml`). The log, which begins on 2026-09-07, holds 41 starts: 20 at 15:35 CT (end of day report), 9 at 06:00 (premarket), 9 at 19:00 (nightly position review), 3 at 20:30 (thematic). By month: September 21, October 5, November 13, December 2.
* A run loads the model in about two and a half minutes, answers, and exits (on 2026-12-07: started 15:35:13, ready 15:37:44, finished 15:38:15).
* A timer (`llama-heavy-guard`, 08:15 CT on weekdays) stops it if a night run left it up.
* The unit file's description says "manual start only; never during market hours", while `config/a7.yaml` lets the report agent start it at 15:35 CT, 35 minutes after the close.

### J4. Training cut off dates

Not available. No model card or other description file is stored beside the model files in `/opt/models`, and the unit files and logs do not state a cut off. It would have to be read from the publisher's model pages.

## How this was collected

* Database: `psql` and one Python script with the connection set to read only. Schema checked first from `information_schema`.
* Section D: a scratch script outside the repo that reads `daily.pkl` and `news.news_items` and prints counts.
* Section F: one GET to `data.alpaca.markets/v1beta1/news` at 16:55 CT.
* Section J: `systemctl cat` and `journalctl` on the existing units. No model server was started or stopped.
* Nothing in `src/`, `config/` or the database was changed. This file is the only thing written.
