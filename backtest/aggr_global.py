"""Can the Upbit aggr edge be traded for real? Take every aggr-4 signal on Upbit (last N days), look up the same coin on
Binance (USDT spot, public data-api.binance.vision, a proxy for its perp), and replay the same short with the same exits on
the Binance price path. Reports coverage and the portfolio result of shorting abroad on Upbit's signal.
Usage: python3 backtest/aggr_global.py [days]"""
import csv, json, sys, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import engine as E
import run as R
import sl_width as W
import aggr_coin as A
import aggr_review as AR

DAYS = int(sys.argv[1]) if len(sys.argv) > 1 else 30
CACHE = Path(__file__).resolve().parent / "data_bn_sig"
CACHE.mkdir(exist_ok=True)


def get(url):
    for a in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as r:
                return json.load(r)
        except Exception:
            time.sleep(0.5 * 2 ** a)
    return None


def ts(s):
    return int(datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp() * 1000)


def binance_path(coin, t0, t1):
    """5-minute closes/highs/lows/opens on R.stamps grid between t0 and t1 (ms) for COINUSDT, or None if not listed."""
    f = CACHE / f"{coin}.json"
    if f.exists():
        rows = json.load(open(f))
    else:
        rows, start = [], t0
        while start < t1:
            k = get(f"https://data-api.binance.vision/api/v3/klines?symbol={coin}USDT&interval=5m&startTime={start}&limit=1000")
            if not k:
                break
            rows += k
            start = k[-1][0] + 300000
            if len(k) < 1000:
                break
            time.sleep(0.1)
        json.dump(rows, open(f, "w"))
    return {r[0]: (float(r[1]), float(r[2]), float(r[3]), float(r[4])) for r in rows} if rows else None


if __name__ == "__main__":
    T0 = R.T - DAYS * 288
    tr = [t for t in AR.trades() if t[0] >= T0]
    stamps = [ts(s) for s in R.stamps]
    coins = sorted({t[3][4:] for t in tr})
    print(f"upbit aggr-4 trades in last {DAYS}d: {len(tr)} on {len(coins)} coins", flush=True)
    paths = {}
    for c in coins:
        paths[c] = binance_path(c, stamps[T0] - 3600_000, stamps[-1] + 300_000)
    listed = {c for c, p in paths.items() if p}
    print(f"listed on Binance spot: {len(listed)}/{len(coins)} coins", flush=True)
    up_cov, bn = [], []
    for e, x, r, n in tr:
        c = n[4:]
        if c not in listed:
            continue
        p = paths[c]
        i = e - 1
        bars = [stamps[j] for j in range(i, min(x + 1, R.T))]
        if not all(b in p for b in bars):
            continue
        class M: pass
        m = M()
        m.o = np.array([p[b][0] for b in bars]); m.h = np.array([p[b][1] for b in bars])
        m.l = np.array([p[b][2] for b in bars]); m.c = np.array([p[b][3] for b in bars])
        t = A.trade(m, 0, AR.SL, AR.TP, AR.TRAIL, len(bars) - 2)
        if not t:
            continue
        up_cov.append((e, x, r, n))
        bn.append((e, i + 1 + t[0] - 1 if t[0] else x, max(-1.0, AR.LEV * t[1]), n))
    H = T0 + (R.T - T0) // 2
    allu = E.portfolio(tr, 4, T0, R.T)
    for name, t in (("upbit all signals", tr), ("upbit, coins also on Binance", up_cov), ("Binance short on Upbit signal", bn)):
        f = E.portfolio(t, 4, T0, R.T); a = E.portfolio(t, 4, T0, H); b = E.portfolio(t, 4, H, R.T)
        print(f"{name:32s} n{f['n']:4d} win {f['win']:5} full {f['ret']:9} ({a['ret']} / {b['ret']}) mdd {f['mdd']}")
    if up_cov:
        ur = np.array([t[2] for t in up_cov]) / AR.LEV; br = np.array([t[2] for t in bn]) / AR.LEV
        print(f"avg 1x move per trade: upbit {ur.mean()*100:+.2f}%  binance {br.mean()*100:+.2f}%  corr {np.corrcoef(ur, br)[0,1]:.2f}")
