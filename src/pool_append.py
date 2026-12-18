#!/usr/bin/env python3
"""Feed the dashboard from the daily run.

The dashboard shows dashboard/pool.json, 20 keywords an hour, always adding to the bottom.
This script takes anything new the miner found in keywords.csv and appends it to the end of
pool.json, so the page keeps getting fresh keywords after the original list runs out.

    python src/pool_append.py

Rules: nothing is ever removed or reordered, a keyword already in the pool is skipped, and a
keyword that does not look like BFSI (insurance, banking, investing, tax) is left out.
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POOL = os.path.join(ROOT, "dashboard", "pool.json")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import store

INSURANCE = re.compile(r"\b(insurance|policy|policies|premium|premia|claim|claims|cover|coverage|insured|"
                       r"insurer|ulip|mediclaim|deductible|floater|rider|annuity|pension|endowment|irdai|"
                       r"policyholder|surrender|nominee|nomination)\b")
INVESTING = re.compile(r"\b(mutual fund|mutual funds|sip|sips|nav|elss|ppf|nps|epf|epfo|pf|vpf|gratuity|"
                       r"stock|stocks|share|shares|equity|ipo|bond|bonds|gold|sgb|demat|trading|index fund|"
                       r"etf|etfs|portfolio|dividend|reit|reits|invit|invits|sensex|nifty|invest|investing|"
                       r"investment|investments|compounding|retirement|corpus|sukanya|ssy|apy|atal)\b")
BANKING = re.compile(r"\b(bank|banking|account|upi|neft|rtgs|imps|cheque|atm|kyc|aadhaar|deposit|fd|rd|"
                     r"loan|loans|emi|cibil|credit|debit|card|repo|dicgc|savings|locker|overdraft|"
                     r"mortgage|passbook|withdrawal)\b")
TAX = re.compile(r"\b(tax|taxes|taxation|itr|tds|gst|hra|lta|80c|80d|80ccd|deduction|deductions|refund|"
                 r"slab|slabs|cess|surcharge|capital gains|ltcg|stcg|salary|salaries|ctc|budget|budgeting|"
                 r"income|wealth|money|financial|finance|expense|expenses|saving|savings|inflation|"
                 r"net worth|emergency fund)\b")


def category(keyword):
    k = keyword.lower()
    if INSURANCE.search(k):
        return "i"
    if INVESTING.search(k):
        return "f"
    if BANKING.search(k):
        return "b"
    if TAX.search(k):
        return "t"
    return None


STOP_END = {"a", "an", "the", "of", "for", "to", "in", "on", "at", "if", "you", "your", "have",
            "is", "are", "and", "or", "with", "from", "by", "as", "that", "this", "it", "be"}


def looks_whole(k):
    words = k.split()
    return len(words) >= 2 and words[-1] not in STOP_END


def main():
    if not os.path.exists(POOL):
        print("no pool.json, nothing to do")
        return 1
    with open(POOL, encoding="utf-8") as f:
        data = json.load(f)
    keys = [k for k in data["k"].split("\n") if k]
    cats = list(data["c"])
    have = set(keys)
    added = 0
    for row in store.read():
        k = " ".join(row["keyword"].lower().split())
        if not k or k in have:
            continue
        if not looks_whole(k):
            continue
        c = category(k)
        if not c:
            continue
        keys.append(k)
        cats.append(c)
        have.add(k)
        added += 1
    if not added:
        print("no new keywords to add")
        return 0
    with open(POOL, "w", encoding="utf-8") as f:
        json.dump({"k": "\n".join(keys), "c": "".join(cats)}, f)
    print(f"added {added} keywords, pool now {len(keys)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
