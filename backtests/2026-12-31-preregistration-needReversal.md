# Pre-registration: needReversal on 14 unseen years (written 2026-12-31, before the run)
Nothing below may change after the run. No strategy result from before 2024-08-09 has been looked at in this project.

## Question
Does MMXM v3.3 with `needReversal` (at least one of C / I / M, not score alone) time entries better than chance on 1H?

## Data
Databento GLBX.MDP3 ohlcv-1m, NQ and ES outright contracts, checksums verified. `research/build_databento.py` builds one series per root:
front contract by the previous session's volume, never rolling back, back-adjusted by the price difference at each of 67 rolls.

| Period | Use |
|---|---|
| 2010-06-06 .. 2024-08-08 | **this test**, once |
| 2024-08-09 .. 2026-04-14 | already seen (IS of the Yahoo runs); rehearsal only |
| 2026-04-15 .. | stays closed for v3.3 / needReversal on 1H; earlier TradingView rounds did use parts of it |

Checks: no invalid bars or off-tick prices. Missing weekdays are holidays plus 2014-06-12, 06-13, 09-23, 09-24 and 09-25 (vendor gaps).
Outside roll weeks 98% of NQ and 99% of ES hourly highs and lows match Yahoo within 2 ticks.

## Setup (constants in `research/run_preregistered.py`)
- 1H bars, fills on 1m bars, both markets, v3.3 defaults, `needReversal=True`, $2.50/contract/side, 1 tick slippage, 4 contracts.
- **One change:** the minimum room to target is 5.5 basis points of the traded price instead of 15 / 4 points. That equals the Pine values
  at late-2026 prices; at 2010 prices the fixed points would be a filter many times stricter. On the seen period it changes 0-1 trades.
- Random test: each trade replayed on up to 200 random days within 365 days, same hour, side, size, costs and exit rules, distances
  scaled by ATR; 20,000 random sets, seed 0.

## Primary measure and decision
Mean net P&L per trade in ATR units (otherwise the volatile recent years decide everything). p = share of random sets at least as good.

| Outcome | Condition | Then |
|---|---|---|
| Pass | p < 0.05 in **both** NQ and ES, and net $ > 0 in both | open the closed period once, same rules |
| One market only | that market p < 0.025 and net $ > 0 | a lead, not a result; needs new data |
| Fail | anything else | drop needReversal; no tuning on these 14 years to rescue it |

Expected about 1,200-1,300 trades per market. Fewer than 540 in a market would make a fail inconclusive for a small edge.

## Secondary (described, never used to decide)
$ per trade, long / short, first / second half, 3 ticks slippage, limits that must trade through, fixed room, v3.3 without needReversal.

## Known limits
- The rules come from ICT material and TradingView rounds of 2024-2026: these years are unseen by us, not by the authors of the ideas.
- The engine is not yet compared trade by trade with TradingView.
- On early-close days the 15:55 exit has no bar, so a position can stay open into the next session (model and random trades alike).
- Until 2015 the exchange also traded 17:00-17:15 and paused 16:15-16:30; prints from 17:00-18:00 are dropped.

## Rehearsal on the seen period (checks the code, not the idea)
| Market | Trades | PF | Net $ | p (ATR) | Same period on Yahoo bars |
|---|---|---|---|---|---|
| NQ | 156 | 1.38 | 164,816 | 0.297 | 157 trades, PF 1.41, 192,620 |
| ES | 139 | 0.84 | -42,439 | 0.680 | 139 trades, PF 1.09, 23,445 |

The ES profit reported from Yahoo does not survive better data. Replacing only the bars already turns it into -29,628 (roll adjustment and
1m fills add little): small price differences swap about one trade in seven. The earlier ES figure should not be relied on.

## Frozen code (SHA-256, first 16 digits)
- `research/run_preregistered.py` 48c55b7e32924b05
- `research/mmxm/strategy.py` 59cd5ad72c8df1e5
- `research/mmxm/broker.py` 3a70953691eb9e3c
- `research/mmxm/bars.py` 473f902551e9444c
- `research/mmxm/random_entry.py` 87d27bc93178c8e5
- `research/mmxm/report.py` 2a67e9832640a85a
- `research/mmxm/databento.py` f1b013006fc13056
- `research/data/nq_1m.parquet` 41f020accd2b7f15
- `research/data/es_1m.parquet` 0affc83b3144d316
