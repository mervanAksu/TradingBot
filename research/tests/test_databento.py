import pandas as pd

from mmxm import bars, databento

HEAD = "ts_event,rtype,publisher_id,instrument_id,open,high,low,close,volume,symbol\n"


def test_expiry_decade():
    assert databento.expiry("NQU0", 2010) == (2010, 9) and databento.expiry("NQH0", 2019) == (2020, 3)


def test_roll_uses_previous_session_and_removes_the_jump(tmp_path):
    rows = []
    vols = {"NQM4": [900, 400, 50, 10], "NQU4": [100, 600, 950, 990]}  # volume moves during the second session
    for s, day in enumerate(("2024-06-10", "2024-06-11", "2024-06-12", "2024-06-13")):
        for m in range(3):
            t = pd.Timestamp(f"{day} 14:0{m}", tz="UTC")
            for sym, base in (("NQM4", 19000), ("NQU4", 19250)):
                p = base + 10 * s + m
                rows.append(f"{t:%Y-%m-%dT%H:%M:%S}.000000000Z,33,1,1,{p},{p + 1},{p - 1},{p},{vols[sym][s]},{sym}")
            rows.append(f"{t:%Y-%m-%dT%H:%M:%S}.000000000Z,33,1,1,250,250,250,250,99999,NQM4-NQU4")
    f = tmp_path / "x.csv"
    f.write_text(HEAD + "\n".join(rows) + "\n")
    df, rolls = databento.continuous(databento.read(f, ("NQ",))["NQ"])
    assert [(str(r.session.date()), r.old, r.new, r.gap) for r in rolls.itertuples()] == [("2024-06-12", "NQM4", "NQU4", 250.0)]
    assert df.close.tolist() == [19250 + 10 * s + m for s in range(4) for m in range(3)]
    assert (df.close - df.offset).tolist()[:6] == [19000 + 10 * s + m for s in range(2) for m in range(3)]
    df.to_parquet(tmp_path / "x.parquet")
    assert bars.load(tmp_path / "x.parquet").equals(df[[*bars.OHLC, "offset"]])
