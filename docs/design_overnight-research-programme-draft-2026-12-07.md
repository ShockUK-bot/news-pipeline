# Overnight research programme, draft 2

Date: 2026-12-07. Written by the design chat for Ian. Status: DRAFT 2, revised after `docs/claude_research-facts-2026-12-07.md`. Ian approved the forward lock (section 3) and the first specification on 2026-12-07. No other study starts before its own specification is approved by Ian and committed.

## 1. Rules that apply to every study

1. Research only. No lane, no config change, no migration, no restart of a trading service, no orders.
2. Models read text and fill in fixed fields. Code measures prices. A model never sees a price, a return or a later headline for the item it is labelling, and its opinion is never counted as evidence.
3. Fills at the open of the bar after the signal, 0.10 percent round trip cost, results against SPY over the same window, mean and median both reported.
4. Long side, and shorts on easy to borrow names only. A result that lives in names that are not easy to borrow is recorded and not pursued.
5. Each study has one specification with the pass mark and the maximum number of variants written before any result. Every variant tried is reported, including the losers.
6. Heavy model jobs run only outside 08:30 to 15:00 Central, detached, lowest priority, resumable from a progress file.
7. The period from 2025-01-01 stays locked for every study that uses the long price history. Finalists are frozen in a commit before it is opened.

## 2. What the facts changed

| Fact | Consequence |
|---|---|
| The journal starts 2026-07-07, so all of it is inside the locked period. The studies of 11-13, 12-03 and 12-04 already measured 2025 and 2026 outcomes | Journal studies cannot have a lock in the past. They use discovery, check and forward parts (section 3) |
| Only Benzinga items carry both a ticker and text (130,340 items, short bodies of about 500 characters). The 96,143 wire items have no ticker. SEC items are one line with no filing text | "News" in the journal studies means Benzinga items. Wires are left out for now. SEC filings are handled by study H |
| 16,840 moves of 5 percent or more on liquid names since July; 7,699 had a Benzinga item that day or the evening before, 4,063 had one before the open | Enough events to measure timing properly, in one five month stretch |
| Price bars on disk: 30 minute, regular session only. No minute bars, no extended hours bars | Intraday entries are at the open of the next 30 minute bar. Items outside the session are entered at the 09:30 open. This is slower than the live system, so it can hide a fast edge and cannot invent one |
| The daily file holds only stocks that still trade today and is not adjusted for dividends | Long results over years are flattered a little by the missing failures. Stated in every write up of study H |
| No SEC filing text and no 8-K item codes are on disk. The per company SEC index gives item codes and acceptance times with about one request per company | Study H splits in two. H1 uses the index only and needs no model. It is cheap and has a clean lock, so it moves up the order |
| Heavy model: about 20 tokens a second, four slots, loads beside the two live models. The nightly agents start and stop it at 15:35, 19:00, 20:30 and 06:00, and a guard stops it at 08:15 | A labelling job must survive the server being stopped under it, wait, and carry on. Window 15:45 to 08:10 Central |
| Benzinga feed silences in market hours rose from 3 a day in July to 11 a day averaging 31 minutes in November. The oldest items in Alpaca's own history name a different source | Before study M is trusted, one day of the journal is compared with Alpaca's history to see whether headlines are being lost |
| The SEC study files of 12-03 are in a temporary folder | Copy them to `/home/trader/research/sec/` in the next run |

## 3. Periods

Journal studies:

* Discovery: 2026-08-03 to 2026-10-30.
* Check: 2026-11-02 to 2026-11-27.
* Forward: news received after the commit that freezes the finalists, scored later from the journal. At least 8 weeks and at least 100 events per finalist. Only this part counts as proof.

Long history studies (H1, H2): train 2016 to 2021, validation 2022 to 2024, locked from 2025-01-01.

## 4. Order of work

| Order | Study | Models | Nights | Specification |
|---|---|---|---|---|
| 1 | M: movers and news timing | none | 1 | `design_news-timing-and-scorecard-spec-2026-12-07.md` |
| 2 | S: scorecard, three tables | none | same night | same document |
| 3 | H1: 8-K item codes over nine years, and big moves with and without a filing | none | 2 to 3, SEC download on a weekend | to write after M and S |
| 4 | L: blind labelling of Benzinga items on liquid names | heavy | about 5 to 10 | to write; label list uses what M shows |
| 5 | E: news event study on the labels | none | 1 | to write with L |
| 6 | H2: the labeller on 8-K press releases, 2016 to 2024, capped sample | heavy | about 10 to 15 | only if H1 or E gives a reason |
| 7 | F: forward scoring of frozen finalists | none | 8 weeks or more | written at the freeze |

## 5. The studies in one paragraph each

**M, movers and news timing (Ian's idea 3).** Code only. Part 1 counts, for every large move, whether a Benzinga item reached us before the open, before the move, after it, or never, what triage did with it, whether a feed silence covered it, and how much of the move was left at the first achievable price. Part 2 is one test: a stock up or down 4 percent at a bar close, split by whether real news came first. Published work says moves with news tend to continue and moves without news tend to reverse. Our two year scanner test found nothing either way but could not make this split. 8 cells, pass marks in the specification.

**S, scorecard (Ian's idea 2).** Three tables, no pass mark: triage recall and precision around large moves, analyst direction by prompt and model period, and the 7,204 gate counterfactual rows by veto reason. At most three filters may be nominated for forward scoring.

**H1, filings index.** For about 2,500 liquid names, the SEC index of every 8-K from 2016 with its item codes and acceptance time. Two tests, code only: each of at most 12 item codes (for example new material agreement, executive departure, restructuring, unregistered share sale) held 5 and 20 sessions; and large daily moves with a filing against large moves with none. Earnings filings are excluded because they were tested and failed. The SEC download runs slowly on a weekend so the live SEC feed, which uses the same address, is not put at risk.

**L and E, labels and event study (Ian's idea 1).** The heavy model reads each Benzinga item on a liquid name, text and time only, and fills fixed fields: event type from a list of at most 25, plus facts such as guidance raised or cut, contract value, offering size, new information or recap. Earnings, guidance and rating headlines are parsed by exact rules instead, because they are structured. Quality check on 1,000 items before any price is read. Then each event type gets one side and one horizon, chosen in advance from published evidence, at most 25 tests, t of 3 or more in discovery and the same sign in check.

**H2, filing text.** The same labeller on a capped sample of 8-K press releases. Company names are masked where practical, because the model may remember what happened to a company after 2016 to 2024.

**Heavy model on missed movers.** Kept small on purpose: after M, a fixed random sample of at most 300 large moves that had news first and no trade, to suggest event types missing from the label list. Nothing else is done with its answers.

## 6. What to expect

More than twenty studies have failed, and the one effect that held cannot be borrowed. The fair expectation is that most of this programme also fails. Its sure products are a map of which news reaches us in time, a labelled data set, and a clear answer on whether news trading at our speed can work. A tradeable edge over SPY is possible, not likely, and the multi day horizon is the more probable place for it.
