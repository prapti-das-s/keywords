"""Turn articles + expansions into scored long-tail keyword candidates."""
import re
from collections import Counter
from common import words, ngrams, phrase_ok, STOP, BRAND

def from_docs(docs):
    """Count how often each phrase appears in titles/headings across Ditto's own articles."""
    hits = Counter()
    for d in docs:
        texts = [d.get("title", "")] + d.get("heads", [])
        seen_here = set()
        for t in texts:
            for seg in re.split(r"[:?|.!\u2013\u2014]", t):
                for g in ngrams(words(seg), 3, 6):
                    p = " ".join(g)
                    if phrase_ok(p) and p not in seen_here:
                        seen_here.add(p)
                        hits[p] += 1
    return prune(hits)

def prune(hits):
    """Keep only maximal phrases: drop any phrase that sits inside a longer one of equal-or-higher count.
    Kills fragments like 'choose ditto for term' when 'choose ditto for term insurance' also exists."""
    items = sorted(hits.items(), key=lambda kv: (-len(kv[0].split()), -kv[1]))
    kept = {}
    for p, c in items:
        padded = f" {p} "
        if any(padded in f" {q} " and (q != p) for q in kept):
            continue
        kept[p] = c
    return Counter(kept)

def seed_phrases(docs, n=12):
    """Short 2-3 word topics for autocomplete. Head terms are the best seeds even though
    they are never output themselves: 'health insurance' expands into the long tail."""
    c = Counter()
    for d in docs:
        for t in [d.get("title", "")] + d.get("heads", []):
            for seg in re.split(r"[:?|.!\u2013\u2014]", t):
                w = [x for x in words(seg) if x not in BRAND]
                for k in (2, 3):
                    for i in range(len(w) - k + 1):
                        g = w[i:i + k]
                        if any(x in STOP for x in g):
                            continue
                        c[" ".join(g)] += 1
    return [p for p, _ in c.most_common(n)]

def build(hits, auto, mention, limit=60):
    """Score and rank candidates. Returns list of (phrase, score, source_label)."""
    cands = {}
    for p, c in hits.items():
        cands.setdefault(p, {"own": 0, "auto": False, "men": False})["own"] = c
    for p in auto:
        cands.setdefault(p, {"own": 0, "auto": False, "men": False})["auto"] = True
    for p in mention:
        cands.setdefault(p, {"own": 0, "auto": False, "men": False})["men"] = True

    scored = []
    for p, f in cands.items():
        # must be tied to what Ditto actually writes about, and have real search demand
        if f["own"] < 1:
            continue
        if not f["auto"] and f["own"] < 2:
            continue
        n = len(p.split())
        s = 5 if f["auto"] else 0          # what people actually type
        s += 2 * min(f["own"], 3)          # Ditto already writes about it
        s += 2 if f["men"] else 0          # other sites use the phrase
        s += 1 if 3 <= n <= 6 else 0
        labels = []
        if f["own"]:
            labels.append("ditto")
        if f["auto"]:
            labels.append("autocomplete")
        if f["men"]:
            labels.append("mentions")
        scored.append((p, s, "+".join(labels)))
    scored.sort(key=lambda x: (-x[1], x[0]))
    return scored[:limit]
