"""Databento CSV(.zst) -> research/data/{nq,es}_1m.parquet (continuous, back-adjusted) and {nq,es}_rolls.csv.

python research/build_databento.py path/to/glbx-mdp3-....ohlcv-1m.csv.zst
"""
import sys
from pathlib import Path

from mmxm import databento

OUT = Path(__file__).resolve().parent / "data"

if __name__ == "__main__":
    for root, raw in databento.read(sys.argv[1]).items():
        df, rolls = databento.continuous(raw)
        df.to_parquet(OUT / f"{root.lower()}_1m.parquet")
        rolls.to_csv(OUT / f"{root.lower()}_rolls.csv", index=False)
        print(f"{root}: {len(raw)} contract rows -> {len(df)} bars, {df.index[0]} .. {df.index[-1]}, {len(rolls)} rolls")
