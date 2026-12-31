"""Databento OHLCV-1m CSV (parent symbols, decimal prices, ISO times, symbol column) -> one continuous series per root."""
import re

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pcsv

from .bars import NY, OHLC

MONTH = {"H": 3, "M": 6, "U": 9, "Z": 12}


def read(path, roots=("NQ", "ES")):
    """{root: outright-contract rows}; spreads are dropped. Streams the file, which may be .zst."""
    cols = ["ts_event", *OHLC, "volume", "symbol"]
    types = {**{c: pa.float64() for c in OHLC}, "volume": pa.int64(), "symbol": pa.string(), "ts_event": pa.timestamp("ns", "UTC")}
    src = pa.OSFile(str(path))
    if str(path).endswith(".zst"):
        src = pa.CompressedInputStream(src, "zstd")
    parts = {r: [] for r in roots}
    reader = pcsv.open_csv(src, read_options=pcsv.ReadOptions(block_size=1 << 25),
                           convert_options=pcsv.ConvertOptions(include_columns=cols, column_types=types))
    for batch in reader:
        t = pa.Table.from_batches([batch])
        for r in roots:
            parts[r].append(t.filter(pc.match_substring_regex(t["symbol"], f"^{r}[HMUZ][0-9]$")))
    out = {}
    for r in roots:
        df = pa.concat_tables(parts[r]).combine_chunks().to_pandas()
        df["symbol"] = df["symbol"].astype("category")
        out[r] = df.set_index(pd.DatetimeIndex(df.pop("ts_event")).tz_convert(NY).rename("time"))
    return out


def expiry(symbol, year):
    """(year, month) of a one-digit-year symbol seen in `year` (contracts are listed less than 10 years ahead)."""
    _, m, y = re.fullmatch(r"(\w+)([HMUZ])(\d)", symbol).groups()
    return year + (int(y) - year) % 10, MONTH[m]


def continuous(df):
    """Front contract by the PREVIOUS session's volume, never rolling back, difference back-adjusted.

    Returns (bars with `offset`, rolls). offset = adjusted - traded price, so point moves, ATR and P&L are those of the traded
    contract, and roll jumps do not look like sweeps.
    """
    day = (df.index.tz_localize(None) + pd.Timedelta(hours=6)).normalize()
    vol = df.groupby([day, "symbol"], observed=True).volume.sum()
    front, cur, cur_exp, prev = {}, None, (0, 0), None
    for d, v in vol.groupby(level=0):
        v = v.droplevel(0)
        ref = v if prev is None else prev
        live = [s for s in ref.index if s in v.index and expiry(s, d.year) >= cur_exp]
        if live:
            best = max(live, key=lambda s: ref[s])
            if cur is None or cur not in v.index or ref[best] > ref.get(cur, 0):
                cur, cur_exp = best, expiry(best, d.year)
        front[d] = cur
        prev = v
    want = pd.Series(day, index=df.index).map(front)
    out = df[df.symbol.astype(str).to_numpy() == want.to_numpy(dtype=str)].copy()

    days = list(front)
    rolls = []
    sym_col = df.symbol.astype(str)
    for a, b in zip(days, days[1:]):
        old, new = front[a], front[b]
        if old != new:
            lo = (a - pd.Timedelta(hours=6)).tz_localize(NY)
            w = df.loc[lo:(a + pd.Timedelta(hours=18)).tz_localize(NY)]
            s = sym_col.loc[w.index[0]:w.index[-1]]
            both = pd.concat([w.close[(s == x).to_numpy()] for x in (old, new)], axis=1, join="inner")
            if both.empty:
                raise ValueError(f"roll {old} -> {new} on {b:%Y-%m-%d}: no common minute to measure the gap")
            rolls.append((b, old, new, float((both.iloc[:, 1] - both.iloc[:, 0]).tail(30).median())))
    oday = (out.index.tz_localize(None) + pd.Timedelta(hours=6)).normalize()
    off = np.zeros(len(out))
    for b, _, _, gap in rolls:
        off[oday < b] += gap
    # keep prices on the 0.25 grid
    off = np.round(off * 4) / 4
    out[OHLC] = out[OHLC].add(off, axis=0)
    out["offset"] = off
    if out.index.has_duplicates or not out.index.is_monotonic_increasing:
        raise ValueError("duplicate or unordered minutes")
    return out[[*OHLC, "volume", "offset"]], pd.DataFrame(rolls, columns=["session", "old", "new", "gap"])
