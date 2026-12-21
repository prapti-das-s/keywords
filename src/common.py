"""Shared helpers: polite HTTP, text cleanup, word lists."""
import gzip, html, re, time, urllib.request, urllib.error

UA = "DittoKeywordMiner/1.0 (research bot; contact: intern at joinditto.in)"
_last = [0.0]

def http_get(url, timeout=30, min_gap=1.0):
    """GET a URL as text, at most once per `min_gap` seconds. Returns '' on failure."""
    wait = min_gap - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-IN,en;q=0.9",
        "Accept-Encoding": "gzip",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
            return raw.decode("utf-8", "ignore")
    except Exception as e:
        print("  ! fetch failed:", url[:90], type(e).__name__)
        return ""

TAG = re.compile(r"<[^>]+>")

def clean(s):
    s = TAG.sub(" ", s or "")
    s = html.unescape(s)
    s = s.replace("\u2019", "'").replace("\u2014", " ").replace("\u2013", " ")
    return re.sub(r"\s+", " ", s).strip()

STOP = set("""a about above after again against all am an and any are as at be because been before being below
between both but by can could did do does doing down during each few for from further had has have having he her
here hers herself him himself his how i if in into is it its itself just me more most my myself no nor not now of
off on once only or other our ours ourselves out over own same she should so some such than that the their theirs
them themselves then there these they this those through to too under until up very was we were what when where
which while who whom why will with would you your yours yourself yourselves s t don doesn didn isn aren wasn weren
let ll ve re m d get got make made take taken use used using new best top good great""".split())

HEAD_TERMS = {
    "insurance", "insurance policy", "term insurance", "health insurance", "life insurance",
    "term plan", "health plan", "life plan", "insurance plan", "insurance plans", "policy",
    "policies", "insurance company", "insurance companies", "buy insurance", "best insurance",
    "term insurance plan", "health insurance policy", "life insurance policy", "insurance india",
    "insurance premium", "premium", "coverage", "ditto", "ditto insurance", "joinditto",
}

def words(s):
    return re.findall(r"[a-z0-9]+(?:'[a-z]+)?", (s or "").lower())

def ngrams(tokens, lo=2, hi=6):
    out = []
    for n in range(lo, hi + 1):
        for i in range(len(tokens) - n + 1):
            out.append(tokens[i:i + n])
    return out

BRAND = {"ditto", "joinditto"}

GENERIC = (
    "frequently asked questions", "table of contents", "related articles", "key takeaways",
    "read more", "also read", "our team", "talk to us", "why choose", "book a call",
    "get in touch", "customer reviews", "terms and conditions", "privacy policy",
    "disclaimer", "latest articles", "popular posts", "written by", "share this",
    "leave a comment", "about us", "contact us", "all rights reserved",
)

GENERIC_WORDS = {
    "things", "keep", "mind", "benefits", "costs", "coverage", "premiums", "discounts",
    "choose", "need", "cover", "still", "tips", "read", "more", "guide", "overview",
    "explained", "everything", "complete", "details", "information", "here", "know",
}

# A bank operation, not a question anyone writes an article about. Keywords of this shape land on
# help pages and calculators, which never take a guest post, so they waste a run slot. Measured on
# the 21 Dec run: specialist insurance topics returned pitchable sites (crop insurance 3 of 4,
# tax audit 3 of 5, mediclaim 3 of 6) while calculator and process queries returned none.
DEAD = re.compile(r"\b(kyc|login|log in|sign in|sign up|download|upload|customer care|customer service|"
                  r"toll free|tollfree|helpline|contact number|phone number|"
                  r"status|apply online|application form|form|forms|registration|register|"
                  r"branch|branches|ifsc|micr|portal|mobile app|net banking|internet banking|"
                  r"calculator|calculators|emi calculator|"
                  r"list of|near me|timings|procedure|documents required|"
                  r"step by step|open account|open an account|"
                  r"grievance|refund status|tracking|activate|activation|"
                  r"otp|password|pin|balance check|mini statement|passbook|"
                  r"customer id|user id|missed call|head office|corporate office)\b")

def phrase_ok(p):
    """A usable long-tail phrase: 3-6 words, no stopword edges, not a head term, not brand or boilerplate."""
    ws = p.split()
    if any(w in BRAND for w in ws):
        return False
    if any(g in p for g in GENERIC):
        return False
    if not (3 <= len(ws) <= 6):
        return False
    if ws[0] in STOP or ws[-1] in STOP:
        return False
    if p in HEAD_TERMS:
        return False
    if not any(re.search(r"[a-z]", w) for w in ws):
        return False
    if sum(1 for w in ws if w in STOP) >= len(ws) - 1:
        return False
    if sum(1 for w in ws if w in GENERIC_WORDS) >= 2:
        return False
    if DEAD.search(p):
        return False
    return True
