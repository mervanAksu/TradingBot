import pytest

from mmxm.broker import Broker, bar_path


def setup(direction=1, limit=None, stop=90, thru=0, slip=0, comm=0):
    b = Broker(0.25, 1.0, comm, slip, thru)
    s = direction
    b.entry = dict(dir=s, limit=limit, stop=stop, info={}, legs=[("TP1", 2, 100 + s * 10), ("TP2", 1, 100 + s * 20), ("OC", 1, 100 + s * 30)])
    return b


def test_path_visits_nearer_extreme_first():
    assert bar_path(100, 101, 95, 98) == (101, 95, 98)
    assert bar_path(100, 105, 99, 104) == (99, 105, 104)


def test_market_entry_and_all_targets():
    b = setup()
    b.bar(0, [(100, 131, 99, 130)])
    (t,) = b.trades
    assert t["pnl"] == 2 * 10 + 20 + 30 and [x[0] for x in t["exits"]] == ["TP1", "TP2", "OC"]


def test_stop_on_entry_bar_when_low_comes_first():
    b = setup()
    b.bar(0, [(100, 115, 89, 112)])  # low nearer to the open -> stop before targets
    assert b.trades[0]["pnl"] == -40


def test_target_then_stop_inside_one_bar_uses_original_stop():
    b = setup()
    b.bar(0, [(100, 111, 85, 86)])  # high nearer -> TP1, then the ORIGINAL stop (break-even starts next bar)
    assert b.trades[0]["pnl"] == 2 * 10 - 2 * 10


def test_gap_through_stop_fills_at_open():
    b = setup()
    b.bar(0, [(100, 101, 99, 100)])
    b.bar(1, [(80, 81, 79, 80)])
    assert b.trades[0]["pnl"] == -80


def test_costs_and_slippage():
    b = setup(slip=1, comm=2.5)
    b.bar(0, [(100, 100, 100, 100)])
    b.close_req = True
    b.bar(1, [(100, 100, 100, 100)])
    assert b.trades[0]["pnl"] == pytest.approx(4 * (-0.5 - 5))


def test_short_limit_entry_needs_trade_through_when_asked():
    b = setup(-1, limit=105, stop=110, thru=1)
    b.bar(0, [(100, 105, 99, 101)])
    assert b.pos == 0
    b.bar(1, [(101, 105.25, 100, 104)])
    assert b.pos == -4 and b.avg == 105


def test_fine_bars_decide_the_order():
    b = setup()
    b.bar(0, [(100, 131, 100, 130), (130, 130, 85, 86)])  # one coarse bar would hit the stop first
    assert b.trades[0]["pnl"] == 70


def test_quiet_bars_never_hide_a_fill():
    """A bar that gaps past the stop or a target does not contain that level but must still fill it."""
    from mmxm.broker import Broker
    for d in (1, -1):
        b = Broker(0.25, 20, 2.5, 1)
        b.entry = dict(dir=d, limit=None, stop=100 - 10 * d, legs=[("TP1", 4, 100 + 10 * d)], info={})
        assert not b.quiet(101, 99)  # nothing open yet
        b.bar(0, [(100, 101, 99, 100)])
        assert b.quiet(105, 95)
        assert not b.quiet(110, 95) and not b.quiet(105, 90)  # touched
        assert not b.quiet(130, 120) and not b.quiet(80, 70)  # gapped past
        b.close_req = True
        assert not b.quiet(105, 95)
