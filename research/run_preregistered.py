"""The one pre-registered test of needReversal. Rules: backtests/2026-12-31-preregistration-needReversal.md. Do not edit after the run.

python research/run_preregistered.py NQ            the test, 2010-06 .. 2024-08 (never looked at before)
python research/run_preregistered.py NQ --rehearse same code on the period that was already seen (checks the code, not the idea)
"""
import argparse
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from mmxm import bars, random_entry, report, strategy

DATA = Path(__file__).resolve().parent / "data"
TF = 60
UNSEEN = ("2010-06-06", "2024-08-09")
SEEN = ("2024-08-09", "2026-04-15")     # everything after this stays closed
PRIMARY = dict(needReversal=True, minRoomBp=5.5)
NEAR, MAX_DAYS, N_SETS = 365, 200, 20000


def load(symbol, period):
    lo, hi = (pd.Timestamp(t, tz=bars.NY) for t in period)
    out = []
    for s in (symbol, "ES" if symbol == "NQ" else "NQ"):
        df = bars.load(DATA / f"{s.lower()}_1m.parquet")
        out.append(bars.clean(df[(df.index >= lo) & (df.index < hi)], None)[0])
    return bars.resample(out[0], TF), bars.resample(out[1], TF), out[0]


def line(name, trades):
    if not trades:
        return f"  {name:34} no trades"
    x = np.array([t["pnl"] for t in trades])
    loss = -x[x < 0].sum()
    return (f"  {name:34} n {len(x):5}  win {100 * (x > 0).mean():5.1f}%  PF {x[x > 0].sum() / loss if loss else np.inf:5.2f}"
            f"  net $ {x.sum():11,.0f}  $/trade {x.mean():7,.0f}")


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("symbol", choices=["NQ", "ES"])
    a.add_argument("--rehearse", action="store_true")
    x = a.parse_args(argv)
    period = SEEN if x.rehearse else UNSEEN
    df, oth, fine = load(x.symbol, period)
    base = getattr(strategy, x.symbol)
    p = replace(base, **PRIMARY)
    trades, _ = strategy.run(df, oth, TF, p, fine)
    print(f"{x.symbol} {TF}m {period[0]} .. {period[1]} {'REHEARSAL' if x.rehearse else 'PRE-REGISTERED TEST'}  bars {len(df)}")
    r = random_entry.compare(df, TF, p, trades, NEAR, N_SETS, fine=fine, max_days=MAX_DAYS)
    for k, name in (("atr", "PRIMARY  ATR units"), ("usd", "secondary  $/trade")):
        u = r[k]
        print(f"  {name:20} model {u['model']:9.3f}  random {u['random']:9.3f} [{u['lo']:9.3f},{u['hi']:9.3f}]  p={u['p']:.4f}")
    for k, v in report.stats(trades).items():
        print(f"    {k:20} {v}")
    print(" secondary (description only)")
    print(line("primary variant", trades))
    print(line("  long", [t for t in trades if t["dir"] == 1]))
    print(line("  short", [t for t in trades if t["dir"] == -1]))
    mid = df.index[len(df) // 2]
    print(line(f"  before {mid:%Y-%m-%d}", [t for t in trades if t["entry_time"] < mid]))
    print(line(f"  from {mid:%Y-%m-%d}", [t for t in trades if t["entry_time"] >= mid]))
    for name, kw in (("slippage 3 ticks", dict(slippage=3)), ("limits must trade through 1 tick", dict(limitThrough=1)),
                     ("fixed minRoom as in Pine", dict(minRoomBp=0.0)), ("v3.3 (needReversal off)", dict(needReversal=False))):
        print(line(name, strategy.run(df, oth, TF, replace(p, **kw), fine)[0]))


if __name__ == "__main__":
    main()
