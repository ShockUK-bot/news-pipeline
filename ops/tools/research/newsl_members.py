#!/usr/bin/env python3
"""Study L, step 0: the membership list (spec docs/design_news-labels-spec-2026-12-07.md, section 2.4).

The only step before the label freeze that reads the daily price file. It writes
(ticker, session) pairs for every liquid ticker on every session, and nothing else:
no price, no volume, no return. The labelling script reads this list and no price file.

Liquid: previous close 5 dollars or more and 20 day average dollar volume 25 million
or more, point in time (the average ends on the previous session).

Usage: newsl_members.py OUT.csv
"""
import sys

import pandas as pd

DAILY = "/home/trader/research/combo/daily.pkl"
FIRST, LAST = "2026-07-27", "2026-11-27"     # one week before the first session D, for the calendar


def members(d, first=FIRST, last=LAST):
    """d: frame with sym, d, c, v. Returns sorted list of (ticker, 'YYYY-MM-DD')."""
    d = d.sort_values(["sym", "d"]).reset_index(drop=True)
    dv = d.c * d.v
    adv = dv.groupby(d.sym, sort=False).transform(lambda s: s.shift(1).rolling(20).mean())
    pc = d.groupby("sym", sort=False)["c"].shift(1)
    day = pd.to_datetime(d.d).dt.strftime("%Y-%m-%d")
    keep = (pc >= 5) & (adv >= 25e6) & (day >= first) & (day <= last)
    return sorted(zip(d.sym[keep].tolist(), day[keep].tolist()))


def main(out):
    m = members(pd.read_pickle(DAILY))
    with open(out, "w") as f:
        f.write("ticker,session\n")
        for s, x in m:
            f.write(f"{s},{x}\n")
    sess = sorted({x for _, x in m})
    print(f"pairs {len(m):,}, tickers {len({s for s, _ in m}):,}, sessions {len(sess)} ({sess[0]} to {sess[-1]})")


if __name__ == "__main__":
    main(sys.argv[1])
