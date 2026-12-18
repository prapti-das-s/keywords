"""Search engines, all free.

Order of preference:
  1. SerpApi      - needs a free key (250 searches/month, no card). Real Google India.
  2. Tavily       - needs a free key (1,000 credits/month, no card).
  3. Google News  - no key at all. News publishers only, but it always works.
  4. SearXNG pool - no key at all. Public instances, quality varies wildly.

No engine here can spend money: the free plans stop answering when the monthly
allowance runs out, and there is nothing to upgrade from inside this tool.
"""

from __future__ import annotations

import html
import json
import re
import urllib.parse

from .net import fetch

STRIP_TAGS = re.compile(r"<[^>]+>")


def _clean(value):
    if not value:
        return ""
    text = html.unescape(STRIP_TAGS.sub(" ", str(value)))
    return re.sub(r"\s+", " ", text).strip()


def _result(url, title, snippet, engine):
    url = (url or "").strip()
    if not url.startswith("http"):
        return None
    if url.startswith(("https://www.bing.com/ck/", "https://news.google.com/", "https://www.google.com/url")):
        return None
    return {"url": url, "title": _clean(title), "snippet": _clean(snippet), "engine": engine}


def _redact(text, secret):
    if secret and text:
        return text.replace(secret, "***")
    return text


# --------------------------------------------------------------------------- SerpApi
def serpapi(query, cfg, key, cache):
    """Real Google India results. Free plan: 250 searches a month, no card."""
    params = {
        "engine": "google",
        "q": query,
        "gl": cfg.get("country", "in"),
        "hl": cfg.get("language", "en"),
        "num": str(cfg.get("results_per_query", 30)),
        "api_key": key,
    }
    url = "https://serpapi.com/search.json?" + urllib.parse.urlencode(params)
    resp = fetch(url, timeout=30, retries=1, cache=cache,
                 cache_key="serpapi:" + query)
    if not resp.ok:
        err = _redact(resp.error, key)
        if resp.status == 401:
            err += " (key rejected)"
        return [], err
    try:
        data = json.loads(resp.text)
    except Exception:
        return [], "unreadable JSON"
    if data.get("error"):
        return [], _redact(str(data["error"]), key)[:160]
    out = []
    for item in data.get("organic_results", []):
        r = _result(item.get("link"), item.get("title"), item.get("snippet"), "google")
        if r:
            out.append(r)
    return out, ""


