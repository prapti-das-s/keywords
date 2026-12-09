"""keywords.csv as the single source of truth, with the recycle rule."""
import csv, os, re
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KW = os.path.join(ROOT, "keywords.csv")
LOG = os.path.join(ROOT, "runs_log.csv")

COLS = ["keyword", "status", "score", "source", "date_added", "date_used", "times_recycled", "notes"]
STATUSES = ("New", "Used", "Recycled")

def read():
    if not os.path.exists(KW):
        return []
    with open(KW, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for c in COLS:
            r.setdefault(c, "")
    return rows

def write(rows):
    with open(KW, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in COLS})

def merge(scored, today=None):
    """Add new candidates at the bottom; recycle Used keywords that resurface.
    Preserves the order and every field of rows the user has edited."""
    today = today or date.today().isoformat()
    rows = read()
    existing = {r["keyword"].strip().lower(): r for r in rows}
    incoming = {p for p, _, _ in scored}

    recycled = 0
    keep, move = [], []
    for r in rows:
        k = r["keyword"].strip().lower()
        if r["status"].strip().lower() == "used" and k in incoming:
            r["status"] = "Recycled"
            try:
                r["times_recycled"] = str(int(r["times_recycled"] or 0) + 1)
            except ValueError:
                r["times_recycled"] = "1"
            note = f"recycled {today}"
            r["notes"] = (r["notes"] + "; " + note).strip("; ") if r["notes"] else note
            recycled += 1
            move.append(r)
        else:
            keep.append(r)

    added = 0
    for p, s, src in scored:
        if p in existing:
            continue
        keep.append({
            "keyword": p, "status": "New", "score": str(s), "source": src,
            "date_added": today, "date_used": "", "times_recycled": "0", "notes": "",
        })
        added += 1

    write(keep + move)
    return added, recycled, len(keep) + len(move)

def log_run(today, new_count, recycled_count, total, sources_ok, errors):
    header = ["date", "new_count", "recycled_count", "total", "sources_ok", "errors"]
    new_file = not os.path.exists(LOG)
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        if new_file:
            w.writerow(header)
        w.writerow([today, new_count, recycled_count, total, ";".join(sources_ok), errors])

def summary():
    rows = read()
    by = {}
    for r in rows:
        by[r["status"]] = by.get(r["status"], 0) + 1
    return len(rows), by
