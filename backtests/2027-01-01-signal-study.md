# MMXM signals one by one: no usable effect (exploration, 2027-01-01)
`research/run_signal_study.py`, method fixed in code before the first run. NQ and ES, 15m and 1H, 2010-06-06 .. 2024-08-08, repeated on
2024-08-09 .. 2026-04-14. All of this is seen data, so this is exploration. Data from 2026-04-15 on was not read.

## Method
- Event = signal bar plus the direction the model expects. Entry at the next bar's open; price read after 1h, after 4h and at 15:55.
- **Move** = average move the expected way, minus the usual move of that market in the same hour and year, in ATR of the timeframe.
- t is clustered by session. 168 tests (14 signals x 2 markets x 2 timeframes x 3 horizons), so the bar is |t| > 3.62.
- Round-trip cost ($2.50/contract/side, 1 tick each way) in ATR: 1H NQ 0.066, ES 0.132; 15m NQ 0.153, ES 0.282.
- Checked: score letters equal those of the strategy, no lookahead, nothing found on random walks, a planted 0.3 ATR move is found.

## Result
1. **0 of 168 tests pass.** 12 exceed |t| 1.96 where about 8 are expected by chance, and 11 of those 12 point the **wrong** way.
2. **A move larger than cost is ruled out (95%) in 148 of 168 tests**, including all 56 at 1h. So this is not only lack of data.
3. One test has a positive net (NQ 1H full score + needReversal to 15:55: +0.005 ATR, t 1.2): zero for practical purposes.
4. The most consistent hint is against the model: in NQ a sweep that ES does not confirm (P) goes on instead of reversing (1h: t -3.2 on 1H,
   -2.9 on 15m, both halves). It misses the bar, ES shows the opposite sign, and 2024-26 is mixed on 1H.

### 1H, move after 4 hours (cost: NQ 0.066, ES 0.132)
| Signal | NQ n | NQ move | t | ES n | ES move | t | 2024-26 NQ / ES |
|---|---|---|---|---|---|---|---|
| sweep | 15,048 | +0.013 | +0.8 | 14,858 | +0.016 | +1.1 | -0.062 / +0.018 |
| SSMT alone | 15,748 | -0.016 | -1.3 | 15,748 | -0.008 | -0.7 | +0.068 / +0.066 |
| sweep + SMT (P) | 4,715 | -0.050 | -1.7 | 4,510 | +0.050 | +1.8 | -0.034 / +0.181 |
| sweep + SSMT (S) | 1,788 | +0.001 | +0.0 | 1,549 | -0.025 | -0.6 | -0.181 / +0.018 |
| sweep in premium/discount | 10,734 | +0.009 | +0.5 | 10,693 | +0.007 | +0.4 | -0.035 / +0.022 |
| sweep in outer quarter (H) | 8,039 | +0.031 | +1.4 | 7,998 | +0.013 | +0.6 | -0.064 / -0.012 |
| sweep in macro (m) | 15,048 | +0.013 | +0.8 | 14,858 | +0.016 | +1.1 | -0.062 / +0.018 |
| sweep in time window (T) | 2,536 | -0.056 | -1.3 | 2,063 | -0.052 | -1.2 | -0.327 / -0.193 |
| sweep -> CISD (C) | 7,686 | -0.010 | -0.5 | 7,583 | -0.005 | -0.3 | +0.018 / -0.052 |
| sweep -> MSS (M) | 5,395 | -0.029 | -1.2 | 5,100 | -0.023 | -1.0 | +0.006 / -0.069 |
| sweep -> IFVG (I) | 7,524 | +0.001 | +0.0 | 7,222 | +0.022 | +1.2 | -0.106 / -0.014 |
| raid beyond the OC | 2,778 | +0.001 | +0.0 | 2,745 | -0.008 | -0.2 | +0.009 / -0.139 |
| full score v3.3 | 2,492 | +0.020 | +0.6 | 2,502 | +0.013 | +0.4 | -0.019 / -0.105 |
| full score + needReversal | 2,035 | +0.042 | +1.1 | 2,068 | +0.050 | +1.3 | +0.101 / -0.074 |

### 15m, move after 4 hours (cost: NQ 0.153, ES 0.282)
| Signal | NQ n | NQ move | t | ES n | ES move | t | 2024-26 NQ / ES |
|---|---|---|---|---|---|---|---|
| sweep | 57,899 | +0.007 | +0.4 | 56,554 | +0.025 | +1.5 | -0.092 / -0.032 |
| SSMT alone | 27,631 | +0.009 | +0.4 | 27,632 | +0.015 | +0.9 | -0.042 / -0.020 |
| sweep + SMT (P) | 16,597 | -0.082 | -2.2 | 16,007 | +0.042 | +1.3 | -0.091 / -0.007 |
| sweep + SSMT (S) | 21,683 | -0.034 | -1.1 | 20,556 | +0.044 | +1.5 | -0.043 / -0.053 |
| sweep in premium/discount | 34,228 | -0.026 | -0.9 | 33,794 | +0.014 | +0.5 | -0.067 / +0.008 |
| sweep in outer quarter (H) | 23,185 | +0.012 | +0.3 | 22,644 | +0.006 | +0.2 | -0.064 / -0.033 |
| sweep in macro (m) | 16,474 | +0.032 | +1.1 | 16,048 | +0.033 | +1.2 | +0.014 / -0.008 |
| sweep in time window (T) | 9,162 | -0.059 | -1.0 | 8,410 | -0.032 | -0.7 | -0.310 / -0.177 |
| sweep -> CISD (C) | 28,615 | +0.015 | +0.8 | 27,928 | +0.007 | +0.5 | +0.044 / +0.043 |
| sweep -> MSS (M) | 18,813 | -0.008 | -0.3 | 17,473 | -0.008 | -0.3 | +0.139 / +0.170 |
| sweep -> IFVG (I) | 28,062 | +0.011 | +0.5 | 26,494 | +0.011 | +0.6 | +0.168 / +0.151 |
| raid beyond the OC | 5,511 | -0.142 | -2.3 | 5,925 | +0.032 | +0.7 | -0.253 / +0.077 |
| full score v3.3 | 4,945 | -0.116 | -1.9 | 5,251 | +0.022 | +0.5 | -0.175 / +0.212 |
| full score + needReversal | 4,648 | -0.044 | -0.8 | 4,924 | +0.053 | +1.1 | -0.063 / +0.071 |

## Side finding: a free half point on 1H
The macro letter `m` looks at the minute of the bar's open. A 1H bar always opens at minute 0, so `m` is **always on** there: every 1H
setup starts with 0.5 points and the 3.0 threshold is really 2.5. The Pine script has the same rule. Not changed.

## What this does and does not say
- It covers these coded definitions with fixed exit times. Stops and targets change the shape of results, but cannot create an average
  gain out of entries that have none.
- Discretionary reading of the chart, 1-5m entries and other markets were not tested. On lower timeframes cost weighs even more per ATR.
- Together with the failed pre-registered test: re-weighting these letters or tuning the threshold has nothing to build on.
