# Ditto keyword miner

Finds long-tail keywords for backlink prospecting at [joinditto.in](https://joinditto.in), and keeps them in
`keywords.csv` in this repo. A GitHub Action runs it once a day. No API keys, no paid services, no cost.

## What it does each day

1. Reads `https://joinditto.in/articles/sitemap.xml` and fetches only articles that are **new or changed**
   since the last run (cached in `data/seen_urls.json`).
2. Pulls 3 to 6 word phrases out of each article's title and headings. Broad terms
   ("term insurance", "health insurance"), brand phrases ("ditto for health insurance"), boilerplate
   ("frequently asked questions") and half-sentence fragments are thrown out.
3. Expands the strongest topics through Google autocomplete, so every keyword has real search demand.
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
| `date_used` | when you marked it used |
| `times_recycled` | how many times it has come back |
| `notes` | free text |

New rows are always appended at the bottom, so the freshest work is at the end.

## The recycle rule

When you've used a keyword, change its `status` to `Used` (and put the date in `date_used`).
If that keyword shows up again later in autocomplete or in a new Ditto article, the next run
flips it to `Recycled`, bumps `times_recycled`, and **moves the row to the bottom** so it is in
front of you again. Nothing you typed is ever overwritten.

## Marking keywords used

Easiest: open `keywords.csv` on github.com, click the pencil icon, change `New` to `Used`, commit.
Or edit it in VS Code and push. Or import the CSV into a Google Sheet (File > Import > Upload >
"Replace spreadsheet") and work there, then paste your status changes back.

## Running it yourself

```bash
python3 src/main.py status            # counts by status
python3 src/main.py run               # the daily job (about 3 minutes)
python3 src/main.py run --limit 40    # read fewer articles, faster
```

Python 3.9+. No dependencies to install: standard library only.

## The daily Action

`.github/workflows/daily.yml` runs `python src/main.py run` every day at 02:30 UTC (08:00 IST) and commits
the updated CSV back to the repo. You can also trigger it by hand: **Actions > Ditto keyword miner >
Run workflow**. It needs no secrets, because it uses the repo's built-in write permission.

## The dashboard

`dashboard/index.html` shows `keywords.csv` as a searchable, sortable table with status colours.
Deploy it free on Vercel: **Add New > Project > import this repo > Root Directory = `dashboard`**.
It reads the CSV straight from the repo, so it updates by itself after each daily run. No token, no
build step, no environment variables.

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
- **A daily run reads up to 80 new or changed articles** (about 3 minutes). The first run after a long
  break only reads the most recently changed ones and works backwards over following days.
