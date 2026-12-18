"""One place for HTTP: headers, retries, gzip and an on-disk cache."""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import random
import time
import urllib.error
import urllib.request

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
]

DEFAULT_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}


class Response:
    """Result of one fetch. status is None when the request never completed."""

    __slots__ = ("status", "text", "error", "url", "final_url")

    def __init__(self, url, status=None, text="", error="", final_url=""):
        self.url = url
        self.status = status
        self.text = text
        self.error = error
        self.final_url = final_url or url

    @property
    def ok(self):
        return self.status is not None and 200 <= self.status < 300 and bool(self.text)

    def __repr__(self):
        return "Response(%s status=%s len=%d err=%s)" % (self.url, self.status, len(self.text), self.error)


class Cache:
    """Tiny JSON file cache. Keeps re-runs free and survives a crashed run."""

    def __init__(self, root, ttl_hours=168.0):
        self.root = root
        self.ttl = float(ttl_hours) * 3600.0
        os.makedirs(self.root, exist_ok=True)

    def _path(self, key):
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]
        return os.path.join(self.root, digest + ".json")

    def get(self, key):
        try:
            with open(self._path(key), "r", encoding="utf-8") as fh:
                blob = json.load(fh)
        except Exception:
            return None
        if self.ttl and time.time() - float(blob.get("t", 0)) > self.ttl:
            return None
        return blob.get("v")

    def put(self, key, value):
        path = self._path(key)
        tmp = path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"t": time.time(), "v": value}, fh)
            os.replace(tmp, path)
        except Exception:
            pass


def _decode(raw, encoding):
    if encoding == "gzip":
        try:
            raw = gzip.decompress(raw)
        except Exception:
            pass
    elif encoding == "deflate":
        import zlib
        try:
            raw = zlib.decompress(raw, -zlib.MAX_WBITS)
        except Exception:
            pass
    return raw.decode("utf-8", "replace")


def fetch(url, timeout=20, retries=2, headers=None, method="GET", data=None,
          cache=None, cache_key=None, accept_gzip=True):
    """GET a URL. Returns a Response; never raises for network trouble."""
    if cache is not None:
        cached = cache.get(cache_key or url)
        if cached is not None:
            return Response(url, status=200, text=cached)

    hdrs = dict(DEFAULT_HEADERS)
    hdrs["User-Agent"] = random.choice(USER_AGENTS)
    if accept_gzip:
        hdrs["Accept-Encoding"] = "gzip, deflate"
    if headers:
        hdrs.update(headers)

    last = Response(url, error="not attempted")
    for attempt in range(max(0, retries) + 1):
        try:
            req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                text = _decode(raw, (resp.headers.get("Content-Encoding") or "").lower())
                if cache is not None and text:
                    cache.put(cache_key or url, text)
                return Response(url, status=resp.status, text=text, final_url=resp.geturl())
        except urllib.error.HTTPError as exc:
            body = ""
            try:
                body = _decode(exc.read(), (exc.headers.get("Content-Encoding") or "").lower())
            except Exception:
                pass
            last = Response(url, status=exc.code, text=body, error="HTTP %s" % exc.code)
            if exc.code in (429, 500, 502, 503, 504):
                time.sleep(1.5 * (attempt + 1) + random.random())
                continue
            return last
        except Exception as exc:  # timeouts, DNS, TLS, connection resets
            last = Response(url, error=type(exc).__name__ + ": " + str(exc)[:120])
            time.sleep(0.8 * (attempt + 1))
    return last
