# Simple index-futures ideas: none passes (exploration, 2027-01-01)
`research/run_ideas.py`, 17 ideas fixed in code before the first run. NQ and ES, 2010-06-06 .. 2024-08-08, repeated on
2024-08-09 .. 2026-04-14. Seen data, so exploration only. Data from 2026-04-15 on was not read.

## Method
- At most one trade per full session; prices are 1m opens at fixed New York times; "close" = 15:55. Definitions: `research/mmxm/ideas.py`.
- **Move** = average result per trade in units of the 20-session average daily range (`atr`), minus the average move of the same window, so market drift is
  not counted as timing. For the three plain "long" ideas and the breakouts with a stop nothing is taken off.
- Net = before that subtraction, after $2.50/contract/side and 1 tick each way (NQ 0.011, ES 0.023 per round trip on average).
- To pass: |t| > 3.18 (34 tests) and net > 0 in **both** markets, same sign in both halves.

## Result
| Idea | NQ move | t | NQ net | ES move | t | ES net | 2024-26 net NQ / ES |
|---|---|---|---|---|---|---|---|
| long overnight (close to 09:30) | +0.029 | +4.1 | +0.018 | +0.021 | +2.9 | -0.002 | +0.038 / +0.027 |
| long day (09:30 to close) | +0.016 | +1.7 | +0.005 | +0.016 | +1.7 | -0.007 | -0.012 / -0.017 |
| long 02:00 to 03:00 | +0.005 | +3.7 | -0.005 | +0.005 | +3.3 | -0.018 | +0.001 / -0.007 |
| gap fade (09:30 to close) | -0.006 | -0.6 | -0.019 | -0.011 | -1.2 | -0.036 | +0.017 / +0.051 |
| last half hour follows 16:00-10:00 | -0.001 | -0.4 | -0.012 | -0.001 | -0.4 | -0.024 | -0.002 / -0.005 |
| trend 20 days | +0.007 | +0.6 | +0.022 | -0.005 | -0.5 | +0.005 | +0.004 / -0.007 |
| trend 60 days | -0.004 | -0.4 | +0.018 | -0.007 | -0.6 | +0.011 | +0.004 / +0.010 |
| trend 250 days | -0.003 | -0.2 | +0.031 | -0.007 | -0.6 | +0.019 | +0.030 / +0.030 |
| reversal of yesterday | +0.016 | +1.4 | +0.001 | +0.012 | +1.1 | -0.014 | +0.052 / +0.061 |
| turn of month (last + first 3) | +0.007 | +0.3 | +0.041 | +0.002 | +0.1 | +0.015 | +0.006 / -0.012 |
| opening range 5m | +0.020 | +2.2 | +0.009 | +0.011 | +1.3 | -0.012 | +0.026 / +0.023 |
| opening range 5m + stop | +0.014 | +2.2 | +0.003 | +0.004 | +0.7 | -0.019 | +0.021 / -0.004 |
| opening range 15m | -0.001 | -0.2 | -0.012 | -0.005 | -0.6 | -0.028 | +0.015 / -0.013 |
| opening range 15m + stop | +0.009 | +1.3 | -0.002 | -0.003 | -0.5 | -0.026 | +0.036 / +0.002 |
| opening range 30m | +0.001 | +0.2 | -0.009 | -0.004 | -0.5 | -0.026 | +0.036 / +0.017 |
| opening range 30m + stop | +0.010 | +1.4 | -0.001 | -0.002 | -0.3 | -0.025 | +0.037 / +0.014 |
| break of yesterday's high / low | -0.004 | -0.3 | -0.014 | -0.002 | -0.2 | -0.025 | +0.043 / +0.021 |

1. **No idea passes.**
2. **Overnight long is the closest** (NQ t 4.1, ES 2.9), but it is market drift, not a separate edge:

| 2010-2024, 1 contract | $/year | Yearly Sharpe (ATR units) | Max drawdown $ |
|---|---|---|---|
| NQ always long, before costs and rolls | 21,420 | 1.01 | 120,650 |
| NQ overnight only, net | 10,201 | 0.67 | 81,800 |
| ES always long, before costs and rolls | 14,691 | 0.84 | 60,325 |
| ES overnight only, net | 698 | -0.08 | 53,830 |

   Trading in and out every day gave less than holding, also per unit of risk; in ES costs take nearly all of it. In 2024-26 the overnight
   part did better per unit of risk than holding (Sharpe 1.37 vs 0.68 NQ, 0.96 vs 0.56 ES), but that is 20 months.
3. **02:00-03:00 is statistically real over the whole period** (t 3.7 / 3.3) but smaller than cost, and nearly gone in the second half (0.009 -> 0.001, 0.010 -> 0.001).
4. **Trend** profits (250 days: net +0.031 / +0.019) are the market's rise: the move beyond drift is slightly negative at 60 and 250 days.
5. **Opening range:** 5 minutes is positive in NQ (t 2.2) but loses after costs in ES. 15 and 30 minutes show nothing over 2010-2024. All
   were better in the second half and in NQ 2024-26 (t up to 2.0). With 34 tests that is weak evidence.

## Limits
- One definition per idea, no filters or tuning. Other markets were not tested; trend following is normally run on dozens of markets.
- Early-close days are left out; a move across such a day counts toward the next full session.

## Where the project stands
Pre-registered needReversal test: failed. 168 signal tests: 0 pass. 34 simple-idea tests: 0 pass. More searching on the same two highly
correlated markets raises the chance of a lucky find, so any candidate from here needs the closed period or new data to count.
