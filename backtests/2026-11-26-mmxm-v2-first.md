# MMXM v2 strategy — first backtest (2026-11-26)
Script: `ICT MMXM v2 strategy` PRIVATE `USER;ffb2118daff34a098fb073bb11bc7718` v2.0 (file pine/strategies/mmxm_v2.pine).
Indicator `ICT MMXM v2` updated to v2.0 (`USER;127678405e174280aac9152bfa074d55`), compiles.

## v1 zero-trade bug
v2 hit a runtime error on first run: `strategy.entry` reused one id ("E") for long and short. The MCP backtest returns an
empty report on some runtime errors, which is the most likely cause of v1's 0 trades (v1 also mixed order/exit sequencing).
Fix: separate ids L / S, cancel the opposite id before placing. v1 is retired.

## Defaults
OC = 07:00-09:30 session window or EQ cluster; SMR raid in HTF (4H, 20 bars) premium/discount; score >= 3.0
(C CISD 2, I IFVG 2, M MSS 1.5, S SSMT 1.5, P point SMT 1.5, H HTF quadrant 1, m macro 0.5, T SMR window 0.5);
entry = IFVG retest limit if IFVG fired else market; stop = SMR extreme + 2 ticks; 4 contracts: TP1 2 at nearest opposite
ray >= minRoom, TP2 1 at OC near edge, runner 1 at OC far edge; stop to entry after TP1; phase gate on; macro filter off;
flat 15:55 NY; commission $2.50/contract/side, 1 tick slippage. Counts below are exit legs (one trade = up to 3 legs).

| Run | Period | Legs | Win% legs | PF | Net ($) | Long PF / net | Short PF / net | Max DD ($) |
|---|---|---|---|---|---|---|---|---|
| NQ1! 15m | 2026-06-02 → 11-26 | 345 | 11.6 | 0.70 | -73,640 | 0.39 / -112,475 | **1.65 / +38,835** | 133,425 |
| NQ1! 5m | 2026-10-05 → 11-26 | 225 | 16.4 | 0.81 | -28,380 | 0.52 / -56,825 | **1.84 / +28,445** | 48,515 |
| ES1! 15m (SMT vs NQ, minRoom 4) | 2026-06-04 → 11-26 | 303 | 16.8 | 0.70 | -24,265 | 0.53 / -23,395 | 0.97 / -870 | 33,615 |

Buy & hold over the same windows: NQ -85k (15m) / -94k (5m) per 4 contracts, ES -17.5k → strongly bearish sample.

## Findings
1. Shorts (MMSM) are profitable on NQ in both TFs (PF 1.65-1.84, avg win ~10x avg loss); longs (MMBM) lose everywhere.
   In a falling market this is expected — the bot has no HTF bias / draw-on-liquidity filter yet. Direction filter is the
   first fix (DOL / daily order flow), not parameter tuning.
2. Many losses exit on the entry bar with 2-10 point risk: stop just beyond the SMR extreme + market entry is too tight
   for 5m/15m noise. Next: entry only at the IFVG/FVG retest (no market fallback), stop beyond the entry array or
   >= 0.5 x ATR, and use bar magnifier for honest intrabar fills.
3. Win rate is low but payoff is high (runner to OC far side) — the model's edge, if any, is in the runner.
4. Sample is small (≈ 40-115 trades per run, one regime). Nothing here is significant; no OOS split possible with this depth.

## Next experiments (one change at a time)
- A: HTF bias filter (trade only toward the DOL / 4H-1D structure) → expect long side to stop bleeding.
- B: limit-only entries + min stop 0.5 x ATR + bar magnifier.
- C: macro filter on; confMin 4.0; score-bucket report (needs more trades → MT5 CFD history for research).

## Round 2 (same day, script v3.0) — NQ1! 15m, 2026-06 → 11-26
New inputs: HTF bias = daily structure (close beyond last daily swing, pivot 2); counter-trend trades capped at 2R
(all exits <= entry ± 2 x risk); entry type (limit-only = IFVG retest or first FVG after SMR, no market); min stop 0.5 x ATR.

| Run | Change vs baseline | Legs | Win% | PF | Net ($) | Long PF / net | Short PF / net | Max DD |
|---|---|---|---|---|---|---|---|---|
| Baseline v2.0 | — | 345 | 11.6 | 0.70 | -73,640 | 0.39 / -112,475 | 1.65 / +38,835 | 133,425 |
| **A** | + HTF bias, CT capped at 2R (market entries allowed, no min stop) | 224 | 21.9 | **0.95** | **-9,670** | 0.59 / -59,915 | **2.11 / +50,245** | 107,685 |
| B | A + limit-only entries + min stop 0.5 ATR | 63 | 36.5 | 0.63 | -34,450 | 0.34 / -49,865 | 1.83 / +15,415 | 60,105 |
| C | B + macro filter + score >= 4.0 | — | — | — | not run (TradingView daily quota) | — | — | — |

