"""Find pages that mention Ditto, free sources only."""
import json, re, urllib.parse
from common import http_get, clean, words, ngrams, phrase_ok

GNEWS = "https://news.google.com/rss/search?hl=en-IN&gl=IN&ceid=IN:en&q="
REDDIT = "https://www.reddit.com/search.json?limit=50&q="
HN = "https://hn.algolia.com/api/v1/search?tags=story&query="

def _titles(xml):
    return [clean(t) for t in re.findall(r"<title>(.*?)</title>", xml, re.S)][1:]

def collect():
    titles, sources_ok = [], []
    q = urllib.parse.quote('joinditto OR "ditto insurance"')
    t = _titles(http_get(GNEWS + q))
    if t:
        titles += t
        sources_ok.append("gnews")
    try:
        d = json.loads(http_get(REDDIT + urllib.parse.quote('joinditto OR "ditto insurance"')) or "{}")
        kids = [c["data"]["title"] for c in d.get("data", {}).get("children", []) if c.get("data", {}).get("title")]
        if kids:
            titles += kids
            sources_ok.append("reddit")
    except Exception:
        pass
    try:
        d = json.loads(http_get(HN + urllib.parse.quote("ditto insurance")) or "{}")
        hits = [h.get("title") or "" for h in d.get("hits", [])]
        hits = [h for h in hits if h]
        if hits:
            titles += hits
            sources_ok.append("hn")
    except Exception:
        pass
    phrases = set()
    for t in titles:
        for g in ngrams(words(t), 3, 6):
            p = " ".join(g)
            if phrase_ok(p):
                phrases.add(p)
    return phrases, {"mention_titles": len(titles), "sources_ok": sources_ok}
