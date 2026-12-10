"""Melon K-pop charts: year-end (1995-2025) and monthly (for the year in progress)."""
import html, re
from yt import get


def _rows(t):
    rows = []
    for m in re.finditer(r'rank01"><span>(.*?)</span>', t, re.S):
        a = re.search(r'title="([^"]*)"', m.group(1)) or re.search(r">([^<]+)</a>", m.group(1))
        seg = t[m.end():m.end() + 1500]
        ar = re.search(r'rank02"[^>]*>\s*<a[^>]*>([^<]*)</a>', seg)
        title = html.unescape(a.group(1)).strip() if a else ""
        title = re.sub(r"\s*재생$", "", title)
        rows.append({"t": title, "a": html.unescape(ar.group(1)).replace("\xa0", " ").strip() if ar else ""})
    return rows


def year_end(y):
    return _rows(get(f"https://www.melon.com/chart/age/list.htm?idx=1&chartType=YE&chartGenre=KPOP&chartDate={y}"))


def month(yyyymm):
    return _rows(get(f"https://www.melon.com/chart/month/index.htm?classCd=GN0000&moved=Y&rankMonth={yyyymm}"))


def now():
    """Current Melon TOP100 (24h chart)."""
    return _rows(get("https://www.melon.com/chart/index.htm"))
