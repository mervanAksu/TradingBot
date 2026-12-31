"""Model trades vs the same trades at random times, IN-SAMPLE only. Arguments as in run_backtest.py.

python research/run_random_entry.py --symbol NQ --bars research/data/nq_1h.csv --other research/data/es_1h.csv --tf 60
p = share of random sets that did at least as well as the model.
"""
from mmxm import random_entry, strategy
from run_backtest import arg_parser, load


def main(argv=None):
    a = arg_parser(__doc__)
    x = a.parse_args(argv)
    p, df, oth, _, cut = load(a, x)
    df = df[df.index < cut]  # the OOS part never enters this test
    trades, _ = strategy.run(df, oth, x.tf, p)
    print(f"{x.symbol} {x.tf}m IS until {cut:%Y-%m-%d}  {len(trades)} trades  {' '.join(x.set)}")
    for side, part in (("all", trades), ("long", [t for t in trades if t["dir"] == 1]), ("short", [t for t in trades if t["dir"] == -1])):
        for name, near in (("any day", None), ("+/-30 days", 30)):
            r = random_entry.compare(df, x.tf, p, part, near)
            u, n = r["usd"], r["atr"]
            print(f"  {side:5} {len(part):3}  {name:10}  $/trade model {u['model']:7.0f}  random {u['random']:6.0f} [{u['lo']:6.0f},{u['hi']:6.0f}]  p={u['p']:.3f}"
                  f"  | ATR units model {n['model']:6.3f}  random {n['random']:6.3f}  p={n['p']:.3f}  | edge needed for p<.05: ${u['beat_needed']:.0f}")


if __name__ == "__main__":
    main()
