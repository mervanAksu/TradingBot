"""Simple, well-known index-futures ideas, one trade per session at most. All prices are 1m opens at fixed New York times.

`close` below means 15:55. Only full sessions count (early closes are known in advance): bars at 09:30 and 15:55 must exist.
"""
import numpy as np
import pandas as pd

from .bars import since_open

TIMES = {"t02": 120, "t03": 180, "open": 570, "t10": 600, "t1530": 930, "close": 955}


def sessions(fine):
    """One row per full session: prices at TIMES, RTH high / low, mean session range of the previous 20 (`atr`), and bar positions."""
    day = (fine.index.tz_localize(None) + pd.Timedelta(hours=6)).normalize()
    clock = (since_open(fine.index) + 1080) % 1440
    g = pd.DataFrame(dict(o=fine.open.to_numpy(), day=day, clock=clock, i=np.arange(len(fine))))
    out = {}
    for k, m in TIMES.items():
        x = g[(g.clock >= m) & (g.clock < m + 5)].drop_duplicates("day").set_index("day")
        out[k] = x.o
        if k in ("open", "close"):
            out["i_" + k] = x.i
    d = pd.DataFrame(out)
    rth = (clock >= 570) & (clock < 955)
    r = fine[rth].groupby(day[rth])
    d["rthH"], d["rthL"] = r.high.max(), r.low.min()
    s = fine.groupby(day)
    d["range"] = s.high.max() - s.low.min()
    d = d.dropna(subset=["open", "close", "rthH"]).sort_index()
    d["atr"] = d.range.rolling(20).mean().shift(1)
    return d.astype({"i_open": int, "i_close": int})


def breakout(d, fine, hi, lo, first_min, tick, stop=False):
    """First trade one tick beyond hi / lo from `first_min` until 15:00, held to the close or, with `stop`, to the other side.

    Returns (direction, points). Entry and stop fill at the level, or at the bar's open if it is already beyond. If the entry bar
    also reaches the stop, the stop is assumed to come second (worst case). No trade when price is outside at the start.
    """
    O, H, L = (fine[k].to_numpy() for k in ("open", "high", "low"))
    clock = (since_open(fine.index) + 1080) % 1440
    dirs, pts = np.zeros(len(d)), np.full(len(d), np.nan)
    for n, (a, z, up, dn) in enumerate(zip(d.i_open, d.i_close, hi, lo)):
        if np.isnan(up) or np.isnan(dn):
            continue
        c = clock[a:z]
        s = a + np.searchsorted(c, first_min)
        e = a + np.searchsorted(c, 900)
        if s >= e or not dn - tick < O[s] < up + tick:
            continue
        hu, hd = H[s:e] >= up + tick, L[s:e] <= dn - tick
        hit = np.flatnonzero(hu | hd)
        if not len(hit):
            continue
        j = s + hit[0]
        if hu[hit[0]] and hd[hit[0]]:
            continue  # both sides in one minute: order unknown
        k = 1 if hu[hit[0]] else -1
        level = up + tick if k == 1 else dn - tick
        entry = max(level, O[j]) if k == 1 else min(level, O[j])
        exit_ = O[z]
        if stop:
            sl = dn if k == 1 else up
            bad = np.flatnonzero(L[j:z] <= sl if k == 1 else H[j:z] >= sl)
            if len(bad):
                b = j + bad[0]
                exit_ = sl if bad[0] == 0 else (min(sl, O[b]) if k == 1 else max(sl, O[b]))
        dirs[n], pts[n] = k, k * (exit_ - entry)
    return dirs, pts


def trades(d, fine, tick=0.25):
    """{idea: DataFrame(dir, pts, usual, turn)} indexed by session. pts = result before costs. usual = average move of the same window
    over the whole period, taken off to separate timing from market drift (0 for the drift ideas). turn = round trips."""
    out = {}
    prev = d.close.shift(1)

    def add(name, direction, move, drift=False, turn=1.0):
        s = np.asarray(direction, float)
        m = (move / d.atr).mean() * d.atr
        out[name] = pd.DataFrame(dict(dir=s, pts=s * move, usual=0.0 if drift else s * m, turn=turn), index=d.index)[(s != 0) & ~np.isnan(s)]

    nxt = d.close - prev                       # previous close to this close
    add("long overnight (close to 09:30)", np.ones(len(d)), d.open - prev, drift=True)
    add("long day (09:30 to close)", np.ones(len(d)), d.close - d.open, drift=True)
    add("long 02:00 to 03:00", np.ones(len(d)), d.t03 - d.t02, drift=True)
    add("gap fade (09:30 to close)", -np.sign(d.open - prev), d.close - d.open)
    add("last half hour follows 16:00-10:00", np.sign(d.t10 - prev), d.close - d.t1530)
    for k in (20, 60, 250):
        s = np.sign(d.close.shift(1) - d.close.shift(1 + k))
        add(f"trend {k} days", s, nxt, turn=(s - s.shift(1)).abs().fillna(0) / 2)
    add("reversal of yesterday", -np.sign(prev - d.close.shift(2)), nxt)
    month = pd.Series(d.index.year * 12 + d.index.month, d.index)
    nth = month.groupby(month).cumcount()
    last = pd.Series(d.index, d.index).dt.to_period("M").dt.to_timestamp(how="end").dt.normalize()
    left = np.busday_count(d.index.to_numpy().astype("datetime64[D]"), last.to_numpy().astype("datetime64[D]") + np.timedelta64(1, "D"))
    add("turn of month (last + first 3)", ((nth < 3) | (left <= 1)).to_numpy().astype(float), nxt)

    H, L = fine.high.to_numpy(), fine.low.to_numpy()
    rest = d.close - d.t10
    for m in (5, 15, 30):
        hi, lo = (np.array([f(x[a:a + m]) for a in d.i_open]) for f, x in ((np.max, H), (np.min, L)))
        for st in (False, True):
            s, p = breakout(d, fine, hi, lo, 570 + m, tick, st)
            u = 0.0 if st else s * (rest / d.atr).mean() * d.atr
            out[f"opening range {m}m{' + stop' if st else ''}"] = pd.DataFrame(dict(dir=s, pts=p, usual=u, turn=1.0), index=d.index)[s != 0]
    s, p = breakout(d, fine, d.rthH.shift(1), d.rthL.shift(1), 570, tick)
    out["break of yesterday's high / low"] = pd.DataFrame(dict(dir=s, pts=p, usual=s * (rest / d.atr).mean() * d.atr, turn=1.0), index=d.index)[s != 0]
    return out


def measure(t, atr, cost_points):
    """In daily ATR per trade: gross, excess over the usual move with its t, and net of costs. sharpe = yearly, net, one contract."""
    a = atr.reindex(t.index)
    x, g = ((t.pts - t.usual) / a).dropna(), (t.pts / a).dropna()
    net_pts = (t.pts - cost_points * t.turn).dropna()
    net = (net_pts / a).dropna()
    years = max((t.index[-1] - t.index[0]).days / 365.25, 0.1)
    return dict(n=len(x), gross=g.mean(), excess=x.mean(), t=x.mean() / (x.std() / np.sqrt(len(x))), net=net.mean(),
                net_pts_year=net_pts.sum() / years, sharpe=net.mean() / net.std() * np.sqrt(len(net) / years))
