from dataclasses import replace

import numpy as np
import pytest

from mmxm.random_entry import Replay, compare
from mmxm.strategy import NQ, run


def test_replay_at_the_original_time_reproduces_the_model(market):
    """Same bar, unscaled distances -> identical P&L, so the random trades follow exactly the model's exit rules."""
    df = market["nq"]
    trades, _ = run(df, market["es"], 15)
    rp, pos = Replay(df, 15, NQ), {t: i for i, t in enumerate(df.index)}
    market_orders = [t for t in trades if t["market"]]
    assert len(market_orders) > 30
    for t in market_orders:
        j, d = pos[t["entry_time"]], t["dir"]
        o = df.open.iloc[j]
        assert rp.pnl(j, d, d * (o - t["stop"]), [d * (x - o) for x in t["targets"]], True) == pytest.approx(t["pnl"])


def test_replay_with_finer_bars(market):
    df, fine = market["nq"].iloc[:6000], market["nq1"].iloc[:90000]
    trades, _ = run(df, market["es"], 15, fine=fine)
    rp, pos = Replay(df, 15, NQ, fine), {t: i for i, t in enumerate(df.index)}
    orders = [t for t in trades if t["market"]]
    assert len(orders) > 10
    for t in orders:
        j, d = pos[t["entry_time"]], t["dir"]
        o = df.open.iloc[j]
        assert rp.pnl(j, d, d * (o - t["stop"]), [d * (x - o) for x in t["targets"]], True) == pytest.approx(t["pnl"])


def test_detects_a_planted_edge_and_not_noise(market):
    df = market["nq"].iloc[:9000]
    trades, _ = run(df, market["es"], 15)
    r = compare(df, 15, NQ, trades, n_sets=2000)["usd"]
    assert 0.01 < r["p"] < 0.99  # random walk: nothing to find
    lucky = [dict(t, pnl=t["pnl"] + 3 * r["beat_needed"]) for t in trades]
    assert compare(df, 15, NQ, lucky, n_sets=2000)["usd"]["p"] < 0.01
