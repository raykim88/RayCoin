#!/usr/bin/env python3
"""11-29: value history of the RUNNING accounts (spot dip-buy, aggressive, executor dry run) for the
Coin tab chart. Keeps spot/curve.json = {"start": iso, "pts": [[iso_kst, spot_usd, aggr_usd, exec_krw], ...]}.
First run backfills from the two bots' round reports (they carry clock times only, so dates are rebuilt
from the clock rolling over). Afterwards push_live.sh calls it every minute; a point is added every 10 min.
"""
import json, os, datetime as dt

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "spot", "curve.json")
KST = dt.timezone(dt.timedelta(hours=9))
START = dt.datetime(2026, 11, 28, 17, 0, tzinfo=KST)   # spot sleeve start = current lineup start
STEP = dt.timedelta(minutes=10)


def load(p):
    try:
        with open(os.path.join(REPO, p), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def clock(s):
    h, m, *_ = (int(x) for x in str(s).split(":"))
    return h, m


def dated_backward(reports, now):
    """latest report is today (or yesterday if its clock is after now); walk back across midnights"""
    out, day, prev = [], now.date(), None
    for r in reversed(reports):
        h, m = clock(r["end"])
        if prev is None and (h, m) > (now.hour, now.minute):
            day -= dt.timedelta(days=1)
        elif prev is not None and (h, m) > prev:
            day -= dt.timedelta(days=1)
        prev = (h, m)
        out.append((dt.datetime(day.year, day.month, day.day, h, m, tzinfo=KST), float(r["value_usd"])))
    return out[::-1]


def rounds(st):
    return [r for r in (st or {}).get("reports", []) if r.get("kind") != "tuning" and r.get("end") and r.get("value_usd") is not None]


def backfill(now):
    sp = dated_backward(rounds(load("spot/status.json")), now)
    ag = dated_backward(rounds(load("aggr/status.json")), now)
    ag_at = lambda t: next((v for tt, v in reversed(ag) if tt <= t), ag[0][1] if ag else 50.0)
    pts = [[START.isoformat(timespec="minutes"), 50.0, round(ag_at(START), 2), 70000]]
    for t, v in sp:
        if t > START:
            pts.append([t.isoformat(timespec="minutes"), round(v, 2), round(ag_at(t), 2), None])
    return pts


def main():
    now = dt.datetime.now(KST)
    cur = load("spot/curve.json")
    if not cur or not cur.get("pts"):
        cur = {"start": START.isoformat(timespec="minutes"), "pts": backfill(now)}
    last = dt.datetime.fromisoformat(cur["pts"][-1][0])
    sp, ag, ex = load("spot/status.json"), load("aggr/status.json"), load("live/state_dry.json")
    row = [now.isoformat(timespec="minutes"),
           round(float(((sp or {}).get("total") or {}).get("value_usd", 50)), 2),
           round(float(((ag or {}).get("total") or {}).get("value_usd", 50)), 2),
           round(float((ex or {}).get("equity_krw") or 0)) or None]
    if now - last >= STEP:
        cur["pts"].append(row)
    cur["now"] = row                      # newest value, always fresh
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cur, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, OUT)


if __name__ == "__main__":
    main()
