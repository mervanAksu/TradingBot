"""Python port of pine/strategies/mmxm_v2.pine v3.3 (default trade path).

Same bar-close logic and order of operations as the Pine script. Not ported because they are off by default and did not help
in round 3: nested premium/discount filter, dynamic % risk. Drawings and stage labels have no effect on trades.
"""
from dataclasses import dataclass
from math import isnan, nan

import numpy as np

from .bars import atr as calc_atr, is_pivot, prev_range, since_open, structure_bias
from .broker import Broker


@dataclass(frozen=True)
class Params:
    # names and defaults = Pine inputs (checked by tests/test_strategy.py)
    swLen: int = 2
    maxRays: int = 8
    eqTolK: float = 0.25
    eqTolT: int = 4
    ocSrc: str = "Both"
    ocMinBars: int = 5
    ocMaxBars: int = 150
    ocMaxK: float = 4.0
    dispK: float = 1.0
    htfLook: int = 20
    zoneOn: bool = True
    smrWin: int = 20
    confMin: float = 3.0
    nQty: int = 4
    q1: int = 2
    q2: int = 1
    stopPad: int = 2
    minRoom: float = 15.0
    armBars: int = 30
    macroOn: bool = False
    phaseGate: bool = True
    flatOn: bool = True
    biasPiv: int = 2
    ctMode: str = "Cap at RR"
    ctRR: float = 2.0
    entryType: str = "Limit or market"
    minStopK: float = 0.0
    avgN: int = 20
    consK: float = 0.7
    # market and costs (strategy() header)
    tick: float = 0.25
    pointValue: float = 20.0
    commission: float = 2.5
    slippage: int = 1
    # research only, not in Pine
    limitThrough: int = 0         # ticks a limit must be traded through before it fills
    minRoomBp: float = 0.0        # >0: minRoom = this many basis points of the traded price instead of fixed points
    needReversal: bool = False    # require at least one of C / I / M, not just score
    drop: str = ""                # ablation: score letters that never count, e.g. "SP"
    legacyConfirm: bool = False   # v3.2 confirmation bug, to measure its effect


NQ = Params()
ES = Params(pointValue=50.0, minRoom=4.0)
WEIGHTS = {"C": 2.0, "I": 2.0, "M": 1.5, "S": 1.5, "P": 1.5, "H": 1.0, "m": 0.5, "T": 0.5}


def confirm_price(direction, extreme_bar, high, low, close, legacy=False):
    """Price allowed to confirm a reversal (direction +1 = raid of highs). On the extreme's own bar only the close is later."""
    if extreme_bar and not legacy:
        return close
    return low if direction == 1 else high


def is_flat(close_so, tf):
    """Exit now if one more bar would fill after 15:55 NY. close_so = bar close in minutes after 18:00 (15:55 = 1315)."""
    return close_so + tf > 1315


