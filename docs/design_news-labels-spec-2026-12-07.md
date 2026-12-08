# Specification: blind labelling of news before the open, and the event study on the labels (studies L and E)

Date: 2026-12-07. Written by the design chat. For Claude Code on the trading machine. Approved by Ian 2026-12-07 to run overnight. Programme: `docs/design_overnight-research-programme-draft-2026-12-07.md`. Narrowed to news received before the open after `docs/claude_news-timing-review-2026-12-07.md`.

## 0. Limits

* Research only. Nothing in `src/` or `config/`, no migration, no orders, no restart of any service.
* **One service action is allowed and no other:** starting and stopping `llama-heavy.service` under the rules of section 3. `llama-a1`, `llama-a2` and every pipeline service are not touched.
* Scripts in `ops/tools/research/` with unit tests. Data and results outside the repo in `/home/trader/research/newsl/`.
* The label list, the prompt, the cells and the pass marks below are fixed. If something cannot be done as written, stop and report; do not choose a replacement.
* The model labels text. Code measures prices. No price, return or later headline is ever shown to the model, and the labelling script must not open any price file.
* No bar after 2026-12-04 is used.

## 1. The question

When a news item about one liquid stock reaches us before the open, and the heavy model says only what kind of news it is, does buying or shorting at the 09:30 open beat SPY, for kinds of news chosen in advance with the side fixed in advance?

## 2. Items to label

From `news.news_items`, first revision of each item, all of the following:

1. `source = 'alpaca_benzinga'` (this label covers both suppliers, Benzinga to 2026-10-21 and fiscal.ai after).
2. Exactly one ticker in `symbols`.
3. `received_ts` after 16:00 New York on a session and before 09:25 New York on the next session D, where D is a session from 2026-08-03 to 2026-11-27. Items received on weekends and holidays belong to the next session.
4. The ticker is liquid on D (previous close 5 dollars or more, 20 day average dollar volume 25 million or more). **This membership list is built by a separate small step that reads the daily file and writes only (ticker, session) pairs. The labelling script reads that list and nothing else about prices.**
5. Not a mover headline (the patterns of the news timing spec, section 2, plus `what's going on` and `stock (climbs|falls|jumps|drops|soars|sinks|slides|surges|plunges)`).

Report the count before starting. If it is above 80,000, stop and report.

## 3. Running the heavy model

* Window: weekdays from 16:00 to 08:00 Central, and all of Saturday and Sunday. Outside the window the job sends nothing and sleeps. It may start at once tonight.
* The job is one detached, lowest priority process that survives the end of the Claude Code session, waits for the window by itself, and resumes from its own output file. Labels are appended to `/home/trader/research/newsl/labels.jsonl`, one line per item, and an item already in the file is never sent again.
* Server: `llama-heavy` on port 8084. If it is not active and no batch agent is running, start it with `sudo -n systemctl start llama-heavy.service` and wait for its health check. At 08:00 Central stop sending; if no batch agent is running, stop the server.
* **The live batch agents come first.** Before each group of requests, check whether any of `a4-premarket a4-late a5-thematic a6-nightly a6-eod a7-eod a9-review` is active. If one is, send nothing until it has finished, then check the server and start it again if the agent stopped it. A request that fails because the server went away is retried later; it is not an error.
* At most 3 requests in flight, so one of the four slots stays free.
* Request shape: the same as the batch agents use for this server, with thinking switched off per request (`chat_template_kwargs {"enable_thinking": false}`), temperature 0, a JSON schema for the reply, at most 100 tokens out.
* After the first 300 items, write the measured items per hour and the expected finish time to the log.

## 4. What the model is shown and asked

Shown: the ticker, the headline, the summary, and the body with markup removed, cut to 1,500 characters. Nothing else: no date, no time, no price, no source name.

System prompt, to be used word for word:

    You label one financial news item about one company. Use only the text given. Do not predict the share price. Reply with JSON only.

    Fields:
    "event_type": exactly one of the values listed below.
    "about_company": true if the company with the given ticker is the main subject of the item, else false.
    "new_information": true if the item reports something new that happened or was announced, false if it is commentary, a list, a recap, an opinion piece or a description of a share price move.

    Values for event_type:
    earnings_results: quarterly or annual results are reported.
    guidance_raise: the company raises its own forecast.
    guidance_cut: the company lowers its own forecast or withdraws it.
    guidance_other: the company gives or repeats a forecast without a clear raise or cut.
    analyst_upgrade: an analyst raises the rating of the stock.
    analyst_downgrade: an analyst lowers the rating of the stock.
    analyst_target_raise: an analyst raises the price target and keeps the rating.
    analyst_target_cut: an analyst lowers the price target and keeps the rating.
    analyst_initiation: an analyst starts coverage.
    mna_target: the company is to be bought, or receives a bid.
    mna_acquirer: the company buys or bids for another business.
    contract_win: the company wins a contract, an order or an award from a customer or a government.
    partnership_or_product: a partnership, a collaboration or a product launch, with no contract award.
    clinical_regulatory_positive: a positive trial result or a regulatory approval.
    clinical_regulatory_negative: a failed trial, a rejection, a hold or a safety problem.
    offering_or_dilution: the company sells new shares or convertible debt.
    buyback_or_dividend_raise: a share repurchase or a higher dividend.
    management_change: a senior officer or director joins or leaves.
    legal_or_investigation: a lawsuit, a regulator's inquiry, a recall or a critical short seller report.
    holder_transaction: an insider or a large holder buys or sells shares.
    commentary: opinion, lists, market wraps, descriptions of a price move.
    other: anything else.

    If an item reports results and also a change in the company's forecast, use guidance_raise or guidance_cut.

