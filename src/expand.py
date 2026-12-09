"""Expand seed phrases with Google's autocomplete endpoint (unofficial, rate limited)."""
import json, re, urllib.parse
from common import http_get, phrase_ok

API = "https://suggestqueries.google.com/complete/search?client=firefox&hl=en&gl=in&q="
SUFFIXES = ["", " how", " what", " can", " is", " for", " after", " vs"]

def suggest(q):
    txt = http_get(API + urllib.parse.quote(q), timeout=15)
    if not txt:
        return []
    try:
        data = json.loads(txt)
        return [str(s) for s in data[1]]
    except Exception:
        return []

def expand(seeds, max_seeds=12):
    """seeds: list of phrases, best first. Returns set of long-tail phrases."""
    found = set()
    for s in seeds[:max_seeds]:
        for suf in SUFFIXES:
            for sug in suggest(s + suf):
                p = re.sub(r"\s+", " ", sug.lower()).strip(" ?.!,")
                if phrase_ok(p):
                    found.add(p)
    return found
