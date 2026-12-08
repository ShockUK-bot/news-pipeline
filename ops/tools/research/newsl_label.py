#!/usr/bin/env python3
"""Study L: blind labelling of news before the open by the heavy model.

Spec: docs/design_news-labels-spec-2026-12-07.md, sections 2 to 4.

This script never reads a price. It reads the membership list written by
newsl_members.py ((ticker, session) pairs only), the news table (read only),
and its own files. A unit test fails if it imports or opens a price file.

Usage:
  newsl_label.py select     write items.jsonl and report the count (stops above 80,000)
  newsl_label.py run        label the items; resumes from labels.jsonl; waits for the window by itself

Files in /home/trader/research/newsl/: members.csv (input), items.jsonl, labels.jsonl,
label.log, runstats.json.
"""
import html
import json
import os
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

OUT = "/home/trader/research/newsl"
MEMBERS = f"{OUT}/members.csv"
ITEMS = f"{OUT}/items.jsonl"
LABELS = f"{OUT}/labels.jsonl"
LOG = f"{OUT}/label.log"
STATS = f"{OUT}/runstats.json"

NY = ZoneInfo("America/New_York")
CT = ZoneInfo("America/Chicago")
FIRST_D, LAST_D = "2026-08-03", "2026-11-27"
MAX_ITEMS = 80000
BODY_CHARS = 1500

ENDPOINT = "http://127.0.0.1:8084"
MODEL_ID = "qwen3.5-122b-a10b-q4_k_m"
UNIT = "llama-heavy.service"
AGENTS = ["a4-premarket", "a4-late", "a5-thematic", "a6-nightly", "a6-eod", "a7-eod", "a9-review"]
IN_FLIGHT = 3
MAX_TOKENS = 100
TIMEOUT = 600
READY_SECS = 600

# the patterns of the news timing spec, section 2, plus the two added by the labels spec, section 2.5
MOVER = [r"shares are trading", r"stock is trading", r"shares of .* are", r"why .* (shares|stock) (is|are)",
         r"what's going on with", r"what's happening with", r"movers", r"gainers", r"losers",
         r"moving (higher|lower)", r"trading (higher|lower)", r"stocks? (to watch|moving)",
         r"52.week (high|low)", r"hits? new (high|low)",
         r"what's going on", r"stock (climbs|falls|jumps|drops|soars|sinks|slides|surges|plunges)"]
MOVER_RE = re.compile("|".join(f"(?:{p})" for p in MOVER))

SYSTEM = """You label one financial news item about one company. Use only the text given. Do not predict the share price. Reply with JSON only.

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

If an item reports results and also a change in the company's forecast, use guidance_raise or guidance_cut."""

EVENT_TYPES = ["earnings_results", "guidance_raise", "guidance_cut", "guidance_other", "analyst_upgrade",
               "analyst_downgrade", "analyst_target_raise", "analyst_target_cut", "analyst_initiation",
               "mna_target", "mna_acquirer", "contract_win", "partnership_or_product",
               "clinical_regulatory_positive", "clinical_regulatory_negative", "offering_or_dilution",
               "buyback_or_dividend_raise", "management_change", "legal_or_investigation",
               "holder_transaction", "commentary", "other"]

SCHEMA = {"type": "object",
          "properties": {"event_type": {"type": "string", "enum": EVENT_TYPES},
                         "about_company": {"type": "boolean"},
                         "new_information": {"type": "boolean"}},
          "required": ["event_type", "about_company", "new_information"],
          "additionalProperties": False}


class ServerGone(Exception):
    """The request failed because the server went away. Retried later; not an error."""


# ------------------------------------------------------------------ selection (section 2)
def is_mover(headline):
    return bool(MOVER_RE.search((headline or "").lower()))


def load_members(path=MEMBERS):
    pairs = set()
    with open(path) as f:
        next(f)
        for line in f:
            s, d = line.strip().split(",")
            pairs.add((s, d))
    return pairs, sorted({d for _, d in pairs})


