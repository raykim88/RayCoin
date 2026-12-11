#!/usr/bin/env python3
"""Pick 5 songs from YouTube Shorts for the 'Shorts 추천' tab (run 4x a day).
Candidates: the current Melon TOP100 plus a few yearly-chart classics; each must have a Shorts clip.
Songs recommended in the last 3 days are skipped. Keeps the last 7 days of picks in music/recs.json."""
import datetime, json, random, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import melon, yt

HERE = Path(__file__).parent
OUT = HERE / "recs.json"
now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) + datetime.timedelta(hours=9)
data = json.loads(OUT.read_text()) if OUT.exists() else {"slots": []}
slots = [s for s in data["slots"] if s["at"] >= (now - datetime.timedelta(days=7)).strftime("%Y-%m-%d %H:%M")]
recent = {(x["t"], x["a"]) for s in slots if s["at"] >= (now - datetime.timedelta(days=3)).strftime("%Y-%m-%d %H:%M") for x in s["items"]}

# scheduled runs come twice per slot (backup cron); skip if a pick was made in the last 3 hours
if "--force" not in sys.argv and "--at" not in sys.argv and slots and slots[-1]["at"] >= (now - datetime.timedelta(hours=3)).strftime("%Y-%m-%d %H:%M"):
    print("recent pick exists, skip"); sys.exit(0)
cands = []
try:
    cands = [dict(r, src=f"멜론 TOP100 {i + 1}위") for i, r in enumerate(melon.now())]
except Exception as e:
    print("melon now failed:", e)
try:
    years = json.loads((HERE / "charts.json").read_text())["years"]
    old = [dict(t=s["t"], a=s["a"], src=f"{y}년 {s['rank']}위") for y, v in years.items() for s in v["songs"]]
    cands += random.sample(old, min(15, len(old)))
except Exception:
    pass
cands = [c for c in cands if (c["t"], c["a"]) not in recent]
# favour higher chart ranks, keep some randomness
random.shuffle(cands)
cands.sort(key=lambda c: random.random() * (3 if "TOP100" in c["src"] and int(c["src"].split()[-1][:-1]) <= 30 else 1), reverse=True)

items = []
for c in cands:
    if len(items) >= 5:
        break
    f = yt.find(c["t"], c["a"])
    time.sleep(0.5)
    if f and f["short"]:
        items.append({"t": c["t"], "a": c["a"], "vid": f["vid"], "clip": f["text"], "src": c["src"]})
if len(items) < 5:
    print("only", len(items), "found")
if items:
    at = sys.argv[sys.argv.index("--at") + 1] if "--at" in sys.argv else now.strftime("%Y-%m-%d %H:%M")
    slots.append({"at": at, "items": items})
    slots.sort(key=lambda s: s["at"])
OUT.write_text(json.dumps({"updated": now.strftime("%Y-%m-%d %H:%M KST"), "slots": slots}, ensure_ascii=False, indent=0))
print(now.strftime("%H:%M"), [i["t"] for i in items])
