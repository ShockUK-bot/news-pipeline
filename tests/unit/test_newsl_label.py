"""Study L: item selection, the schema check and retry, the window, and the rule that the
labelling script never touches a price file (spec docs/design_news-labels-spec-2026-12-07.md)."""
import ast
import builtins
import importlib.util
import json
import pathlib
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
PATH = ROOT / "ops/tools/research/newsl_label.py"
spec = importlib.util.spec_from_file_location("newsl_label", PATH)
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)
NY = ZoneInfo("America/New_York")
CT = ZoneInfo("America/Chicago")

# Thu 08-06, Fri 08-07, Mon 08-10; 09-07 Labor Day is not a session
SESS = ["2026-07-31", "2026-08-03", "2026-08-04", "2026-08-05", "2026-08-06", "2026-08-07", "2026-08-10",
        "2026-09-03", "2026-09-04", "2026-09-08", "2026-09-09"]


def ny(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=NY)


@pytest.mark.parametrize("ts,want", [
    ("2026-08-06 09:24:59", "2026-08-06"),      # before 09:25 on a session
    ("2026-08-06 09:25:00", None),              # 09:25 is not before 09:25
    ("2026-08-06 12:00:00", None),              # inside the session
    ("2026-08-06 16:00:00", None),              # 16:00 is not after 16:00
    ("2026-08-06 16:00:01", "2026-08-07"),      # after the close: next session
    ("2026-08-07 20:00:00", "2026-08-10"),      # Friday evening: Monday
    ("2026-08-08 11:00:00", "2026-08-10"),      # Saturday
    ("2026-08-09 23:59:59", "2026-08-10"),      # Sunday
    ("2026-08-10 03:00:00", "2026-08-10"),      # Monday before the open
    ("2026-09-04 17:00:00", "2026-09-08"),      # Friday before Labor Day
    ("2026-09-07 10:00:00", "2026-09-08"),      # the holiday itself, at an hour that is in session on other days
    ("2026-09-09 18:00:00", None),              # no later session in the list
    ("2026-07-01 08:00:00", None),              # before the list
])
def test_session_of(ts, want):
    assert L.session_of(ny(ts), SESS) == want


def test_session_of_takes_utc_times():
    # 13:24 UTC on 08-06 is 09:24 New York
    assert L.session_of(datetime(2026, 8, 6, 13, 24, tzinfo=timezone.utc), SESS) == "2026-08-06"
    assert L.session_of(datetime(2026, 8, 6, 13, 26, tzinfo=timezone.utc), SESS) is None


def row(i, ts, syms, headline="Acme wins order", body="<p>Acme &amp; Co won an <b>order</b>.</p>"):
    return dict(item_id=f"x:{i}", received_ts=ny(ts), headline=headline, summary="s", body=body, symbols=syms,
                supplier="benzinga")


def test_select():
    pairs = {("ACME", "2026-08-06"), ("ACME", "2026-08-10"), ("ACME", "2026-07-31")}
    rows = [row(1, "2026-08-06 08:00:00", ["ACME"]),                 # kept
            row(2, "2026-08-06 08:00:00", ["ACME", "ZED"]),          # two tickers
            row(3, "2026-08-06 08:00:00", []),                       # no ticker
            row(4, "2026-08-06 10:00:00", ["ACME"]),                 # in session
            row(5, "2026-08-06 08:00:00", ["ZED"]),                  # not liquid
            row(6, "2026-08-05 08:00:00", ["ACME"]),                 # ACME not liquid on that session
            row(7, "2026-08-08 08:00:00", ["ACME"]),                 # weekend, kept for Monday
            row(8, "2026-08-06 08:00:00", ["ACME"], "Why Acme Shares Are Trading Higher"),
            row(9, "2026-08-06 08:00:00", ["ACME"], "What's Going On With Acme?"),
            row(10, "2026-08-06 08:00:00", ["ACME"], "Acme Stock Soars After Results"),
            row(11, "2026-07-31 08:00:00", ["ACME"])]                # session before the first D
    items, c = L.select(rows, pairs, SESS)
    assert [(i["item_id"], i["session"]) for i in items] == [("x:1", "2026-08-06"), ("x:7", "2026-08-10")]
    assert c == dict(rows=11, not_one_ticker=2, outside_window=2, not_liquid=2, mover=3, items=2)
    assert items[0]["text"] == "Acme & Co won an order."
    long = L.select([row(1, "2026-08-06 08:00:00", ["ACME"], body="a" * 4000)], pairs, SESS)[0][0]
    assert len(long["text"]) == 1500


def test_mover_patterns_are_those_of_the_timing_study_plus_two():
    src = (ROOT / "ops/tools/research/newsm.py").read_text()
    node = next(n for n in ast.parse(src).body
                if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "MOVER")
    assert L.MOVER == ast.literal_eval(node.value) + [
        r"what's going on", r"stock (climbs|falls|jumps|drops|soars|sinks|slides|surges|plunges)"]
    assert L.is_mover("Acme stock plunges on outlook") and not L.is_mover("Acme raises FY outlook")