def session_of(ts, sessions):
    """Session D of an item received at ts (aware datetime), or None.

    After 16:00 New York on a session up to before 09:25 New York on the next session
    belongs to that next session. Weekends and holidays belong to the next session.
    Between 09:25 and 16:00 on a session (both ends included) the item belongs to none.
    `sessions` is the sorted list of session dates; a date outside its range gives None.
    """
    t = ts.astimezone(NY)
    day = t.strftime("%Y-%m-%d")
    hm = t.hour * 60 + t.minute + t.second / 60 + t.microsecond / 6e7
    if not sessions or day < sessions[0] or day > sessions[-1]:
        return None
    import bisect
    i = bisect.bisect_left(sessions, day)
    is_session = i < len(sessions) and sessions[i] == day
    if is_session:
        if hm < 9 * 60 + 25:
            return day
        if hm > 16 * 60:
            return sessions[i + 1] if i + 1 < len(sessions) else None
        return None
    return sessions[i] if i < len(sessions) else None


TAG_RE = re.compile(r"<(script|style)\b.*?</\1>|<[^>]+>", re.S | re.I)


def clean(text):
    """Markup removed: tags out, entities decoded, white space collapsed."""
    if not text:
        return ""
    t = re.sub(r"\s+", " ", html.unescape(TAG_RE.sub(" ", text))).strip()
    return re.sub(r" ([.,;:!?)])", r"\1", t)        # the space a removed tag leaves before punctuation


def user_message(ticker, headline, summary, text):
    return f"Ticker: {ticker}\nHeadline: {headline}\nSummary: {summary}\nText: {text}"


def select(rows, pairs, sessions):
    """rows: dicts with item_id, received_ts, headline, summary, body, symbols, supplier.
    Returns (items, counts). One row per item (first revision) is expected."""
    c = dict(rows=len(rows), not_one_ticker=0, outside_window=0, not_liquid=0, mover=0)
    items = []
    for r in rows:
        if len(r["symbols"] or []) != 1:
            c["not_one_ticker"] += 1
            continue
        d = session_of(r["received_ts"], sessions)
        if d is None or not (FIRST_D <= d <= LAST_D):
            c["outside_window"] += 1
            continue
        sym = r["symbols"][0]
        if (sym, d) not in pairs:
            c["not_liquid"] += 1
            continue
        if is_mover(r["headline"]):
            c["mover"] += 1
            continue
        items.append(dict(item_id=r["item_id"], ticker=sym, session=d, supplier=r.get("supplier"),
                          received_ts=r["received_ts"].astimezone(timezone.utc).isoformat(),
                          headline=r["headline"] or "", summary=clean(r["summary"]),
                          text=clean(r["body"])[:BODY_CHARS]))
    c["items"] = len(items)
    return items, c


def cmd_select():
    import psycopg
    pairs, sessions = load_members()
    conn = psycopg.connect(os.environ["PIPELINE_DSN"], options="-c default_transaction_read_only=on")
    cur = conn.execute("""SELECT DISTINCT ON (item_id) item_id, received_ts, headline, summary,
                                 raw->>'content', symbols, raw->>'source'
                          FROM news.news_items
                          WHERE source = 'alpaca_benzinga'
                            AND received_ts >= '2026-07-31 00:00+00' AND received_ts < '2026-11-28 00:00+00'
                          ORDER BY item_id, revision""")
    rows = [dict(item_id=a, received_ts=b, headline=c, summary=d, body=e, symbols=f, supplier=g)
            for a, b, c, d, e, f, g in cur]
    items, c = select(rows, pairs, sessions)
    items.sort(key=lambda x: (x["received_ts"], x["item_id"]))
    with open(ITEMS, "w") as f:
        for it in items:
            f.write(json.dumps(it) + "\n")
    json.dump(c, open(f"{OUT}/select_counts.json", "w"), indent=1)
    print(json.dumps(c))
    print(f"ITEMS TO LABEL: {len(items):,}")
    if len(items) > MAX_ITEMS:
        print("ABOVE 80,000: stop and report")
        sys.exit(5)


