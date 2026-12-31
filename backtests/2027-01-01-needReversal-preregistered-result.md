# Pre-registered test of needReversal: FAIL (run once, 2027-01-01)
Rules: `2026-12-31-preregistration-needReversal.md`. All nine code and data fingerprints matched before the run.
1H, 1m fills, 2010-06-06 .. 2024-08-08. 2026-04-15 onward stays closed. Raw output: `research/data/prereg_{NQ,ES}.txt` (local).

## Decision
| Market | Trades | Model, ATR/trade | Random (95%) | p | Net $ | PF | Condition met? |
|---|---|---|---|---|---|---|---|
| NQ | 1,295 | -0.056 | -0.057 (-0.138 .. 0.024) | 0.490 | 33,861 | 1.02 | no: p |
| ES | 1,273 | -0.015 | -0.109 (-0.189 .. -0.028) | 0.011 | -13,791 | 0.99 | no: net $ below 0 |

Neither "pass" nor "one market only" applies. Per the plan **needReversal is dropped** and these 14 years are not used to rescue it.

## Reading
1. **NQ timing is the same as random.** The sample is more than twice the 540 trades planned for, so the NQ lead on 2024-2026 was most likely chance.
2. **ES entries beat random entries, but not costs.** Random entries lose 0.109 ATR per trade, the model 0.015. That is a smaller loss, not a profit.
3. All dollar intervals include zero: NQ -181 .. 244, ES -141 .. 117 per trade.

## Secondary (description only, cannot change the decision)
| Variant | NQ PF | NQ net $ | ES PF | ES net $ |
|---|---|---|---|---|
| Primary | 1.02 | 33,861 | 0.99 | -13,791 |
| Long | 0.99 | -10,495 | 1.10 | 48,158 |
| Short | 1.06 | 44,356 | 0.88 | -61,949 |
| Before 2017-07-20 | 0.79 | -60,645 | 0.93 | -19,401 |
| From 2017-07-20 | 1.08 | 94,506 | 1.01 | 5,610 |
| 3 ticks slippage | 0.97 | -40,439 | 0.82 | -198,196 |
| Limits must trade through | 1.02 | 26,554 | 0.96 | -38,671 |
| Fixed room as in Pine | 1.03 | 44,872 | 1.01 | 11,420 |
| v3.3, needReversal off | 1.05 | 60,902 | 0.86 | -148,187 |

- Max drawdown at 4 contracts: NQ 138,642, ES 68,978. Without the best 5 trades both markets lose (-64,061 / -78,304).
- Long / short preferences point in opposite directions in the two markets, so there is no side to keep.
- v3.3 as it stands in Pine also shows no profit worth the drawdown. It was not tested against random entries here.

## Scope
This covers these rules on 1H with these exits. It does not test 5m / 15m, or ICT ideas in general. The engine is still not compared
trade by trade with TradingView. These 14 years are now seen: later ideas may be explored on them, but not confirmed on them.
