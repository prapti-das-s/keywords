"""Expand seed phrases with Google's autocomplete endpoint (unofficial, rate limited)."""
import json, re, urllib.parse
from common import http_get, phrase_ok

API = "https://suggestqueries.google.com/complete/search?client=firefox&hl=en&gl=in&q="

# A wide pool, rotated by day, so each run digs a different part of the long tail
# instead of re-finding yesterday's keywords.
SUFFIX_POOL = [
    "", " how", " what", " can", " is", " for", " after", " vs", " best", " cost",
    " in india", " for family", " for senior citizens", " without", " with", " when",
    " why", " which", " meaning", " calculator", " vs term", " for women", " for nri",
    " for parents", " for housewife", " tax", " rules", " documents", " claim",
] + [" " + c for c in "abcdefghijklmnopqrstuvwxyz"]

def suggest(q):
    txt = http_get(API + urllib.parse.quote(q), timeout=15)
    if not txt:
        return []
    try:
        data = json.loads(txt)
        return [str(s) for s in data[1]]
    except Exception:
        return []

def todays_suffixes(window=10, today=None):
    """Rotate through SUFFIX_POOL so consecutive days ask different questions."""
    from datetime import date
    day = (today or date.today()).toordinal()
    n = len(SUFFIX_POOL)
    return [SUFFIX_POOL[(day * window + i) % n] for i in range(window)]


def expand(seeds, max_seeds=12, suffixes=None):
    """seeds: list of phrases, best first. Returns set of long-tail phrases."""
    found = set()
    suffixes = suffixes or todays_suffixes()
    for s in seeds[:max_seeds]:
        for suf in suffixes:
            for sug in suggest(s + suf):
                p = re.sub(r"\s+", " ", sug.lower()).strip(" ?.!,")
                if phrase_ok(p):
                    found.add(p)
    return found