# ------------------------------------------------------------------ the model (sections 3 and 4)
def validate(text):
    """The reply as a dict if it is valid against the schema, else None."""
    try:
        d = json.loads(text)
    except (TypeError, ValueError):
        return None
    if not isinstance(d, dict) or set(d) != {"event_type", "about_company", "new_information"}:
        return None
    if d["event_type"] not in EVENT_TYPES:
        return None
    if not isinstance(d["about_company"], bool) or not isinstance(d["new_information"], bool):
        return None
    return d


def request_body(item):
    """Same shape as the batch agents use for this server (src/a1_triage/backends.py)."""
    return {"model": MODEL_ID,
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": user_message(item["ticker"], item["headline"],
                                                                  item["summary"], item["text"])}],
            "temperature": 0.0,
            "max_tokens": MAX_TOKENS,
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "label", "strict": True, "schema": SCHEMA}},
            "chat_template_kwargs": {"enable_thinking": False}}


def http_post(item):
    """Returns the reply text. Raises ServerGone if the server went away."""
    import httpx
    try:
        r = httpx.post(f"{ENDPOINT}/v1/chat/completions", json=request_body(item), timeout=TIMEOUT)
    except httpx.HTTPError as e:
        raise ServerGone(repr(e))
    if r.status_code >= 500:
        raise ServerGone(f"status {r.status_code}")
    if r.status_code != 200:
        return f"HTTP {r.status_code}"
    try:
        m = r.json()["choices"][0]["message"]
    except (ValueError, KeyError, IndexError):
        return ""
    return (m.get("content") or "").strip() or (m.get("reasoning_content") or "").strip()


def label_one(item, post=http_post):
    """One label record. A reply that is not valid is retried once, then stored as invalid.
    ServerGone passes through: the item is not stored and is sent again later."""
    last = ""
    for attempt in (1, 2):
        last = post(item)
        d = validate(last)
        if d is not None:
            return dict(item_id=item["item_id"], event_type=d["event_type"], about_company=d["about_company"],
                        new_information=d["new_information"], attempts=attempt)
    return dict(item_id=item["item_id"], event_type="invalid", about_company=None, new_information=None,
                attempts=2, raw=(last or "")[:300])


# ------------------------------------------------------------------ the window and the agents
def in_window(now=None):
    """Weekdays 16:00 to 08:00 Central, and all of Saturday and Sunday."""
    now = now or datetime.now(CT)
    # NEWSL_EARLY_DATE=YYYY-MM-DD: Ian's permission to send outside the window on that one Central date
    if os.environ.get("NEWSL_EARLY_DATE") == now.strftime("%Y-%m-%d"):
        return True
    return now.weekday() >= 5 or now.hour >= 16 or now.hour < 8


def finish_time(now, hours):
    """When `hours` of sending are done, counting only time inside the window."""
    step = timedelta(minutes=5)
    left = timedelta(hours=hours)
    t = now
    while left > timedelta(0):
        if in_window(t):
            left -= step
        t += step
    return t


