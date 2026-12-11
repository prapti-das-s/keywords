# Ditto keywords

## The page

`dashboard/index.html` is the whole thing: it shows one batch of 20 keywords, with the batch's date and
time at the top, and copies to the clipboard on a tap. A new batch every hour, on the hour.

- The list is `dashboard/pool.json`: 7,221 keywords across health, finance, business and lifestyle,
  every one of them a real Google autocomplete suggestion.
- The page splits that list into 361 batches of 20 and shows the batch for the current hour. No keyword
  reappears until all 361 batches have gone by, so a full cycle lasts about 15 days.
- Nothing runs on a server and nothing needs a login. The batch is worked out from the clock, so it is
  always fresh and always the same batch for everyone in that hour.
- When the list runs low, add more keywords to `pool.json` and bump `?v=` in the fetch at the bottom of
  `index.html` so browsers pick up the new file.

## The daily miner

Finds long-tail keywords for backlink prospecting at [joinditto.in](https://joinditto.in), and keeps them in
`keywords.csv` in this repo. A GitHub Action runs it once a day. No API keys, no paid services, no cost.

## What it does each day

1. Reads the **pillar pages** listed in `pillars.json` (eight by default: the health insurance and term
   insurance hubs, the 101 guide, the checklist, the plan comparison, claims, and the general guides).
   Those pages are the core topics, so every keyword stays on them instead of wandering across all
   1,579 articles. Edit `pillars.json` any time to change the focus.
2. Pulls 3 to 6 word phrases out of each pillar's title, headings and link texts. Broad terms
   ("term insurance", "health insurance"), brand phrases ("ditto for health insurance"), boilerplate
   ("frequently asked questions") and half-sentence fragments are thrown out.
3. Expands the strongest topics through Google autocomplete, so every keyword has real search demand.
   The question pattern rotates by day (how / for family / in india / a-z / ...), so each run digs a
   different part of the long tail instead of re-finding yesterday's list.
4. Checks Google News RSS for pages that mention Ditto and mines the phrases those pages use.
5. Scores everything, adds the winners to the bottom of `keywords.csv`, and writes a line to `runs_log.csv`.

A keyword only gets in if it is **tied to something Ditto actually writes about** and **someone actually
searches for it**. That is the difference between this and a generic keyword tool.

## The CSV

`keywords.csv` is the master copy. Columns:

| column | meaning |
|---|---|
| `keyword` | the phrase |
| `status` | `New`, `Used` or `Recycled` |
| `score` | how strong the evidence is |
| `source` | `ditto` (own content), `autocomplete` (search demand), `mentions` (other sites) |
| `date_added` | when the miner found it |
| `date_used` | the last time you used it |
| `times_used` | **how many times you have used it** |
| `times_recycled` | how many times it has come back |
| `notes` | free text |

New rows are always appended at the bottom, so the freshest work is at the end.

## Counting uses

Every time you use a keyword for a link, run:

```bash
python src/main.py use "term insurance for nri"
```

That sets its status to `Used`, stamps `date_used`, and adds 1 to `times_used`, so you can see which
keywords are earning their keep. The dashboard shows the count in the **Times used** column.
Partial text works as long as it matches one row.

You can also just edit the `times_used` cell in the CSV by hand. Same thing.

## The recycle rule

When you've used a keyword, change its `status` to `Used` (and put the date in `date_used`).
If that keyword shows up again later in autocomplete or in a new pillar page, the next run
flips it to `Recycled`, bumps `times_recycled`, and **moves the row to the bottom** so it is in
front of you again. Nothing you typed is ever overwritten.

## Marking keywords used

**On the dashboard:** tick the box next to a keyword. It flips to `Used`, adds 1 to `times_used`, and
commits the change to `keywords.csv`. Untick to reopen it. The first tick asks for a GitHub token; it is
stored in that browser only and never sent anywhere except `api.github.com`.

**By hand:** open `keywords.csv` on github.com, click the pencil icon, change `New` to `Used`, commit.
Or edit it in VS Code and push. Or import the CSV into a Google Sheet (File > Import > Upload >
"Replace spreadsheet") and work there, then paste your status changes back.

**From the command line:** `python src/main.py use "term insurance for nri"`.

## Running it yourself

```bash
python3 src/main.py status                          # counts by status and total uses
python3 src/main.py run                             # the daily job, pillars only (about a minute)
python3 src/main.py use "term insurance for nri"    # mark used, +1 on its counter
python3 src/main.py run --mode sitemap --limit 40   # the wider crawl, if you ever want it
```

Python 3.9+. No dependencies to install: standard library only.

## The daily Action

`.github/workflows/daily.yml` runs `python src/main.py run` every day at 02:30 UTC (08:00 IST) and commits
the updated CSV back to the repo. You can also trigger it by hand: **Actions > Ditto keyword miner >
Run workflow**. It needs no secrets, because it uses the repo's built-in write permission.

## The dashboard

`dashboard/index.html` shows `keywords.csv` as a searchable, sortable table with status colours.
Deploy it free on Vercel: **Add New > Project > import this repo > Root Directory = `dashboard`**.
It reads the CSV straight from the repo, so it updates by itself after each daily run.

The tick boxes post to `dashboard/api/mark.js`, a tiny serverless function that does the GitHub write
server-side, so the browser never talks to GitHub itself. Paste a token into the box the page asks for
once; it needs **Contents: read and write** on this repo and nothing else. The page keeps it for the tab
and, if the browser allows it, for next time.

Because this repo is public, the dashboard is public too. If you want it private, make the repo private
and open the CSV on github.com instead.

## Honest limits

- **Free sources are a sample, not an index.** Google News RSS and Reddit do not show every page that
  mentions Ditto, so mention mining finds some of them.
- **Google autocomplete is an unofficial endpoint.** It works today and is rate limited to one request
  per second. If Google changes it, the `autocomplete` source goes quiet and the miner falls back to
  Ditto's own content.
- **No search volumes.** Nothing here tells you how many people search a phrase. The `score` column is
  evidence strength, not traffic.
- **Reddit search blocks unauthenticated requests.** That source is skipped automatically when it fails.
- **Pillar mode only sees the pillar pages.** That is the point: it keeps the list focused. If a topic
  lives outside those pages, add its URL to `pillars.json`.
- **`--mode sitemap` still works** if you ever want the wide sweep across all articles. It is slower
  (about 3 minutes) and noisier, which is why it is not the default.
