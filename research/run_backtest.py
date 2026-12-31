"""Backtest MMXM v3.3 on local CSV files. In-sample only unless --oos is given (touch OOS once per version).

python research/run_backtest.py --symbol NQ --bars nq_1m.csv --other es_1m.csv --tf 15 [--set confMin=4 --set needReversal=True]
Finer bars than --tf are resampled and also used for intrabar fills.
"""
import argparse
import ast
from dataclasses import replace

import pandas as pd

from mmxm import bars, report, strategy


def arg_parser(doc):
    a = argparse.ArgumentParser(description=doc, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--symbol", choices=["NQ", "ES"], required=True)
    a.add_argument("--bars", required=True)
    a.add_argument("--other", required=True, help="correlated index (ES for NQ, NQ for ES)")
    a.add_argument("--tf", type=int, default=15)
    a.add_argument("--tz", help="time zone of CSV times without an offset")
    a.add_argument("--set", action="append", default=[], metavar="NAME=VALUE")
    return a


def load(a, x):
    """Parsed arguments -> (params, chart bars, other index, finer bars or None, IS/OOS split time)."""
    p = getattr(strategy, x.symbol)
    for kv in x.set:
        k, v = kv.split("=", 1)
        cur = getattr(p, k)
        val = v if isinstance(cur, str) else ast.literal_eval(v)
        if isinstance(cur, bool) != isinstance(val, bool):
            a.error(f"{k} expects {type(cur).__name__}")
        p = replace(p, **{k: val})
    (raw, bad), (oth, bad2) = (bars.clean(bars.load(f, x.tz), None if f.endswith(".parquet") else 4.0) for f in (x.bars, x.other))
    for f, b in ((x.bars, bad), (x.other, bad2)):
        if b:
            print(f"{f}: repaired bad open at {', '.join(f'{t:%Y-%m-%d %H:%M}' for t in b)}")
    step = raw.index.to_series().diff().median()
    if step > pd.Timedelta(minutes=x.tf):
        a.error(f"{x.bars} has {step} bars, coarser than --tf {x.tf}")
    fine = raw if step < pd.Timedelta(minutes=x.tf) else None
    df, oth = bars.resample(raw, x.tf), bars.resample(oth, x.tf)
    return p, df, oth, fine, df.index[int(len(df) * 0.7)]


def main(argv=None):
    a = arg_parser(__doc__)
    a.add_argument("--oos", action="store_true", help="report the newest 30%% instead of the oldest 70%%")
    a.add_argument("--trades", help="write the trade list to this CSV")
    x = a.parse_args(argv)

    p, df, oth, fine, cut = load(a, x)
    trades, _ = strategy.run(df, oth, x.tf, p, fine)
    part = [t for t in trades if (t["entry_time"] >= cut if x.oos else t["exit_time"] < cut)]
    print(f"{x.symbol} {x.tf}m  {'OOS' if x.oos else 'IS'}  split {cut:%Y-%m-%d %H:%M}  bars {len(df)}  "
          f"fills {'intrabar' if fine is not None else 'OHLC path'}  {' '.join(x.set)}")
    s = report.stats(part)
    for k, v in s.items():
        print(f"  {k:20} {v}")
    for f in report.red_flags(s):
        print("  RED FLAG:", f)
    if part:
        print(report.by_score(part).to_string())
        if x.trades:
            pd.DataFrame(part).to_csv(x.trades, index=False)


if __name__ == "__main__":
    main()