User message: `Ticker: X` then `Headline: ...`, `Summary: ...`, `Text: ...`.

A reply that is not valid against the schema is retried once, then stored as `invalid`.

## 5. Label checks, before any price is read

1. Share of `invalid`. If above 2 percent, stop and report.
2. Keyword gates on the headline, lower cased, items of the Benzinga period only:
   * headline contains `upgrades`: at least 90 percent labelled `analyst_upgrade`.
   * headline contains `downgrades`: at least 90 percent labelled `analyst_downgrade`.
   * headline matches `raises (fy|full|q[1-4]).*(guidance|outlook)`: at least 85 percent labelled `guidance_raise`.
   * headline matches `(lowers|cuts) (fy|full|q[1-4]).*(guidance|outlook)`: at least 85 percent labelled `guidance_cut`.
   * headline matches `public offering|registered direct|private placement`: at least 85 percent labelled `offering_or_dilution`.
   If any gate with 30 or more headlines fails, stop and report. Do not change the prompt.
3. Table: model label against the `CLASSES` pattern class of `news_study.py`, and label counts for each supplier.
4. Appendix for reading by a person: 10 random items for each event type, with headline and the three fields.
5. Write the SHA-256 of `labels.jsonl` to `ops/tools/research/newsl_labels_frozen.json` with the item count, and commit it. **Only after this commit may the event study step run.**

## 6. Study E: the event study

Signal: on session D, a liquid ticker has at least one labelled item of the event type with `about_company` true and `new_information` true. One trade per ticker, session and event type.

Entry at the 09:30 open of D. Two exits: `day`, the open of the 15:30 bar of D (the last bar of the session on an early close); `5d`, the 09:30 open five sessions after D. Excess is the return after 0.10 percent round trip cost minus SPY over the same span, with the sign of the side. Prices from the 30 minute files and the daily file as in the news timing study.

The cells: ten event types with the side fixed in advance, two exits, 20 cells.

| Type | Side |
|---|---|
| guidance_raise | long |
| analyst_upgrade | long |
| contract_win | long |
| clinical_regulatory_positive | long |
| buyback_or_dividend_raise | long |
| guidance_cut | short, easy to borrow only |
| analyst_downgrade | short, easy to borrow only |
| clinical_regulatory_negative | short, easy to borrow only |
| offering_or_dilution | short, easy to borrow only |
| legal_or_investigation | short, easy to borrow only |

Every other event type, the opposite side of each cell, and shorts on names that are not easy to borrow are reported for information only. `earnings_results` is information only because earnings were tested on 2026-12-03 and failed. No other type, side, exit, filter or split may be tested.

Periods: discovery, sessions 2026-08-03 to 2026-10-30. Check, sessions 2026-11-02 to 2026-11-27.

Random reference: for each trade, 10 random liquid names entered at the same open with the same exit and side.

Pass mark for a cell, every line must hold:

1. Discovery: at least 150 trades on at least 30 sessions. Check: at least 50 trades on at least 10 sessions.
2. Discovery: mean excess and median excess both above zero.
3. Discovery: t of 3.0 or more on daily mean excess (one value per session). The bar is 3 because 20 cells are tested.
4. Discovery: mean and median excess both higher than the random reference.
5. Discovery: median excess above zero after removing the ten sessions with the most trades.
6. Check: mean excess and median excess both above zero, and both higher than the random reference.

A cell that passes is a candidate for forward scoring on news received after the freeze. It is not a lane.

Report for every cell and every information row: trades, names, sessions, mean and median plain return, mean and median excess, winners, t, worst trade, the median gap from the previous close to the entry open, the random reference, the figures without the ten busiest sessions, and the same by supplier period (to 2026-10-21, from 2026-10-22) and by liquidity tier.

After the tables are complete, write the list of passed cells to `ops/tools/research/newsl_passed.json` and commit it, even if it is empty.

## 7. Tests

* The item selection on built examples: one ticker only, the 16:00 to 09:25 window, weekends, mover headlines.
* The labelling script does not import or open any price file (a test that fails if it does).
* The schema check and the retry on built replies.
* The event study against a slow trade by trade simulation; no bar after the exit is read; no trade outside discovery and check; the event study refuses to run when the label file's hash differs from the frozen one.

## 8. Limits to state in the review

Four months of news from two suppliers; the check period is the new supplier only; the new supplier's items arrive in half hourly batches, so some items stamped before 09:25 were published much earlier; today's names and today's borrow flag; no dividends; labels come from one model at one prompt.

## 9. Output

`docs/claude_news-labels-review-2026-12-XX.md`: a one line verdict per cell in plain words first, then the labelling run (items, hours, pauses for agents, restarts), the label checks, the tables, the appendix and the limits. Then a new current state note. If labelling is still running when the Claude Code session ends, write a short status note saying how far it got and how to see progress, and write the review when it has finished.
