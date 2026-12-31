"""Simple ideas on the seen data. EXPLORATION ONLY. Same bar as the signal study, fixed before the first run.

python research/run_ideas.py
17 ideas x NQ and ES, 2010-06-06 .. 2024-08-08, repeated on 2024-08-09 .. 2026-04-14. Data from 2026-04-15 on is not read.
Worth a follow-up only if |t| passes the Bonferroni line in both markets, the sign agrees in both halves and net > 0 in both.
"""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import NormalDist

import pandas as pd

import run_preregistered as pre
from mmxm import bars, ideas, strategy

OUT = Path(__file__).resolve().parent / "data"


def study(symbol):
    lo, mid, hi = (pd.Timestamp(t) for t in (*pre.UNSEEN, pre.SEEN[1]))
    df = bars.load(OUT / f"{symbol.lower()}_1m.parquet")
    df = bars.clean(df[df.index < hi.tz_localize(bars.NY)], None)[0]
    p = getattr(strategy, symbol)
    cost = 2 * p.commission / p.pointValue + 2 * p.slippage * p.tick
    d = ideas.sessions(df)
    old = d[d.index < mid]
    half = old.index[len(old) // 2]
    main, late = ideas.trades(old, df), ideas.trades(d, df)
    rows = []
    for name, t in main.items():
        r = ideas.measure(t, d.atr, cost)
        a, b = ideas.measure(t[t.index < half], d.atr, cost), ideas.measure(t[t.index >= half], d.atr, cost)
        z = late[name]
        z = ideas.measure(z[z.index >= mid], d.atr, cost)
        rows.append(dict(symbol=symbol, idea=name, **r, first=a["excess"], second=b["excess"], cost=(cost / d.atr[old.index]).mean(),
                         late_n=z["n"], late=z["excess"], late_t=z["t"], late_net=z["net"]))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    with ProcessPoolExecutor(2) as ex:
        r = pd.concat(ex.map(study, ("NQ", "ES")))
    r.to_csv(OUT / "ideas.csv", index=False)
    line = NormalDist().inv_cdf(1 - 0.025 / len(r))
    print(f"{len(r)} tests, line |t| > {line:.2f}")
    print(r.round(3).to_string(index=False))
