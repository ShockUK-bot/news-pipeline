"""Movers and news timing study (ops/tools/research/newsm.py): headline
patterns, class rule, part 2 against a slow bar by bar simulation."""
import importlib.util, pathlib
import numpy as np, pandas as pd, pytest

_p = pathlib.Path(__file__).resolve().parents[2] / "ops" / "tools" / "research" / "newsm.py"
_s = importlib.util.spec_from_file_location("newsm", _p)
nm = importlib.util.module_from_spec(_s); _s.loader.exec_module(nm)

MOVERS = [
    "Why Tesla Shares Are Trading Higher Today",
    "Nvidia Stock Is Trading Lower Tuesday: What's Going On?",
    "Shares of several chip makers are falling amid tariff worries",
    "Why Is Palantir Stock Is Sliding",
    "What's Going On With AMD Stock Today?",
    "What's Happening With Rivian Shares",
    "Top Movers In Wednesday's Pre-Market Session",
    "12 Health Care Stocks Moving In Friday's After-Market Session",
    "Biggest Gainers Of The Morning",
    "Dow Losers Include Boeing And Nike",
    "Crude Oil Moving Higher; Energy Names Follow",
    "Micron Trading Lower After Peer Results",
    "5 Stocks To Watch For December 1",
    "Stocks Moving In The Afternoon Session",
    "Apple Hits New High As Rally Extends",
    "Carvana Sets New 52-Week High",
    "Stocks That Hit 52 Week Lows On Thursday",
    "Why Coinbase Shares Are Jumping",
]
REAL = [
    "Acme Q3 EPS $1.02 Beats $0.95 Estimate, Sales $2.1B Beat $2.0B Estimate",
    "Acme Raises FY26 Guidance",
    "FDA Approves Acme's Lead Drug For Adults",
    "Acme To Be Acquired By Globex For $45 Per Share In Cash",
    "Morgan Stanley Maintains Overweight On Acme, Raises Price Target To $120",
    "Acme Announces $500M Public Offering Of Common Stock",
    "Acme Wins $1.2B Contract From US Army",
    "Acme CEO To Step Down; CFO Named Interim Chief",
    "Acme Announces $2B Share Repurchase Program",
    "Acme Reports Topline Results From Phase 3 Trial",
    "Acme Files For Chapter 11 Protection",
    "Short Seller Report Targets Acme, Alleging Accounting Irregularities",
]


def test_mover_patterns_on_thirty_headlines():
    assert len(MOVERS) + len(REAL) == 30
    for h in MOVERS:
        assert nm.is_mover(h), h
    for h in REAL:
        assert not nm.is_mover(h), h
    assert not nm.is_mover(None) and not nm.is_mover("")


def test_class_rule():
    op, mv = 100, 160                      # open at 100, move bar starts at 160
    assert nm.day_class(50, True, True, op, mv) == "A"
    assert nm.day_class(100, False, True, op, mv) == "B"     # at the open is in the session
    assert nm.day_class(159, False, True, op, mv) == "B"
    assert nm.day_class(160, False, True, op, mv) == "C"     # at the start of the move bar is after
    assert nm.day_class(400, True, True, op, mv) == "C"
    assert nm.day_class(None, True, True, op, mv) == "D"
    assert nm.day_class(None, False, False, op, mv) == "E"
    # a move bar at the open leaves no room for class B
    assert nm.day_class(100, False, True, 100, 100) == "C"


def test_move_bar():
    assert nm.move_bar([100.5, 102, 103.1, 106], 100, 106) == 2
    assert nm.move_bar([99, 98, 96.9, 94], 100, 94) == 2
    assert nm.move_bar([104, 101, 106], 100, 106) == 0       # the gap already held half the move
    assert nm.move_bar([100, 100.1, 100.2], 100, 106) == 2   # move in the closing print: last bar
    assert nm.move_bar([103, 99, 94], 100, 94) == 2          # wrong direction does not count


def test_period_and_tier():
    assert nm.period("2026-08-03") == "D" and nm.period("2026-10-30") == "D"
    assert nm.period("2026-11-02") == "C" and nm.period("2026-11-27") == "C"
    assert nm.period("2026-07-31") is None and nm.period("2026-11-30") is None and nm.period("2026-11-01") is None
    assert nm.tier(30e6) == "25-100M" and nm.tier(100e6) == "100M-1B" and nm.tier(2e9) == ">1B"


