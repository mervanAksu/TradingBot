"""The model's signals one by one, outside the strategy, and what price does after them.

An event is (bar, direction): direction = where the model expects price to go (+1 after sell-side liquidity is taken).
Definitions are those of strategy.py (tests/test_events.py compares them).
"""
from dataclasses import replace
from math import isnan, nan

import numpy as np
import pandas as pd

from .bars import OHLC, atr as calc_atr, is_pivot, prev_range, since_open
from .strategy import confirm_price, run

HORIZONS = ("1h", "4h", "15:55")


def detect(df, other, p):
    """(sweeps, ssmt). sweeps = dicts with bar, dir, flags known on the sweep bar and `watch` = [(bar, C, M, I), ...] after it."""
    n, mt, sw = len(df), p.tick, p.swLen
    O, H, L, C = (df[k].tolist() for k in OHLC)
    oth = other[["high", "low"]].reindex(df.index, method="ffill")
    oH3, oL3 = oth.high.rolling(3).max().tolist(), oth.low.rolling(3).min().tolist()
    oHp, oLp = oth.high.rolling(2 * sw + 1).max().tolist(), oth.low.rolling(2 * sw + 1).min().tolist()
    oH, oL = oth.high.tolist(), oth.low.tolist()
    hHi, hLo = (x.tolist() for x in prev_range(df, 240, p.htfLook))
    so = since_open(df.index)
    minute, clock, q90 = df.index.minute.tolist(), ((so + 1080) % 1440).tolist(), (so // 90).tolist()
    day = (df.index.tz_localize(None) + np.timedelta64(6, "h")).normalize().asi8.tolist()

    def series_open(i, up):
        s = 0
        while s < 10 and i - s > 0 and (C[i - s] <= O[i - s] if up else C[i - s] >= O[i - s]):
            s += 1
        e = s
        while e < 30 and i - e - 1 >= 0 and (C[i - e - 1] > O[i - e - 1] if up else C[i - e - 1] < O[i - e - 1]):
            e += 1
        return O[i - e]

    def watch(b, r, mss, ifvg):
        """r = +1 when highs were swept. Same bars as the strategy: the sweep bar and smrWin + 1 more."""
        ext, xb, cisd = (H[b] if r == 1 else L[b]), b, series_open(b, r == 1)
        c = m = f = False
        out = []
        for i in range(b, min(n, b + p.smrWin + 2)):
            x = H[i] if r == 1 else L[i]
            if r * (x - ext) > 0:
                ext, xb, cisd = x, i, series_open(i, r == 1)
                c = m = f = False
            px = confirm_price(r, i == xb, H[i], L[i], C[i])
            c = c or r * (cisd - px) >= mt
            m = m or r * (mss - px) >= mt
            f = f or r * (ifvg - C[i]) > 0
            out.append((i, c, m, f))
        return out

    bs, ss, sweeps, ssmt = [], [], [], []
    lastSL = lastSH = lbf = lsf = nan
    qH = qL = oqH = oqL = pH = pL = poH = poL = nan
    bear = bull = False
    for i in range(n):
        h, l = H[i], L[i]
        was = (bear, bull)
        if i == 0 or q90[i] != q90[i - 1] or day[i] != day[i - 1]:
            pH, pL, poH, poL = qH, qL, oqH, oqL
            qH, qL, oqH, oqL = h, l, oH[i], oL[i]
            bear = bull = False
            was = (False, False)
        else:
            qH, qL, oqH, oqL = max(qH, h), min(qL, l), max(oqH, oH[i]), min(oqL, oL[i])
        bear = bear or (qH > pH and oqH <= poH) or (qH <= pH and oqH > poH)
        bull = bull or (qL < pL and oqL >= poL) or (qL >= pL and oqL < poL)
        if bear and not was[0]:
            ssmt.append((i, -1))
        if bull and not was[1]:
            ssmt.append((i, 1))
        b = i - sw
        if b >= sw and is_pivot(H, b, sw, 1):
            lastSH = H[b]
            bs = (bs + [(H[b], b, oHp[i])])[-p.maxRays:]
        if b >= sw and is_pivot(L, b, sw, -1):
            lastSL = L[b]
            ss = (ss + [(L[b], b, oLp[i])])[-p.maxRays:]
        hitB, hitS = [x for x in bs if h >= x[0] + mt], [x for x in ss if l <= x[0] - mt]
        bs, ss = [x for x in bs if h < x[0] + mt], [x for x in ss if l > x[0] - mt]
        if i >= 2:
            if l > H[i - 2]:
                lbf = H[i - 2]
            if h < L[i - 2]:
                lsf = L[i - 2]
        eq, q = (hHi[i] + hLo[i]) / 2, 0.25 * (hHi[i] - hLo[i])
        now = dict(m=minute[i] >= 50 or minute[i] < 10, T=510 <= clock[i] < 600 or 690 <= clock[i] < 750)
        if hitB:
            x = max(hitB, key=lambda x: (x[0], x[1]))
            sweeps.append(dict(now, bar=i, dir=-1, P=oH3[i] < x[2], S=bear, zone=h > eq, H=h >= hLo[i] + 3 * q,
                               watch=watch(i, 1, lastSL, lbf)))
        if hitS:
            x = min(hitS, key=lambda x: (x[0], -x[1]))
            sweeps.append(dict(now, bar=i, dir=1, P=oL3[i] > x[2], S=bull, zone=l < eq, H=l <= hLo[i] + q,
                               watch=watch(i, -1, lastSH, lsf)))
    return sweeps, ssmt


def catalogue(df, other, tf, p):
    """{signal name: sorted unique [(bar, dir)]}"""
    sweeps, ssmt = detect(df, other, p)
    out = {"sweep": [(s["bar"], s["dir"]) for s in sweeps], "SSMT alone": ssmt}
    for k, name in (("P", "sweep + SMT (P)"), ("S", "sweep + SSMT (S)"), ("zone", "sweep in premium/discount"), ("H", "sweep in outer quarter (H)"),
                    ("m", "sweep in macro (m)"), ("T", "sweep in time window (T)")):
        out[name] = [(s["bar"], s["dir"]) for s in sweeps if s[k]]
    for k, name in ((1, "sweep -> CISD (C)"), (2, "sweep -> MSS (M)"), (3, "sweep -> IFVG (I)")):
        out[name] = [(next(w[0] for w in s["watch"] if w[k]), s["dir"]) for s in sweeps if any(w[k] for w in s["watch"])]
    pos = {t: i for i, t in enumerate(df.index)}
    for name, kw in (("raid beyond the OC", dict(confMin=0.0)), ("full score v3.3", {}), ("full score + needReversal", dict(needReversal=True))):
        out[name] = [(pos[s[0]], s[1]) for s in run(df, other, tf, replace(p, **kw))[1]]
    return {k: sorted(set(v)) for k, v in out.items()}


def forward(df, fine, tf):
    """Move from the next bar's open to each horizon, in ATR(tf). NaN where there is no such window. Column `atr` in points."""
    t = fine.index.asi8 // 10**9 if fine.index.unit == "ns" else fine.index.as_unit("s").asi8
    op = fine.open.to_numpy()
    n = len(df)
    start = df.index.as_unit("s").asi8
    a = calc_atr(df)
    entry_t, entry = np.r_[start[1:], start[-1]], np.r_[df.open.to_numpy()[1:], np.nan]
    out = {"atr": a}

    def price_at(when, ok):
        j = np.searchsorted(t, when)
        good = ok & (j < len(t))
        x = np.full(n, np.nan)
        x[good] = op[j[good]]
        return x

    for name, sec in (("1h", 3600), ("4h", 14400)):
        out[name] = (price_at(entry_t + sec, np.ones(n, bool)) - entry) / a
    nxt = pd.DatetimeIndex(np.r_[df.index[1:], df.index[-1:]])
    so = since_open(nxt)
    end = (nxt.tz_localize(None) + pd.Timedelta(hours=6)).normalize() + pd.Timedelta(hours=15, minutes=55)
    end = end.tz_localize(nxt.tz).as_unit("s").asi8
    out["15:55"] = (price_at(end, so < 1260) - entry) / a  # at least 55 minutes left
    r = pd.DataFrame(out, index=df.index)
    r["slot"], r["year"] = since_open(nxt), nxt.year
    r["day"] = (nxt.tz_localize(None) + pd.Timedelta(hours=6)).normalize()
    return r


def measure(fw, events, cost_points):
    """Per horizon: n, gross = mean move the expected way, excess = the same minus the usual move of that hour and year,
    t = excess / its standard error clustered by session, net = gross - round-trip cost. All in ATR per event."""
    i, d = (np.array(x) for x in zip(*events)) if events else (np.array([], int), np.array([]))
    ev = fw.iloc[i]
    out = {}
    for h in HORIZONS:
        usual = fw.groupby(["slot", "year"])[h].transform("mean").to_numpy()[i]
        g, x = d * ev[h].to_numpy(), d * (ev[h].to_numpy() - usual)
        ok = ~np.isnan(x)
        if ok.sum() < 30:
            continue
        dev = pd.Series(x[ok] - x[ok].mean()).groupby(ev.day.to_numpy()[ok]).sum()
        se = np.sqrt((dev ** 2).sum()) / ok.sum()
        cost = np.nanmean(cost_points / ev.atr.to_numpy()[ok])
        out[h] = dict(n=int(ok.sum()), gross=g[ok].mean(), excess=x[ok].mean(), t=x[ok].mean() / se, cost=cost, net=g[ok].mean() - cost)
    return out
