import numpy as np
import pandas as pd
import pytest

from mmxm import events
from mmxm.strategy import NQ, run


def test_same_flags_as_the_strategy(market):
    """Every strategy signal must be explained by a sweep found here, with identical score letters."""
    df = market["nq"]
    sweeps, _ = events.detect(df, market["es"], NQ)
    pos = {t: i for i, t in enumerate(df.index)}
    at = {}
    for s in sweeps:
        for w in s["watch"]:
            at.setdefault((w[0], s["dir"]), []).append((s, w))
    signals = run(df, market["es"], 15)[1]
    first = [s for s in signals if s[4]]
    assert len(first) > 20 and len(signals) - len(first) > 20
    for t, d, _, comp, on_raid in signals:
        found = at[pos[t], d]
        cim = {frozenset(k for k, v in zip("CMI", w[1:]) if v) for s, w in found}
        assert set(comp) & set("CMI") in cim
        if on_raid:
            s = next(s for s, w in found if s["bar"] == pos[t])
            assert {k for k in "SPHmT" if s[k]} == set(comp) & set("SPHmT")


def test_no_lookahead(market):
    df, es, cut = market["nq"], market["es"], 7013
    a = events.catalogue(df, es, 15, NQ)
    b = events.catalogue(df.iloc[:cut], es.loc[:df.index[cut - 1]], 15, NQ)
    assert all(b[k] == [e for e in a[k] if e[0] < cut] for k in a)


def test_forward_prices_by_hand(market):
    df, fine = market["nq"], market["nq1"]
    fw = events.forward(df, fine, 15)
    t = df.index[2000]
    i = 2000
    while not (df.index[i].hour == 9 and df.index[i].minute == 30):
        i += 1
    t = df.index[i]
    px = lambda m: fine.open[t + pd.Timedelta(minutes=m)]
    a = fw.atr.iloc[i]
    want = [(px(15 + 60) - px(15)) / a, (px(15 + 240) - px(15)) / a, (px(385) - px(15)) / a]
    assert fw.iloc[i][["1h", "4h", "15:55"]].astype(float).tolist() == pytest.approx(want)
    assert fw["15:55"][(fw.slot >= 1260)].isna().all()


def test_random_walk_shows_nothing_and_a_planted_move_is_found(market):
    df, fine = market["nq"], market["nq1"]
    fw, cat = events.forward(df, fine, 15), events.catalogue(df, market["es"], 15, NQ)
    t = [r["t"] for ev in cat.values() for r in events.measure(fw, ev, 0.75).values()]
    assert len(t) >= 36 and np.abs(t).max() < 4 and abs(np.mean(t)) < 1.5
    ev = cat["sweep"]
    up = fw.copy()
    i, d = map(np.array, zip(*ev))
    up.iloc[i, up.columns.get_loc("4h")] += 0.3 * d
    gain = events.measure(up, ev, 0.75)["4h"]["gross"] - events.measure(fw, ev, 0.75)["4h"]["gross"]
    assert gain == pytest.approx(0.3, abs=0.1) and events.measure(up, ev, 0.75)["4h"]["t"] > 3
