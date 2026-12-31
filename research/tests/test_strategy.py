import re
from dataclasses import fields, replace
from pathlib import Path

import pytest

from mmxm import strategy
from mmxm.strategy import NQ, confirm_price, run

PINE = Path(__file__).resolve().parents[2] / "pine/strategies/mmxm_v2.pine"


def key(t):
    return t["entry_time"], t["exit_time"], t["dir"], round(t["pnl"], 6)


def test_defaults_match_pine():
    src = PINE.read_text(encoding="utf-8")
    pine = {m[1]: m[2] for m in re.finditer(r'^(\w+)\s*=\s*input\.\w+\(("[^"]*"|[^,]+),', src, re.M)}
    ours = {f.name: f.default for f in fields(NQ)}
    not_inputs = {"tick", "pointValue", "commission", "slippage", "limitThrough", "needReversal", "drop", "legacyConfirm", "minRoomBp"}
    assert set(ours) - set(pine) == not_inputs
    for name in set(ours) - not_inputs:
        v = pine[name].strip('"')
        v = {"true": True, "false": False}.get(v, v)
        assert (v if isinstance(ours[name], (str, bool)) else float(v)) == ours[name], name
    assert (pine["pdMode"], pine["sizeMode"]) == ('"Off"', '"Fixed contracts"')  # the parts this port leaves out
    header = src[src.index("strategy("):src.index("// ───────── Inputs")]
    assert f"commission_value = {NQ.commission}" in header and f"slippage = {NQ.slippage}" in header
    score = re.search(r"score = (.*)", src)[1]
    assert dict(zip("CIMSPHmT", map(float, re.findall(r"\? ([\d.]+) : 0", score)))) == strategy.WEIGHTS


def test_confirmation_needs_price_after_the_extreme():
    assert confirm_price(1, True, 110, 90, 105) == 105     # raid bar: older lower wick is ignored
    assert confirm_price(1, False, 110, 90, 105) == 90
    assert confirm_price(-1, True, 110, 90, 95) == 95
    assert confirm_price(1, True, 110, 90, 105, legacy=True) == 90


def test_no_lookahead(market):
    """Cutting off the future must not change any trade that had already closed."""
    full, sig = run(market["nq"], market["es"], 15)
    assert len(full) > 100
    for cut in (4001, 7013, 11002):
        df = market["nq"].iloc[:cut]
        part, psig = run(df, market["es"].loc[:df.index[-1]], 15)
        assert [key(t) for t in part] == [key(t) for t in full if t["exit_time"] <= df.index[-1]]
        assert psig == [s for s in sig if s[0] <= df.index[-1]]


def test_buy_and_sell_models_are_mirrors(market):
    flip = lambda d, c: (c - d).rename(columns=dict(high="low", low="high"))[["open", "high", "low", "close"]]
    a, _ = run(market["nq"], market["es"], 15)
    b, _ = run(flip(market["nq"], 40000), flip(market["es"], 12000), 15)
    assert [(k[0], k[1], -k[2], pytest.approx(k[3], abs=1e-3)) for k in map(key, b)] == [key(t) for t in a]


@pytest.mark.parametrize("tf,last", [(5, "15:55"), (15, "15:45")])
def test_flat_by_1555(market, tf, last):
    from mmxm.bars import resample
    t, _ = run(resample(market["nq1"].iloc[:120000], tf), resample(market["es1"].iloc[:120000], tf), tf)
    exits = [x["exit_time"] for x in t if x["exits"][-1][0] == "flat"]
    assert exits and {f"{x:%H:%M}" for x in exits} == {last}
    assert not [x for x in t if x["entry_time"].date() == x["exit_time"].date() and x["entry_time"].hour < 15 and x["exit_time"].hour >= 16 and x["exit_time"].hour < 18]


def test_room_follows_the_traded_price(market):
    """Back-adjustment must not change the room: only close - offset counts."""
    df = market["nq"].assign(offset=5000.0)
    bp = replace(NQ, minRoomBp=5.5)
    a, _ = run(market["nq"], market["es"], 15, bp)
    shifted = df.assign(**{c: df[c] + 5000 for c in ("open", "high", "low", "close")})
    b, _ = run(shifted, market["es"], 15, bp)
    assert a and [(k[:3], pytest.approx(k[3])) for k in map(key, b)] == [(key(t)[:3], key(t)[3]) for t in a]
    flat_price = df.assign(offset=df.close - 15 / 5.5e-4)  # 5.5 bp of this traded price is exactly 15 points
    c, _ = run(flat_price, market["es"], 15, bp)
    assert [key(t) for t in c] == [key(t) for t in run(market["nq"], market["es"], 15)[0]]


def test_options(market):
    df, es = market["nq"], market["es"]
    _, sig = run(df, es, 15)
    _, rev = run(df, es, 15, replace(NQ, needReversal=True))
    _, abl = run(df, es, 15, replace(NQ, drop="SP"))
    assert any(not set(s[3]) & set("CIM") for s in sig) and all(set(s[3]) & set("CIM") for s in rev)
    assert not any(set(s[3]) & set("SP") for s in abl)
