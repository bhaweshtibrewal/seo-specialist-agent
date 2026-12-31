# Worked example 1: a Monday, 40 minutes

Invented: Harborline makes booking software for loading docks. One founder, 30 pages, no SEO person. The export and the page list are in
`examples/`, so you can repeat this run.

```text
$ python3 next_page.py Queries.csv --pages pages.tsv --brand harborline
10 queries read, 1 with your name left out

1. https://www.harborline.example/product/scheduling (a guess: it shares scheduling): about 74 clicks missed in this period
   title now: Scheduling made simple | Harborline
   TITLE    'dock scheduling software': 1600 times seen at position 5.2, 14 clicks. Your others: 5.5%, this one 0.9%
            not in the title: dock, software

2. https://www.harborline.example/blog/truck-wait (a guess: it shares truck, wait): about 65 clicks missed in this period
   title now: Why trucks wait at your gate | Harborline
   CONTENT  'truck wait time calculator': 2400 times seen at position 13.4, 3 clicks. Your others: 2.8%, this one 0.1%
            not in the title: time, calculator

3. no page named: look up 'yard management small business' in the console: about 4 clicks missed in this period
   CONTENT  'yard management small business': 180 times seen at position 17.0, 1 clicks. Your others: 2.8%, this one 0.6%

Missed clicks are an estimate from your own rates, not a promise. The console leaves out rare queries.
```

**What the agent says.** "One page this week: /product/scheduling. 1,600 times someone looked for 'dock scheduling software', saw you on place
5 and clicked elsewhere. On your other results at that height 5 in 100 click, here not even 1. Your title says 'Scheduling made simple'. It never
says dock and never says software."

| | Now | New |
|---|---|---|
| Title | Scheduling made simple \| Harborline | Dock scheduling software for small warehouses \| Harborline |
| Description | Simple and powerful scheduling. | Drivers book their own slot, you see the day on one screen. Free for one dock. |

"'Free for one dock' is on your price page, so I may use it. Please look at the console first: is that really the page shown for
this query? I guessed it from one word."

**The sum, so it can be checked:** the other two queries at that height have 104 clicks of 1,900 views, 5.47%. 1,600 times 5.47% is 88. He has 14, so 74
are missing. Chance alone explains about 19 (2 times the square root of 88).

**Four weeks later** the agent compares the same query again before it touches the next page. No change by then: put the old title back or try the text.

# Worked example 2: Company A's weekly technical check

Invented company, invented URLs, invented numbers.

## Run

```
python3 scripts/seo_check.py site https://www.company-a.example --out checks/2026-04-06-weekly/raw --max 50
https://www.company-a.example/blog/old-guide: redirect chain of 2 hops
https://www.company-a.example/pricing-2025: sitemap lists a redirecting URL
https://www.company-a.example/careers: noindex
duplicate description on 2 pages: 'Company A helps small teams track work in one place.'
sitemap URLs: 42 | checked: 42 | findings: 4 | raw: checks/2026-04-06-weekly/raw/
```

The sitemap was an index file with two child sitemaps (pages and blog). Both were read.

## Results table

| Check | Expected | Found | OK? | Last week |
|---|---|---|---|---|
| Sitemap listed in robots.txt | yes | yes | OK | OK |
| Sitemap URLs | every public page | 42 | OK | 41 |
| Sitemap URL status | all 200 | 2 redirecting | no | 0 |
| Noindex on sitemap URLs | none | 1 (careers) | no | 1 |
| Titles and descriptions | unique | 1 duplicate description | no | 0 |

## Read

- The careers noindex was there last week too. It is deliberate (the page is a placeholder), so the fix is to drop it
  from the sitemap. That is one line in the sitemap settings.
- The two redirecting URLs come from a renamed post and an old pricing page. The sitemap generator
  needs a small code change. Done on a branch, shown before it goes live.
- The duplicate description is on the home page and the about page. Two new descriptions, ready to paste.

## Hand-over

The table, three changes on a branch and the raw folder path. Nothing went live without a yes.
