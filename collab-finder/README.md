# Ditto collaboration finder

Finds Indian sites that publish guest posts and link insertions on the topics
Ditto writes about, and gives you a ranked list with the page to pitch and a
contact email.

Free to run. No paid API, no card, nothing to install.

## Run it

```
python run.py
```

That is the whole setup. Python 3.9 or newer is the only requirement.

Results land in `out/latest.csv`, plus a dated copy. A `--selftest` flag checks
the code offline, with no network, before you trust it:

```
python run.py --selftest
python run.py --limit 5      # try five keywords first
```

## What a run does

1. Reads `keywords.csv` (keyword, category, anchor_page_url).
2. Searches each keyword, plus a few "write for us" / "guest post" footprint
   queries per category.
3. Drops competitors in `blocklist.txt`, platforms (Reddit, Medium, Wikipedia),
   government sites, insurers and aggregators.
4. Keeps Indian sites that write about money, insurance or health.
5. Opens each one, looking for a page that invites outside writers, and for a
   contact email.
6. Scores 0-100 and writes the CSV, best first.

Score = collaboration page found (45) + topic match (25) + site type (15) +
contact email (10) + appeared for more than one query (5).

## Reading the CSV

| column | meaning |
| --- | --- |
| `score` | 0-100, higher is a better bet |
| `collab` | `dedicated` = a page inviting contributions was found, `strong` = the phrase is on the homepage, `medium` = they take sponsored content, `none` = nothing found |
| `collab_url` | the page to pitch, when one was found |
| `email` | first contact email on the site, often empty |
| `type` | blog, news, independent-site |
| `matched_queries` | which of your keywords or footprints surfaced it |

A `dedicated` hit is worth reading yourself before you pitch: the page tells you
the word count, the topics they want and whether they charge.

## What it costs

Nothing, and it cannot spend money. There is no paid tier in the code.

## The honest part: free search is the weak link

Searching the web for free, without a key, is hard in 2026. The big engines block
automated queries. The free engines this tool falls back on are:

- **Google News RSS** - free, no key, reliable. Returns news publishers only.
- **A public SearXNG instance** - free, no key, but the instance is shared and its
  engines come and go. Some runs return junk or nothing.

So a run with no key finds fewer sites and skews towards news outlets. It works,
but it is thin. Two vendors give away a free monthly allowance that never
expires and never asks for a card. Either one makes the results much better:

| option | free allowance | card | what you get |
| --- | --- | --- | --- |
| [SerpApi](https://serpapi.com) | 250 searches/month | no | real Google India results, closest to the original spec |
| [Tavily](https://tavily.com) | 1,000 credits/month | no | their own index, roomier allowance |

Both stop answering when the allowance runs out. Neither can charge you.

To use one, put the key in an environment variable and never in this repo:

```
SERPAPI_KEY=... python run.py      # Windows: set SERPAPI_KEY=... then python run.py
```

On GitHub Actions, add it under Settings > Secrets and variables > Actions.
The workflow already passes both secrets through.

## Running it on GitHub Actions

`.github/workflows/collab-finder.yml` runs it every Monday at 9:00am IST and
commits the results to `out/`. You can also press **Run workflow** in the Actions
tab any time.

Two things that will bite eventually: GitHub delays scheduled runs at busy
times, and it switches scheduled workflows off after 60 days with no repo
activity. If a Monday run goes missing, press Run workflow.

## Tuning it

`config.json`, in plain English:

- `max_queries` - how many searches a run may make (default 60). Lower it to stay
  inside a free allowance.
- `max_domains` - how many sites a run may open (default 150).
- `footprint_queries` - the `"write for us"` searches. These find the good hits,
  so leave it on.
- `expand_keywords` - also search Google's autocomplete suggestions for each
  keyword. Costs extra searches.
- `india_only`, `require_topic` - the two filters that keep the list usable.
- `engines` - order of search sources. Remove one you do not want.
- `searx_instances` - add another public instance if the default one misbehaves.
- `cache_ttl_hours` - repeated searches are cached, so re-runs are free.

## What it does not do

- It does not tell you whether a site is worth pitching, only that it publishes
  outside writers. Read the page.
- No Ahrefs or Moz ratings: they are paid, and the score is built without them.
- It cannot see everything. Free sources sample the web; a site that ranks for
  your keyword may simply never show up.
- Nothing here is guaranteed to keep working. If a source changes, the run says
  so in the summary instead of pretending it found nothing.
