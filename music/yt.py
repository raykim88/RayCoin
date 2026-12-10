"""YouTube search helpers (no API key): find a Shorts clip for a song, else a normal video."""
import html, json, re, time, urllib.parse, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
      "Accept-Language": "ko-KR,ko;q=0.9"}
SHORTS, VIDEOS = "EgIQCQ%3D%3D", "EgIQAQ%3D%3D"
# clips that are about the song rather than the song itself
NEG = re.compile(r"비하인드|behind|인터뷰|interview|리액션|reaction|해설|강의|레슨|lesson|tutorial|튜토리얼|메이킹|making|브이로그|vlog|teaser|티저|unboxing|언박싱|asmr|패러디|parody", re.I)


def get(url, tries=3):
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read().decode("utf-8", "replace")
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 + 3 * i)


def norm(s):
    s = html.unescape(s or "").lower().replace("\xa0", " ")
    s = re.sub(r"\(.*?\)|\[.*?\]", " ", s)
    return re.sub(r"[^0-9a-z가-힣]+", "", s)


def views(txt):
    m = re.search(r"조회수\s*([\d.,]+)\s*(천|만|억)?회", txt or "")
    if not m:
        return 0
    n = float(m.group(1).replace(",", ""))
    return int(n * {"천": 1e3, "만": 1e4, "억": 1e8}.get(m.group(2), 1))


def _walk(o, out):
    if isinstance(o, dict):
        if "shortsLockupViewModel" in o:
            v = o["shortsLockupViewModel"]
            try:
                vid = v["onTap"]["innertubeCommand"]["reelWatchEndpoint"]["videoId"]
                out.append({"vid": vid, "text": v.get("accessibilityText", ""), "short": True})
            except Exception:
                pass
        if "videoRenderer" in o:
            v = o["videoRenderer"]
            title = "".join(r.get("text", "") for r in v.get("title", {}).get("runs", []))
            vc = v.get("viewCountText", {}).get("simpleText", "")
            secs = 0
            lt = v.get("lengthText", {}).get("simpleText", "")
            for p in lt.split(":"):
                secs = secs * 60 + int(p) if p.isdigit() else secs
            out.append({"vid": v.get("videoId"), "text": f"{title}, {vc}", "short": False, "secs": secs})
        for x in o.values():
            _walk(x, out)
    elif isinstance(o, list):
        for x in o:
            _walk(x, out)


def search(q, sp):
    t = get(f"https://www.youtube.com/results?search_query={urllib.parse.quote(q)}&sp={sp}")
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", t, re.S)
    out = []
    if m:
        _walk(json.loads(m.group(1)), out)
    seen, res = set(), []
    for r in out:
        if r["vid"] and r["vid"] not in seen:
            seen.add(r["vid"]); res.append(r)
    return res


_embed = {}
def embeddable(vid):
    if vid not in _embed:
        try:
            urllib.request.urlopen(urllib.request.Request(
                "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote("https://www.youtube.com/watch?v=" + vid),
                headers=UA), timeout=20).read()
            _embed[vid] = True
        except Exception:
            _embed[vid] = False
    return _embed[vid]


def artist_core(a):
    a = html.unescape(a or "").replace("\xa0", " ")
    parts = [norm(a)] + [norm(x) for x in re.findall(r"\((.*?)\)", a)]
    return [p for p in parts if len(p) >= 2]


def find(title, artist, want_short=True):
    """Best clip for the song: the most-viewed Shorts whose text has the song title (and artist when possible).
    Falls back to the top regular video. Returns {vid, short, views, text} or None."""
    tn = norm(title)
    if not tn:
        return None
    an = artist_core(artist)
    q = f"{re.sub(r'[(（].*?[)）]', '', html.unescape(artist).replace(chr(160), ' ')).strip()} {re.sub(r'[(（].*?[)）]', '', html.unescape(title)).strip()}"
    tries = [(SHORTS, True), (VIDEOS, False)] if want_short else [(VIDEOS, False)]
    for sp, is_short in tries:
        try:
            rs = search(q, sp)
        except Exception:
            continue
        good = []
        for r in rs:
            if r["short"] != is_short:
                continue
            tx = norm(r["text"])
            if NEG.search(r["text"]):
                continue
            if tn not in tx:
                continue
            if not is_short and r.get("secs", 0) > 900:
                continue
            hit = any(x in tx for x in an)
            good.append(((hit, views(r["text"])), r))
        good.sort(key=lambda x: x[0], reverse=True)
        for score, r in good[:4]:
            if embeddable(r["vid"]):
                return {"vid": r["vid"], "short": is_short, "views": views(r["text"]),
                        "text": re.sub(r"\s*-\s*Shorts 동영상 재생$", "", r["text"])[:140]}
        time.sleep(0.6)
    return None


if __name__ == "__main__":
    import sys
    print(find(sys.argv[1], sys.argv[2]))
