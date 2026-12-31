"""Bars: loading, resampling and higher-timeframe context. Times are bar OPEN times in America/New_York."""
import numpy as np
import pandas as pd

NY = "America/New_York"
OHLC = ["open", "high", "low", "close"]


def load_csv(path, tz=None):
    """CSV with time, open, high, low, close. `time` = epoch seconds or ISO text; text without an offset needs `tz`."""
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    t = df["time"]
    if pd.api.types.is_numeric_dtype(t):
        idx = pd.DatetimeIndex(pd.to_datetime(t, unit="s", utc=True))
    elif t.astype(str).str.contains(r"(?:Z|[+-]\d{2}:?\d{2})$").all():
        idx = pd.DatetimeIndex(pd.to_datetime(t, utc=True))
    elif tz:
        idx = pd.DatetimeIndex(pd.to_datetime(t)).tz_localize(tz)
    else:
        raise ValueError(f"{path}: times have no UTC offset, pass the time zone")
    out = df[OHLC].astype(float).set_axis(idx.tz_convert(NY), axis=0)
    if out.index.has_duplicates or not out.index.is_monotonic_increasing:
        raise ValueError(f"{path}: times must be unique and ascending")
    if out.isna().any().any() or (out.high < out[OHLC].max(axis=1)).any() or (out.low > out[OHLC].min(axis=1)).any():
        raise ValueError(f"{path}: missing or inconsistent OHLC values")
    return out


def load(path, tz=None):
    """Bars from a CSV or from a parquet file written by build_databento.py (that one also has `offset` = adjusted - traded)."""
    return pd.read_parquet(path)[[*OHLC, "offset"]] if str(path).endswith(".parquet") else load_csv(path, tz)


def clean(df, k=4.0):
    """Drop prints from the 17:00-18:00 break and repair bad opens. Returns (bars, list of repaired times).

    Bad open = more than k x ATR away from the previous close with no time gap, the bar's own extreme, and gone by the close
    (at least 65% of the jump is undone). Real gaps and contract rolls stay at the new level, so they are left alone.
    k=None: no repairs, for exchange data (on quiet 1m bars the rule would "repair" ordinary one-tick moves).
    """
    df = df[since_open(df.index) < 1380].copy()
    if k is None:
        return df, []
    a = pd.Series(atr(df), index=df.index).shift(1)
    pc = df.close.shift(1)
    step = df.index.to_series().diff()
    bad = ((df.open - pc).abs() > k * a) & (step == step.median()) & ((df.close - pc).abs() < 0.35 * (df.open - pc).abs())
    bad &= (df.open == df.high) | (df.open == df.low)
    for t in df.index[bad]:
        o, c = pc[t], df.at[t, "close"]
        side, f = ("high", max) if df.at[t, "open"] == df.at[t, "high"] else ("low", min)
        df.loc[t, ["open", side]] = o, f(o, c)
    df["high"], df["low"] = df[OHLC].max(axis=1), df[OHLC].min(axis=1)
    return df, list(df.index[bad])


def since_open(idx):
    """Minutes since the 18:00 NY session open."""
    return (idx.hour * 60 + idx.minute - 18 * 60).to_numpy() % 1440


def _keys(idx, minutes):
    """Session-anchored bucket of each bar (sessions start 18:00 NY and carry the next calendar date)."""
    wall = idx.tz_localize(None)  # wall clock: DST must not shift the session date
    day = (wall + pd.Timedelta(hours=6)).normalize()
    return day, since_open(idx) // minutes


def resample(df, minutes):
    day, b = _keys(df.index, minutes)
    g = df.groupby([day, b], sort=False)
    out = g.agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"),
                **({"offset": ("offset", "last")} if "offset" in df else {}))
    start = day + pd.to_timedelta(b * minutes - 360, unit="min")
    out.index = pd.DatetimeIndex(start[~pd.MultiIndex.from_arrays([day, b]).duplicated()]).tz_localize(NY)
    return out


def htf_groups(df, minutes):
    """(htf high, low, close arrays, index of the HTF bar each chart bar belongs to). minutes=1440 -> daily."""
    day, b = _keys(df.index, minutes)
    code = pd.factorize(pd.MultiIndex.from_arrays([day, b]))[0]
    g = df.groupby(code)
    return g.high.max().to_numpy(), g.low.min().to_numpy(), g.close.last().to_numpy(), code


def prev_range(df, minutes, look):
    """Highest high / lowest low of the `look` COMPLETED HTF bars before the current one."""
    h, l, _, code = htf_groups(df, minutes)
    hh = pd.Series(h).rolling(look).max().shift(1).to_numpy()
    ll = pd.Series(l).rolling(look).min().shift(1).to_numpy()
    return hh[code], ll[code]


def is_pivot(x, p, n, sign):
    """Swing at p, n bars each side (sign +1 high, -1 low): strict on the left, ties allowed on the right (ict_core rule)."""
    v = sign * x[p]
    return p >= n and all(sign * x[p - k] < v for k in range(1, n + 1)) and all(sign * x[p + k] <= v for k in range(1, n + 1))


def structure_bias(df, piv, minutes=1440):
    """+1 / -1 / 0 as of the last COMPLETED HTF bar: close beyond the last confirmed swing."""
    h, l, c, code = htf_groups(df, minutes)
    b, sh, sl, out = 0, np.nan, np.nan, np.zeros(len(c), int)
    for i in range(len(c)):
        out[i] = b  # value before bar i closes
        if i >= 2 * piv:
            if is_pivot(h, i - piv, piv, 1):
                sh = h[i - piv]
            if is_pivot(l, i - piv, piv, -1):
                sl = l[i - piv]
        if c[i] > sh:
            b = 1
        elif c[i] < sl:
            b = -1
    return out[code]


def atr(df, n=14):
    """Wilder ATR seeded with the simple mean, like ta.atr."""
    pc = df.close.shift(1).fillna(df.close.iloc[0])
    tr = (np.maximum(df.high, pc) - np.minimum(df.low, pc)).to_numpy()
    out = np.full(len(tr), np.nan)
    if len(tr) >= n:
        out[n - 1] = tr[:n].mean()
        for i in range(n, len(tr)):
            out[i] = (out[i - 1] * (n - 1) + tr[i]) / n
    return out