def _world(seed=7, nsess=14, early=None):
    """Random bars for one name on sessions around the discovery start."""
    rng = np.random.default_rng(seed)
    days = [d.strftime("%Y-%m-%d") for d in pd.bdate_range("2026-07-28", periods=nsess)]
    hms = list(range(570, 960, 30))
    si, hm, o, h, l, c = [], [], [], [], [], []
    px, elig, spy_open = 50.0, {}, {}
    for s, day in enumerate(days):
        elig[s] = px
        for m in hms:
            if early and day == early and m >= 13 * 60:
                continue
            if rng.random() < 0.04 and m not in (570, 930):
                continue                                    # a missing bar
            op = px * (1 + rng.normal(0, 0.004)); cl = op * (1 + rng.normal(0, 0.03))
            si.append(s); hm.append(m); o.append(op); c.append(cl)
            h.append(max(op, cl) * (1 + abs(rng.normal(0, 0.01)))); l.append(min(op, cl) * (1 - abs(rng.normal(0, 0.01))))
            px = cl
        for m in hms:
            spy_open[(s, m)] = 700 * (1 + 0.001 * s + 0.00001 * m)
    sb = dict(si=np.array(si), hm=np.array(hm), o=np.array(o), h=np.array(h), l=np.array(l), c=np.array(c))
    return sb, elig, days, spy_open


def _slow(sb, elig, days, spy_open):
    """Bar by bar reference, written without the fast code's index tricks."""
    bars = list(zip(sb["si"], sb["hm"], sb["o"], sb["h"], sb["l"], sb["c"]))
    out = []
    for s in sorted(elig):
        if nm.period(days[s]) is None:
            continue
        todays = [b for b in bars if b[0] == s]
        sig = None
        for i, b in enumerate(todays):
            if 600 <= b[1] + 30 <= 900 and abs(b[5] / elig[s] - 1) >= 0.04:
                sig = i; break
        if sig is None:
            continue
        rec = dict(si=s, dirn=1 if todays[sig][5] > elig[s] else -1, sig_hm=todays[sig][1])
        if sig + 1 >= len(todays):
            rec["drop"] = True; out.append(rec); continue
        e = todays[sig + 1]; rec["entry"] = e[2]; t_entry = (s, e[1])
        close_hm = nm.session_close_hm(days[s])
        last = [b for b in todays if b[1] == 930 and b[1] > e[1] and 930 < close_hm]
        if last:
            path = [b for b in todays if e[1] <= b[1] < 930]
            rec.update(ret_day=last[0][2] / e[2] - 1, spy_day=spy_open[(s, 930)] / spy_open[t_entry] - 1,
                       lo_day=min(b[4] for b in path) / e[2] - 1, hi_day=max(b[3] for b in path) / e[2] - 1)
        if s + 5 < len(days) and days[s + 5] <= nm.LAST_BAR_DAY:
            x = [b for b in bars if b[0] == s + 5 and b[1] == 570]
            if x:
                path = [b for b in bars if (b[0], b[1]) >= t_entry and (b[0], b[1]) < (s + 5, 570)]
                rec.update(ret_5d=x[0][2] / e[2] - 1, spy_5d=spy_open[(s + 5, 570)] / spy_open[t_entry] - 1,
                           lo_5d=min(b[4] for b in path) / e[2] - 1, hi_5d=max(b[3] for b in path) / e[2] - 1)
        out.append(rec)
    return out


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5, 6])
def test_part2_matches_slow_simulation(seed):
    sb, elig, days, spy_open = _world(seed)
    fast, slow = nm.trades_for_name(sb, elig, days, spy_open), _slow(sb, elig, days, spy_open)
    assert len(fast) == len(slow) and len(fast) >= 3
    for f, s in zip(fast, slow):
        assert f["si"] == s["si"] and f["dirn"] == s["dirn"] and f["sig_hm"] == s["sig_hm"]
        assert ("drop" in f) == ("drop" in s)
        for k in ("entry", "ret_day", "spy_day", "lo_day", "hi_day", "ret_5d", "spy_5d", "lo_5d", "hi_5d"):
            assert (k in f) == (k in s), k
            if k in f:
                assert f[k] == pytest.approx(s[k], rel=1e-12), k


