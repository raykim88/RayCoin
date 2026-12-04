#!/usr/bin/env python3
"""RayCoin leveraged futures paper trader (long/short, 2x-10x), built on paper_trader_v2.

Upbit has no futures or short selling, so this SIMULATES USDT-M style perpetuals on Upbit KRW prices:
  - margin $10 per position, isolated; fee 0.05% of notional per side (Binance-futures taker)
  - ROE (return on margin) = side * lev * price change - fees
  - liquidation when the 1-minute candle's low (long) / high (short) crosses the liquidation price
    long  liq = entry * (1 - 1/lev + MMR),  short liq = entry * (1 + 1/lev - MMR)  -> margin lost
  - funding fees are ignored (30-minute holding periods)
Direction: 15-min momentum + 3 x 5-min slope (long if > 0, short if < 0); RSI > 78 leans short,
RSI < 22 leans long (mean reversion).
Leverage: the largest of 2/3/5/10x whose liquidation distance is >= 4 x the expected 30-minute move
(1-min volatility x sqrt(30)).
Exit rules (+tp / sl / hard / trail) are in ROE %. Held positions whose signal flips strongly are reversed
when the expected move covers the switching cost.
"""
import argparse
import json
import math
import time

import paper_trader as v1
import paper_trader_v2 as v2

FEE = float(__import__("os").environ.get("RC_FEE", "0.0005"))   # per side, on notional (Bithumb shadow: 0.0025)
MMR = 0.005           # maintenance margin rate
LEVS = [2, 3, 5, 10]
FLIP_SIGNAL = 2.5     # default |momentum signal| (%) needed to reverse a held position (tuned hourly)
FLIP_MIN_HOLD = 10    # minutes a position must be held before it may be reversed
MIN_SIGNAL = 1.0      # |momentum signal| (%) needed to open a new position
MAX_WEIGHT = 0.40     # at most 40% of equity in one position
MIN_MARGIN = 3.0      # skip entries smaller than $3
# cross-sectional reversal (backtest/xs12h.py): every 12h at 09:00/21:00 KST rank the 30 most-traded
# coins by their 24h return, LONG the 3 biggest losers and SHORT the 3 biggest winners at 1x.
XS_K = 3
XS_LOOKBACK_H = 24
XS_SL = 5.0            # price % against the position -> stop
XS_UNIVERSE = 30
STOP_BAN = 60          # minutes a coin is banned after a stop-loss (review-5)


