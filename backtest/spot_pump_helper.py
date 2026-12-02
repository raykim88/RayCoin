"""Spot dip-buy (live spot-1) with helper rules taken from the aggressive pump-fade signal (user 12/2):
  A) skip: do not buy a coin whose pump signal fired in the last `skip` bars
  B) sell: while holding, exit at the next open when the coin's pump signal fires (optionally only in profit)
Pessimistic fills: gaps through the stop fill at the open, stop is checked before tp inside a bar.
Usage: [RC_DATA=backtest/data_bithumb] python3 backtest/spot_pump_helper.py"""
import numpy as np
import engine as E
import run as R
import sl_width as W

# live spot-1: 6h -15% dip, sl 8 tp 15 trail 8/4, 12h, 4 slots, top-60 universe
DTH, DLOOK, SL, TP, TRAIL, HOLD = .15, 72, .08, .15, (.08, .04), 144


def pump_sig(m, k):
    """live aggr-4 entry: 2h > +10% or 1h > +8%, last 30m < +10%, top-60 by 24h value."""
    c = m.c; T = len(c)
    r2 = np.zeros(T); r2[24:] = c[24:] / c[:-24] - 1
    r1 = np.zeros(T); r1[12:] = c[12:] / c[:-12] - 1
    r30 = np.zeros(T); r30[6:] = c[6:] / c[:-6] - 1
    return ((r2 > .10) | (r1 > .08)) & (r30 < .10) & (W.rank[k] < 60)


def trade(m, i, sig, sell, sell_profit_only):
    e = i + 1
    if e >= len(m.c): return None
    px = m.o[e]; end = min(len(m.c) - 1, e + HOLD); peak = 0.0
    for j in range(e, end + 1):
        if (px - m.o[j]) / px >= SL and j > e: return j, (m.o[j] - px) / px - 2 * E.COST
        if (px - m.l[j]) / px >= SL: return j, -SL - 2 * E.COST
        fav = (m.h[j] - px) / px
        if fav >= TP: return j, TP - 2 * E.COST
        peak = max(peak, fav); cur = m.c[j] / px - 1
        if peak >= TRAIL[0] and cur <= peak - TRAIL[1]: return j, cur - 2 * E.COST
        if sell and j < end and sig[j] and (not sell_profit_only or cur > 0):
            return j + 1, m.o[j + 1] / px - 1 - 2 * E.COST
    return end, m.c[end] / px - 1 - 2 * E.COST


def trades(skip=0, sell=False, sell_profit_only=False):
    out = []
    for k, n in enumerate(W.names):
        m = R.M[n]; c = m.c
        sig = pump_sig(m, k)
        recent = np.zeros(len(c), bool)
        if skip:
            cs = np.r_[0, np.cumsum(sig)]
            idx = np.arange(len(c))
            recent = (cs[idx + 1] - cs[np.maximum(0, idx + 1 - skip)]) > 0
        d = np.zeros(len(c)); d[DLOOK:] = c[DLOOK:] / c[:-DLOOK] - 1
        ok = (d < -DTH) & (W.rank[k] < 60) & ~recent
        busy = -1
        for i in np.nonzero(ok)[0]:
            if i <= busy or i < 288: continue
            t = trade(m, i, sig, sell, sell_profit_only)
            if t: out.append((i + 1, t[0], t[1], n)); busy = t[0]
    return out


if __name__ == "__main__":
    H = R.T // 2; days = R.T / 288
    print(f"{E.DATA.name}: {len(W.names)} markets, {R.stamps[0]} .. {R.stamps[-1]} ({days:.0f}d)")
    print("variant                         n  win%   full%   1st%   2nd%  mdd%")
    C = [("live (no helper)", {}),
         ("A skip pump 2h", dict(skip=24)), ("A skip pump 6h", dict(skip=72)),
         ("A skip pump 12h", dict(skip=144)), ("A skip pump 24h", dict(skip=288)),
         ("B sell on pump", dict(sell=True)), ("B sell on pump if profit", dict(sell=True, sell_profit_only=True)),
         ("A6h + B", dict(skip=72, sell=True)), ("A6h + B profit", dict(skip=72, sell=True, sell_profit_only=True)),
         ("A12h + B", dict(skip=144, sell=True))]
    for name, kw in C:
        t = trades(**kw)
        f = E.portfolio(t, 4, 0, R.T); a = E.portfolio(t, 4, 0, H); b = E.portfolio(t, 4, H, R.T)
        print(f"{name:28s} {f['n']:4d} {f['win']:5} {f['ret']:7} {a['ret']:6} {b['ret']:6} {f['mdd']:5}", flush=True)
