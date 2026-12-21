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

Results land in `out/latest.csv`, plus a dated copy, and the page in `docs/` is
rebuilt from them. A `--selftest` flag checks the code offline, with no network,
before you trust it:

```
python run.py --selftest
python run.py --limit 5        # try five keywords first
python run.py --report-only    # rebuild the page, no searching
```

## What a run does

1. Takes the next 40 keywords from the live keyword pool, the same list the
   keyword page publishes (about 6,500 insurance, banking, investing and tax
   phrases). Each run starts where the last one stopped, so it works through the
   pool over time instead of searching the same words every week. If the pool
   cannot be read, it says so and uses the 28 keywords in `keywords.csv` instead.
2. Searches each of those keywords, plus a few "write for us" / "guest post"
   footprint queries per category.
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

## The page

`docs/index.html` is the same list as a page you can read on your phone: the site,
the page to pitch, the contact email and the date of the run, with buttons to show
only sites that have a guest-post page or an email. The workflow rebuilds it after
every run, so there is nothing to do.

It is served by GitHub Pages at <https://prapti-das-s.github.io/keywords/> once
Pages is switched on. That is one setting, once:

> **Settings > Pages > Build and deployment > Source: Deploy from a branch >
> Branch: `main`, folder: `/docs`**, then Save.

The page is public, like this repo and the CSV. It asks search engines not to
index it, but anyone with the link can read it.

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

- `pool_slice` - how many keywords a run takes from the live pool (default 40).
  `out/pool_state.json` holds the bookmark of where the next run starts, so it is
  committed along with the results.
- `pool_url` - where the pool is. Change it only if the keyword page moves.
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

Two flags are for poking at it by hand: `--pool-offset 200` repeats a slice you
have already searched, and `--no-pool` searches `keywords.csv` alone.

## What it does not do

- It does not tell you whether a site is worth pitching, only that it publishes
  outside writers. Read the page.
- No Ahrefs or Moz ratings: they are paid, and the score is built without them.
- It cannot see everything. Free sources sample the web; a site that ranks for
  your keyword may simply never show up.
- Nothing here is guaranteed to keep working. If a source changes, the run says
  so in the summary instead of pretending it found nothing.
