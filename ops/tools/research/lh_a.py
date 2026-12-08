"""Long horizon research, part 2: study A, portfolios on improving reported figures
(spec docs/design_long-horizon-data-and-fundamentals-spec-2026-12-08.md, sections 5 to 9).

  lh_a.py sectors            today's sector labels from journal.sectors (read only) -> sectors.json
  lh_a.py study PASSED.json  the 15 cells and three references -> tables.md, verdicts.md, lists.md, PASSED.json

Runs only after the data gate has passed (gate.json). THE LOCK: no formation day, mark or return
in 2025 or later; the store itself holds no bar after 2024-12-31.
"""
from __future__ import annotations

import json
import math
import os
import pickle
import sys
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lh_build as B  # noqa: E402

ROOT = B.ROOT
HOLDS = (3, 6, 12)
COST = 0.001
TRAIN = ("2016-04", "2021-12")
VALID = ("2022-01", "2024-12")
LIST_DAYS = ("2017-06", "2019-06", "2021-06", "2023-06")
# The return of December 2024 needs the open of the first session of January 2025, which is locked.
# The spec gives no rule for it. Ian decided on 2026-12-08 ("use your recommendations for all three"):
# "close" = that month is marked at the close of 2024-12-31. (None = the study refuses to run;
# "drop" = validation would end with November 2024.)
FINAL_MONTH = "close"


# ------------------------------------------------------------------ marks

def month_firsts(sessions: list[str]) -> list[str]:
    """The first session of each month from 2016-04 to 2024-12."""
    first = {}
    for d in sessions:
        first.setdefault(d[:7], d)
    return [d for m, d in sorted(first.items()) if "2016-04" <= m <= "2024-12"]


def build_marks(df: pd.DataFrame, final_month: str | None):
    """-> (months, marks, entry_ok). months[i] is a calendar month 'YYYY-MM'; marks has one row more than
    months: row i is the value mark at the first session open of months[i], row i+1 ends that month.
    A mark is the dividend adjusted open of that session, or, when the company has no bar that day
    (halted, or gone: spec 3.5), its last adjusted close before it."""
    assert df.d.max() < B.LOCK, "locked bars in the store"
    x = df[df.cik != 0]
    spy = df[df.cik == 0].set_index("d")
    sessions = sorted(spy.index)
    firsts = month_firsts(sessions)
    ao = x.pivot(index="d", columns="cik", values="ao").reindex(sessions)
    ac = x.pivot(index="d", columns="cik", values="ac").reindex(sessions).ffill()
    ao[0], ac[0] = spy.ao.reindex(sessions), spy.ac.reindex(sessions)
    prev = ac.shift(1)
    marks = ao.loc[firsts].where(ao.loc[firsts].notna(), prev.loc[firsts])
    entry_ok = ao.loc[firsts].notna()
    months = [d[:7] for d in firsts]
    if final_month == "close":
        last = ac.loc[[sessions[-1]]]; last.index = ["2024-12-31 close"]
        marks = pd.concat([marks, last])
    elif final_month == "drop":
        months = months[:-1]
    else:
        raise SystemExit("FINAL_MONTH is not decided: December 2024 cannot be measured as the spec is written")
    assert all(m < "2025-01" for m in months)
    return months, marks, entry_ok


# ------------------------------------------------------------------ cohorts and cells

def top_tenth(values: dict[int, float], bottom: bool = False) -> list[int]:
    n = len(values)
    k = int(n / 10 + 0.5)
    order = sorted(values, key=lambda c: (values[c] if bottom else -values[c], c))
    return order[:k]


def cohort_returns(members: list[int], j: int, hold: int, M: np.ndarray, col: dict[int, int]) -> list[tuple[int, float]]:
    """Equal weight at entry (mark row j), then held untouched. -> [(month index, return)] for each month of
    the hold that the marks cover. The cost is charged once, in the first month."""
    cols = [col[c] for c in members]
    if not cols:
        return []
    base = M[j, cols]
    out, prev = [], 1.0
    for k in range(1, hold + 1):
        if j + k >= M.shape[0]:
            break
        v = float(np.mean(M[j + k, cols] / base))
        out.append((j + k - 1, v / prev - 1 - (COST if k == 1 else 0.0)))
        prev = v
    return out


