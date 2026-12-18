"""Domains, blocklist, domain types and the 0-100 score.

Everything here is a plain rule you can read and change. No model, no API.
"""

from __future__ import annotations

import re
import urllib.parse

# Two-label public suffixes we care about. Anything not listed falls back to
# "last two labels", which is right for .com, .in, .org, .net and friends.
MULTI_LABEL_SUFFIXES = {
    "co.in", "net.in", "org.in", "firm.in", "gen.in", "ind.in", "ac.in", "edu.in",
    "gov.in", "nic.in", "res.in", "co.uk", "org.uk", "ac.uk", "gov.uk", "co.nz",
    "com.au", "net.au", "co.za", "com.sg", "com.br", "co.jp", "com.pk", "com.bd",
    "com.np", "com.lk", "co.id", "com.my", "co.th", "com.ph", "com.tr", "co.ae",
}

# Platforms that never take a guest post. Skipped, not scored.
PLATFORMS = {
    "facebook.com", "instagram.com", "twitter.com", "x.com", "linkedin.com",
    "youtube.com", "reddit.com", "quora.com", "medium.com", "pinterest.com",
    "tumblr.com", "threads.net", "whatsapp.com", "telegram.me", "t.me",
    "wikipedia.org", "wikimedia.org", "amazon.in", "amazon.com", "flipkart.com",
    "github.com", "sites.google.com", "blogspot.com", "wordpress.com",
    "google.com", "bing.com", "yahoo.com", "play.google.com", "apps.apple.com",
    "slideshare.net", "issuu.com", "scribd.com", "glassdoor.co.in", "naukri.com",
    "indeed.com", "justdial.com", "zomato.com", "swiggy.com", "olx.in",
    "shiksha.com", "collegedunia.com", "quora.co.in", "fiverr.com", "upwork.com",
}

# Insurers, brokers, aggregators, banks and regulators: they write about the same
# topics but will not publish a guest post for a rival advisory. Counted, not output.
COMPETITOR_HINTS = (
    "policybazaar", "acko", "coverfox", "insurancedekho", "bankbazaar", "paisabazaar",
    "gopd", "godigit", "hdfclife", "icicilombard", "iciciprulife", "maxlife",
    "bajajallianz", "bajajfinserv", "tataaig", "kotak", "sbilife", "licindia",
    "starhealth", "nivabupa", "careinsurance", "reliancegeneral", "newindia",
    "orientalinsurance", "nationalinsurance", "unitedindia", "futuregenerali",
    "adityabirlacapital", "toffeemoney", "jupiter", "fi.money", "paytm",
    "phonepe", "groww", "zerodha", "upstox", "angelone", "5paisa", "cleartax",
    "etmoney", "scripbox", "kuvera", "indmoney", "wintwealth", "dezerv",
    "hdfcbank", "icicibank", "axisbank", "kotakbank", "sbi.co", "yesbank",
    "idfcfirstbank", "au.bank", "federalbank", "bandhanbank", "indusind",
    "irdai", "irda", "irdai.gov", "nseindia", "bseindia", "amfi", "sebi",
    "policyboss", "insurancebazaar", "policyx", "myinsuranceclub", "easypolicy",
    "renewbuy", "turtlemint", "beshak",
)

NEWS_HINTS = (
    "news", "times", "herald", "tribune", "express", "today", "chronicle",
    "journal", "gazette", "mirror", "standard", "telegraph", "moneycontrol",
    "livemint", "business-standard", "financialexpress", "economictimes",
    "zeenews", "ndtv", "hindustantimes", "indianexpress", "thehindu", "firstpost",
    "news18", "india.com", "opindia", "thewire", "scroll", "thequint", "wion",
    "republic", "abplive", "aajtak", "jagran", "bhaskar", "patrika", "lokmat",
    "businessworld", "outlook", "forbes", "bloomberg", "reuters", "cnbc",
    "investopedia", "nerdwallet", "bankrate", "valuepenguin", "investing",
)

GOV_HINTS = (".gov.in", ".nic.in", ".gov", ".ac.in", ".edu.in", ".mil")

BLOG_HINTS = ("blog", "blogger", "diary", "notes", "writes", "stories", "desk", "corner")

WEAK_WORDS = {
    "the", "a", "an", "of", "in", "for", "to", "is", "are", "and", "or", "on",
    "what", "how", "why", "does", "do", "should", "you", "your", "my", "i",
    "best", "top", "vs", "with", "at", "it", "be", "can", "if", "when",
}


