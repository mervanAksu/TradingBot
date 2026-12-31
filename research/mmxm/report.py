"""Trade-level statistics (one trade = all its partial exits together)."""
import numpy as np
import pandas as pd


def stats(trades, seed=0):
    if not trades:
        return dict(trades=0)
    t = pd.DataFrame(trades)
    x = t.pnl.to_numpy()
    r = (t.pnl / t.risk).to_numpy()
    eq = np.r_[0.0, x.cumsum()]
    streak = best = 0
    for v in x:
        streak = streak + 1 if v <= 0 else 0
        best = max(best, streak)
    boot = np.random.default_rng(seed).choice(x, (4000, len(x))).mean(axis=1)
    weeks = max((t.exit_time.max() - t.entry_time.min()).days / 7, 1)
    side = lambda d: round(float(t.pnl[t.dir == d].sum()))
    return dict(trades=len(t), win_pct=round(100 * (x > 0).mean(), 1), pf=round(x[x > 0].sum() / max(-x[x <= 0].sum(), 1e-9), 2),
                net=round(x.sum()), exp_usd=round(x.mean(), 1), ci95=(round(np.quantile(boot, .025)), round(np.quantile(boot, .975))),
                median_R=round(float(np.median(r)), 2), max_dd=round((np.maximum.accumulate(eq) - eq).max()), lose_streak=best,
                per_week=round(len(t) / weeks, 1), long_net=side(1), short_net=side(-1),
                entry_bar_stop_pct=round(100 * ((t.entry_time == t.exit_time) & (x <= 0)).mean(), 1),
                net_without_top5=round(np.sort(x)[:-5].sum()) if len(x) > 5 else None)


def red_flags(s):
    out = []
    if s["trades"] < 30:
        return [f"only {s['trades']} trades (< 30)"]
    if s["ci95"][0] <= 0 <= s["ci95"][1]:
        out.append("mean trade not distinguishable from zero (95% CI spans 0)")
    if s["net"] > 0 >= s["net_without_top5"]:
        out.append("profit comes from 5 trades or fewer")
    return out


def by_score(trades):
    t = pd.DataFrame(trades)
    g = t.groupby(pd.cut(t.score, [0, 4, 5, 6, 99], right=False, labels=["3-4", "4-5", "5-6", ">=6"]), observed=True).pnl
    return g.agg(trades="size", net="sum", mean="mean").round(0)
