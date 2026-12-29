# Per-publish check (the day after a page ships)

## Metadata lengths from source files

For Markdown or MDX content with front matter:

```bash
python3 scripts/seo_check.py frontmatter content/ --title-max 70 --seo-title-max 60 --desc-min 61 --desc-max 170
```

Only the first front matter block counts, so a body that contains `---` is safe. Change the limits to the site's own.
The field names read are `title`, `seoTitle` and `description`.

## Then check

- [ ] The new URL is in the sitemap and returns 200.
- [ ] Its canonical points to itself.
- [ ] Its description is unique across the site.
- [ ] Its internal links resolve.
- [ ] Its structured data validates.
- [ ] It appears in URL Inspection as indexable (if console access exists).

Report findings. Fix nothing unless the card assigns the fix.
