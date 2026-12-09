#!/usr/bin/env python3
"""Ditto backlink keyword miner.

    python src/main.py run              # daily job: crawl, expand, score, merge into keywords.csv
    python src/main.py run --limit 40   # smaller crawl
    python src/main.py status           # what is in keywords.csv right now

Everything is free and stdlib-only: Ditto's own sitemap, Google autocomplete,
Google News RSS, Reddit and Hacker News. No API keys.
"""
import sys, os, argparse
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl, expand, mentions, score, store


def cmd_run(args):
    errors = []
    sources_ok = []

    print("[1/5] crawling joinditto.in sitemap ...")
    docs, cstats = crawl.collect(limit=args.limit)
    print(f"      {cstats['fetched']} articles read ({cstats['sitemap_total']} in sitemap, {cstats['known']} known)")
    if cstats["fetched"]:
        sources_ok.append("ditto-sitemap")

    print("[2/5] extracting phrases from titles and headings ...")
    hits = score.from_docs(docs)
    print(f"      {len(hits)} candidate phrases from own content")

    print("[3/5] expanding with Google autocomplete ...")
    auto = set()
    if hits:
        auto = expand.expand(score.seed_phrases(docs, args.seeds), max_seeds=args.seeds)
    print(f"      {len(auto)} long-tail phrases with real search demand")
    if auto:
        sources_ok.append("autocomplete")

    print("[4/5] checking pages that mention Ditto ...")
    men, mstats = mentions.collect()
    print(f"      {mstats['mention_titles']} mention headlines, sources: {', '.join(mstats['sources_ok']) or 'none'}")
    sources_ok += mstats["sources_ok"]

    print("[5/5] scoring and merging into keywords.csv ...")
    ranked = score.build(hits, auto, men, limit=args.max_new)
    added, recycled, total = store.merge(ranked)
    today = date.today().isoformat()
    store.log_run(today, added, recycled, total, sources_ok, "; ".join(errors))

    print()
    print(f"done {today}: +{added} new, {recycled} recycled, {total} total keywords")
    for p, s, src in ranked[:10]:
        print(f"  {s:>3}  {p}   [{src}]")


def cmd_status(args):
    total, by = store.summary()
    print(f"{total} keywords in keywords.csv")
    for k in ("New", "Used", "Recycled"):
        print(f"  {k:<9} {by.get(k, 0)}")
    for other, n in by.items():
        if other not in ("New", "Used", "Recycled"):
            print(f"  {other or '(blank)':<9} {n}")


def main():
    ap = argparse.ArgumentParser(description="Ditto backlink keyword miner")
    sub = ap.add_subparsers(dest="cmd")
    r = sub.add_parser("run", help="run the daily mining job")
    r.add_argument("--limit", type=int, default=80, help="max new/changed articles to read (default 80)")
    r.add_argument("--seeds", type=int, default=12, help="autocomplete seed phrases (default 12)")
    r.add_argument("--max-new", type=int, default=60, help="max keywords added per run (default 60)")
    r.set_defaults(func=cmd_run)
    s = sub.add_parser("status", help="show keyword counts")
    s.set_defaults(func=cmd_status)
    args = ap.parse_args()
    if not getattr(args, "func", None):
        ap.print_help()
        return 1
    args.func(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