class FuturesBot(v2.Bot):
    MODE = "futures"
    # bounded grids: very tight stops / far targets overfit one hour of noise (review-3)
    TPS = [8.0, 10.0, 12.0, 15.0, 20.0, 25.0, 30.0]
    SLS = [-8.0, -10.0, -12.0, -15.0, -20.0, -25.0]

    def __init__(self, args):
        super().__init__(args)
        self.params = dict(tp=20.0, sl=-20.0, hard=-40.0, trail=5.0, steep=0.4, margin=0.7, flip=FLIP_SIGNAL,
                           entry_min=0.5)
        self.flips = []      # keys of positions opened by a direction flip

    # ---------- direction & leverage ----------
    @staticmethod
    def signal(row):
        return row["mom15"] + 3 * row.get("slope5", 0.0)

    def decide(self, row):
        if row.get("force_side"):
            lev = int(row.get("lev_hint") or self.params.get("force_lev", 1)) if self.params.get("strategy") == "pump" else 1
            row["side"], row["lev"] = row["force_side"], lev
            return (1 if row["force_side"] == "LONG" else -1), lev
        sig = self.signal(row)
        side = 1 if sig >= 0 else -1
        if row["rsi"] > 78:
            side = -1
        elif row["rsi"] < 22:
            side = 1
        move30 = max(row["vol"], 0.05) * math.sqrt(30)          # expected 30-min move, %
        lev = max([l for l in LEVS if 100 / l >= 4 * move30] or [LEVS[0]])
        lev = min(lev, int(self.params.get("max_lev", 10)))
        row["side"], row["lev"] = ("LONG" if side > 0 else "SHORT"), lev
        return side, lev

    def scan(self, extra):
        if self.xs_mode():
            return []
        rows = v2.scan(extra)
        for r in rows:
            self.decide(r)
        return rows

    # ---------- accounting ----------
    def path_fee(self, p):
        return 2 * FEE * p.get("lev", 1) * 100

    def derive_params(self):
        tp, sl = self.params["tp"], self.params["sl"]
        self.params["steep"] = round(max(0.3, tp / 50), 2)        # price %/min in the trade's direction
        self.params["trail"] = round(max(2.0, tp / 4), 2)         # ROE points from the peak
        self.params["hard"] = round(max(-80.0, min(sl * 2, sl - 5)), 2)

    def pnl(self, p, px):
        if "side" not in p:   # spot position from the earlier rounds
            return super().pnl(p, px)
        side, lev = (1 if p["side"] == "LONG" else -1), p["lev"]
        ret = (px / p["entry"] - 1) * side
        fees = FEE * lev * (1 + px / p["entry"])
        return lev * ret - fees

    # ---------- 12/4 (user): aggr-5 trades only coins with an OKX USDT perpetual, priced on OKX ----------
    def okx_on(self):
        return self.params.get("price_src") == "okx"

    def okx_px(self):
        """Last price of every OKX USDT perpetual, keyed by base symbol (one public call). {} on failure."""
        import urllib.request
        try:
            req = urllib.request.Request("https://www.okx.com/api/v5/market/tickers?instType=SWAP",
                                         headers={"User-Agent": "curl/8.0"})
            r = json.load(urllib.request.urlopen(req, timeout=10))
            return {d["instId"][:-10]: float(d["last"]) for d in r.get("data", []) if d["instId"].endswith("-USDT-SWAP")}
        except Exception as e:
            self.log(f"WARN okx price: {e!r}")
            return {}

    def okx_prices(self, opens):
        """market -> OKX price for open OKX-priced positions; positions without a quote are left out (never
        mixed with Upbit KRW prices, whose units differ)."""
        q = self.okx_px()
        return {p["market"]: q[p["symbol"]] for p in opens if p.get("px_src") == "okx" and p["symbol"] in q}

    def okx_ctval(self, sym):
        if not hasattr(self, "_ctval"):
            import urllib.request
            try:
                req = urllib.request.Request("https://www.okx.com/api/v5/public/instruments?instType=SWAP",
                                             headers={"User-Agent": "curl/8.0"})
                r = json.load(urllib.request.urlopen(req, timeout=15))
                self._ctval = {d["instId"][:-10]: float(d["ctVal"]) for d in r.get("data", []) if d["instId"].endswith("-USDT-SWAP") and d.get("ctVal")}
            except Exception as e:
                self.log(f"WARN okx ctVal: {e!r}")
                return None
        return self._ctval.get(sym)

    def okx_fill(self, sym, side, sizes):
        """12/4 slippage record: walk the live OKX order book (400 levels) for a market order of each USD notional.
        side 'sell' (short entry) eats bids, 'buy' (short exit) eats asks. Returns ({usd: (vwap, slip%)}, mid);
        slip% < 0 means a worse fill than the mid price; None for a size the book cannot fill."""
        import urllib.request
        ct = self.okx_ctval(sym)
        if not ct:
            return None, None
        try:
            req = urllib.request.Request(f"https://www.okx.com/api/v5/market/books?instId={sym}-USDT-SWAP&sz=400",
                                         headers={"User-Agent": "curl/8.0"})
            b = json.load(urllib.request.urlopen(req, timeout=10))["data"][0]
        except Exception as e:
            self.log(f"WARN okx book {sym}: {e!r}")
            return None, None
        bids, asks = [(float(x[0]), float(x[1])) for x in b["bids"]], [(float(x[0]), float(x[1])) for x in b["asks"]]
        if not bids or not asks:
            return None, None
        mid = (bids[0][0] + asks[0][0]) / 2
        levels = bids if side == "sell" else asks
        out = {}
        for usd in sizes:
            rem, qty = usd, 0.0
            for px, sz in levels:
                take = min(px * sz * ct, rem)
                qty += take / px
                rem -= take
                if rem <= 1e-9:
                    break
            if rem > 1e-6:
                out[usd] = None
                continue
            vwap = usd / qty
            slip = (vwap / mid - 1) * 100 * (1 if side == "sell" else -1)
            out[usd] = (vwap, round(slip, 3))
        return out, mid

    def slip_note(self, fills, own):
        parts = []
        for usd, v in fills.items():
            tag = f"${usd:,.0f}" + ("(실제)" if usd == own else "")
            parts.append(f"{tag} {v[1]:+.2f}%" if v else f"{tag} 호가 부족")
        return "슬리피지 " + " · ".join(parts)

    def allowed(self):
        f = self.params.get("pump_allow_file")
        if not f:
            return None
        try:
            return set(json.load(open(f, encoding="utf-8"))["symbols"])
        except Exception as e:
            self.log(f"WARN allow list: {e!r}")
            return set()

    def buy(self, row, why):
        m, px = row["market"], row["price"]
        src = None
        if self.okx_on() and row.get("force_side") == "SHORT":
            q = self.okx_px().get(m[4:])
            if not q:
                self.log(f"SKIP {m}: OKX 선물 시세 없음")
                return
            px, src = q, "okx"
            why += f" · OKX 선물 @ {q:g} USDT"
        side, lev = self.decide(row)
        key = f"{m}#{sum(1 for k in self.pos if k.startswith(m + '#')) + 1}"
        liq = px * (1 - 1 / lev + MMR) if side > 0 else px * (1 + 1 / lev - MMR)
        label = f"{row['side']} {lev}x"
        margin = self.alloc_for(row)
        if margin < MIN_MARGIN:
            self.log(f"SKIP {m}: no free cash")
            return
        slip = None
        if src == "okx":     # fill at the order-book VWAP for our notional, not at the last trade
            own = round(margin * lev, 2)
            fills, mid = self.okx_fill(m[4:], "sell", [own, 500, 2000])
            if fills and fills.get(own):
                px = fills[own][0]
                liq = px * (1 - 1 / lev + MMR) if side > 0 else px * (1 + 1 / lev - MMR)
                slip = dict(entry_mid=mid, entry={str(k): (v[1] if v else None) for k, v in fills.items()})
                why += " · " + self.slip_note(fills, own)
        self.pos[key] = dict(key=key, market=m, symbol=m[4:], entry=px, qty=margin * lev * self.usdkrw / px,
                             cost_usd=margin, usdkrw=self.usdkrw, side=row["side"], lev=lev, liq=round(liq, 6),
                             peak=px, peak_roe=-FEE * lev * 200, last=px, pnl=round(-FEE * lev * 200, 3),
                             status="OPEN", mode="normal", reason=None, exit_time=None,
                             series=[round(-FEE * lev * 200, 3)], slope=0.0, rsi=50, score=round(row["score"], 2),
                             bought_min=self.gmin, bought_time=v1.now_kst(), round=self.round, vol=row["vol"])
        if src:
            self.pos[key]["px_src"] = src
        if slip:
            self.pos[key]["slip"] = slip
        self.log(f"OPEN {label:<9} {m:<12} @ {px:,.6g}  margin ${margin:.2f}  liq {liq:,.6g}  ({why}, score {row['score']:.2f})")
        self.event("BUY", m, f"{label} 진입 @ {px:,.6g} · 증거금 ${margin:.2f} · 청산가 {liq:,.6g} · {why}")

    def sell(self, p, px, why, kind="SELL"):
        if p.get("px_src") == "okx" and why != "청산":
            own = round(p["cost_usd"] * p["lev"] * px / p["entry"], 2)
            fills, mid = self.okx_fill(p["symbol"], "buy" if p.get("side") == "SHORT" else "sell", [own, 500, 2000])
            if fills and fills.get(own):
                px = fills[own][0]
                p.setdefault("slip", {}).update(exit_mid=mid, exit={str(k): (v[1] if v else None) for k, v in fills.items()})
                why += " · " + self.slip_note(fills, own)
        pnl = self.pnl(p, px) if why != "청산" else -1.0
        p.update(status="CLOSED", last=px, pnl=round(pnl * 100, 3), reason=why, exit_time=v1.now_kst(), exit_round=self.round)
        p["series"].append(round(pnl * 100, 3))
        self.sold_at[p["market"]] = self.gmin
        if pnl < 0 and ("손절" in why or why == "청산"):
            self.stopped_at = getattr(self, "stopped_at", {})
            self.stopped_at[p["market"]] = self.gmin   # no re-entry for STOP_BAN minutes
        tag = f"{p.get('side', 'SPOT')} {p.get('lev', 1)}x"
        self.log(f"CLOSE {tag:<9} {p['market']:<12} @ {px:,.6g}  ROE {pnl*100:+.2f}%  [{why}]")
        self.event(kind, p["market"], f"{tag} 종료 @ {px:,.6g} · ROE {pnl*100:+.2f}% · {why}")

    # ---------- switching from spot ----------
    def convert_from_spot(self):
        spot = [p for p in self.open_pos() if "side" not in p]
        if not spot:
            return
        prices = {t["market"]: t["trade_price"]
                  for t in v1.get("ticker", markets=",".join(sorted({p["market"] for p in spot})))}
        for p in spot:
            v2.Bot.pnl  # spot formula
            pnl = super().pnl(p, prices[p["market"]])
            p.update(status="CLOSED", last=prices[p["market"]], pnl=round(pnl * 100, 3),
                     reason="선물 모드 전환으로 현물 정리", exit_time=v1.now_kst())
            p["series"].append(round(pnl * 100, 3))
            self.event("SELL", p["market"], f"현물 정리 @ {prices[p['market']]:,.4f} · {pnl*100:+.2f}% · 선물 모드 전환")
            self.log(f"SELL {p['market']:<12} spot -> futures switch, PnL {pnl*100:+.2f}%")
        old = dict(self.params)
        self.params = dict(tp=20.0, sl=-20.0, hard=-40.0, trail=5.0, steep=0.4, margin=old.get("margin", 0.7))
        self.reports.append(dict(kind="tuning", round=self.round - 1, time=v1.now_kst(), params=dict(self.params),
                                 changes={k: [old.get(k), self.params[k]] for k in self.params if old.get(k) != self.params[k]},
                                 note=("레버리지 선물 모드로 전환. 현물 5개를 정리하고 롱/숏 + 2~10x 배수로 다시 진입. "
                                       "익절/손절은 증거금 대비 수익률(ROE) 기준 +20% / -20%, 강제 손절 -40%. "
                                       "변동성이 클수록 낮은 배수를 써서 30분 예상 변동폭의 4배보다 청산가가 멀도록 함.")))
        self.event("TUNE", "", "선물 모드 전환 · ROE 기준 익절 +20% / 손절 -20%")

    def resume(self, path):
        st = json.load(open(path, encoding="utf-8"))
        super().resume(path)
        self.flips = st.get("flips", [])
        self.xs_last = st.get("xs_last")
        self.params.setdefault("flip", FLIP_SIGNAL)
        if self.params["flip"] < FLIP_SIGNAL and not st.get("flips_tuned"):
            self.params["flip"] = FLIP_SIGNAL
        self.convert_from_spot()
        self.apply_overrides()      # a pending strategy switch must apply before the first rotate

    def write_status(self):
        super().write_status()
        st = json.load(open(self.args.status, encoding="utf-8"))
        st["flips"] = self.flips
        st["xs_last"] = getattr(self, "xs_last", None)
        st["strategy"] = self.params.get("strategy", "momentum")
        tmp = self.args.status + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(st, f, ensure_ascii=False)
        import os
        os.replace(tmp, self.args.status)

    # ---------- per-minute rules ----------
    def exits(self, prices):
        if self.xs_mode():
            return self.xs_exits(prices)
        P = self.params
        for p in self.open_pos():
            if "side" not in p:
                continue
            px = prices[p["market"]]
            side = 1 if p["side"] == "LONG" else -1
            c = v1.candles_1m(p["market"], 20)
            closes = [x["trade_price"] for x in c]
            last = c[-1]
            sl5, r14 = v1.slope_pct_per_min(closes[-5:]), v1.rsi(closes)
            p.update(last=px, slope=round(sl5, 3), rsi=round(r14))
            # liquidation: did the last minute's extreme cross the liquidation price?
            extreme = last["low_price"] if side > 0 else last["high_price"]
            if (side > 0 and extreme <= p["liq"]) or (side < 0 and extreme >= p["liq"]):
                self.sell(p, p["liq"], "청산")
                continue
            roe = self.pnl(p, px) * 100
            p["pnl"] = round(roe, 3)
            p["peak_roe"] = max(p.get("peak_roe", roe), roe)
            p["series"].append(round(roe, 3))
            trend = side * sl5                                   # slope in the trade's favour
            green = (last["trade_price"] > last["opening_price"]) == (side > 0)
            action = None
            if roe >= P["tp"]:
                if p["mode"] != "ride" and trend >= P["steep"]:
                    p["mode"] = "ride"
                    self.event("HOLD", p["market"], f"ROE +{roe:.1f}% · 추세가 가팔라 보유 (분당 {trend:.2f}%)")
                elif p["mode"] == "ride" and (roe <= p["peak_roe"] - P["trail"] or trend <= 0):
                    action = f"익절 (추세 꺾임, 최고 ROE {p['peak_roe']:.1f}%)"
                elif p["mode"] != "ride":
                    action = f"익절 ROE +{roe:.1f}%"
            elif p["mode"] == "ride":
                action = f"익절 (ROE +{P['tp']:g}% 아래로 되돌림)"
            elif roe <= P["sl"]:
                rebound = (trend > 0) or ((r14 <= 30 if side > 0 else r14 >= 70) and green)
                if roe <= P["hard"]:
                    action = f"강제 손절 ROE {roe:.1f}%"
                elif rebound:
                    if p["mode"] != "rebound":
                        self.event("HOLD", p["market"], f"ROE {roe:.1f}% · 반등 신호라 보유 (RSI {r14:.0f})")
                    p["mode"] = "rebound"
                else:
                    action = f"손절 ROE {roe:.1f}%"
            elif p["mode"] == "rebound":
                p["mode"] = "normal"
                self.event("RECOVER", p["market"], f"ROE {P['sl']:g}% 위로 회복 ({roe:.1f}%)")
            if action:
                self.sell(p, px, action)

    def rotate(self, rows):
        if self.params.get("strategy") == "pump":
            return self.pump_rotate()
        if self.xs_mode():
            return self.xs_rotate()
        # fill every empty slot at once (e.g. right after switching from spot or after liquidations)
        held = {p["market"] for p in self.open_pos()}
        good = [r for r in self.qualified(rows) if r["market"] not in held]
        filled = False
        while len(self.open_pos()) < v2.MIN_OPEN and good and self.cash() >= MIN_MARGIN:
            r = good.pop(0)
            n = len(self.open_pos())
            self.buy(r, f"확신 진입 (점수 {r['score']:.2f}, 신호 {self.signal(r):+.2f}%)")
            filled = filled or len(self.open_pos()) > n
        if filled:
            return
        # reverse a position whose direction signal flipped strongly (fee-checked)
        score = {r["market"]: r for r in rows}
        for p in self.open_pos():
            r = score.get(p["market"])
            if not r or "side" not in p or p["mode"] != "normal" or self.gmin - p["bought_min"] < FLIP_MIN_HOLD:
                continue
            sig = self.signal(r)
            self.decide(r)
            want = r["side"]          # the side we would actually open (includes the RSI overrides)
            exp_move = abs(sig) / 15 * v2.HORIZON          # momentum per minute x horizon, %
            if self.params.get("flip_enabled", 1) and want != p["side"] and abs(sig) >= self.params.get("flip", FLIP_SIGNAL) \
                    and exp_move > 3 * 2 * FEE * 100:
                self.sell(p, r["price"], f"방향 전환 → {want} (신호 {sig:+.2f}%)", kind="SWAP")
                self.buy(r, f"{p['side']}→{want} 방향 전환")
                self.flips.append(list(self.pos)[-1])
                self.counts["swaps"] += 1
                return
        if len(self.open_pos()) >= v2.MIN_OPEN:   # all slots used: consider swapping the weakest
            super().rotate(self.qualified(rows) + [r for r in rows if r["market"] in held])

    def qualified(self, rows):
        """Candidates worth money: strong enough score and a clear direction."""
        out = []
        for r in rows:
            if r["warned"] or self.gmin - self.sold_at.get(r["market"], -99) < v2.COOLDOWN:
                continue
            if self.gmin - getattr(self, "stopped_at", {}).get(r["market"], -999) < self.params.get("stop_ban", STOP_BAN):
                continue
            self.decide(r)
            strong_dir = abs(self.signal(r)) >= MIN_SIGNAL or r["rsi"] > 78 or r["rsi"] < 22
            if r["side"] == "LONG" and not self.params.get("allow_long", 1):
                continue
            if r["side"] == "SHORT" and not self.params.get("allow_short", 1):
                continue
            if r["score"] >= self.params.get("entry_min", 0.5) and strong_dir:
                out.append(r)
        return out

    def alloc_for(self, row):
        """Conviction sizing: free cash split over empty slots, scaled by score, capped at 40% of equity."""
        if self.params.get("strategy") == "pump":   # equal weight: equity / pump_k
            return round(min(max(0.0, self.cash()), self.equity()[1] / int(self.params.get("pump_k", 4))), 4)
        if self.xs_mode():   # equal weight: equity / (2k), never more than the free cash
            k = int(self.params.get("xs_k", XS_K))
            return round(min(max(0.0, self.cash()), self.equity()[1] / (2 * k)), 4)
        free = max(0.0, self.cash())
        slots = max(1, v2.MIN_OPEN - len(self.open_pos()))
        weight = min(3.0, max(0.5, row.get("score", 1.0)))
        equity = self.equity()[1]
        return round(min(free, MAX_WEIGHT * equity, free / slots * weight), 4)

    # ---------- cross-sectional reversal (twice a day) ----------
    def apply_overrides(self, path=None):
        path = path or __import__("os").environ.get("RC_OVERRIDES", "overrides.json")   # review-295: shadow has its own
        """Same as v2, plus a one-shot "xs_rebalance_now": true that re-runs the 12h rebalance at once."""
        super().apply_overrides(path)
        if self.params.pop("xs_rebalance_now", None):
            self.xs_last = None
            self.log("=== XS REBALANCE requested by review: rebalancing now")

    def xs_mode(self):
        return self.params.get("strategy") in ("xs_rev", "pump")

    @staticmethod
    def xs_slot():
        """Id of the current 12h window: 09:00-21:00 KST is 'AM', 21:00-09:00 is 'PM' of the day it began."""
        from datetime import datetime, timedelta
        now = datetime.now(v1.KST)
        start = now if now.hour >= 9 else now - timedelta(days=1)
        return start.strftime("%m-%d") + ("AM" if 9 <= now.hour < 21 else "PM")

    def xs_rank(self):
        markets = v1.get("market/all", isDetails="true")
        krw, warned = [], set()
        for m in markets:
            code = m["market"]
            if not code.startswith("KRW-") or code in v1.EXCLUDE:
                continue
            ev = m.get("market_event") or {}
            if ev.get("warning") is True or m.get("market_warning") == "CAUTION":
                warned.add(code)
            krw.append(code)
        tickers = []
        for i in range(0, len(krw), 100):
            tickers += v1.get("ticker", markets=",".join(krw[i:i + 100]))
        tickers.sort(key=lambda t: t["acc_trade_price_24h"], reverse=True)
        pool = [t for t in tickers if t["market"] not in warned][:int(self.params.get("xs_universe", XS_UNIVERSE))]
        look = int(self.params.get("xs_lookback_h", XS_LOOKBACK_H))
        rows = []
        for t in pool:
            c = v1.get("candles/minutes/60", market=t["market"], count=look + 1)
            v1.time.sleep(0.12)
            if len(c) < look + 1:
                continue
            ret = (c[0]["trade_price"] / c[look]["trade_price"] - 1) * 100     # newest first
            rows.append(dict(market=t["market"], price=t["trade_price"], ret=ret, score=round(ret, 2), vol=0.0))
        rows.sort(key=lambda r: r["ret"])
        return rows

    def xs_rotate(self):
        slot = self.xs_slot()
        if slot == getattr(self, "xs_last", None):
            return
        rows = self.xs_rank()
        k = int(self.params.get("xs_k", XS_K))
        if len(rows) < 2 * k:
            self.log(f"WARN xs: only {len(rows)} ranked markets, retry next minute")
            return
        sides = str(self.params.get("xs_sides", "long,short"))
        longs = rows[:k] if "long" in sides else []
        skip = int(self.params.get("xs_skip_top", 0))
        shorts = rows[len(rows) - k - skip:len(rows) - skip] if "short" in sides else []
        btc_max = self.params.get("xs_btc_max")
        if btc_max is not None and shorts:
            c = v1.get("candles/minutes/60", market="KRW-BTC", count=25)
            btc = (c[0]["trade_price"] / c[24]["trade_price"] - 1) * 100
            if btc > float(btc_max):
                self.log(f"xs: BTC 24h {btc:+.1f}% > +{float(btc_max):g}% -> no shorts this window")
                shorts = []
        for r in longs:
            r["force_side"] = "LONG"
        for r in shorts:
            r["force_side"] = "SHORT"
        want = {r["market"]: r for r in longs + shorts}
        opens = self.open_pos()
        px = {r["market"]: r["price"] for r in rows}
        missing = sorted({p["market"] for p in opens} - set(px))
        if missing:
            px.update({t["market"]: t["trade_price"] for t in v1.get("ticker", markets=",".join(missing))})
        kept = []
        for p in opens:
            r = want.get(p["market"])
            if r and r["force_side"] == p.get("side") and p.get("lev") == 1:
                kept.append(p["market"])
                continue
            self.sell(p, px[p["market"]], "12시간 교체", kind="SWAP")
            self.counts["swaps"] = self.counts.get("swaps", 0) + 1
        for m, r in want.items():
            if m not in kept:
                self.buy(r, f"24시간 {r['ret']:+.1f}% → {'역추세 롱' if r['force_side'] == 'LONG' else '역추세 숏'}")
        self.xs_last = slot
        desc = lambda rs: ", ".join(f"{r['market'][4:]} {r['ret']:+.1f}%" for r in rs)
        self.log(f"=== XS REBALANCE {slot}: LONG {desc(longs)} | SHORT {desc(shorts)} | kept {kept}")
        self.event("TUNE", "", f"12시간 교체 ({slot}): 롱 {desc(longs)} · 숏 {desc(shorts)}")

    def wait_until(self, target):
        """Between minute ticks, re-check pump-fade stops every 10 s (review-234: live stops slipped past -7% on
        fast tiny-coin spikes, e.g. NCT 11.2 -> 12.8 within two minutes). Take-profit and trailing stay per-minute."""
        while True:
            rem = target - time.time()
            if rem <= 0:
                return
            if rem < 11 or not self.xs_mode() or not self.open_pos() or not self.params.get("fast_stop", True):
                time.sleep(rem); return
            time.sleep(10)
            try:
                opens = self.open_pos()
                if not opens:
                    continue
                px = {t["market"]: t["trade_price"] for t in v1.get("ticker", markets=",".join(sorted({p["market"] for p in opens})))}
                if any(p.get("px_src") == "okx" for p in opens):
                    px = {k: v for k, v in px.items() if not any(p["market"] == k and p.get("px_src") == "okx" for p in opens)}
                    px.update(self.okx_prices(opens))
                sl = float(self.params.get("xs_sl", XS_SL))
                for p in opens:
                    if p["market"] not in px or "side" not in p:
                        continue
                    side = 1 if p["side"] == "LONG" else -1
                    move = side * (px[p["market"]] / p["entry"] - 1) * 100
                    ta = float(self.params.get("xs_trail_at", 0) or 0)
                    tb = float(self.params.get("xs_trail_gap", 0) or 0)
                    pk = p.get("peak_move", move)
                    if move <= -sl:
                        p.update(last=px[p["market"]], pnl=round(self.pnl(p, px[p["market"]]) * 100, 3))
                        self.sell(p, px[p["market"]], f"손절 (가격 -{sl:g}%, 10초 점검)")
                        self.write_status()
                    elif ta and pk >= ta and move <= pk - tb + 1e-9:
                        # review-277: MMT trail level hit at 03:24 but the price spiked 193 -> 205 before the next
                        # minute tick, turning a +3.5% exit into -2.6%. Same rule, checked every 10 s.
                        p.update(last=px[p["market"]], pnl=round(self.pnl(p, px[p["market"]]) * 100, 3))
                        self.sell(p, px[p["market"]], f"추적 청산 (최고 +{pk:.1f}%에서 {tb:g}%p 반납, 10초 점검)")
                        self.write_status()
            except Exception as e:
                self.log(f"WARN fast stop: {e!r}")

    def xs_exits(self, prices):
        if any(p.get("px_src") == "okx" for p in self.open_pos()):
            okx = self.okx_prices(self.open_pos())
            prices = {k: v for k, v in prices.items()
                      if not any(p["market"] == k and p.get("px_src") == "okx" for p in self.open_pos())}
            prices.update(okx)
        sl = float(self.params.get("xs_sl", XS_SL))
        for p in self.open_pos():
            if "side" not in p or p["market"] not in prices:
                continue
            px = prices[p["market"]]
            side = 1 if p["side"] == "LONG" else -1
            roe = self.pnl(p, px) * 100
            p.update(last=px, pnl=round(roe, 3))
            p["peak_roe"] = max(p.get("peak_roe", roe), roe)
            p["series"].append(round(roe, 3))
            move = side * (px / p["entry"] - 1) * 100
            tp = float(self.params.get("xs_tp", 0) or 0)
            hold = float(self.params.get("xs_hold_h", 0) or 0)
            p["peak_move"] = max(p.get("peak_move", move), move)
            ta = float(self.params.get("xs_trail_at", 0) or 0)
            tb = float(self.params.get("xs_trail_gap", 0) or 0)
            if move <= -sl:
                self.sell(p, px, f"손절 (가격 -{sl:g}%)")
            elif tp and move >= tp:
                self.sell(p, px, f"익절 (가격 +{tp:g}%)")
            elif ta and p["peak_move"] >= ta and move <= p["peak_move"] - tb + 1e-9:
                self.sell(p, px, f"추적 청산 (최고 +{p['peak_move']:.1f}%에서 {tb:g}%p 반납)")
            elif hold and self.gmin - p.get("bought_min", self.gmin) >= hold * 60:
                self.sell(p, px, f"보유 {hold:g}시간 만료")

    # ---------- pump fade: short a coin right after a sharp spike (backtest/xs_boost.py) ----------
    def pump_rotate(self):
        """Every 5 minutes, scan the most-traded KRW coins; short any whose 2h rise exceeds pump_th %."""
        if self.gmin % 5 and getattr(self, "pump_scanned", False):
            return
        self.pump_scanned = True
        k = int(self.params.get("pump_k", 4))
        if self.params.get("pump_dir") == "dip" and self.params.get("dip_pump_exit"):
            self.dip_pump_exit()
        if self.params.get("pump_pause"):     # review-295: no new entries; open positions still exit by the rules
            return
        if len(self.open_pos()) >= k:
            return
        markets = v1.get("market/all", isDetails="true")
        krw, warned = [], set()
        for m in markets:
            code = m["market"]
            if not code.startswith("KRW-") or code in v1.EXCLUDE:
                continue
            ev = m.get("market_event") or {}
            if ev.get("warning") is True or m.get("market_warning") == "CAUTION":
                warned.add(code)
            krw.append(code)
        tickers = []
        for i in range(0, len(krw), 100):
            tickers += v1.get("ticker", markets=",".join(krw[i:i + 100]))
        tickers.sort(key=lambda t: t["acc_trade_price_24h"], reverse=True)
        n = int(self.params.get("pump_universe", 40))
        pool = [t for t in tickers if t["market"] not in warned and t["market"] != "KRW-BTC"][:n]
        allow = self.allowed()
        if allow is not None:      # 12/4 aggr-5: only coins shortable on an OKX USDT perpetual
            pool = [t for t in pool if t["market"][4:] in allow]
        held = {p["market"] for p in self.open_pos()}
        look = int(round(float(self.params.get("pump_look_h", 2)) * 12))      # 5-minute bars
        th = float(self.params.get("pump_th", 20.0))
        th_lo = float(self.params.get("pump_th_lo", th))       # review-203: smaller spikes also fade, at lower leverage
        lev_lo = int(self.params.get("pump_lev_lo", 1))
        # review-333: optional second, shorter window (aggr sleeve: 2h>10% OR 1h>8%)
        look2 = int(round(float(self.params.get("pump_look2_h", 0)) * 12))
        th2 = float(self.params.get("pump_th2", 1e9))
        hits = []
        dip = self.params.get("pump_dir") == "dip"   # 11-28: spot dip-buy (6h drop > th -> LONG 1x), real-cash candidate
        for t in pool:
            if t["market"] in held:
                continue
            c = v1.get("candles/minutes/5", market=t["market"], count=max(look, look2) + 2)
            v1.time.sleep(0.12)
            if len(c) < max(look, look2) + 2:
                continue
            # review-311: base = median of 3 closes, so one bad print (Bithumb RLC 226 vs ~460) cannot fake a +100% pump
            base = sorted(x["trade_price"] for x in c[look - 1:look + 2])[1]
            ret = (c[0]["trade_price"] / base - 1) * 100     # newest first
            win = self.params.get("pump_look_h", 2)
            if dip:
                if ret < -th_lo:
                    hits.append(dict(market=t["market"], price=t["trade_price"], ret=ret, score=round(-ret, 2), win=win,
                                     vol=0.0, force_side="LONG", lev_hint=1, conv=None, conv_why=""))
                continue
            if look2 and ret <= th_lo:
                b2 = sorted(x["trade_price"] for x in c[look2 - 1:look2 + 2])[1]
                r2 = (c[0]["trade_price"] / b2 - 1) * 100
                if r2 > th2:
                    ret, win = r2, self.params.get("pump_look2_h")
            if ret > th_lo or (look2 and win != self.params.get("pump_look_h", 2)):
                amax = self.params.get("pump_accel_max")      # review-208: skip spikes still accelerating
                r30 = (c[0]["trade_price"] / c[6]["trade_price"] - 1) * 100
                if amax is not None and r30 >= float(amax):
                    self.log(f"pump skip {t['market'][4:]} {ret:+.1f}%: 30분 {r30:+.1f}% 아직 가속 중 (기준 {float(amax):g}%)")
                    continue
                lev = None if ret > th else lev_lo
                sc, why = self.pump_conviction(t["market"], c, ret)
                if sc is not None and self.params.get("pump_conv"):
                    if sc == 0 and self.params.get("pump_skip0"):
                        self.log(f"pump skip {t['market'][4:]} {ret:+.1f}%: 확신 점수 0 ({why})")
                        continue
                    if sc >= int(self.params.get("pump_conv_need", 2)):
                        lev = int(self.params.get("pump_lev_hi", 3))
                hits.append(dict(market=t["market"], price=t["trade_price"], ret=ret, score=round(ret, 2), win=win,
                                 vol=0.0, force_side="SHORT", lev_hint=lev, conv=sc, conv_why=why))
        hits.sort(key=lambda r: r["ret"] if dip else -r["ret"])
        for r in hits[:k - len(self.open_pos())]:
            if dip:
                self.buy(r, f"{float(win):g}시간 {r['ret']:+.1f}% 급락 → 반등 매수(현물 1배)")
                continue
            conv = f" · 확신 {r['conv']}점({r['conv_why']})" if r.get("conv") is not None else ""
            self.buy(r, f"{float(r.get('win', self.params.get('pump_look_h', 2))):g}시간 {r['ret']:+.1f}% 급등 → 되돌림 숏{conv}")
        if hits:
            self.log("pump: " + ", ".join(f"{r['market'][4:]} {r['ret']:+.1f}%" for r in hits))

    def dip_pump_exit(self):
        """review-354 (user 12/2): sell a held spot coin early, in profit only, when the aggr pump-fade signal fires
        on it (2h > +10% or 1h > +8%, last 30m < +10%). backtest/spot_pump_helper.py: Upbit 45d +36.6 -> +47.7%
        (1st +22.9 -> +29.6, 2nd +12.1 -> +15.0, mdd 20 -> 16), Bithumb 30d +10.9 -> +14.6% (+7.8 -> +10.4, +2.9 -> +3.8)."""
        t2 = float(self.params.get("dip_pump_th2h", 10)); t1 = float(self.params.get("dip_pump_th1h", 8))
        amax = float(self.params.get("dip_pump_accel", 10))
        for p in list(self.open_pos()):
            if p.get("side") != "LONG":
                continue
            try:
                c = v1.get("candles/minutes/5", market=p["market"], count=26)
                v1.time.sleep(0.12)
            except Exception as e:
                self.log(f"WARN dip pump exit {p['market']}: {e!r}"); continue
            if len(c) < 26:
                continue
            px = c[0]["trade_price"]
            b2 = sorted(x["trade_price"] for x in c[23:26])[1]
            b1 = sorted(x["trade_price"] for x in c[11:14])[1]
            r2, r1 = (px / b2 - 1) * 100, (px / b1 - 1) * 100
            r30 = (px / c[6]["trade_price"] - 1) * 100
            move = (px / p["entry"] - 1) * 100
            if (r2 > t2 or r1 > t1) and r30 < amax and move > 0:
                p.update(last=px, pnl=round(self.pnl(p, px) * 100, 3))
                self.sell(p, px, f"급등 신호 매도 (2시간 {r2:+.1f}% · 1시간 {r1:+.1f}%, 수익 중 조기 정리)")
                self.write_status()

    def pump_conviction(self, market, c5, ret2):
        """review-204 (backtest/conviction.py): one point each for a 30-min rise of 6-10%, 2h traded value 4-8x
        the prior 22h pace, a 24h rise under 20%, and a 2h rise of 20-30%. Avg 1x trade by score over 4 weeks:
        0 -> -0.17%, 1 -> +0.79%, 2 -> +1.71%, 3 -> +4.14%, the same order in both halves of the sample."""
        try:
            r30 = c5[0]["trade_price"] / c5[6]["trade_price"] - 1
            v2h = sum(x["candle_acc_trade_price"] for x in c5[:24])
            h = v1.get("candles/minutes/60", market=market, count=25)
            v1.time.sleep(0.12)
            prior = [x["candle_acc_trade_price"] for x in h[3:25]]
            vs = v2h / max(sum(prior) / len(prior) * 2, 1e-9)
            r24 = c5[0]["trade_price"] / h[24]["trade_price"] - 1
        except Exception as e:      # missing data -> no score, fall back to the plain tiers
            self.log(f"pump conviction {market}: {e}")
            return None, ""
        pts = [("30분 +6~10%", 0.06 <= r30 < 0.10), ("거래대금 4~8배", 4 <= vs < 8),
               ("24시간 +20% 미만", r24 < 0.20), ("2시간 +20~30%", 20 <= ret2 < 30)]
        why = f"30분 {100*r30:+.1f}%, 거래대금 {vs:.1f}배, 24시간 {100*r24:+.1f}%"
        return sum(ok for _, ok in pts), why

    def tune(self, upto_round):
        old_flip = self.params.get("flip", FLIP_SIGNAL)
        judged = [self.pos[k]["pnl"] for k in self.flips if k in self.pos]
        LOCK = ("tp", "sl", "hard", "trail", "steep")
        locked = {k: self.params.get(k) for k in LOCK} if self.params.get("tpsl_lock") else None
        super().tune(upto_round)
        if locked:   # review-8: hourly grid kept overfitting (50/-3, 10/-8, 30/-8, 8/-25) -> keep Claude's TP/SL
            rep0 = self.reports[-1]
            if any(rep0["changes"].pop(k, None) for k in LOCK):
                rep0["note"] += " (익절/손절 고정 중이라 자동 조정 결과는 적용하지 않음)"
            self.params.update(locked)
        if judged:
            avg = sum(judged) / len(judged)
            new = min(5.0, old_flip + 0.5) if avg < 0 else max(1.5, old_flip - 0.25)
            why = f"방향 전환 {len(judged)}건의 평균 ROE {avg:+.2f}% → 전환 기준 {old_flip}→{new}."
        else:
            new = max(1.5, old_flip - 0.25)
            why = f"방향 전환 없음 → 전환 기준 소폭 완화 {old_flip}→{new}."
        self.params["flip"] = new
        self.flips = []
        # entry selectivity from the last hour's closed trades (dollar-weighted ROE)
        old_entry = self.params.get("entry_min", 0.5)
        closed = [p for p in self.pos.values() if p["status"] == "CLOSED" and "side" in p
                  and p.get("exit_round", p.get("round", 0)) >= upto_round - 1]
        if closed:
            usd = sum(p["cost_usd"] * p["pnl"] / 100 for p in closed)
            new_entry = round(min(2.0, old_entry + 0.2), 2) if usd < 0 else round(max(0.2, old_entry - 0.1), 2)
            why += f" 지난 1시간 마감 {len(closed)}건 손익 ${usd:+.2f} → 진입 기준 {old_entry}→{new_entry}."
            self.params["entry_min"] = new_entry
        rep = self.reports[-1]
        rep["params"] = dict(self.params)
        if new != old_flip:
            rep["changes"]["flip"] = [old_flip, new]
        if self.params.get("entry_min") != old_entry:
            rep["changes"]["entry_min"] = [old_entry, self.params["entry_min"]]
        rep["note"] += " " + why

    def round_report(self, start_equity):
        super().round_report(start_equity)
        r = self.reports[-1]
        liq = sum(1 for e in self.events if e.get("round") == self.round and "청산" in e.get("text", "")
                  and e["kind"] == "SELL")
        opens = self.open_pos()
        mix = ", ".join(f"{p['symbol']} {p.get('side', 'SPOT')[0]}{p.get('lev', 1)}x" for p in opens)
        r["note"] += f" 청산 {liq}건. 보유: {mix or '없음'}."


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--resume", required=True)
    ap.add_argument("--last-round", type=int, default=0)
    ap.add_argument("--round-min", type=int, default=30)
    ap.add_argument("--log", default="trade_log_v2.txt")
    ap.add_argument("--status", default="status.json")
    ap.add_argument("--seed", default=None)
    ap.add_argument("--r1-start", default=None)
    ap.add_argument("--r1-end", default=None)
    args = ap.parse_args()
    bot = FuturesBot(args)
    bot.resume(args.resume)
    bot.run()


if __name__ == "__main__":
    main()
