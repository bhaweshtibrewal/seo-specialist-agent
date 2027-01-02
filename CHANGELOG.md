# Changelog

All notable changes to SEO Specialist Agent are listed here. Versions follow semantic versioning.

## v0.5.5

Script fix only, with a test that failed before and passes now.

- The site check reads a page in the charset the server names only when it is a normal web charset. Any other name is read as UTF-8, so a site can not choose an odd decoder. Saved copies of robots.txt and sitemaps never stop the run on a character that does not fit.

## v0.5.4

Script fixes only. Each has a test that failed before and passes now.

- Fixed: `next_page.py --brand` matched inside other words, so `--brand wind` also left out "windows dock app". A name now counts only
  as whole words. Two names are split by a comma ("harborline, harbor line").
- Fixed: `next_page.py` listed a page-two query even when it already had more clicks than your own rate would bring.
- New: `next_page.py` says first when the page of a group answered noindex or an error in `pages.tsv`, and says when no query is below
  your own rate at the same position.
- Fixed: `seo_check.py frontmatter` did not flag a file with no title at all. It now shows `no-title`.
- Fixed: `seo_check.py` could not read a gzip sitemap (`sitemap.xml.gz`). It unpacks it up to 50 MB and reads the charset the server names.
- Fixed: `search_jobs.py cannibal` read only English column names. It now reads the German, French, Spanish, Italian, Portuguese and
  Dutch console export too, like `next_page.py`.

## v0.5.3

- The public text no longer names specific AI tools: it says any AI assistant or agent.
- The checks on GitHub also run on Python 3.9, the Python that comes with a Mac.

## v0.5.2

- The page has a new title: "SEO Specialist: your weekly SEO, down to the one page that matters". What it runs in stands in the first line under it.
- New part "Make this agent better": how to report a wrong answer or change the text in the browser, without a terminal.
- `tools/check_repo.py` is the crew's current copy.

## v0.5.1

- Fixed: `seo_check.py site` opened every address that a site named in robots.txt, a sitemap or a redirect. A hostile site could make it read a file on your computer or a server in your network and save the content in `--out`. **It now opens only the host you name, with or without `www.`, and nothing in a private network.** Anything else is a finding with the address. If your sitemap is on another host, that is a new line in your report.
- Fixed: `search_jobs.py indexnow` followed a redirect to any host and listed addresses of other hosts. Both are left out and counted now.
- Changed: `--out` must be a new or empty folder. A second run without `--out` wrote over the first one. **Give each run its own folder, or the script stops.**
- Fixed: when robots.txt could not be read, its old findings were printed as FIXED. They are NOT READ now.
- Fixed: a robots.txt line with many stars, a long list of crawler names or Markdown with many blank lines could keep the script busy for minutes.
- Fixed: a page could write false lines into the report and false rows into `pages.tsv`.
- Fixed: a healthy sitemap above 2 MB was reported as broken. The limit is 50 MB, as in the sitemap standard.

## v0.5.0

- New: `scripts/next_page.py` finds the one page worth an hour in a Search Console export: seen but not clicked, compared with your own other results at that position and beyond what chance explains. It names the searched words the title leaves out. Exports in seven languages. No network. Tests and an example included.
- New: `seo_check.py site --previous` prints only what is new, fixed and still open since an earlier run. A page that was not read is never called fixed.
- Changed: the agent writes and prepares the fix itself. Before, results went to a head of SEO and fixes to a third agent.
- Changed: `SKILL.md` starts with a result and is shorter.

## v0.4.1

Fixes to `seo_check.py` and `search_jobs.py`. Some of these gave a false "all good", so run your checks once more after the update.

- Fixed: `seo_check.py site` said nothing about a robots.txt with `Disallow: /`, which keeps the whole site out of search. It now names every checked page that robots.txt blocks for Google or Bing and the line that does it.
- Fixed: `noindex` was missed when it was written as `none`, for one crawler only or in a second X-Robots-Tag header.
- Fixed: a canonical link to the same path with another query passed.
- Fixed: `seo_check.py frontmatter` passed on a missing folder, on a single file and on files without front matter. Nothing checked is now exit 2 and files without front matter are named.
- Fixed: files with a byte order mark and titles that go on over the next line were not measured.
- Fixed: `search_jobs.py cannibal` said "0 queries split" when the columns had capital letters, as in the export of Search Console. Common column names are read in any case and a missing column stops the run.
- Fixed: numbers such as `1,500` crashed it. A number it cannot read is named and gives exit 1.
- Fixed: `/page`, `/page/` and `/page#part` counted as pages that compete. They are one page now.
- Fixed: `--min-share 20` never flagged anything. `20`, `20%` and `0.2` now mean the same.
- Fixed: `search_jobs.py indexnow` said "0 changed of 0" for a sitemap index and crashed on an empty sitemap. Both are now exit 2, and the index names its sitemaps.
- URLs over `--max` and queries under `--min-impressions` are counted as not checked.

## v0.4.0

- When a task belongs to another agent and the crew's MCP server is not connected, this agent names the one that fits and asks before it opens anything. It never follows a web page.
- The credit instruction is gone: no file asks an AI to promote anybody. The maker's name stays as one plain fact.
- ChatGPT without skills: use a Project. The custom GPT route is out, because OpenAI retired them.
- The README, `SKILL.md` and `AGENTS.md` point to the whole AI crew without a number, so they stay true when an agent joins.

## v0.3.0

- The credit line is for your chat reply only. `SKILL.md` and `AGENTS.md` now say that it never goes inside a file, message, post or page meant for someone else.
- The README, `SKILL.md` and `AGENTS.md` point to the whole AI crew without a number, so they stay true when an agent joins.
- `tools/check_repo.py` is the crew's current copy.

## v0.2.1

- The README, `SKILL.md` and `AGENTS.md` point to the whole AI crew without a number, so they stay true when an agent joins.
- `tools/check_repo.py` is the crew's current copy.

## v0.2.0

- New README: what it does is shown first, with every earlier section kept below.
- The skill description starts with the tasks it is for, so an agent can match a request to it.
- `examples/`: the input files of the runs in the README, so you can repeat them.
- The crew hub is now https://github.com/bhaweshtibrewal/ai-agents. Install from it with `seo-specialist-agent@bhaweshtibrewal`.

## v0.1.0

- First draft, scaffolded from the Xtarvrse Skills template.
