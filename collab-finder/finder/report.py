"""The results page: one static HTML file, built from the CSV.

The workflow rebuilds it after every run and commits it to docs/, so GitHub
Pages serves it at https://prapti-das-s.github.io/keywords/ and nobody has to
open GitHub or a CSV to read the list.

No framework, no external file, no script from anywhere else: the page is one
self-contained file with the results baked in, so it also works opened straight
from disk.
"""

from __future__ import annotations

import csv
import datetime
import html
import json
import os
import shutil

from .analyze import registrable_domain

MONTHS = ("January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December")

COLLAB_LABEL = {
    "dedicated": "guest-post page",
    "strong": "invites writers",
    "medium": "takes sponsored posts",
    "none": "no invite found",
}


def human_time(stamp):
    """'2026-12-18T12:59:15+00:00' -> '18 December 2026, 6:29 pm IST'."""
    if not stamp:
        return ""
    try:
        when = datetime.datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except Exception:
        return str(stamp)
    if when.tzinfo is None:
        when = when.replace(tzinfo=datetime.timezone.utc)
    try:
        from zoneinfo import ZoneInfo
        when = when.astimezone(ZoneInfo("Asia/Kolkata"))
    except Exception:
        when = when.astimezone(datetime.timezone(datetime.timedelta(hours=5, minutes=30)))
    hour = when.hour % 12 or 12
    return "%d %s %d, %d:%02d %s IST" % (when.day, MONTHS[when.month - 1], when.year,
                                         hour, when.minute, "am" if when.hour < 12 else "pm")


def read_rows(path):
    rows = []
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                if (row.get("domain") or "").strip():
                    rows.append(row)
    except FileNotFoundError:
        return []
    return rows