def cell_series(cohorts: dict[int, list[int]], hold: int, M: np.ndarray, col: dict[int, int], n_months: int):
    """cohorts: entry row j -> members. -> (monthly return, companies held, share replaced), by month index."""
    rets, held = defaultdict(list), defaultdict(list)
    for j, members in cohorts.items():
        for m, r in cohort_returns(members, j, hold, M, col):
            rets[m].append(r); held[m].append(members)
    ret = np.array([np.mean(rets[m]) if rets[m] else np.nan for m in range(n_months)])
    count = np.array([len(set().union(*map(set, held[m]))) if held[m] else 0 for m in range(n_months)])
    weights = []
    for m in range(n_months):
        w = Counter()
        for mem in held[m]:
            for c in mem:
                w[c] += 1 / (len(held[m]) * len(mem))
        weights.append(w)
    repl = np.array([np.nan] + [0.5 * sum(abs(weights[m][c] - weights[m - 1][c]) for c in set(weights[m]) | set(weights[m - 1]))
                               if weights[m] and weights[m - 1] else np.nan for m in range(1, n_months)])
    return ret, count, repl


def momentum_values(df: pd.DataFrame, days: list[str], sessions: list[str]) -> dict[str, dict[int, float]]:
    """Formation day -> cik -> adjusted close one month before divided by that twelve months before, minus 1
    (both taken at the last session of those months; the company's last close up to that session)."""
    last = {}
    for d in sessions:
        last[d[:7]] = d
    ends = [last[m] for m in sorted(last)]
    ac = df[df.cik != 0].pivot(index="d", columns="cik", values="ac").reindex(sessions).ffill().loc[ends]
    out = {}
    for d in days:
        i = ends.index(d)
        if i < 12:
            out[d] = {}; continue
        r = (ac.iloc[i - 1] / ac.iloc[i - 12] - 1).dropna()
        out[d] = r.to_dict()
    return out


# ------------------------------------------------------------------ statistics and pass marks

def span(months: list[str], a: str, z: str) -> np.ndarray:
    return np.array([a <= m <= z for m in months])


def stats(r: np.ndarray) -> dict:
    r = r[~np.isnan(r)]
    if len(r) == 0:
        return dict(n=0)
    curve = np.cumprod(1 + r)
    peak = np.maximum.accumulate(np.concatenate([[1.0], curve]))[1:]
    return dict(n=len(r), mean=float(r.mean()), median=float(np.median(r)), yearly=float(curve[-1] ** (12 / len(r)) - 1),
                worst=float(r.min()), fall=float((curve / peak - 1).min()))


def versus(r: np.ndarray, ref: np.ndarray) -> dict:
    ok = ~np.isnan(r) & ~np.isnan(ref)
    d = r[ok] - ref[ok]
    if len(d) < 2:
        return dict(n=len(d), mean=float("nan"), t=float("nan"), share=float("nan"))
    sd = d.std(ddof=1)
    return dict(n=len(d), mean=float(d.mean()), t=float(d.mean() / (sd / math.sqrt(len(d)))) if sd > 0 else float("nan"),
                share=float((d > 0).mean()))


def pass_lines(months, cell, count, ex_mom, spy, uni) -> list[tuple[str, bool]]:
    tr, va = span(months, *TRAIN), span(months, *VALID)
    mean = lambda x, s: float(np.nanmean(x[s]))
    vu_tr, vu_va = versus(cell[tr], uni[tr]), versus(cell[va], uni[va])
    lines = [
        ("1 at least 50 companies on average, train and validation", count[tr].mean() >= 50 and count[va].mean() >= 50),
        ("2 train: mean above SPY and above the universe", mean(cell, tr) > mean(spy, tr) and mean(cell, tr) > mean(uni, tr)),
        ("3 train: t of 2.0 or more against the universe", vu_tr["t"] >= 2.0),
        ("4 train: beats the universe in 55 percent of months or more", vu_tr["share"] >= 0.55),
        ("5 validation: mean above SPY and above the universe", mean(cell, va) > mean(spy, va) and mean(cell, va) > mean(uni, va)),
        ("6 validation: beats the universe in more than half the months", vu_va["share"] > 0.5),
        ("7 without the momentum names, lines 2 and 5 still hold",
         mean(ex_mom, tr) > mean(spy, tr) and mean(ex_mom, tr) > mean(uni, tr)
         and mean(ex_mom, va) > mean(spy, va) and mean(ex_mom, va) > mean(uni, va)),
    ]
    return [(name, bool(v)) for name, v in lines]


# ------------------------------------------------------------------ the study

def pct(x, d=2):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:+.{d}f}"


def sectors_stage():
    import psycopg
    conn = psycopg.connect(os.environ["PIPELINE_DSN"], options="-c default_transaction_read_only=on")
    rows = conn.execute("select ticker, sector from journal.sectors where sector is not null").fetchall()
    json.dump(dict(rows), open(f"{ROOT}/sectors.json", "w"))
    print("sectors", len(rows))


