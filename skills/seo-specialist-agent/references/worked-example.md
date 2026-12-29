# Worked example: Company A's weekly technical check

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
  from the sitemap. That is a metadata change: assigned to this skill.
- The two redirecting URLs come from a renamed post and an old pricing page. Updating the sitemap generator is a code
  change: to `seo-implementation-engineer-agent` through the head of SEO.
- The duplicate description is on the home page and the about page. A metadata fix, assigned.

## Hand-back

Report to `head-of-seo-agent` with the raw folder path, the table and the three actions above. Nothing public written.
