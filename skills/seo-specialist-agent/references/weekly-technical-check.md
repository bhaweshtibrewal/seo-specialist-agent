# Weekly technical check

Replace `example.com` with the site's hosts. Run from the run folder.

Run the script. It reads robots.txt and every sitemap (sitemap index files included), then checks each URL's
redirect chain, final status, title, meta description, canonical, noindex (meta robots and the `X-Robots-Tag`
header) and hreflang. It flags duplicate titles and descriptions and saves raw files.

```bash
python3 scripts/seo_check.py site https://www.example.com --out checks/2027-01-11/raw --max 50
python3 scripts/seo_check.py site https://app.example.com --out checks/2027-01-11/raw-app --max 10
```

From the second week on add `--previous <last run>/raw`. It prints NEW, FIXED, NOT READ and STILL OPEN. Give each run its own folder:
the script stops when the folder is not empty.

It opens only the host you name, with or without `www.`. A sitemap or page on another host is a finding: check that host in its own run.

Raw files: `robots.txt`, `sitemap-NN.xml`, `pages.tsv` (one row per URL) and `findings.txt`. Exit 1 means findings.

A 403 or 429 from bot protection is "challenged". The script writes it down as such. Do not retry with a crawler's
user agent.

## Noindex check

Every URL in the sitemap should be indexable. A `noindex` in meta robots or in the `X-Robots-Tag` header on a
sitemap URL is a finding either way: drop it from the sitemap or remove the noindex. The script flags both.

## Optional: page speed read

A read-only lab test through a public page speed API, for the five most important pages only. Most such APIs allow a
small number of calls without a key and more with a free key; check today's quota on the API's own docs page and note
it in the run. Record the performance score, largest contentful paint and cumulative layout shift, with the date.
Lab numbers vary run to run. Compare trends, not single values.

## Internal links

If pages cannot be fetched, check links from source: list every internal link in the content files and confirm each one
maps to a route or a published file. If pages can be fetched, a link checker such as `lychee` or `linkinator` works.

## Results table

| Check | Expected | Found | OK? |
|---|---|---|---|
| www robots.txt | matches the crawler decision; private paths disallowed | | |
| app robots.txt | `Disallow: /` if the app has no public pages | | |
| Sitemap listed in robots.txt | yes | | |
| Sitemap URLs | every public page | count | |
| Sitemap URL status | all 200 | non-200 count | |
| llms.txt | present and true of the product today | first line | |
| Canonicals | every page self-referencing | findings | |
| Titles and descriptions | unique, within length | findings | |
| Structured data | valid in the engines' test tools | findings | |
| Internal links | all resolve | findings | |
| Noindex on sitemap URLs | none | findings | |
| Redirect chains | none longer than one hop | findings | |

Add a "Last week" column when you have a previous run.