def study_stage(passed_path: str):
    gate = json.load(open(f"{ROOT}/gate.json"))
    if not gate["ok"]:
        raise SystemExit("the data gate did not pass: no return is computed")
    df = B.load_store()
    quarters = pickle.load(open(B.QUARTERS_PKL, "rb"))
    sessions = sorted(df[df.cik == 0].d.unique())
    days = B.formation_days(sessions)
    assert days[-1] < B.LOCK
    months, marks, entry_ok = build_marks(df, FINAL_MONTH)
    col = {c: i for i, c in enumerate(marks.columns)}
    M = marks.to_numpy()
    nm = len(months)
    row_of = {m: i for i, m in enumerate(months)}
    liq = B.liquid_on(df, days)
    sig = B.signal_table(quarters, liq)
    mom = momentum_values(df, days, sessions)
    sym = df[df.cik != 0].groupby("cik").sym.first().to_dict()
    sectors = json.load(open(f"{ROOT}/sectors.json")) if os.path.exists(f"{ROOT}/sectors.json") else {}

    def entry_row(day):                       # the month after the formation day
        y, m = int(day[:4]), int(day[5:7])
        return row_of.get(f"{y + (m == 12)}-{m % 12 + 1:02d}")

    def buyable(ciks, j):
        ok = entry_ok.iloc[j]
        return [c for c in ciks if c in col and bool(ok[c]) and M[j, col[c]] > 0]

    groups = defaultdict(dict)                # name -> entry row -> members
    picks = {}                                # (signal, day) -> ranked list with values
    for day in days:
        j = entry_row(day)
        if j is None:
            continue
        rows = sig[day]
        liquid = liq.get(day, set())
        m_vals = {c: v for c, v in mom[day].items() if c in liquid}
        mset = set(top_tenth(m_vals))
        groups["MOM"][j] = buyable(sorted(mset), j)
        groups["SPY"][j] = [0]
        groups["UNI"][j] = buyable(sorted(rows), j)
        for s in B.SIGNALS:
            vals = {c: r[s] for c, r in rows.items() if s in r}
            top = top_tenth(vals)
            groups[s][j] = buyable(top, j)
            groups[s + "_exmom"][j] = buyable([c for c in top if c not in mset], j)
            groups[s + "_bottom"][j] = buyable(top_tenth(vals, bottom=True), j)
            picks[(s, day)] = [(c, vals[c]) for c in sorted(vals, key=lambda c: (-vals[c], c))]

    T = ["## Study A tables", "",
         f"Months {months[0]} to {months[-1]}. Train {TRAIN[0]} to {TRAIN[1]}, validation {VALID[0]} to {VALID[1]}. "
         f"Returns in percent a month unless said otherwise, after the cost of 0.10 percent charged in a position's first month.", ""]
    V = ["## Verdicts", ""]
    passed = []
    tr, va = span(months, *TRAIN), span(months, *VALID)
    years = sorted({m[:4] for m in months})

    def block(name, r, count, repl, spy_h, uni, extra=None):
        L = [f"### {name}", "", "| | Train | Validation | All |", "|---|---|---|---|"]
        parts = [(tr, "t"), (va, "v"), (np.ones(nm, bool), "a")]
        st = [stats(r[s]) for s, _ in parts]
        vs_spy = [versus(r[s], spy_h[s]) for s, _ in parts]
        vs_uni = [versus(r[s], uni[s]) for s, _ in parts] if uni is not None else None
        row = lambda label, f: L.append(f"| {label} | " + " | ".join(f(i) for i in range(3)) + " |")
        row("Months", lambda i: str(st[i]["n"]))
        row("Average number of companies", lambda i: f"{count[parts[i][0]].mean():.0f}")
        row("Mean monthly return", lambda i: pct(st[i]["mean"]))
        row("Median monthly return", lambda i: pct(st[i]["median"]))
        row("Yearly return", lambda i: pct(st[i]["yearly"], 1))
        row("Mean monthly, against SPY", lambda i: pct(vs_spy[i]["mean"]))
        row("t against SPY", lambda i: f"{vs_spy[i]['t']:.2f}")
        row("Share of months beating SPY", lambda i: pct(vs_spy[i]["share"], 0).lstrip("+"))
        if vs_uni:
            row("Mean monthly, against the universe", lambda i: pct(vs_uni[i]["mean"]))
            row("t against the universe", lambda i: f"{vs_uni[i]['t']:.2f}")
            row("Share of months beating the universe", lambda i: pct(vs_uni[i]["share"], 0).lstrip("+"))
        row("Worst month", lambda i: pct(st[i]["worst"], 1))
        row("Deepest fall from a peak", lambda i: pct(st[i]["fall"], 1))
        row("Share of the portfolio replaced each month", lambda i: pct(float(np.nanmean(repl[parts[i][0]])), 0).lstrip("+"))
        L += ["", "By calendar year, percent for the year: " + ", ".join(
            f"{y} {pct(float(np.prod(1 + r[[m[:4] == y for m in months]][~np.isnan(r[[m[:4] == y for m in months]])]) - 1), 1)}"
            for y in years), ""]
        if extra:
            L += extra + [""]
        return L

    for h in HOLDS:
        uni, uni_n, uni_rp = cell_series(groups["UNI"], h, M, col, nm)
        momr, mom_n, mom_rp = cell_series(groups["MOM"], h, M, col, nm)
        spy_h, _, _ = cell_series(groups["SPY"], h, M, col, nm)       # built the same way: cohorts of one name, cost included
        T += [f"## Hold {h} months", ""]
        T += block(f"Reference: SPY, hold {h}", spy_h, np.ones(nm), np.full(nm, 1 / h), spy_h, None)
        T += block(f"Reference: universe, hold {h}", uni, uni_n, uni_rp, spy_h, None)
        T += block(f"Reference: momentum control, hold {h}", momr, mom_n, mom_rp, spy_h, uni)
        for s in B.SIGNALS:
            r, n, rp = cell_series(groups[s], h, M, col, nm)
            ex, _, _ = cell_series(groups[s + "_exmom"], h, M, col, nm)
            bot, _, _ = cell_series(groups[s + "_bottom"], h, M, col, nm)
            lines = pass_lines(months, r, n, ex, spy_h, uni)
            ok = all(v for _, v in lines)
            over = np.mean([len(set(groups[s][j]) - set(groups[s + "_exmom"][j])) / len(groups[s][j])
                            for j in groups[s] if groups[s][j]])
            mix = Counter(sectors.get(sym.get(c), "no label") for j in groups[s] for c in groups[s][j])
            tot = sum(mix.values())
            extra = ["For information. Bottom tenth, mean monthly: train " + pct(float(np.nanmean(bot[tr]))) + ", validation "
                     + pct(float(np.nanmean(bot[va]))) + ". Without the momentum names, mean monthly: train "
                     + pct(float(np.nanmean(ex[tr]))) + ", validation " + pct(float(np.nanmean(ex[va])))
                     + f". Share of the picks that are also in the momentum control: {100 * over:.0f} percent.",
                     "Sector mix of the picks (today's labels): " + ", ".join(f"{k} {100 * v / tot:.0f}" for k, v in mix.most_common()) + ".",
                     "Pass lines: " + "; ".join(f"{name}: {'yes' if v else 'NO'}" for name, v in lines) + "."]
            T += block(f"Cell {s}, hold {h}", r, n, rp, spy_h, uni, extra)
            failed = [name.split(" ")[0] for name, v in lines if not v]
            V.append(f"* **{s}, hold {h} months: {'PASSES' if ok else 'fails'}.** Train {pct(float(np.nanmean(r[tr])))} a month "
                     f"(universe {pct(float(np.nanmean(uni[tr])))}, SPY {pct(float(np.nanmean(spy_h[tr])))}), t against the universe "
                     f"{versus(r[tr], uni[tr])['t']:.2f}; validation {pct(float(np.nanmean(r[va])))} "
                     f"(universe {pct(float(np.nanmean(uni[va])))}, SPY {pct(float(np.nanmean(spy_h[va])))})."
                     + ("" if ok else f" Lines failed: {', '.join(failed)}."))
            if ok:
                passed.append(dict(signal=s, hold=h))

    Ls = ["## What the rule picks: S5, the 20 highest ranked companies", ""]
    for ym in LIST_DAYS:
        day = next(d for d in days if d[:7] == ym)
        Ls += [f"### Formation day {day}", "", "| Rank | Ticker | S5 | S1 | S3 | S4 |", "|---|---|---|---|---|---|"]
        for k, (c, v) in enumerate(picks[("S5", day)][:20], 1):
            r = sig[day][c]
            Ls.append(f"| {k} | {sym.get(c, c)} | {v:.3f} | {r['S1']:+.3f} | {r['S3']:+.3f} | {r['S4']:+.2f} |")
        Ls.append("")
    open(f"{ROOT}/tables.md", "w").write("\n".join(T))
    open(f"{ROOT}/verdicts.md", "w").write("\n".join(V) + "\n")
    open(f"{ROOT}/lists.md", "w").write("\n".join(Ls))
    json.dump(dict(study="long horizon study A", spec="docs/design_long-horizon-data-and-fundamentals-spec-2026-12-08.md",
                   cells=15, final_month_rule=FINAL_MONTH, passed=passed), open(passed_path, "w"), indent=1)
    print(f"STUDY DONE passed {len(passed)} of 15")


if __name__ == "__main__":
    if sys.argv[1] == "sectors":
        sectors_stage()
    else:
        study_stage(sys.argv[2])
