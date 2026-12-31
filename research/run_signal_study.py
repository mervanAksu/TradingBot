"""What does price do after each MMXM signal on its own? EXPLORATION ONLY: all of this period has been seen.

python research/run_signal_study.py NQ 60 [--later]
Fixed before the first run: signals as in the strategy defaults, entry at the next bar's open, horizons 1h / 4h / 15:55 of the session,
2010-06-06 .. 2024-08-08 for the study, --later = 2024-08-09 .. 2026-04-14 as a repeat. Data from 2026-04-15 on is not read.
Worth a follow-up only if |t| passes the Bonferroni line for all tests together, the sign agrees in both markets and both halves, and net > 0.
"""
import argparse
from pathlib import Path

import pandas as pd

import run_preregistered as pre
from mmxm import bars, events, strategy

OUT = Path(__file__).resolve().parent / "data"


def study(symbol, tf, period):
    pre.TF = tf
    df, oth, fine = pre.load(symbol, period)
    p = getattr(strategy, symbol)
    cost = 2 * p.commission / p.pointValue + 2 * p.slippage * p.tick
    fw, cat = events.forward(df, fine, tf), events.catalogue(df, oth, tf, p)
    mid = len(df) // 2
    rows = []
    for name, ev in cat.items():
        full = events.measure(fw, ev, cost)
        a, b = (events.measure(fw, [e for e in ev if (e[0] < mid) == first], cost) for first in (True, False))
        for h, r in full.items():
            rows.append(dict(symbol=symbol, tf=tf, signal=name, horizon=h, **r, first=a.get(h, {}).get("excess"), second=b.get(h, {}).get("excess")))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("symbol", choices=["NQ", "ES"])
    a.add_argument("tf", type=int)
    a.add_argument("--later", action="store_true")
    x = a.parse_args()
    r = study(x.symbol, x.tf, pre.SEEN if x.later else pre.UNSEEN)
    r.to_csv(OUT / f"signals_{x.symbol}_{x.tf}{'_later' if x.later else ''}.csv", index=False)
    print(r.round(3).to_string(index=False))
