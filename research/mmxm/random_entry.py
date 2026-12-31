"""Does the model beat random timing? Each model trade is replayed on other days: same side, clock time, size and exit rules,
stop and target distances scaled by ATR. Side, session, payoff shape and costs are therefore equal; only the timing differs.
"""
import numpy as np

from .bars import atr as calc_atr, since_open
from .broker import Broker
from .strategy import is_flat


class Replay:
    def __init__(self, df, tf, p, fine=None):
        self.p, self.tf = p, tf
        self.O, self.H, self.L, self.C = (df[k].tolist() for k in ("open", "high", "low", "close"))
        self.atr = np.r_[np.nan, calc_atr(df)[:-1]]  # known at the bar's open
        self.so = since_open(df.index)
        self.F = None
        if fine is not None:
            self.F, self.sub = fine[["open", "high", "low", "close"]].to_numpy(), [*np.searchsorted(fine.index, df.index), len(fine)]
        self.flat = (is_flat(np.minimum(self.so + tf, 1380), tf) & p.flatOn).tolist()

    def pnl(self, j, d, stop, targets, market):
        """Enter at the open of bar j (stop / targets = distances from the entry reference). None if still open at the end."""
        p, o = self.p, self.O[j]
        br = Broker(p.tick, p.pointValue, p.commission, p.slippage, p.limitThrough)
        q = (p.q1, p.q2, p.nQty - p.q1 - p.q2)
        br.entry = dict(dir=d, limit=None if market else o, stop=o - d * stop, info={},
                        legs=[(k, n, o + d * t) for k, n, t in zip(("TP1", "TP2", "OC"), q, targets)])
        for k in range(j, len(self.O)):
            if br.quiet(self.H[k], self.L[k]):
                br.close_req = self.flat[k]
                continue
            path = [] if self.F is None else self.F[self.sub[k]:self.sub[k + 1]].tolist()
            br.bar(k, path or [(self.O[k], self.H[k], self.L[k], self.C[k])])
            if br.trades:
                return br.trades[0]["pnl"]
            if abs(br.pos) < p.nQty:
                br.stop = br.avg
            br.close_req = self.flat[k]
        return None


def compare(df, tf, p, trades, near=None, n_sets=20000, seed=0, fine=None, max_days=None):
    """Random sets of the same trades on random days (`near` = only within that many calendar days of the original).

    fine = finer bars for fills, as in strategy.run. max_days = replay at most this many randomly chosen days per trade.
    """
    rp, rng = Replay(df, tf, p, fine), np.random.default_rng(seed)
    pos = {t: i for i, t in enumerate(df.index)}
    start = pos[trades[0]["entry_time"]]
    day = (df.index - df.index[0]).days.to_numpy()
    usd, norm = np.empty((2, n_sets, len(trades)))
    real_norm = []
    for c, t in enumerate(trades):
        j0, d, a = pos[t["entry_time"]], t["dir"], t["atr"]
        unit = p.pointValue * p.nQty
        real_norm.append(t["pnl"] / (a * unit))
        ref = t["entry"] - d * p.slippage * p.tick if t["market"] else t["entry"]
        stop, targets = d * (ref - t["stop"]) / a, [d * (x - ref) / a for x in t["targets"]]
        ok = (rp.so == rp.so[j0]) & (np.arange(len(df)) >= start) & (np.arange(len(df)) != j0) & ~np.isnan(rp.atr)
        if near:
            ok &= abs(day - day[j0]) <= near
        days = np.flatnonzero(ok)
        if max_days and len(days) > max_days:
            days = rng.choice(days, max_days, replace=False)
        x = []
        for j in days:
            b = rp.atr[j]
            v = rp.pnl(j, d, stop * b, [k * b for k in targets], t["market"])
            if v is not None:
                x.append((v, v / (b * unit)))
        pick = np.array(x)[rng.integers(len(x), size=n_sets)]
        usd[:, c], norm[:, c] = pick[:, 0], pick[:, 1]
    out = {}
    for name, real, rnd in (("usd", np.array([t["pnl"] for t in trades]), usd), ("atr", np.array(real_norm), norm)):
        m = rnd.mean(axis=1)
        out[name] = dict(model=real.mean(), random=m.mean(), lo=np.quantile(m, .025), hi=np.quantile(m, .975),
                         p=(1 + (m >= real.mean()).sum()) / (1 + n_sets), beat_needed=np.quantile(m, .95) - m.mean())
    return out
