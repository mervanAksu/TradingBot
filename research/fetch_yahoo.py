"""Download free NQ=F / ES=F bars from Yahoo into research/data/ (git-ignored). Limits: 15m = last 60 days, 1h = last 730 days.

python research/fetch_yahoo.py
"""
from pathlib import Path

import yfinance as yf

OUT = Path(__file__).resolve().parent / "data"


def main():
    OUT.mkdir(exist_ok=True)
    for name, sym in (("nq", "NQ=F"), ("es", "ES=F")):
        for tf, period in (("15m", "60d"), ("1h", "730d")):
            df = yf.Ticker(sym).history(period=period, interval=tf, prepost=True, auto_adjust=False)
            if df.empty:
                raise SystemExit(f"{sym} {tf}: Yahoo returned no data")
            df = df.iloc[:-1]  # the newest bar is still forming
            df = df[["Open", "High", "Low", "Close", "Volume"]].rename(columns=str.lower).tz_convert("UTC").rename_axis("time")
            f = OUT / f"{name}_{tf}.csv"
            df.to_csv(f)
            print(f"{f.name}: {len(df)} bars, {df.index[0]} -> {df.index[-1]}, {f.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
