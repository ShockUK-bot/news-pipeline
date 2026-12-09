# Specification: long horizon study B (the heavy model reads earnings releases)

Date: 2026-12-09. Written by the design chat. For Claude Code on the trading machine. Follows `docs/claude_long-horizon-study-a-review-2026-12-08.md` and reuses its price store, its portfolio code and its amended rules (December 2024 at the close, the rule for several claimants, the momentum control from 2017).

Agreed with Ian on 2026-12-09: this is the last test of stock picking signals on this machine. If no cell passes, the search ends.

## 0. Limits

* Research only. Nothing in `src/` or `config/`, no migration, no orders, no restart of any service.
* **One service action is allowed and no other:** starting and stopping `llama-heavy.service` under the rules of section 4. `llama-a1`, `llama-a2` and every pipeline service are not touched.
* **The heavy model never runs between 08:00 and 16:00 Central on a weekday. This job has no early date switch, for any date.** On 2026-12-08 the heavy model beside both live models left under 1 GB of memory.
* **The lock.** No release filed on or after 2025-01-01 is downloaded, labelled or used. The price store already ends at 2024-12-31. Unit tests must prove both.
* Scripts in `ops/tools/research/` with unit tests. Data and results in `/home/trader/research/lh/b/`.
* The prompt, the fields, the signals, the cells and the pass marks below are fixed. If something cannot be done as written, stop and report; do not choose a replacement.
* The model reads text. Code measures prices. The labelling script must not open any price file.

## 1. The question

An earnings release says what management expects: its forecast, and how demand, prices and orders are going. The reported figures of study A only describe the past. Do companies whose releases say the business is getting better, and keep saying it, beat SPY when held for 3, 6 or 12 months?

## 2. Which releases

1. **Companies:** every company in the study A price store that is liquid (split adjusted close 5 dollars or more, 20 day average dollar volume 25 million or more) on at least one formation day (last session of a month) from 2016-03-31 to 2024-11-29. A separate small step writes this list, with the months each company is liquid, and the labelling script reads only that list.
2. **Filing index:** the 8-K index on disk (`/home/trader/research/sec/h1/8k_index.jsonl`) covers only companies that trade today. For every company of step 1 that is not in it, fetch the SEC submissions file and its older pages, as `h1.py` does, and add its 8-K rows to a second index file in `/home/trader/research/lh/b/`.
3. **Releases in scope:** form 8-K (not 8-K/A) with item 2.02, accepted from 2015-10-01 to 2024-12-31, of a company that is liquid on at least one formation day in the 12 months after the acceptance date. One per company and day; if a company has several that day, the first.
4. Report the count by year before any download. If it is above 70,000, stop and report.

## 3. Download

* For each release in scope: read the filing index page, find the document of type `EX-99.1` and follow its link exactly as given on the page. If there is no `EX-99.1`, take the first document whose type starts with `EX-99`. If there is none, count the filing as "no release" and move on.
* Keep the exhibit as downloaded (compressed) and as plain text: tags removed, table cells separated by a space, white space collapsed.
* SEC rules: at most 1 request a second, one connection, the pipeline's registered User-Agent. Weekdays from 16:00 to 04:00 Central, and all of Saturday and Sunday. Stop at once on a 403 or 429, wait until the next window, and say so. Other errors: three tries with a growing wait, then skip and list.
* Detached, lowest priority, resumable from a progress file.

## 4. Running the heavy model

The rules of `docs/design_news-labels-spec-2026-12-07.md`, section 3, apply unchanged, with these points repeated because they matter:

* Window: weekdays 16:00 to 08:00 Central, and all of Saturday and Sunday. Outside it the job sleeps.
* The live batch agents come first. Before each group of requests check whether any of `a4-premarket a4-late a5-thematic a6-nightly a6-eod a7-eod a9-review` is active; if one is, send nothing until it has finished.
* At most 3 requests in flight. Thinking switched off per request, temperature 0, a JSON schema for the reply, at most 120 tokens out.
* One detached process that survives the end of the Claude Code session, waits for the window by itself, and resumes from its own output file `/home/trader/research/lh/b/labels.jsonl`. A release already in the file is never sent again.
* Labelling may start as soon as releases are on disk; it does not wait for the download to finish. Releases are labelled in random order, so a partial file is never biased toward some years.
* After the first 300 releases, write the measured speed and the expected finish date to the log and to a short status note in `docs/`.

## 5. What the model is shown and asked

Shown, and nothing else (no ticker, no date, no price):

1. The plain text of the release with every occurrence of the company's name (the SEC name without endings such as Inc, Corp, Ltd, Co, Holdings, Group, and any ticker in brackets) replaced by `the Company`.
2. The first 8,000 characters of that text.
3. Then, in their original order, sentences from the rest of the text that contain any of `outlook`, `guidance`, `expect`, `forecast`, `anticipate`, until 2,000 more characters are reached.

System prompt, to be used word for word:

    You read one company earnings release. Use only the text given. Do not use anything you know about the company. Do not predict the share price. Reply with JSON only.

    Fields:
    "guidance": what the release says about the company's own forecast for the current or coming period, compared with its previous forecast. One of:
      "raised": the forecast is higher than before.
      "lowered": the forecast is lower than before, or it is withdrawn.
      "maintained": the forecast is repeated unchanged.
      "given": a forecast is stated with no comparison to an earlier one.
      "none": no forecast is stated.
    "guidance_quote": if guidance is "raised" or "lowered", copy up to 25 consecutive words from the text that show it, exactly as written. Otherwise an empty string.
    "demand": what the release says about demand from customers. One of "stronger", "weaker", "mixed", "not_discussed".
    "pricing": what the release says about the prices the company gets for what it sells. One of "rising", "falling", "mixed", "not_discussed".
    "orders": what the release says about its order book, backlog or bookings. One of "rising", "falling", "mixed", "not_discussed".

    Label only what the text states. If the text does not clearly state something, use "none" or "not_discussed".