def registrable_domain(url_or_host):
    """example.co.in -> example.co.in ; blog.example.co.in -> example.co.in"""
    if not url_or_host:
        return ""
    host = url_or_host.strip().lower()
    if "//" in host:
        host = urllib.parse.urlsplit(host).netloc
    host = host.split("@")[-1].split(":")[0].strip(".")
    if host.startswith("www."):
        host = host[4:]
    if not host or "." not in host:
        return host
    labels = host.split(".")
    if len(labels) >= 3 and ".".join(labels[-2:]) in MULTI_LABEL_SUFFIXES:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def load_blocklist(path):
    entries = set()
    try:
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.split("#")[0].strip().lower()
                if not line:
                    continue
                entries.add(registrable_domain(line) or line)
    except FileNotFoundError:
        pass
    return entries


def is_blocked(domain, blocklist):
    """Match the registered domain and every subdomain under it."""
    if not domain:
        return True
    if domain in blocklist:
        return True
    return any(domain.endswith("." + blocked) for blocked in blocklist)


def domain_type(domain, title="", snippet=""):
    """Rough type of site, from the domain itself.

    Deliberately domain-only for brands and news: a blog that writes *about*
    Policybazaar is a guest-post target, not a competitor.
    """
    domain = (domain or "").lower()
    blob = (domain + " " + (title or "") + " " + (snippet or "")).lower()
    if any(h in domain for h in GOV_HINTS):
        return "government"
    if domain in PLATFORMS or any(domain.endswith("." + p) for p in PLATFORMS):
        return "platform"
    if any(h in domain for h in COMPETITOR_HINTS):
        return "insurer-or-aggregator"
    if any(h in domain for h in NEWS_HINTS):
        return "news"
    if any(h in domain for h in BLOG_HINTS):
        return "blog"
    if "forum" in blob or "community" in blob or "answers" in blob:
        return "forum"
    return "independent-site"


# Types we drop before spending a request on their homepage.
DROP_TYPES = {"platform", "government", "insurer-or-aggregator", "forum"}


def keyword_tokens(text):
    return {w for w in re.findall(r"[a-z]+", (text or "").lower()) if len(w) > 2 and w not in WEAK_WORDS}


def topical_fit(tokens, *texts):
    """Share of the query's meaningful words that show up in the page's own words."""
    if not tokens:
        return 0.0
    blob = keyword_tokens(" ".join(t or "" for t in texts))
    if not blob:
        return 0.0
    return len(tokens & blob) / float(len(tokens))


INDIA_TLDS = (".in", ".co.in", ".org.in", ".net.in", ".ac.in", ".gov.in", ".nic.in",
              ".firm.in", ".gen.in", ".ind.in", ".res.in", ".co.in")

TOPIC_WORDS = (
    "insurance", "insurer", "policy", "premium", "claim", "mediclaim", "health",
    "money", "finance", "financial", "invest", "mutual fund", "sip", "tax", "loan",
    "credit", "bank", "wealth", "saving", "savings", "retirement", "pension", "nps",
    "ppf", "stock", "market", "emi", "deduction", "ulip", "annuity", "cover",
)


def is_india(domain, india_mentions=0, *texts):
    """Indian site? Either an Indian domain, or the page talks about India."""
    if (domain or "").endswith(INDIA_TLDS):
        return True
    blob = " ".join(t or "" for t in texts).lower()
    if any(marker in blob for marker in ("india", "\u20b9", "crore", "lakh", "irdai", "inr")):
        return True
    return india_mentions >= 2


def is_on_topic(*texts):
    """Does the site actually write about money, insurance or health decisions?"""
    blob = " ".join(t or "" for t in texts).lower()
    return any(word in blob for word in TOPIC_WORDS)


TYPE_POINTS = {"blog": 15, "independent-site": 11, "news": 8, "other": 6}
COLLAB_POINTS = {"dedicated": 45, "strong": 30, "medium": 15, "none": 0}


def score(domain, sig, fit, dtype, has_email, queries_hit):
    """0-100. Weights: collab 45, topical 25, type 15, contact 10, repeat 5."""
    parts = {
        "collab": COLLAB_POINTS.get(sig.get("collab_level", "none"), 0),
        "topical": round(25 * max(0.0, min(1.0, fit))),
        "type": TYPE_POINTS.get(dtype, 6),
        "contact": 10 if has_email else 0,
        "repeat": 5 if queries_hit >= 2 else (2 if queries_hit == 1 else 0),
    }
    total = sum(parts.values())
    return total, parts