def run(df, other, tf, p=NQ, fine=None):
    """Backtest `df` (chart bars, `tf` minutes) with `other` = the correlated index. `fine` = finer bars of df for fills."""
    n, mt, sw = len(df), p.tick, p.swLen
    O, H, L, C = (df[k].tolist() for k in ("open", "high", "low", "close"))
    oth = other[["high", "low"]].reindex(df.index, method="ffill")
    oH, oL = oth.high, oth.low
    oH3, oL3 = oH.rolling(3).max().tolist(), oL.rolling(3).min().tolist()
    oHp, oLp = oH.rolling(2 * sw + 1).max().tolist(), oL.rolling(2 * sw + 1).min().tolist()
    oH, oL = oH.tolist(), oL.tolist()
    ATR = calc_atr(df).tolist()
    traded = (df.close - df.offset if "offset" in df else df.close).tolist()
    hHi, hLo = (x.tolist() for x in prev_range(df, 240, p.htfLook))
    BIAS = structure_bias(df, p.biasPiv).tolist()
    so = since_open(df.index)
    minute = df.index.minute.tolist()
    clock = ((so + 1080) % 1440).tolist()
    day = (df.index.tz_localize(None) + np.timedelta64(6, "h")).normalize().asi8.tolist()
    q90 = (so // 90).tolist()
    close_so = np.minimum(so + tf, 1380).tolist()
    times = df.index
    sub = np.searchsorted(fine.index, times) if fine is not None else None
    if fine is not None:
        F = fine[["open", "high", "low", "close"]].to_numpy()
        sub = sub.tolist() + [len(F)]
    macro = lambda m: m >= 50 or m < 10
    in_win = lambda m, a, b: a <= m < b

    br = Broker(mt, p.pointValue, p.commission, p.slippage, p.limitThrough)
    bs, ss = [], []                     # open rays: (price, bar, other index extreme)
    lastSL = lastSH = nan
    ocHi = ocLo = nan; ocLeft = -1; ocLive = False
    wH = wL = nan; wB = -1
    mDir = 0; mHi = mLo = nan
    lbf = lsf = nan
    rDir = 0; rExt = rCisd = rMss = rIfvg = nan; rBar = rExtB = -1
    rMac = rPt = rTw = fC = fM = fI = False
    pDir = 0; pStop = pLim = pDraw = pNear = nan; pBar = -1; pTag = ""; pScore = 0.0
    qH = qL = oqH = oqL = pH = pL = poH = poL = nan
    rngs = []; cons = False; ssBear = ssBull = False
    signals = []

    def series_open(i, up):
        s = 0
        while s < 10 and i - s > 0 and (C[i - s] <= O[i - s] if up else C[i - s] >= O[i - s]):
            s += 1
        e = s
        while e < 30 and i - e - 1 >= 0 and (C[i - e - 1] > O[i - e - 1] if up else C[i - e - 1] < O[i - e - 1]):
            e += 1
        return O[i - e]

    for i in range(n):
        o, h, l, c, a = O[i], H[i], L[i], C[i], ATR[i]
        if (br.pos or br.entry) and not br.quiet(h, l):
            br.bar(times[i], fine is not None and F[sub[i]:sub[i + 1]].tolist() or [(o, h, l, c)])
        tol = max(p.eqTolK * a, p.eqTolT * mt) if not isnan(a) else nan
        eq = (hHi[i] + hLo[i]) / 2

        # ── 90-minute quarters: range baseline, consolidation flag, SSMT
        if i == 0 or q90[i] != q90[i - 1] or day[i] != day[i - 1]:
            if not isnan(qH):
                rng = qH - qL
                base = sum(rngs) / len(rngs) if rngs else rng
                cons = rng < p.consK * base and not qH > pH and not qL < pL
                rngs.append(rng)
                if len(rngs) > p.avgN:
                    rngs.pop(0)
                pH, pL, poH, poL = qH, qL, oqH, oqL
            qH, qL, oqH, oqL = h, l, oH[i], oL[i]
            ssBear = ssBull = False
        else:
            qH, qL, oqH, oqL = max(qH, h), min(qL, l), max(oqH, oH[i]), min(oqL, oL[i])
        ssBear = ssBear or (qH > pH and oqH <= poH) or (qH <= pH and oqH > poH)
        ssBull = ssBull or (qL < pL and oqL >= poL) or (qL >= pL and oqL < poL)

        # ── swings -> liquidity rays and relative-equal OC candidates
        cHi = cLo = nan; cLeft = -1
        b = i - sw
        if b >= sw and is_pivot(H, b, sw, 1):
            ph = lastSH = H[b]
            m = [x for x in bs if abs(x[0] - ph) <= tol and p.ocMinBars <= b - x[1] <= p.ocMaxBars]
            if m:
                cHi, cLeft = max(ph, m[-1][0]), m[-1][1]
                cLo = min(L[cLeft:b + 1])
            bs = (bs + [(ph, b, oHp[i])])[-p.maxRays:]
        if b >= sw and is_pivot(L, b, sw, -1):
            pl = lastSL = L[b]
            m = [x for x in ss if abs(x[0] - pl) <= tol and p.ocMinBars <= b - x[1] <= p.ocMaxBars]
            if m and (isnan(cHi) or m[-1][1] > cLeft):
                cLo, cLeft = min(pl, m[-1][0]), m[-1][1]
                cHi = max(H[cLeft:b + 1])
            ss = (ss + [(pl, b, oLp[i])])[-p.maxRays:]

        # ── sweeps: most extreme level traded through this bar
        hit = [x for x in bs if h >= x[0] + mt]
        bsl = max(hit, key=lambda x: (x[0], x[1])) if hit else None
        bs = [x for x in bs if h < x[0] + mt]
        hit = [x for x in ss if l <= x[0] - mt]
        ssl = min(hit, key=lambda x: (x[0], -x[1])) if hit else None
        ss = [x for x in ss if l > x[0] - mt]

        # ── original consolidation and departure
        inS = in_win(clock[i], 420, 570)
        wasS = i > 0 and in_win(clock[i - 1], 420, 570)
        if inS:
            if not wasS:
                wH, wL, wB = h, l, i
            else:
                wH, wL = max(wH, h), min(wL, l)
        if not inS and wasS and p.ocSrc != "EQ cluster":
            ocHi, ocLo, ocLeft, ocLive = wH, wL, wB, True
        elif p.ocSrc != "Session window" and 0 < cHi - cLo <= p.ocMaxK * a and (not ocLive or cLeft >= ocLeft):
            ocHi, ocLo, ocLeft, ocLive = cHi, cLo, cLeft, True
        if ocLive:
            up, dn = c > ocHi and c - o >= p.dispK * a, c < ocLo and o - c >= p.dispK * a
            if up or dn:
                ocLive, mDir, mHi, mLo = False, 1 if up else -1, ocHi, ocLo
            elif i - ocLeft > 2 * p.ocMaxBars:
                ocLive = False

        # ── raid beyond the OC in HTF premium / discount
        if i >= 2:
            if l > H[i - 2]:
                lbf = H[i - 2]
            if h < L[i - 2]:
                lsf = L[i - 2]
        raid = 0
        if rDir == 0:
            if mDir == 1 and bsl and bsl[0] > mHi and (not p.zoneOn or h > eq):
                raid = 1
            elif mDir == -1 and ssl and ssl[0] < mLo and (not p.zoneOn or l < eq):
                raid = -1
        if raid:
            rDir, rExt, rBar, rExtB = raid, h if raid == 1 else l, i, i
            rCisd = series_open(i, raid == 1)
            rMss, rIfvg = (lastSL, lbf) if raid == 1 else (lastSH, lsf)
            rPt = oH3[i] < bsl[2] if raid == 1 else oL3[i] > ssl[2]
            rMac = macro(minute[i])
            rTw = in_win(clock[i], 510, 600) or in_win(clock[i], 690, 750)
            fC = fM = fI = False

        # ── confirmation score
        if rDir:
            if rDir * ((h if rDir == 1 else l) - rExt) > 0:
                rExt, rExtB = (h if rDir == 1 else l), i
                rCisd = series_open(i, rDir == 1)
                fC = fM = fI = False
            px = confirm_price(rDir, i == rExtB, h, l, c, p.legacyConfirm)
            fC = fC or rDir * (rCisd - px) >= mt
            fM = fM or rDir * (rMss - px) >= mt
            fI = fI or rDir * (rIfvg - c) > 0
            q = 0.25 * (hHi[i] - hLo[i])
            hq = rExt >= hLo[i] + 3 * q if rDir == 1 else rExt <= hLo[i] + q
            on = dict(C=fC, I=fI, M=fM, S=ssBear if rDir == 1 else ssBull, P=rPt, H=hq, m=rMac, T=rTw)
            comp = "".join(k for k, v in on.items() if v and k not in p.drop)
            score = sum(WEIGHTS[k] for k in comp)
            if score >= p.confMin and (not p.needReversal or set(comp) & set("CIM")):
                pDir, pBar, pTag, pScore = -rDir, i, comp, score
                pStop = rExt + rDir * p.stopPad * mt
                pLim = rIfvg if fI else nan
                pDraw, pNear = (mLo, mHi) if rDir == 1 else (mHi, mLo)
                signals.append((times[i], pDir, score, comp, i == rBar))
                rDir = mDir = 0
            elif i - rBar > p.smrWin:
                rDir = 0

        # ── orders (work from the next bar)
        flat = p.flatOn and is_flat(close_so[i], tf)
        ph_block = cons and qH - qL < (sum(rngs) / len(rngs) if rngs else 0.0)
        can = (not p.macroOn or macro((clock[i] + tf) % 60)) and not flat and (not p.phaseGate or not ph_block)
        limit_only = p.entryType != "Limit or market"
        if pDir and br.pos == 0:
            if isnan(pLim) and limit_only and i > pBar and i >= 2:
                if pDir == -1 and h < L[i - 2]:
                    pLim = h
                if pDir == 1 and l > H[i - 2]:
                    pLim = l
            ct = BIAS[i] != 0 and pDir != BIAS[i]
            if ct and p.ctMode == "Skip":
                pDir = 0
        if pDir and br.pos == 0:
            d = pDir
            ref = c if isnan(pLim) else pLim
            stp = d * min(d * pStop, d * ref - p.minStopK * a)
            room = p.minRoomBp / 1e4 * traded[i] if p.minRoomBp else p.minRoom
            between = lambda x: d * (x - ref) > room and d * (pDraw - x) > 0
            cand = [x[0] for x in (bs if d == 1 else ss) if between(x[0])]
            if cand:
                t1 = min(cand, key=lambda x: d * x)
            elif between(pNear):
                t1 = pNear
            else:
                t1 = (ref + pDraw) / 2 if d * (pDraw - ref) > 2 * room else nan
            t2 = pNear if d * (pNear - t1) > 0 and d * (pDraw - pNear) > 0 else (t1 + pDraw) / 2
            dr = pDraw
            if ct and p.ctMode == "Cap at RR":
                cap = ref + d * p.ctRR * abs(ref - stp)
                t1, t2, dr = (cap if isnan(x) else d * min(d * x, d * cap) for x in (t1, t2, dr))
            adverse, favour = (l, h) if d == 1 else (h, l)
            gone = i - pBar > p.armBars or d * (adverse - stp) <= 0 or d * (favour - t1) >= 0
            ok = not isnan(t1) and d * (ref - stp) > 0 and (not limit_only or not isnan(pLim))
            br.entry = None
            if gone:
                pDir = 0
            elif ok and can:
                legs = [("TP1", p.q1, t1), ("TP2", p.q2, t2), ("OC", p.nQty - p.q1 - p.q2, dr)]
                br.entry = dict(dir=d, limit=None if isnan(pLim) else pLim, stop=stp, legs=legs,
                                info=dict(tag=pTag, score=pScore, ct=ct, atr=a, targets=(t1, t2, dr), market=isnan(pLim)))
        if br.pos:
            pDir = 0
            if abs(br.pos) < p.nQty:
                br.stop = br.avg  # break-even from the next bar on, like the Pine script
        if flat:
            br.entry, pDir = None, 0
            br.close_req = br.pos != 0
    return br.trades, signals
