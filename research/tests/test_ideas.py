import numpy as np
import pandas as pd
import pytest

from mmxm import ideas


@pytest.fixture(scope="module")
def data(market):
    return ideas.sessions(market["nq1"]), market["nq1"]


def test_prices_by_hand(data):
    d, fine = data
    day, before = d.index[50], d.index[49]
    px = lambda day, t: fine.open[pd.Timestamp(f"{day:%Y-%m-%d} {t}", tz="America/New_York")]
    r = d.loc[day]
    assert [r.open, r.t10, r.close, r.t02] == [px(day, t) for t in ("09:30", "10:00", "15:55", "02:00")]
    t = ideas.trades(d, fine)
    assert t["long overnight (close to 09:30)"].pts[day] == px(day, "09:30") - px(before, "15:55")
    s = np.sign(px(day, "10:00") - px(before, "15:55"))
    assert t["last half hour follows 16:00-10:00"].pts[day] == pytest.approx(s * (px(day, "15:55") - px(day, "15:30")))


def bars_of(path):
    """1m bars from 09:30 with the given (open, high, low); flat after that until 15:55."""
    path = path + [(path[-1][0],) * 3] * (386 - len(path))
    i = pd.date_range("2024-01-02 09:30", periods=386, freq="min", tz="America/New_York")
    f = pd.DataFrame(path, columns=["open", "high", "low"], index=i, dtype=float)
    return f, pd.DataFrame(dict(i_open=[0], i_close=[385]))


def test_breakout_fills():
    go = lambda path, stop: [float(x[0]) for x in ideas.breakout(d, f, [101.0], [99.0], 571, 0.25, stop)]
    f, d = bars_of([(100, 101, 99), (100, 100.5, 100), (100.5, 102, 100.5), (103, 103, 103)])
    assert go(f, False) == [1, 103 - 101.25]
    f, d = bars_of([(100, 101, 99), (100, 102, 100), (101, 101, 98), (105, 105, 105)])
    assert go(f, False) == [1, 105 - 101.25] and go(f, True) == [1, 99 - 101.25]
    f, d = bars_of([(100, 101, 99), (100, 100, 98), (98, 98, 98), (102, 102, 102)])      # short, stop gapped over
    assert go(f, True) == [-1, 98.75 - 102]
    f, d = bars_of([(100, 101, 99), (100, 102, 98), (100, 100, 100)])                    # both sides in one minute
    assert go(f, False)[0] == 0


def test_no_lookahead(data):
    d, fine = data
    cut = d.index[120]
    end = fine.index[d.i_close.iloc[120]]
    part = fine[fine.index <= end + pd.Timedelta(minutes=5)]
    a, b = ideas.trades(d, fine), ideas.trades(ideas.sessions(part), part)
    for k in a:
        x, y = a[k].loc[:cut, ["dir", "pts"]], b[k].loc[:cut, ["dir", "pts"]]
        pd.testing.assert_frame_equal(x, y, obj=k)


def test_random_walk_shows_nothing_and_drift_is_found(data):
    d, fine = data
    t = {k: ideas.measure(v, d.atr, 0.75)["t"] for k, v in ideas.trades(d, fine).items() if len(v)}
    assert len(t) == 16  # the walk is too short for the 250-day trend
    assert max(map(abs, t.values())) < 3.5
    up = fine.copy()
    lift = np.arange(len(up)) * 0.05
    up = up.add(lift, axis=0)
    assert ideas.measure(ideas.trades(ideas.sessions(up), up)["long overnight (close to 09:30)"], d.atr, 0.75)["t"] > t["long overnight (close to 09:30)"] + 1