def test_no_bar_after_the_exit_is_read():
    sb, elig, days, spy_open = _world(3)
    base = nm.trades_for_name(sb, elig, days, spy_open)
    t = [x for x in base if "ret_5d" in x][0]
    # poison every bar after the 09:30 bar five sessions later, and the rest of the exit bar itself
    bad = {k: v.copy() for k, v in sb.items()}
    after = (bad["si"] > t["si"] + 5) | ((bad["si"] == t["si"] + 5) & (bad["hm"] > 570))
    for k in ("o", "h", "l", "c"):
        bad[k][after] = 1e9
    exit_bar = (bad["si"] == t["si"] + 5) & (bad["hm"] == 570)
    for k in ("h", "l", "c"):
        bad[k][exit_bar] = 1e9
    again = [x for x in nm.trades_for_name(bad, elig, days, spy_open) if x["si"] == t["si"]][0]
    for k in ("entry", "ret_day", "lo_day", "hi_day", "ret_5d", "lo_5d", "hi_5d"):
        assert again[k] == t[k], k
    # the day exit reads nothing after the open of the 15:30 bar
    t = [x for x in base if "ret_day" in x][0]
    bad = {k: v.copy() for k, v in sb.items()}
    m = (bad["si"] == t["si"]) & (bad["hm"] == 930)
    for k in ("h", "l", "c"):
        bad[k][m] = 1e9
    again = [x for x in nm.trades_for_name(bad, elig, days, spy_open) if x["si"] == t["si"]][0]
    for k in ("ret_day", "lo_day", "hi_day"):
        assert again[k] == t[k], k


def test_no_trade_outside_discovery_and_check():
    sb, elig, days, spy_open = _world(5, nsess=14)
    got = nm.trades_for_name(sb, elig, days, spy_open)
    assert got and all(nm.period(days[x["si"]]) is not None for x in got)
    assert min(days[x["si"]] for x in got) >= "2026-08-03"
    # sessions after the check period give nothing
    late = [d.strftime("%Y-%m-%d") for d in pd.bdate_range("2026-11-30", periods=14)]
    assert nm.trades_for_name(sb, elig, late, spy_open) == []


def test_signal_window_and_previous_close():
    hm = np.array([570, 600, 630, 870, 900, 930])
    pc = 100.0
    assert nm.find_signal(hm, np.array([104, 100, 100, 100, 100, 100.0]), pc) == (0, 1)      # bar ending 10:00
    assert nm.find_signal(hm, np.array([100, 100, 95.9, 100, 100, 100.0]), pc) == (2, -1)
    assert nm.find_signal(hm, np.array([100, 100, 100, 104, 100, 100.0]), pc) == (3, 1)      # bar ending 15:00
    assert nm.find_signal(hm, np.array([100, 100, 100, 100, 110, 110.0]), pc) is None        # ends 15:30 and 16:00
    assert nm.find_signal(hm, np.array([103.9, 100, 100, 100, 100, 100.0]), pc) is None


def test_early_close_day_has_no_day_exit():
    sb, elig, days, spy_open = _world(2, nsess=90, early="2026-11-27")
    got = [x for x in nm.trades_for_name(sb, elig, days, spy_open) if days[x["si"]] == "2026-11-27"]
    assert all("ret_day" not in x for x in got)


def test_cell_sides_and_pass_lines():
    rows = []
    for i in range(400):
        day = f"2026-09-{1 + i % 20:02d}" if i < 300 else f"2026-11-{2 + i % 15:02d}"
        rows.append(dict(sym=f"S{i % 50}", day=day, period="D" if i < 300 else "C", group="N" if i % 2 else "X",
                         dirn=1 if i % 4 < 2 else -1, etb=i % 3 > 0, ret_day=0.02, spy_day=0.005, lo_day=-0.06, hi_day=0.01,
                         ret_5d=np.nan, spy_5d=np.nan, lo_5d=np.nan, hi_5d=np.nan, tier="25-100M", month=day[:7]))
    sig = pd.DataFrame(rows)
    g = nm.cell_frame(sig, "N", "follow", "long", "day")
    assert (g.dirn == 1).all() and g.plain.iloc[0] == pytest.approx(0.019) and g.excess.iloc[0] == pytest.approx(0.014) and g.adverse.all()
    s = nm.cell_frame(sig, "N", "follow", "short", "day")
    assert (s.dirn == -1).all() and s.etb.all() and s.plain.iloc[0] == pytest.approx(-0.021) and s.excess.iloc[0] == pytest.approx(-0.016)
    assert not s.adverse.any()
    f = nm.cell_frame(sig, "X", "fade", "long", "day")
    assert (f.dirn == -1).all() and (f.group == "X").all()
    assert len(nm.cell_frame(sig, "N", "follow", "long", "5d")) == 0
    ok, det = nm.pass_lines(g, nm.cell_frame(sig, "X", "follow", "long", "day"))
    assert ok[0] is False and ok[1] is True and ok[3] is False     # too few trades; equal to the other group
