"""Look at a site and answer one question: does it invite outside writers?"""

from __future__ import annotations

import html
import re
import urllib.parse

from .net import fetch

# Phrases that mean "send us your article".
STRONG = (
    "write for us", "write-for-us", "guest post", "guest posts", "guest article",
    "submit a guest post", "submit an article", "submit your article",
    "contribute an article", "become a contributor", "write a guest post",
    "guest column", "guest blogging", "write for our blog", "contribute to our blog",
)
# Weaker: they take money for links, or invite advertisers. Still worth a look.
MEDIUM = (
    "advertise with us", "advertising rates", "sponsored post", "sponsored content",
    "partner with us", "link insertion", "paid guest post", "editorial guidelines",
    "media kit", "guest post charges", "sponsorship",
)

# Where a site that takes guest posts usually keeps the page.
PATHS = (
    "/write-for-us", "/write-for-us/", "/writeforus", "/guest-post",
    "/guest-posts", "/submit-guest-post", "/contribute", "/contribute/",
    "/write-for-us-guest-post", "/blog/write-for-us", "/advertise",
    "/advertise-with-us", "/work-with-us", "/guest-blogging",
)

TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)
ANCHOR_RE = re.compile(r'<a\s[^>]*href="([^"#]+)"[^>]*>(.*?)</a>', re.S | re.I)
MAILTO_RE = re.compile(r'href="mailto:([^"?]+)', re.I)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")

JUNK_EMAIL = (
    "sentry", "wixpress", "example.com", "domain.com", "yourname", "email.com",
    "w3.org", "schema.org", "godaddy", "cloudflare", ".png", ".jpg", ".gif",
    ".svg", ".webp", "javascript", "no-reply@", "noreply@", "donotreply",
)


def page_text(raw):
    """HTML to something a phrase search can read."""
    text = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", raw or "", flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text)).lower()


def page_title(raw):
    match = TITLE_RE.search(raw or "")
    if not match:
        return ""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", match.group(1)))).strip()[:200]


def find_email(raw):
    for candidate in MAILTO_RE.findall(raw or ""):
        candidate = urllib.parse.unquote(candidate).strip()
        if _email_ok(candidate):
            return candidate.lower()
    for candidate in EMAIL_RE.findall(raw or ""):
        if _email_ok(candidate):
            return candidate.lower()
    return ""


# Filenames in page markup look like addresses to a loose regex: 75x75@1.5x.jpeg
FILE_TLDS = {"jpeg", "jpg", "png", "gif", "webp", "svg", "avif", "css", "js",
             "html", "php", "ico", "woff", "ttf", "mp4", "pdf", "json", "xml"}


def _email_ok(value):
    low = value.lower()
    if len(low) > 80 or any(junk in low for junk in JUNK_EMAIL):
        return False
    if not re.match(r"^[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,12}$", low):
        return False
    return low.rsplit(".", 1)[-1] not in FILE_TLDS


def collab_links(raw, base_url, limit=3):
    """Same-site links whose URL or text looks like a contribution page."""
    out = []
    host = urllib.parse.urlsplit(base_url).netloc.lower()
    for href, label in ANCHOR_RE.findall(raw or ""):
        blob = (href + " " + re.sub(r"<[^>]+>", " ", label)).lower()
        if not any(word in blob for word in ("write-for-us", "write for us", "guest post",
                                             "guest-post", "contribute", "advertise")):
            continue
        full = urllib.parse.urljoin(base_url, href.strip())
        if urllib.parse.urlsplit(full).netloc.lower() != host:
            continue
        if full not in out:
            out.append(full)
        if len(out) >= limit:
            break
    return out


INDIA_MARKERS = ("india", "indian", "\u20b9", "inr", "crore", "lakh", "irdai", "sebi",
                 "mediclaim", "ayushman", "aadhaar", "pan card", "nri", "gst", "rupee")


def india_mentions(text):
    """How many India markers a page carries. Used to keep the list India-focused."""
    return min(5, sum(text.count(marker) for marker in INDIA_MARKERS))


def _level(text):
    if any(phrase in text for phrase in STRONG):
        return "strong"
    if any(phrase in text for phrase in MEDIUM):
        return "medium"
    return "none"


def check_site(domain, cfg, cache, known_collab_url=""):
    """Fetch one homepage (plus at most one contribution page) and report what we saw."""
    result = {"domain": domain, "collab_level": "none", "collab_url": "", "email": "",
              "page_title": "", "status": None, "note": "", "india_mentions": 0}

    if known_collab_url:
        page = fetch(known_collab_url, timeout=20, retries=1, cache=cache)
        if page.ok:
            text = page_text(page.text)
            result.update(collab_level="dedicated", collab_url=known_collab_url,
                          email=find_email(page.text), page_title=page_title(page.text),
                          status=page.status, note="search hit was itself a guest-post page",
                          india_mentions=india_mentions(text))
            if _level(text) == "none":
                result["collab_level"] = "strong"
            return result
        result["note"] = "guest-post hit did not load: %s" % (page.error or page.status)

    home = "https://" + domain + "/"
    page = fetch(home, timeout=20, retries=1, cache=cache)
    if not page.ok:
        page = fetch("http://" + domain + "/", timeout=20, retries=1, cache=cache)
    if not page.ok:
        result["status"] = page.status
        result["note"] = page.error or ("HTTP %s" % page.status)
        return result

    text = page_text(page.text)
    result.update(status=page.status, page_title=page_title(page.text),
                  email=find_email(page.text), collab_level=_level(text),
                  india_mentions=india_mentions(text))

    # If the homepage points at a contribution page, open that one too.
    for link in collab_links(page.text, page.final_url):
        target = fetch(link, timeout=20, retries=1, cache=cache)
        target_level = _level(page_text(target.text)) if target.ok else "none"
        if target_level == "strong":
            result.update(collab_level="dedicated", collab_url=link,
                          email=result["email"] or find_email(target.text))
            break
        if target_level == "medium" and result["collab_level"] == "none":
            result.update(collab_level="medium", collab_url=link,
                          email=result["email"] or find_email(target.text))
    return result


def probe_paths(domain, cfg, cache):
    """Optional: try the usual /write-for-us style paths when the homepage said nothing."""
    for path in PATHS:
        url = "https://" + domain + path
        page = fetch(url, timeout=12, retries=0, cache=cache)
        if page.ok and _level(page_text(page.text)) == "strong":
            return {"collab_level": "dedicated", "collab_url": page.final_url,
                    "email": find_email(page.text)}
    return {}