Reading:
- A is the clear improvement: the bias filter plus the 2R cap cut the loss by ~87% and lifted shorts (with-trend in this
  sample) to PF 2.1. Longs are still the whole problem: they were mostly counter-trend in a falling market.
- B made it worse: limit-only removed ~70% of trades and the wider minimum stop doubled the average loss
  (avg loss 2,348 vs 1,085) without raising the payoff enough. Keep market entries for now; revisit the stop as
  "beyond the entry array" rather than an ATR floor.
- Next: C on top of A (not B); A with counter-trend = Skip; same on ES1! 15m and NQ1! 5m.

## Round 3 (v3.1 / v3.2) — 2026-11-27, NQ1! / MNQ1! 15m, 2026-06-01 .. 2026-11-27

TradingView script versions: v4.0 = file v3.1 (nested PD + dynamic risk), v5.0 = file v3.2 (sizing fix attempt).
Baseline A (round 2, fixed 4 NQ, structure bias, PD off): 224 legs, PF 0.95, net -9,670, long PF 0.59, short PF 2.11.

| Run | Symbol | Settings | Legs | Win % | PF | Net $ | Max DD | Long PF / net | Short PF / net |
|---|---|---|---|---|---|---|---|---|---|
| R1 | NQ1! | v3.1 defaults: PD net>=2, PD bias (D zone), dynamic 5% | 138 | 1.4 | 0.06 | -47,460 | 47.5% | 0.00 / -16,645 | 0.08 / -30,815 |
| R2 | NQ1! | PD net>=2, PD bias, fixed 4 | 300 | 9.7 | 0.58 | -86,985 | 115k | 0.41 / -93,260 | 1.12 / +6,275 |
| R2s | NQ1! | PD net>=2, **structure bias**, fixed 4 | 199 | 17.1 | 0.93 | -11,295 | 92k | 0.61 / -46,740 | 1.87 / +35,445 |
| R4 | NQ1! | PD off, structure bias, dynamic 5% (v3.1) | 75 | 2.7 | 0.04 | -31,980 | 32.0% | 0.04 / -17,560 | 0.04 / -14,420 |
| R4b | NQ1! | same, v3.2 (0.1 steps) | 70 | 11.4 | 0.31 | -20,125 | 20.4% | 0.18 / -13,480 | 0.48 / -6,645 |
| R4m | MNQ1! | same, v3.2 integer MNQ, max 400, comm 0.62 | 190 | 20.0 | 0.43 | -19,911 | 24.8% | 0.43 / -12,710 | 0.43 / -7,201 |

Findings
1. **PD as the HTF bias is wrong in a falling market.** With bias = daily PD zone, price sat in the daily discount most of the period,
   so buys counted as with-trend (full targets) and sells as counter-trend (capped, half risk). Longs: 161 legs, PF 0.41.
   ICT reading: PD tells *where* to act within the order flow, not *which way* the order flow runs.
2. **PD as a location filter on top of structure bias (R2s) ~ neutral**: PF 0.93 vs 0.95, 11% fewer legs, short edge kept (PF 1.87).
3. **Dynamic sizing hurt badly, for two separate reasons.**
   a) Full-size NQ: once risk fell to the 1% floor, wide-stop setups could not afford 1 contract and were skipped; the trades that remained
      were tight-stop ones that mostly stopped on the entry bar (survivorship of the worst setups). Tight stops early also produced 40-lot trades.
   b) TradingView futures backtests reject fractional qty (0.1 NQ steps were rounded/refused; no trades after 2026-10-27), so the micro-step idea
      only works on the micro symbol itself (MNQ1!/MES1!).
   c) On MNQ with integer sizing (R4m) PF is still 0.43: equal-risk sizing weights tight-stop setups far more than wide-stop setups, and the
      fixed-size profit came mostly from wide-stop (larger-range) setups. So tight-stop setups have negative expectancy here.
4. Most stop-outs happen on the entry bar (15m). Stop placement (SMR extreme + 2 ticks) is too tight for 15m noise.

Not run (quota): R3 all-TF agree, R5 macro + conf>=4, R6 ES15, R7 NQ5, R8 skip CT.

Next (proposed)
- Bias = structure (default), PD = location filter (default `biasSrc` = Structure).
- Sizing on MNQ/MES symbols; risk 5% only after the edge is positive at fixed size; add min stop distance for sizing AND for the actual stop
  (e.g. stop = max(SMR extreme, entry ± 0.5-1 ATR) or beyond the entry FVG/OB) — re-test round 2 B idea with the stop beyond the array.
- Filter or down-weight tight-stop setups (stop < k x ATR) instead of up-sizing them.
