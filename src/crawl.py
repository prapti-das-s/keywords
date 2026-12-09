"""Read Ditto's article sitemap; pull title + headings from new or changed articles."""
import json, os, re
from common import http_get, clean

SITEMAP = "https://joinditto.in/articles/sitemap.xml"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEEN = os.path.join(ROOT, "data", "seen_urls.json")

def load_seen():
    try:
        with open(SEEN, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_seen(seen):
    os.makedirs(os.path.dirname(SEEN), exist_ok=True)
    with open(SEEN, "w", encoding="utf-8") as f:
        json.dump(seen, f, indent=0, sort_keys=True)

def sitemap_entries():
    xml = http_get(SITEMAP)
    if not xml:
        return []
    out = []
    for block in re.findall(r"<url>(.*?)</url>", xml, re.S):
        loc = re.search(r"<loc>(.*?)</loc>", block, re.S)
        mod = re.search(r"<lastmod>(.*?)</lastmod>", block, re.S)
        if loc:
            out.append((loc.group(1).strip(), (mod.group(1).strip() if mod else "")))
    return out

def parse_article(page):
    title = re.search(r"<title[^>]*>(.*?)</title>", page, re.S)
    heads = []
    for lvl, txt in re.findall(r"<h([123])[^>]*>(.*?)</h\1>", page, re.S):
        t = clean(txt)
        if 8 <= len(t) <= 160:
            heads.append(t)
    desc = re.search(r'<meta[^>]+name="description"[^>]+content="([^"]*)"', page, re.I)
    return {
        "title": clean(title.group(1)) if title else "",
        "heads": heads,
        "desc": clean(desc.group(1)) if desc else "",
    }

def collect(limit=80, max_age_days=None):
    """Return (docs, stats). docs: [{url, title, heads, desc}]"""
    seen = load_seen()
    entries = sitemap_entries()
    todo = [(u, m) for (u, m) in entries if seen.get(u) != m]
    todo.sort(key=lambda x: x[1], reverse=True)
    todo = todo[:limit]
    docs = []
    for url, mod in todo:
        page = http_get(url)
        if not page:
            continue
        d = parse_article(page)
        d["url"] = url
        if d["title"] or d["heads"]:
            docs.append(d)
            seen[url] = mod
    save_seen(seen)
    return docs, {"sitemap_total": len(entries), "fetched": len(docs), "known": len(seen)}