def sh(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def agents_active(run=sh):
    out = run("systemctl", "is-active", *[a + ".service" for a in AGENTS]).stdout.split()
    return [a for a, s in zip(AGENTS, out) if s in ("active", "activating", "reloading", "deactivating")]


def unit_active(run=sh):
    return run("systemctl", "is-active", UNIT).stdout.strip() in ("active", "activating")


def healthy():
    import httpx
    try:
        return httpx.get(f"{ENDPOINT}/health", timeout=5).status_code == 200
    except httpx.HTTPError:
        return False


_loglock = threading.Lock()


def log(msg):
    with _loglock, open(LOG, "a") as f:
        f.write(f"{datetime.now(CT).strftime('%m-%d %H:%M:%S')} {msg}\n")


def load_stats():
    try:
        return json.load(open(STATS))
    except (OSError, ValueError):
        return dict(send_seconds=0.0, labelled=0, agent_pauses=0, agent_pause_seconds=0.0, server_starts=0,
                    server_stops=0, server_gone=0, window_pauses=0, process_starts=0)


def save_stats(s):
    tmp = STATS + ".tmp"
    json.dump(s, open(tmp, "w"), indent=1)
    os.replace(tmp, STATS)


def cmd_run():
    items = [json.loads(x) for x in open(ITEMS)]
    done = set()
    if os.path.exists(LABELS):
        done = {json.loads(x)["item_id"] for x in open(LABELS) if x.strip()}
    todo = [it for it in items if it["item_id"] not in done]
    st = load_stats()
    st["process_starts"] += 1
    save_stats(st)
    log(f"START items {len(items):,}, already labelled {len(done):,}, to do {len(todo):,}")
    out = open(LABELS, "a")
    pool = ThreadPoolExecutor(IN_FLIGHT)
    sending = False          # True once this process has sent in the current window
    we_started = False
    in_agent_pause = None
    run_n, run_secs, speed_logged = 0, 0.0, False

    while todo:
        if not in_window():
            if sending:
                sending = False
                st["window_pauses"] += 1
                if unit_active() and not agents_active():
                    sh("sudo", "-n", "systemctl", "stop", UNIT)
                    st["server_stops"] += 1
                    log("08:00 Central: stopped sending, no batch agent running, server stopped")
                else:
                    log("08:00 Central: stopped sending, server left alone")
                save_stats(st)
            time.sleep(60)
            continue
        act = agents_active()
        if act:
            if in_agent_pause is None:
                in_agent_pause = time.time()
                st["agent_pauses"] += 1
                log(f"batch agent running ({', '.join(act)}): sending nothing")
            time.sleep(20)
            continue
        if in_agent_pause is not None:
            st["agent_pause_seconds"] += time.time() - in_agent_pause
            log(f"batch agent finished after {int(time.time() - in_agent_pause)} s of pause")
            in_agent_pause = None
            save_stats(st)
        if not healthy():
            if not unit_active():
                sh("sudo", "-n", "systemctl", "start", UNIT)
                st["server_starts"] += 1
                we_started = True
                save_stats(st)
                log("server not active and no batch agent running: started llama-heavy")
            t0 = time.time()
            while time.time() - t0 < READY_SECS and not healthy() and unit_active() and not agents_active():
                time.sleep(5)
            if not healthy():
                log("server not healthy yet; trying again in a minute")
                time.sleep(60)
            else:
                log(f"server healthy after {int(time.time() - t0)} s")
            continue
        sending = True
        group = todo[:IN_FLIGHT]
        t0 = time.time()

        def one(it):
            try:
                return label_one(it)
            except ServerGone as e:
                return e
        res = list(pool.map(one, group))
        dt = time.time() - t0
        ok = [(it, r) for it, r in zip(group, res) if not isinstance(r, Exception)]
        for it, r in ok:
            out.write(json.dumps(r) + "\n")
        out.flush()
        os.fsync(out.fileno())
        okids = {it["item_id"] for it, _ in ok}
        todo = [it for it in todo if it["item_id"] not in okids]
        st["send_seconds"] += dt
        st["labelled"] += len(ok)
        run_n += len(ok)
        run_secs += dt
        gone = len(group) - len(ok)
        if gone:
            st["server_gone"] += gone
            log(f"{gone} request(s) failed because the server went away; they will be sent again")
            time.sleep(15)
        if run_n and (run_n // 100) != ((run_n - len(ok)) // 100):
            save_stats(st)
            log(f"labelled {len(items) - len(todo):,} of {len(items):,}; this run {run_n} in {run_secs / 3600:.2f} h "
                f"({run_n / run_secs * 3600:.0f} per hour)")
        if not speed_logged and run_n >= 300:
            speed_logged = True
            per_hour = run_n / run_secs * 3600
            eta = finish_time(datetime.now(CT), len(todo) / per_hour)
            log(f"MEASURED SPEED after {run_n} items: {per_hour:.0f} items per hour; {len(todo):,} left; "
                f"expected finish {eta.strftime('%a %Y-%m-%d %H:%M')} Central (window time only, no agent pauses counted)")
    save_stats(st)
    if we_started and unit_active() and not agents_active():
        sh("sudo", "-n", "systemctl", "stop", UNIT)
        st["server_stops"] += 1
        save_stats(st)
        log("all items labelled; this job had started the server and no batch agent is running: server stopped")
    log(f"LABELLING COMPLETE {len(items):,} items")


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("select", "run"):
        sys.exit(__doc__)
    cmd_select() if sys.argv[1] == "select" else cmd_run()
