# Daily IndexNow ping, the cannibalisation check and the hidden-query caveat

## 1. A daily IndexNow ping for changed URLs

IndexNow lets a site tell the engines that share it which URLs just changed, instead of waiting for a crawl.

Setup, once:

1. The head of SEO approves the key and the host. The key file `https://<host>/<key>.txt` must serve the key as plain
   text. That file change goes through the engineer, not you.
2. Pick the scope. Often only one section (for example `/blog/`) changes daily. Use `--prefix` for it.
3. Pick where the job runs: a scheduled job on a machine that is on most mornings, or the site's own scheduler. Write
   down which one, so it never runs from two places and double-sends.

Each run:

```
python3 scripts/search_jobs.py indexnow --sitemap https://<host>/sitemap.xml --state indexnow-state.json \
    --host <host> --key <key> --prefix /blog/            # dry run: lists changed URLs only
python3 scripts/search_jobs.py indexnow ... --send       # checks the key file, then sends
```

Rules:

- A URL counts as changed when it is new in the live sitemap or its `<lastmod>` moved since the state file.
- The key file is checked before any send. A missing or wrong key file stops the run.
- The state file is saved only after a 200 or 202 reply. A failed run is tried again next time, and no URL is lost.
- The first run on a new state file lists every URL. Seed it with a dry run and send once on purpose.
- Keep the job's log. A run that sent nothing for many days while pages were published means the sitemap's
  `<lastmod>` is not being updated.

## 2. Keyword cannibalisation across every URL that earns impressions

Two of your own pages competing for the same query split clicks and confuse the engine about which one to show.

1. Export the query-by-page report from the search console for a full period (28 days or more). Include every URL that
   earned any impressions, not just the pages you think matter.
2. Run `python3 scripts/search_jobs.py cannibal --csv query-page.csv --min-share 0.2 --min-impressions 50`.
3. For each flagged query, decide with the head of SEO which page should own it. The other page then links to the
   owner, narrows its own topic or is merged into it with a 301. You only report. The fix goes through the head.
4. Work the list largest first. The queries with the most impressions cost the most.

Not every flag is a problem. A home page and a product page can both rank for the brand name. Mark those as
expected and move on.

## 3. The hidden-query caveat in every readout

The search console leaves many low-volume queries out of query-level reports to protect searchers' privacy. Page-level
totals still count those clicks. So:

- Query-level clicks always add up to less than page-level clicks for the same period. That gap is normal.
- Never compare a query total with a page total as if they measure the same thing.
- Put one line in every readout that uses query data: "Query rows leave out queries the console hides. Page totals
  are the full count."
- When you compare periods, compare like with like: the same number of days, the same weekdays and pages old enough
  to have been indexed for both periods.
