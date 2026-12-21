"""The live keyword pool: fetch it, check it, take a rotating slice.

The keyword page at https://keywords-brown.vercel.app/ publishes its whole list as
pool.json. Shape, as of 18 Dec 2026 (read it before assuming):

    {"k": "health policy portability in india\\nwhat is gadget insurance\\n...",
     "c": "iiiiiiiiiiiii..."}

`k` is every keyword, one per line. `c` is one letter per keyword, in the same
order: i insurance, b banking, f investing, t tax. Both strings are around
6,500 entries and the list grows daily, so nothing here hardcodes a size.

A run takes a slice of `pool_slice` keywords and remembers where it stopped in
out/pool_state.json, so the next run carries on from there and works through the
whole pool over time. `--pool-offset` repeats any slice on demand.

If the pool cannot be read, the run says so and falls back to keywords.csv
rather than failing.
"""

from __future__ import annotations

import datetime
import json
import os

from .net import fetch

POOL_URL = "https://keywords-brown.vercel.app/pool.json"

# The dashboard colours its tags from these letters.
LETTER_CATEGORY = {"i": "insurance", "b": "banking", "f": "investing", "t": "tax"}

# A pool smaller than this is not the real list; treat it as a failed fetch.
MIN_ENTRIES = 50


class PoolError(Exception):
    """The pool could not be read. The caller falls back to keywords.csv."""


def decode(payload, min_entries=MIN_ENTRIES):
    """Pool JSON in, [{keyword, category, letter}] out. Raises PoolError if it looks wrong."""
    try:
        data = json.loads(payload) if isinstance(payload, (str, bytes)) else payload
    except Exception as exc:
        raise PoolError("not valid JSON (%s)" % type(exc).__name__)
    if not isinstance(data, dict):
        raise PoolError("expected a JSON object, got %s" % type(data).__name__)
    blob = data.get("k")
    if not isinstance(blob, str):
        raise PoolError('no "k" string in the pool')
    letters = data.get("c") if isinstance(data.get("c"), str) else ""

    entries = []
    seen = set()
    for index, line in enumerate(blob.split("\n")):
        keyword = line.strip()
        if not keyword or keyword.lower() in seen:
            continue
        seen.add(keyword.lower())
        letter = letters[index].lower() if index < len(letters) else ""
        entries.append({
            "keyword": keyword,
            "category": LETTER_CATEGORY.get(letter, "general"),
            "letter": letter,
        })

    if len(entries) < int(min_entries):
        raise PoolError("only %d keywords in the pool, expected at least %d" % (len(entries), min_entries))
    return entries


def load(url=POOL_URL, timeout=30):
    """Fetch and decode the pool. Raises PoolError with a readable reason on any failure."""
    resp = fetch(url, timeout=timeout, retries=2)
    if not resp.ok:
        raise PoolError("could not fetch %s (%s)" % (url, resp.error or ("HTTP %s" % resp.status)))
    return decode(resp.text)


def take_slice(entries, size, offset):
    """`size` keywords starting at `offset`, wrapping round the end of the pool."""
    total = len(entries)
    size = int(size)
    if not total or size <= 0:
        return []
    start = int(offset) % total
    size = min(size, total)
    return [entries[(start + i) % total] for i in range(size)]


def summarise(entries, total, offset, size):
    """What went into this run, in the shape summary.json and the page both read."""
    total = int(total or 0)
    counts = {}
    for item in entries:
        counts[item["category"]] = counts.get(item["category"], 0) + 1
    return {
        "status": "ok",
        "total": total,
        "offset": (int(offset) % total) if total else 0,
        "size": len(entries),
        "next_offset": ((int(offset) + len(entries)) % total) if total else 0,
        "first_keyword": entries[0]["keyword"] if entries else "",
        "last_keyword": entries[-1]["keyword"] if entries else "",
        "categories": counts,
    }


def read_state(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def write_state(path, state):
    if not path:
        return
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=2, sort_keys=True)
        fh.write("\n")
    os.replace(tmp, path)


def save_state(path, info):
    """Move the bookmark forward. Only after a run that actually used the pool."""
    if not path or not info or info.get("status") != "ok":
        return
    write_state(path, {
        "next_offset": info.get("next_offset", 0),
        "total": info.get("total", 0),
        "size": info.get("size", 0),
        "url": info.get("url", POOL_URL),
        "last_run_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    })


def keywords_for_run(seeds, cfg, args, log=print):
    """This run's keywords, plus a record of where they came from.

    Returns (keywords, info). info["status"] is "ok", "unavailable" or "off", and
    info is written to summary.json and onto the results page.
    """
    size = int(getattr(args, "pool_slice", 0) or cfg.get("pool_slice", 40) or 40)
    url = (getattr(args, "pool_url", "") or cfg.get("pool_url", "") or POOL_URL).strip()
    state_path = getattr(args, "pool_state", "") or ""

    if getattr(args, "no_pool", False):
        log("keyword pool: switched off, using keywords.csv (%d keywords)" % len(seeds))
        return seeds, {"status": "off", "url": url, "size": len(seeds),
                       "detail": "pool switched off with --no-pool"}

    offset = getattr(args, "pool_offset", None)
    if offset is None:
        offset = int(read_state(state_path).get("next_offset", 0) or 0) if state_path else 0

    try:
        entries = load(url)
    except PoolError as exc:
        log("keyword pool: %s" % exc)
        log("keyword pool: falling back to keywords.csv (%d keywords)" % len(seeds))
        return seeds, {"status": "unavailable", "url": url, "error": str(exc),
                       "fallback": "keywords.csv", "size": len(seeds)}

    picked = take_slice(entries, size, offset)
    if not picked:
        log("keyword pool: empty slice at offset %s, falling back to keywords.csv" % offset)
        return seeds, {"status": "unavailable", "url": url, "error": "empty slice",
                       "fallback": "keywords.csv", "size": len(seeds)}

    info = summarise(picked, len(entries), offset, size)
    info["url"] = url
    info["picked_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    log("keyword pool: %d keywords in the pool, this run takes #%d to #%d (%s)"
        % (info["total"], info["offset"] + 1, info["offset"] + info["size"],
           ", ".join("%s %d" % (name, count) for name, count in sorted(info["categories"].items()))))
    return picked, info