A reply that is not valid against the schema is retried once, then stored as `invalid`.

**Quote rule, applied by code:** when guidance is `raised` or `lowered`, the quote, with white space collapsed and case ignored, must appear in the text that was shown. If it does not, the guidance label is changed to `none` and the release is counted as "quote not found". This keeps the label tied to the words on the page and not to what the model may remember about the company.

## 6. Label checks, before any price is read

1. Share of `invalid`: if above 2 percent, stop and report.
2. Share of `raised` and `lowered` labels with "quote not found": if above 15 percent, stop and report.
3. Keyword gates on the shown text, lower cased:
   * matches `rais(es|ed|ing) (its )?(full[- ]year|fiscal|annual|fy|20\d\d)[^.]{0,80}(guidance|outlook|forecast)`: at least 80 percent labelled `raised`.
   * matches `(lower(s|ed|ing)|reduc(es|ed|ing)|cut(s|ting)?) (its )?(full[- ]year|fiscal|annual|fy|20\d\d)[^.]{0,80}(guidance|outlook|forecast)`: at least 80 percent labelled `lowered`.
   If a gate with 100 or more releases fails, stop and report. Do not change the prompt.
4. Table: share of each value of each field by year of filing, 2015 to 2024.
5. Appendix for reading by a person: 10 random releases for each guidance value, with the five fields and the first 300 characters shown.
6. Write the SHA-256 of `labels.jsonl` and the count to `ops/tools/research/lh_b_labels_frozen.json` and commit it. **Only after this commit may the portfolio step run.**

## 7. Signals

On each formation day (last session of the month, 2016-03-31 to 2024-11-29), for each liquid company:

* `r0` is its most recent labelled release accepted before the formation day and not more than 135 days before it. Without one, the company has no signal that month.
* `r1` is the labelled release before `r0`, accepted 60 to 135 days before `r0`. Without one, signals that need `r1` are false.
* The score of a release is the sum of: guidance raised +1, lowered -1; demand stronger +1, weaker -1; pricing rising +1, falling -1; orders rising +1, falling -1. Every other value counts 0.

| Signal | Name | True when |
|---|---|---|
| B1 | Forecast raised | guidance of `r0` is raised |
| B2 | Forecast raised twice running | guidance of `r0` and of `r1` are both raised |
| B3 | Business improving | score of `r0` is 2 or more |
| B4 | Improving twice running | score of `r0` and score of `r1` are both 2 or more |
| B5 | Turning up | score of `r0` minus score of `r1` is 2 or more |

## 8. Portfolios and references

As in study A, with one difference: a signal here is true or false, so the cohort is **every** liquid company for which the signal is true, equal weight. Entry at the open of the first session after the formation day; holds of 3, 6 and 12 calendar months; cost 0.10 percent of each position in its first month; overlapping cohorts; train is calendar months 2016-04 to 2021-12 and validation 2022-01 to 2024-12.

Cells: 5 signals, 3 holds, 15 cells, long only. No other signal, score, threshold, hold or filter may be tested.

References, built the same way: SPY with dividends; the universe (all liquid companies with an `r0`, equal weight); the momentum control of study A.

For information only: the mirror of each signal (lowered, lowered twice, score of minus 2 or less, both, falling by 2 or more).

## 9. Pass mark for a cell (all lines must hold)

1. At least 30 companies in the portfolio in every month on average, in train and in validation.
2. Train: mean monthly return above SPY and above the universe.
3. Train: t of 2.0 or more on the monthly difference between the portfolio and the universe.
4. Train: the portfolio beats the universe in at least 55 percent of months.
5. Validation: mean monthly return above SPY and above the universe.
6. Validation: the portfolio beats the universe in more than half the months.
7. Not momentum in disguise: with every company that is also in the momentum control that month removed, lines 2 and 5 still hold.

After the tables are complete, write the list of passed cells to `ops/tools/research/lh_b_passed.json` and commit it, even if it is empty. Only after that commit may a second specification open 2025 and 2026 for the cells on the list.

## 10. Report

For every cell, mirror and reference: the same table as in study A. For B2 and B4 with the 6 month hold: every company in the cohort at the formation days of 2017-06, 2019-06, 2021-06 and 2023-06, with the guidance quotes of `r0`, so a person can see what the rule picks and why.

## 11. Tests

* The scope rule, the exhibit finder (a page with one exhibit, with several, with none, with a link under another company number) and the plain text builder on built examples.
* The masking of the company name, the 8,000 plus 2,000 character rule and the quote rule on built examples.
* The labelling script opens no price file.
* `r0`, `r1`, the score and each signal on built examples, including the 135 day and 60 day limits.
* The portfolio step refuses to run when the label file's hash differs from the frozen one.
* No release accepted in 2025 or later is in the index used, the download list or the label file.

## 12. Limits to state in the review

* The model has read about these years in training. The masking and the quote rule reduce what it can bring from memory; they cannot remove it. A pass therefore still has to be confirmed on the locked period and then on live releases.
* The model sees at most 10,000 characters of each release.
* Releases with no exhibit 99 are missing.
* The data limits of study A (missing companies, last price for a company that stops trading, today's adjustments) apply unchanged.
* Entry is at the start of the month after the release, so up to a month late.

## 13. Output

A status note on the first evening (count of releases, download and labelling speed, expected finish date) and once a week after that. At the end `docs/claude_long-horizon-study-b-review-2026-12-XX.md` (or the real date): the download and labelling report, the label checks, a one line verdict per cell in plain words, the tables, the lists of names and the limits. Then a new current state note.