# --------------------------------------------------------------------------- Tavily
def tavily(query, cfg, key, cache):
    """Tavily search. Free plan: 1,000 credits a month, no card."""
    body = json.dumps({
        "query": query,
        "max_results": min(20, int(cfg.get("results_per_query", 30))),
        "search_depth": "basic",
        "include_answer": False,
    }).encode("utf-8")
    cache_key = "tavily:" + query
    cached = cache.get(cache_key) if cache else None
    if cached:
        return cached, ""
    resp = fetch("https://api.tavily.com/search", timeout=40, retries=1, method="POST", data=body,
                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    if not resp.ok:
        return [], _redact(resp.error, key)[:160]
    try:
        data = json.loads(resp.text)
    except Exception:
        return [], "unreadable JSON"
    out = []
    for item in data.get("results", []):
        r = _result(item.get("url"), item.get("title"), item.get("content"), "tavily")
        if r:
            out.append(r)
    if cache:
        cache.put(cache_key, out)
    return out, ""


# --------------------------------------------------------------------------- Google News RSS
GNEWS_ITEM = re.compile(r"<item>(.*?)</item>", re.S)


def gnews(query, cfg, cache):
    """Google News RSS. No key, no quota we have ever hit. News sites only."""
    params = {"q": query, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"}
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(params)
    resp = fetch(url, timeout=25, retries=1, cache=cache, cache_key="gnews:" + query)
    if not resp.ok:
        return [], resp.error or "no response"
    out = []
    for block in GNEWS_ITEM.findall(resp.text):
        title = re.search(r"<title>(.*?)</title>", block, re.S)
        source = re.search(r'<source url="([^"]+)"', block)
        if not source:
            continue
        r = _result(source.group(1), title.group(1) if title else "", "", "google-news")
        if r:
            out.append(r)
    return out, ""


# --------------------------------------------------------------------------- SearXNG
SEARX_ARTICLE = re.compile(r'<article class="result.*?</article>', re.S)


def searx(query, cfg, cache):
    """Public SearXNG instances. Free and keyless, but instances come and go."""
    out = []
    errors = []
    for host in cfg.get("searx_instances", []):
        params = {"q": query, "language": "en-IN"}
        url = host.rstrip("/") + "/search?" + urllib.parse.urlencode(params)
        resp = fetch(url, timeout=20, retries=0, cache=cache, cache_key="searx:" + host + ":" + query)
        if not resp.ok:
            errors.append("%s:%s" % (urllib.parse.urlsplit(host).netloc, resp.status or resp.error))
            continue
        for block in SEARX_ARTICLE.findall(resp.text):
            link = re.search(r'class="result__a[^"]*"\s+href="([^"]+)"[^>]*>(.*?)</a>', block, re.S)
            if not link:
                continue
            snippet = re.search(r'class="result__snippet[^"]*"[^>]*>(.*?)</p>', block, re.S)
            engine = re.search(r'<span class="engine">(.*?)</span>', block, re.S)
            r = _result(link.group(1), link.group(2), snippet.group(1) if snippet else "",
                        "searx/" + (_clean(engine.group(1)) if engine else "?"))
            if r:
                out.append(r)
        if out:
            break
    return out, "; ".join(errors)


# --------------------------------------------------------------------------- autocomplete
def autocomplete(seed, cfg, cache, limit=4):
    """Google's public suggest endpoint: real queries people type in India."""
    params = {"client": "firefox", "hl": cfg.get("language", "en"), "gl": cfg.get("country", "in"), "q": seed}
    url = "https://suggestqueries.google.com/complete/search?" + urllib.parse.urlencode(params)
    resp = fetch(url, timeout=15, retries=1, cache=cache, cache_key="suggest:" + seed)
    if not resp.ok:
        return []
    try:
        data = json.loads(resp.text)
        suggestions = data[1]
    except Exception:
        return []
    out = []
    seed_words = set(re.findall(r"[a-z]+", seed.lower()))
    for item in suggestions:
        item = _clean(item)
        if not item or item.lower() == seed.lower():
            continue
        if seed_words & set(re.findall(r"[a-z]+", item.lower())):
            out.append(item)
        if len(out) >= limit:
            break
    return out


# --------------------------------------------------------------------------- chain
def run_query(query, cfg, cache, keys, stats, kind="keyword"):
    """Try each configured engine until one answers. Returns a list of results."""
    engines = cfg.get("engines") or ["gnews", "searx"]
    wanted = int(cfg.get("results_per_query", 30))
    collected = []
    seen = set()

    for name in engines:
        if len(collected) >= wanted:
            break
        if name == "serpapi":
            if not keys.get("serpapi"):
                continue
            results, err = serpapi(query, cfg, keys["serpapi"], cache)
        elif name == "tavily":
            if not keys.get("tavily"):
                continue
            results, err = tavily(query, cfg, keys["tavily"], cache)
        elif name == "gnews":
            # Google News does fuzzy matching, so it cannot answer a quoted
            # "write for us" footprint query. Only use it for plain keywords.
            if kind == "footprint":
                continue
            results, err = gnews(query, cfg, cache)
        elif name == "searx":
            results, err = searx(query, cfg, cache)
        else:
            continue

        stat = stats.setdefault(name, {"queries": 0, "results": 0, "errors": 0, "last_error": ""})
        stat["queries"] += 1
        if err:
            stat["errors"] += 1
            stat["last_error"] = err[:160]
        stat["results"] += len(results)

        for r in results:
            if r["url"] in seen:
                continue
            seen.add(r["url"])
            collected.append(r)
    return collected[:wanted]