def read_summary(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _number(value, default=0):
    try:
        return int(float(value))
    except Exception:
        return default


def _esc(value):
    return html.escape(str(value or ""), quote=True)


def _source_line(summary):
    """One sentence saying which keywords this run searched, and where they came from."""
    info = summary.get("pool") if isinstance(summary.get("pool"), dict) else {}
    used = summary.get("keywords_used") or []
    status = info.get("status", "")

    if status == "ok":
        counts = info.get("categories") or {}
        mix = ", ".join("%s %d" % (name, counts[name]) for name in sorted(counts))
        return ("Keywords: %d from the live pool, #%d to #%d of %d (%s). "
                "The next run carries on from there."
                % (info.get("size", 0), info.get("offset", 0) + 1,
                   info.get("offset", 0) + info.get("size", 0), info.get("total", 0), mix))

    if status == "unavailable":
        return ("Keywords: the live pool could not be read this run (%s), so it used the "
                "%d keywords in keywords.csv instead." % (info.get("error", "no reason given"),
                                                          len(used) or info.get("size", 0)))

    if status == "off":
        return "Keywords: the seed list in keywords.csv, because the pool was switched off."

    count = len(used) or _number(summary.get("keywords"))
    if count:
        return ("Keywords: %d, from the seed list in keywords.csv. This page was built before the "
                "finder started reading the live pool, so the next run will name its slice here."
                % count)
    return ""


# A free mailbox on a small blog is the owner's own address, not a wrong one.
FREE_MAIL = {
    "gmail.com", "googlemail.com", "yahoo.com", "yahoo.co.in", "yahoo.in", "ymail.com",
    "hotmail.com", "outlook.com", "live.com", "rediffmail.com", "protonmail.com",
    "proton.me", "icloud.com", "zoho.com", "aol.com", "gmx.com", "mail.com",
}


def _foreign_email(email, domain):
    """An address on a different domain than the site: often a real contact, often not."""
    host = (email or "").split("@")[-1].lower()
    if not host or not domain:
        return False
    if registrable_domain(host) in FREE_MAIL:
        return False
    if registrable_domain(host) == registrable_domain(domain):
        return False
    # peoplematters.in and gopeoplematters.com are the same outfit.
    label = registrable_domain(domain).split(".")[0]
    return not (len(label) >= 4 and label in host)


def _card(row):
    rank = _number(row.get("rank"))
    score = _number(row.get("score"))
    collab = (row.get("collab") or "none").strip().lower()
    domain = (row.get("domain") or "").strip()
    site = (row.get("sample_url") or "").strip() or ("https://" + domain + "/" if domain else "")
    pitch = (row.get("collab_url") or "").strip()
    email = (row.get("email") or "").strip()
    dtype = (row.get("type") or "").strip().replace("-", " ")
    hits = _number(row.get("queries_hit"))
    matched = [part.strip() for part in (row.get("matched_queries") or "").split(";") if part.strip()]

    parts = ['<article class="card" data-pitch="%s" data-mail="%s">'
             % ("1" if collab == "dedicated" else "0", "1" if email else "0")]
    parts.append('<div class="top"><span class="rank">%d</span>' % rank)
    if site:
        parts.append('<a class="dom" href="%s" target="_blank" rel="noopener noreferrer">%s</a>'
                     % (_esc(site), _esc(domain)))
    else:
        parts.append('<span class="dom">%s</span>' % _esc(domain))
    parts.append('<span class="score" title="score out of 100">%d</span></div>' % score)

    parts.append('<div class="meta"><span class="pill %s">%s</span>'
                 % (_esc(collab), _esc(COLLAB_LABEL.get(collab, collab))))
    if dtype:
        parts.append('<span class="type">%s</span>' % _esc(dtype))
    if hits:
        parts.append('<span class="type">%d keyword%s</span>' % (hits, "" if hits == 1 else "s"))
    parts.append('</div>')

    if pitch:
        parts.append('<a class="pitch" href="%s" target="_blank" rel="noopener noreferrer">'
                     'Page to pitch &#8599;</a>' % _esc(pitch))
    elif site:
        parts.append('<a class="pitch quiet" href="%s" target="_blank" rel="noopener noreferrer">'
                     'Open the site &#8599;</a>' % _esc(site))

    if email:
        parts.append('<div class="mail"><a href="mailto:%s">%s</a>'
                     '<button type="button" class="copy" data-copy="%s">copy</button>'
                     % (_esc(email), _esc(email), _esc(email)))
        if _foreign_email(email, domain):
            parts.append('<span class="note">not this site\'s domain, check before sending</span>')
        parts.append('</div>')
    else:
        parts.append('<div class="mail none">no email found on the site</div>')

    if matched:
        parts.append('<div class="kw">found for: %s</div>'
                     % _esc(", ".join(matched[:4])))
    parts.append('</article>')
    return "".join(parts)


def build_html(rows, summary=None):
    """The whole page, as a string."""
    summary = summary or {}
    rows = rows or []
    run_at = human_time(summary.get("run_at", ""))
    with_pitch = sum(1 for row in rows if (row.get("collab") or "").lower() == "dedicated")
    with_mail = sum(1 for row in rows if (row.get("email") or "").strip())

    out = []
    out.append('<!doctype html>')
    out.append('<html lang="en">')
    out.append('<head>')
    out.append('<meta charset="utf-8">')
    out.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    out.append('<meta name="robots" content="noindex">')
    out.append('<title>Ditto collab finder</title>')
    out.append("""<style>
  :root{
    --bg:#0f1115; --card:#171a21; --line:#252a34; --text:#e8eaed; --muted:#8b93a1;
    --accent:#3b82f6; --good:#22c55e; --warn:#f59e0b; --soft:#a78bfa;
  }
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--text);
    font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
    -webkit-font-smoothing:antialiased}
  .wrap{max-width:760px;margin:0 auto;padding:0 16px 70px}
  header{position:sticky;top:0;z-index:5;background:rgba(15,17,21,.95);
    backdrop-filter:blur(8px);border-bottom:1px solid var(--line);padding:14px 0 10px}
  h1{font-size:19px;margin:0 0 2px;letter-spacing:-.01em}
  .sub{color:var(--muted);font-size:13px}
  .bar{display:flex;justify-content:space-between;align-items:baseline;gap:10px;
    margin-top:8px;font-size:13px;color:var(--muted);flex-wrap:wrap}
  .bar b{color:var(--text);font-weight:600}
  .filters{display:flex;gap:7px;margin-top:10px;flex-wrap:wrap}
  button{font:inherit;cursor:pointer;border-radius:9px;border:1px solid var(--line);
    background:#1e2330;color:var(--text);padding:6px 10px;font-size:12px}
  button.on{background:var(--accent);border-color:var(--accent);color:#fff}
  button:active{transform:translateY(1px)}
  .source{margin:16px 2px 0;color:var(--muted);font-size:12px;line-height:1.6}
  main{margin-top:12px}
  .card{border:1px solid var(--line);border-radius:12px;background:var(--card);
    padding:12px 13px;margin-bottom:9px}
  .top{display:flex;align-items:baseline;gap:9px}
  .rank{color:var(--muted);font-size:12px;min-width:18px}
  .dom{flex:1;font-weight:600;color:var(--text);text-decoration:none;word-break:break-word}
  .dom:hover{color:var(--accent)}
  .score{font-size:13px;font-weight:600;color:var(--muted);border:1px solid var(--line);
    border-radius:8px;padding:1px 7px}
  .meta{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0 0 27px}
  .pill{font-size:10px;letter-spacing:.06em;text-transform:uppercase;padding:3px 7px;
    border-radius:20px;border:1px solid var(--line);color:var(--muted)}
  .pill.dedicated{color:var(--good);border-color:#1f4030}
  .pill.strong{color:var(--warn);border-color:#4a3a12}
  .pill.medium{color:var(--soft);border-color:#3b2f57}
  .type{font-size:11px;color:var(--muted);padding:3px 0}
  .pitch{display:inline-block;margin:9px 0 0 27px;font-size:13px;color:var(--accent);
    text-decoration:none}
  .pitch.quiet{color:var(--muted)}
  .mail{margin:7px 0 0 27px;font-size:13px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
  .mail a{color:var(--text);text-decoration:none;border-bottom:1px dotted #3d4557;
    word-break:break-all}
  .mail.none{color:#5f6775;font-size:12px}
  .copy{padding:3px 8px;font-size:11px}
  .note{font-size:11px;color:var(--warn)}
  .kw{margin:7px 0 0 27px;color:var(--muted);font-size:12px;word-break:break-word}
  .empty{border:1px solid var(--line);border-radius:12px;background:var(--card);
    padding:18px;color:var(--muted);font-size:13px;line-height:1.6}
  .foot{color:var(--muted);font-size:12px;margin-top:24px;line-height:1.7}
  .foot a{color:var(--accent);text-decoration:none}
  .foot h2{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);
    margin:20px 0 6px;font-weight:600}
  .toast{position:fixed;left:50%;bottom:22px;transform:translateX(-50%) translateY(8px);
    background:#1e2330;border:1px solid var(--line);color:var(--text);padding:10px 16px;
    border-radius:10px;font-size:13px;opacity:0;pointer-events:none;transition:.18s;max-width:80vw}
  .toast.show{opacity:1;transform:translateX(-50%) translateY(0)}
</style>""")
    out.append('</head>')
    out.append('<body>')
    out.append('<div class="wrap">')

    # header
    out.append('<header>')
    out.append('<h1>Collab finder</h1>')
    out.append('<div class="sub">Indian sites that take guest posts on insurance, '
               'banking and money.</div>')
    out.append('<div class="bar"><span id="count"></span>')
    out.append('<span>%s</span></div>' % ('last run <b>%s</b>' % _esc(run_at) if run_at else ''))
    out.append('<div class="filters">')
    out.append('<button type="button" class="on" data-filter="all">All %d</button>' % len(rows))
    out.append('<button type="button" data-filter="pitch">Guest-post page %d</button>' % with_pitch)
    out.append('<button type="button" data-filter="mail">Has email %d</button>' % with_mail)
    out.append('</div>')
    out.append('</header>')

    source = _source_line(summary)
    if source:
        out.append('<div class="source">%s</div>' % _esc(source))

    out.append('<main>')
    if rows:
        for row in rows:
            out.append(_card(row))
    else:
        out.append('<div class="empty">No sites scored in the last run. The CSV is empty, '
                   'which usually means every search source refused to answer. '
                   'Run it again from the Actions tab, or open the CSV in '
                   '<a href="latest.csv">latest.csv</a>.</div>')
    out.append('</main>')

    out.append('<div class="foot">')
    out.append('<h2>How to read this</h2>')
    out.append('<p><b>guest-post page</b> means the site has a page inviting outside writers, '
               'and the link takes you straight to it. <b>invites writers</b> means the phrase is '
               'on the homepage. <b>takes sponsored posts</b> means they sell links or space. '
               'The score out of 100 weighs a contribution page most, then how closely the site '
               'writes about your topics, then the site type, a contact email, and appearing for '
               'more than one keyword.</p>')
    out.append('<p>Always read the page before pitching: it says what they want and whether '
               'they charge.</p>')
    out.append('<h2>The raw list</h2>')
    out.append('<p><a href="latest.csv">latest.csv</a> has every column, including the page '
               'that matched and the search engine that found it.</p>')
    out.append('<h2>How it is made</h2>')
    out.append('<p>Free and automatic: GitHub Actions runs it every Monday at 9am IST and '
               'rebuilds this page. No paid API, no account, no key. It searches a rotating slice '
               'of the keyword pool, drops competitors, platforms and government sites, then '
               'opens each remaining site to look for a contribution page and an email.</p>')
    if summary.get("sites_checked"):
        out.append('<p>Last run: %d searches, %d domains seen, %d sites opened, %s seconds.</p>'
                   % (_number(summary.get("queries")), _number(summary.get("domains_seen")),
                      _number(summary.get("sites_checked")), _esc(summary.get("seconds", ""))))
    out.append('</div>')

    out.append('</div>')
    out.append('<div class="toast" id="toast"></div>')
    out.append("""<script>
(function(){
  var cards = Array.prototype.slice.call(document.querySelectorAll("article.card"));
  var buttons = Array.prototype.slice.call(document.querySelectorAll("[data-filter]"));
  var count = document.getElementById("count");

  function apply(name){
    var shown = 0;
    cards.forEach(function(card){
      var ok = name === "all"
        || (name === "pitch" && card.dataset.pitch === "1")
        || (name === "mail" && card.dataset.mail === "1");
      card.hidden = !ok;
      if (ok) shown++;
    });
    buttons.forEach(function(b){ b.classList.toggle("on", b.dataset.filter === name); });
    count.textContent = shown + (shown === 1 ? " site" : " sites");
  }

  buttons.forEach(function(b){
    b.addEventListener("click", function(){ apply(b.dataset.filter); });
  });
  apply("all");

  var toast = document.getElementById("toast");
  var timer = null;
  function say(message){
    toast.textContent = message;
    toast.classList.add("show");
    clearTimeout(timer);
    timer = setTimeout(function(){ toast.classList.remove("show"); }, 1500);
  }

  document.addEventListener("click", function(event){
    var button = event.target.closest(".copy");
    if (!button) return;
    var text = button.dataset.copy || "";
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function(){ say("Copied " + text); },
                                               function(){ say("Could not copy"); });
    } else {
      say(text);
    }
  });
})();
</script>""")
    out.append('</body>')
    out.append('</html>')
    return "\n".join(out) + "\n"


def write_page(rows, summary, path, csv_source=""):
    """Write the page, and a copy of the CSV next to it so the page can link to it."""
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(build_html(rows, summary))
    os.replace(tmp, path)
    if csv_source and os.path.exists(csv_source):
        shutil.copyfile(csv_source, os.path.join(folder, "latest.csv"))
    return path
