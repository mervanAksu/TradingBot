import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mmxm import bars  # noqa: E402


def make_1m(days, seed):
    """Two correlated random walks on the CME session grid (18:00-17:00 NY, Sun-Fri). No edge by construction."""
    rng = np.random.default_rng(seed)
    opens = pd.date_range("2026-01-04 18:00", periods=days, freq="D")
    opens = opens[opens.day_of_week.isin([6, 0, 1, 2, 3])]
    wall = (opens.to_numpy()[:, None] + np.arange(1380) * np.timedelta64(1, "m")).ravel()
    idx = pd.DatetimeIndex(wall).tz_localize(bars.NY)
    busy = np.where((idx.hour >= 8) & (idx.hour < 16), 2.0, 0.8)
    common = rng.standard_t(4, (len(idx), 4))
    out = []
    for start, scale in ((20000, 3.0), (6000, 0.8)):
        step = (common * 0.9 + rng.standard_t(4, (len(idx), 4)) * 0.45) * busy[:, None] * scale / 2
        path = (start + step.ravel().cumsum()).reshape(-1, 4)
        o = np.r_[start, path[:-1, -1]]
        full = np.c_[o, path]
        out.append(pd.DataFrame(dict(open=o, high=full.max(1), low=full.min(1), close=path[:, -1]), index=idx))
    return out


@pytest.fixture(scope="session")
def market():
    nq, es = make_1m(300, 3)
    return dict(nq1=nq, es1=es, nq=bars.resample(nq, 15), es=bars.resample(es, 15))