def test_prompt_shows_only_the_four_fields():
    it = dict(item_id="x:1", ticker="ACME", session="2026-08-06", supplier="benzinga",
              received_ts="2026-08-06T12:00:00+00:00", headline="H", summary="S", text="T")
    b = L.request_body(it)
    assert b["messages"][1]["content"] == "Ticker: ACME\nHeadline: H\nSummary: S\nText: T"
    assert b["messages"][0]["content"] == L.SYSTEM
    dump = json.dumps(b)
    assert "2026" not in dump and "benzinga" not in dump and "x:1" not in dump
    assert b["temperature"] == 0.0 and b["max_tokens"] == 100
    assert b["chat_template_kwargs"] == {"enable_thinking": False}
    assert b["response_format"]["json_schema"]["schema"]["properties"]["event_type"]["enum"] == L.EVENT_TYPES
    assert len(L.EVENT_TYPES) == 22
    for e in L.EVENT_TYPES:
        assert f"\n{e}: " in L.SYSTEM


GOOD = '{"event_type": "contract_win", "about_company": true, "new_information": true}'


@pytest.mark.parametrize("text", [
    "", "not json", "[1]", '{"event_type": "contract_win"}',
    '{"event_type": "nonsense", "about_company": true, "new_information": true}',
    '{"event_type": "contract_win", "about_company": "yes", "new_information": true}',
    '{"event_type": "contract_win", "about_company": true, "new_information": true, "extra": 1}',
    '{"event_type": "invalid", "about_company": true, "new_information": true}',
])
def test_validate_rejects(text):
    assert L.validate(text) is None


def test_validate_accepts():
    assert L.validate(GOOD) == dict(event_type="contract_win", about_company=True, new_information=True)


def test_retry_once_then_invalid():
    it = dict(item_id="x:1")
    calls = []

    def post(replies):
        def f(item):
            calls.append(item["item_id"])
            return replies.pop(0)
        return f
    r = L.label_one(it, post([GOOD]))
    assert r["event_type"] == "contract_win" and r["attempts"] == 1 and len(calls) == 1
    calls.clear()
    r = L.label_one(it, post(["garbage", GOOD]))
    assert r["event_type"] == "contract_win" and r["attempts"] == 2 and len(calls) == 2
    calls.clear()
    r = L.label_one(it, post(["garbage", "more garbage", GOOD]))
    assert r["event_type"] == "invalid" and r["about_company"] is None and len(calls) == 2


def test_server_gone_is_not_stored():
    def post(item):
        raise L.ServerGone("down")
    with pytest.raises(L.ServerGone):
        L.label_one(dict(item_id="x:1"), post)


@pytest.mark.parametrize("ts,want", [
    ("2026-12-07 21:00", True), ("2026-12-08 07:59", True), ("2026-12-08 08:00", False),
    ("2026-12-08 15:59", False), ("2026-12-08 16:00", True), ("2026-12-11 12:00", False),
    ("2026-12-12 12:00", True), ("2026-12-13 12:00", True), ("2026-12-14 07:00", True),
    ("2026-12-14 09:00", False),
])
def test_window(ts, want):
    assert L.in_window(datetime.strptime(ts, "%Y-%m-%d %H:%M").replace(tzinfo=CT)) is want


def test_finish_time_skips_the_closed_hours():
    start = datetime(2026, 12, 8, 6, 0, tzinfo=CT)                    # Tuesday 06:00
    assert L.finish_time(start, 1.0) == datetime(2026, 12, 8, 7, 0, tzinfo=CT)
    assert L.finish_time(start, 3.0) == datetime(2026, 12, 8, 17, 0, tzinfo=CT)   # 2 h, pause, 1 h


def test_agents_active_reads_systemctl():
    class R:
        stdout = "inactive\nactive\ninactive\nactivating\ninactive\nfailed\ninactive\n"
    assert L.agents_active(lambda *a: R) == ["a4-late", "a6-nightly"]
    assert L.AGENTS == ["a4-premarket", "a4-late", "a5-thematic", "a6-nightly", "a6-eod", "a7-eod", "a9-review"]


def test_no_price_file_is_imported_or_named():
    src = PATH.read_text()
    tree = ast.parse(src)
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            mods.add((n.module or "").split(".")[0])
    assert not mods & {"pandas", "numpy", "pickle", "newsm", "newsl_members", "newsl", "news_study"}
    strings = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
               and n.value != ast.get_docstring(tree)]
    for s in strings:
        for bad in ("daily.pkl", "/combo", "m30", ".pkl", "assets.json", "bars"):
            assert bad not in s, (bad, s[:80])


def test_no_price_file_is_opened(monkeypatch, tmp_path):
    """Run the selection and a labelling pass with every open() recorded."""
    opened = []
    real = builtins.open

    def spy(file, *a, **k):
        opened.append(str(file))
        return real(file, *a, **k)
    mem = tmp_path / "members.csv"
    mem.write_text("ticker,session\nACME,2026-08-06\nSPY,2026-08-05\nSPY,2026-08-06\n")
    monkeypatch.setattr(builtins, "open", spy)
    pairs, sessions = L.load_members(str(mem))
    items, _ = L.select([row(1, "2026-08-06 08:00:00", ["ACME"])], pairs, sessions)
    r = L.label_one(items[0], lambda it: GOOD)
    assert r["event_type"] == "contract_win"
    assert opened == [str(mem)]


def test_dated_permission_opens_one_day_only(monkeypatch):
    def at(ts):
        return L.in_window(datetime.strptime(ts, "%Y-%m-%d %H:%M").replace(tzinfo=CT))
    assert at("2026-12-08 10:00") is False
    monkeypatch.setenv("NEWSL_EARLY_DATE", "2026-12-08")
    assert at("2026-12-08 10:00") is True and at("2026-12-08 08:00") is True
    assert at("2026-12-09 10:00") is False and at("2026-12-07 10:00") is False
    assert at("2026-12-09 07:00") is True
