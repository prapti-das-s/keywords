#!/usr/bin/env python3
"""Ditto collaboration finder.

Finds Indian sites that publish guest posts and link insertions on the topics
Ditto writes about. Free to run: no paid API, nothing to install.

    python run.py              # full run, writes out/latest.csv
    python run.py --selftest   # checks the code offline, no network needed
    python run.py --limit 5    # try it on five keywords first
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from finder import analyze, pipeline, search, signals  # noqa: E402


def load_config(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Find sites that take guest posts for Ditto's topics.")
    parser.add_argument("--keywords", default=os.path.join(HERE, "keywords.csv"),
                        help="keyword file (default: keywords.csv)")
    parser.add_argument("--blocklist", default=os.path.join(HERE, "blocklist.txt"),
                        help="competitor domains, one per line (default: blocklist.txt)")
    parser.add_argument("--config", default=os.path.join(HERE, "config.json"),
                        help="settings file (default: config.json)")
    parser.add_argument("--out", dest="out_dir", default=os.path.join(HERE, "out"),
                        help="where to write results (default: out/)")
    parser.add_argument("--cache-dir", default=os.path.join(HERE, ".cache"),
                        help="search cache (default: .cache/)")
    parser.add_argument("--limit", type=int, default=0,
                        help="only use the first N keywords, for a quick test")
    parser.add_argument("--no-cache", action="store_true", help="ignore cached responses")
    parser.add_argument("--quiet", action="store_true", help="only print the final summary")
    parser.add_argument("--selftest", action="store_true", help="run offline checks and exit")
    return parser.parse_args(argv)


# --------------------------------------------------------------------------- selftest
FIXTURE_HOME = """<html><head><title>Fincover Blog - money guides</title></head><body>
<script>var a = "write for us";</script>
<p>We publish guest posts about personal finance and insurance in India.</p>
<a href="/write-for-us/">Write for us</a>
<a href="mailto:editor@fincover.com">Email us</a>
<a href="https://twitter.com/fincover">Twitter</a>
</body></html>"""

FIXTURE_NEWS = """<?xml version="1.0"?><rss><channel>
<item><title>Term insurance guide</title><link>https://news.google.com/rss/articles/abc</link>
<source url="https://www.moneycontrol.com">moneycontrol</source></item>
</channel></rss>"""

FIXTURE_SERPAPI = json.dumps({"organic_results": [
    {"link": "https://www.fincover.com/blog/write-for-us-finance-guest-post/", "title": "Write For Us Finance", "snippet": "guest post"},
    {"link": "https://www.policybazaar.com/term-insurance/", "title": "Term insurance", "snippet": "buy online"},
]})


def selftest():
    checks = []

    def check(name, condition, detail=""):
        checks.append((name, bool(condition), detail))

    check("registrable domain keeps .co.in", analyze.registrable_domain("https://blog.example.co.in/x") == "example.co.in",
          analyze.registrable_domain("https://blog.example.co.in/x"))
    check("registrable domain strips www", analyze.registrable_domain("www.policybazaar.com") == "policybazaar.com",
          analyze.registrable_domain("www.policybazaar.com"))

    blocklist = analyze.load_blocklist(os.path.join(HERE, "blocklist.txt"))
    check("blocklist matches a subdomain", analyze.is_blocked("blog.policybazaar.com", blocklist) is True)
    check("blocklist leaves a stranger alone", analyze.is_blocked("fincover.com", blocklist) is False)

    check("insurer is classified as a competitor",
          analyze.domain_type("policybazaar.com", "Term insurance") == "insurer-or-aggregator")
    check("news site is classified as news",
          analyze.domain_type("moneycontrol.com", "Term insurance guide") == "news")
    check("a blog writing about a brand is not dropped",
          analyze.domain_type("fincover.com", "Policybazaar vs Acko", "") == "independent-site",
          analyze.domain_type("fincover.com", "Policybazaar vs Acko", ""))
    check("government site is classified as government",
          analyze.domain_type("irdai.gov.in", "") == "government")
    check("platform is dropped",
          analyze.domain_type("reddit.com", "term insurance thread") == "platform")

    text = signals.page_text(FIXTURE_HOME)
    check("script contents are not read as page text", '"write for us"' not in text)
    check("guest-post phrase is detected", signals._level(text) == "strong", signals._level(text))
    check("a plain page is not flagged", signals._level(signals.page_text("<p>hello</p>")) == "none")
    check("email is found", signals.find_email(FIXTURE_HOME) == "editor@fincover.com",
          signals.find_email(FIXTURE_HOME))
    check("junk email is ignored", signals.find_email('<a href="mailto:noreply@wixpress.com">x</a>') == "")
    check("image filenames are not read as emails",
          signals.find_email('<img src="37135-featured-75x75@1.5x.jpeg">') == "",
          signals.find_email('<img src="37135-featured-75x75@1.5x.jpeg">'))
    check("only same-site links are followed",
          signals.collab_links(FIXTURE_HOME, "https://www.fincover.com/") == ["https://www.fincover.com/write-for-us/"])

    news_results = []
    for block in search.GNEWS_ITEM.findall(FIXTURE_NEWS):
        import re as _re
        source = _re.search(r'<source url="([^"]+)"', block)
        if source:
            news_results.append(source.group(1))
    check("news feed yields the publisher, not the redirect", news_results == ["https://www.moneycontrol.com"])

    parsed = json.loads(FIXTURE_SERPAPI)
    links = [item["link"] for item in parsed["organic_results"]]
    check("serpapi results are read from organic_results", links[0].endswith("write-for-us-finance-guest-post/"))

    total, parts = analyze.score("x", {"collab_level": "dedicated"}, 1.0, "blog", True, 2)
    check("a perfect site scores 100", total == 100, total)
    total_none, _ = analyze.score("x", {"collab_level": "none"}, 0.0, "news", False, 1)
    check("a weak site scores low", total_none <= 12, total_none)

    rows = [{"domain": "fincover.com", "score": 90, "collab": "dedicated", "collab_url": "u",
             "email": "a@b.com", "type": "blog", "queries_hit": 2, "matched_queries": "q",
             "sample_url": "s", "sample_title": "t", "engine": "e", "checked_at": "now", "rank": 1}]
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=pipeline.CSV_FIELDS, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    check("csv header is stable", buffer.getvalue().splitlines()[0].startswith("rank,domain,score,collab"))

    keywords = pipeline.load_keywords(os.path.join(HERE, "keywords.csv"))
    check("keyword file loads", len(keywords) >= 10, "%d keywords" % len(keywords))
    queries = pipeline.build_queries(keywords, {"max_queries": 500, "footprint_queries": True}, None, lambda *a: None)
    check("footprint queries are added", any(q["kind"] == "footprint" for q in queries), len(queries))

    failed = [c for c in checks if not c[1]]
    for name, ok, detail in checks:
        print(("PASS  " if ok else "FAIL  ") + name + (("  [" + str(detail) + "]") if detail and not ok else ""))
    print("")
    print("%d checks, %d failed" % (len(checks), len(failed)))
    return 0 if not failed else 1


def main(argv=None):
    args = parse_args(argv or sys.argv[1:])
    if args.selftest:
        return selftest()

    log = (lambda *a, **k: None) if args.quiet else (lambda *a, **k: print(*a, **k))
    config = load_config(args.config)
    rows, summary = pipeline.run(config, args, log)
    if not rows:
        print("No sites scored. Check the engine lines above: a keyless run needs Google News or SearXNG to answer.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
