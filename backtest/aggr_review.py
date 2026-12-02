"""12/2 weekly review of the live aggressive sleeve (aggr-4, 5x): does a same-coin cooldown after a stop (or after
any exit), or skipping conviction-0 entries, help on both exchanges and both halves? Pessimistic stops.
Usage: [RC_DATA=backtest/data_bithumb] python3 backtest/aggr_review.py"""
import numpy as np
import engine as E
import run as R
import sl_width as W
import aggr_coin as A

SL, TP, TRAIL, HOLD, LEV = .06, .08, (.04, .02), 72, 5


def score(m, i, r2):
    c, v = m.c, m.v
    r30 = c[i] / c[i - 6] - 1
    vs = v[i - 24:i].sum() / max(v[i - 288:i - 24].mean() * 24, 1e-9)
    r24 = c[i] / c[max(0, i - 288)] - 1
    return int(.06 <= r30 < .10) + int(4 <= vs < 8) + int(r24 < .20) + int(.20 <= r2 < .30)


def trades(cool_stop=0, cool_any=0, skip0=False):
    out = []
    for k, n in enumerate(W.names):
        m = R.M[n]; c = m.c; T = len(c)
        r2 = np.zeros(T); r2[24:] = c[24:] / c[:-24] - 1
        r1 = np.zeros(T); r1[12:] = c[12:] / c[:-12] - 1
        r30 = np.zeros(T); r30[6:] = c[6:] / c[:-6] - 1
        ok = ((r2 > .10) | (r1 > .08)) & (r30 < .10) & (W.rank[k] < 60)
        busy, last_stop, last_exit = -1, -10 ** 9, -10 ** 9
        for i in np.nonzero(ok)[0]:
            if i <= busy or i < 288: continue
            if i - last_stop < cool_stop or i - last_exit < cool_any: continue
            if skip0 and score(m, i, r2[i]) == 0: continue
            t = A.trade(m, i, SL, TP, TRAIL, HOLD)
            if not t: continue
            out.append((i + 1, t[0], max(-1.0, LEV * t[1]), n)); busy = t[0]; last_exit = t[0]
            if t[1] <= -SL: last_stop = t[0]
    return out


if __name__ == "__main__":
    H = R.T // 2; days = R.T / 288
    print(f"{E.DATA.name}: {len(W.names)} markets, {R.stamps[0]} .. {R.stamps[-1]} ({days:.0f}d)")
    print("variant                          n  win%     full%     1st%     2nd%  mdd%")
    C = [("live aggr-4", {})]
    for h in (1, 2, 6, 24):
        C.append((f"cool after stop {h}h", dict(cool_stop=12 * h)))
    for h in (1, 6):
        C.append((f"cool after any exit {h}h", dict(cool_any=12 * h)))
    C += [("skip score0", dict(skip0=True)), ("skip0 + cool stop 6h", dict(skip0=True, cool_stop=72))]
    for name, kw in C:
        t = trades(**kw)
        f = E.portfolio(t, 4, 0, R.T); a = E.portfolio(t, 4, 0, H); b = E.portfolio(t, 4, H, R.T)
        print(f"{name:28s} {f['n']:4d} {f['win']:5} {f['ret']:9} {a['ret']:8} {b['ret']:8} {f['mdd']:5}", flush=True)
