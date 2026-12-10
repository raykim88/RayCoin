#!/usr/bin/env python3
"""Build music/charts.json: Melon K-pop yearly top 20 (1995-) with a YouTube clip per song, Shorts first.
The year in progress has no year-end chart yet, so it sums the monthly charts so far (101 - rank points).
Resumable: songs already looked up are reused."""
import datetime, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import melon, yt

OUT = Path(__file__).parent / "charts.json"
old = json.loads(OUT.read_text()) if OUT.exists() else {"years": {}}
cache = {(s["t"], s["a"]): s for y in old["years"].values() for s in y["songs"] if s.get("vid")}
now = datetime.datetime.utcnow() + datetime.timedelta(hours=9)
first, last = int(sys.argv[1]) if len(sys.argv) > 1 else 1995, now.year
years = old["years"]

for y in range(first, last + 1):
    note = "멜론 연간 차트"
    rows = melon.year_end(y) if y < now.year else []
    if not rows:
        pts = {}
        months = [f"{y}{m:02d}" for m in range(1, 13) if (y, m) < (now.year, now.month)]
        for mo in months:
            for i, r in enumerate(melon.month(mo)):
                k = (r["t"], r["a"]); pts[k] = pts.get(k, 0) + 101 - (i + 1)
            time.sleep(0.4)
        rows = [{"t": t, "a": a} for (t, a), _ in sorted(pts.items(), key=lambda x: -x[1])]
        note = f"멜론 월간 차트 {len(months)}개월 합산 (연간 차트 발표 전)"
    songs = []
    for i, r in enumerate(rows[:20]):
        r["a"] = r["a"].replace("\xa0", " ")
        c = cache.get((r["t"], r["a"]))
        if not c:
            f = yt.find(r["t"], r["a"]) or {}
            c = {"t": r["t"], "a": r["a"], "vid": f.get("vid"), "short": f.get("short", False), "clip": f.get("text", "")}
            time.sleep(0.5)
        songs.append({"rank": i + 1, **{k: c.get(k) for k in ("t", "a", "vid", "short", "clip")}})
    years[str(y)] = {"note": note, "songs": songs}
    print(y, len(songs), sum(1 for s in songs if s["short"]), "shorts", sum(1 for s in songs if not s["vid"]), "missing", flush=True)
    OUT.write_text(json.dumps({"updated": now.strftime("%Y-%m-%d %H:%M KST"), "years": dict(sorted(years.items()))}, ensure_ascii=False, indent=0))
