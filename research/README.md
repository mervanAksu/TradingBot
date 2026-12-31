# research/ — local backtests without TradingView

Python port of the default trade path of `pine/strategies/mmxm_v2.pine` v3.3. Needs Python 3.12, numpy, pandas, pyarrow, pytest.

| File | What |
|---|---|
| `mmxm/bars.py` | CSV loading, resampling, 4H range and daily structure bias from completed bars only |
| `mmxm/strategy.py` | signals, score, targets and stops; `Params` = the Pine inputs |
| `mmxm/broker.py` | order simulator: next-bar fills, gaps, partial exits, slippage, commission |
| `mmxm/report.py` | trade-level statistics (partials of one trade are counted together) and red flags |
| `run_backtest.py` | command line |
| `run_random_entry.py` | model trades vs the same trades on random days (`mmxm/random_entry.py`), IS only |
| `build_databento.py` | Databento 1m CSV(.zst) -> `data/{nq,es}_1m.parquet`, rolled and back-adjusted (`mmxm/databento.py`) |
| `run_preregistered.py` | the frozen needReversal test; rules in `backtests/2026-12-31-preregistration-needReversal.md` |
| `run_signal_study.py` | move after each signal on its own (`mmxm/events.py`); result in `backtests/2027-01-01-signal-study.md` |
| `run_ideas.py` | 17 simple ideas, overnight, opening range, trend and others (`mmxm/ideas.py`); result in `backtests/2027-01-01-simple-ideas.md` |
| `fetch_yahoo.py` | free NQ=F / ES=F bars into `data/` (15m: 60 days, 1h: 730 days); needs a current yfinance, 0.2.37 fails |

## Run
```
python research/run_backtest.py --symbol NQ --bars research/data/nq_1m.parquet --other research/data/es_1m.parquet --tf 60
python -m pytest research/tests
```
- CSV columns: `time,open,high,low,close`. `time` is the bar OPEN, as epoch seconds or ISO text (`--tz` if it has no offset).
- Bars finer than `--tf` are resampled and also decide the order of fills inside a bar. Prefer 1m data.
- The pre-registered test ran on 2027-01-01 and failed (`backtests/2027-01-01-needReversal-preregistered-result.md`). 2010-06 .. 2024-08 is
  now seen data: fine for exploring, not for confirming.
- **Careful:** with the Databento files `--oos` starts in late December 2021, not at 2026-04-15. Data from 2026-04-15 on stays closed.
- Prints the oldest 70% (IS). `--oos` prints the newest 30%: use it once per strategy version (backtest protocol).
- Prints from the 17:00-18:00 break are dropped and single bad opens are repaired (`bars.clean`, CSV only); repairs are listed in the output.
- `research/data/` is git-ignored: do not commit vendor data.

## Research switches (not in Pine; all off by default)
`needReversal` (require C, I or M, not score alone) · `drop=SP` (ablation: these score letters never count) ·
`minRoomBp=5.5` (room to target in basis points of the traded price) ·
`limitThrough=1` (limits fill only when traded through) · `legacyConfirm` (the v3.2 confirmation bug).

## What the tests cover
Inputs, weights and costs equal the Pine file; no trade changes when the future is cut off; the sell and buy models are exact
mirrors; flat by 15:55; hand-checked fills. On random walks (4 x 420 days, 1,026 trades) the mean trade without costs is
+80 +/- 248 USD, so the simulator shows no detectable bias.

## Limits
- **Not yet compared trade by trade with TradingView.** The tie rule of `ta.pivothigh/low` and the 4H/daily session anchoring
  (18:00 NY) are assumptions until then.
- Not ported: nested premium/discount filter and dynamic % risk (off by default, no help in round 3).
- Yahoo bars: roll gaps are not adjusted (Databento files are). On early-close days the 15:55 exit has no bar to act on.
- Size is the script's 4 contracts, not the protocol's 1, because the exits need partials.
