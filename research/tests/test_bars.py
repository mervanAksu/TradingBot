import numpy as np
import pandas as pd
import pytest

from mmxm import bars


def test_session_buckets_and_htf_use_completed_bars_only(market):
    df = market["nq"]
    four = bars.resample(market["nq1"], 240)
    assert set(four.index.hour) == {18, 22, 2, 6, 10, 14}
    hi, lo = bars.prev_range(df, 240, 20)
    k = 3000
    done = four[four.index + pd.Timedelta(hours=4) <= df.index[k]]
    cur = four.index[four.index <= df.index[k]][-1]
    done = done[done.index < cur].tail(20)
    assert hi[k] == done.high.max() and lo[k] == done.low.min()


def test_atr_matches_wilder():
    df = pd.DataFrame(dict(open=1.0, high=[2, 3, 5.0], low=[1, 1, 2.0], close=[1, 2, 4.0]))
    assert np.allclose(bars.atr(df, 2)[1:], [1.5, 2.25])


def test_load_csv(tmp_path):
    f = tmp_path / "x.csv"
    f.write_text("time,open,high,low,close,Volume\n1767600000,1,2,0.5,1.5,9\n1767600060,1,2,0.5,1.5,9\n")
    assert str(bars.load_csv(f).index[0]) == "2026-01-05 03:00:00-05:00"
    f.write_text("time,open,high,low,close\n2026-01-05 03:00,1,2,0.5,1.5\n")
    with pytest.raises(ValueError, match="time zone"):
        bars.load_csv(f)
    assert bars.load_csv(f, "America/New_York").index[0].hour == 3
    f.write_text("time,open,high,low,close\n1767600000,1,0.9,0.5,1.5\n")
    with pytest.raises(ValueError, match="inconsistent"):
        bars.load_csv(f)


def test_clean_repairs_bad_open_but_keeps_real_gaps(market):
    df = market["nq"].iloc[:400].copy()
    assert bars.clean(df)[1] == [] and bars.clean(df)[0].equals(df)
    t = df.index[200]
    pc = df.close.iloc[199]
    df.loc[t, ["open", "high"]] = pc + 1500
    fixed, bad = bars.clean(df)
    assert bad == [t] and fixed.open[t] == pc and fixed.high[t] == max(pc, fixed.close[t])
    gap = market["nq"].iloc[:400].copy()
    gap.iloc[200:] += 1500  # roll: the new level holds
    gap.iloc[200, 0] = gap.iloc[200, 2]
    assert bars.clean(gap)[1] == []


def test_clean_repairs_the_real_yahoo_case():
    """NQ=F 15m, 2026-10-30 15:00 NY: open and high print 29562 between bars near 28300 (own ATR about 74 before it)."""
    idx = pd.date_range("2026-10-30 10:00", periods=22, freq="15min", tz=bars.NY)
    df = pd.DataFrame(dict(open=28270.0, high=28310.0, low=28236.0, close=28234.25), index=idx)
    df.loc["2026-10-30 15:00":"2026-10-30 15:00"] = [29562.0, 29562.0, 28283.25, 28392.5]
    fixed, bad = bars.clean(df)
    assert [f"{t:%H:%M}" for t in bad] == ["15:00"]
    assert fixed.loc[bad[0]].tolist() == [28234.25, 28392.5, 28234.25, 28392.5]
