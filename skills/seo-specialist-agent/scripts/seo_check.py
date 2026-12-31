#!/usr/bin/env python3
"""Weekly technical SEO check and front matter lengths. Standard library only.

  seo_check.py site https://www.example.com [--out raw] [--max 50] [--timeout 15] [--previous last-run/raw]
      robots.txt, every sitemap (sitemap index files included), then per URL: the redirect chain, final status,
      title, meta description, canonical, noindex (meta robots and X-Robots-Tag) and hreflang. Flags pages that
      robots.txt blocks for Google or Bing ("Disallow: /" blocks the whole site), non-200
      pages, chains of more than one hop, missing or foreign canonicals, noindex, missing titles or descriptions
      and duplicate titles or descriptions. Saves raw files to --out. Exit 1 when there are findings.
      With --previous it prints only what is new, what is fixed and what is still open since that run, plus titles that
      changed and pages that left the sitemap. A page that was not read this time is never called fixed.
  seo_check.py frontmatter content/ [--title-max 70] [--seo-title-max 60] [--desc-min 61] [--desc-max 170]
      lengths of title, seoTitle and description in Markdown front matter. Only the first block counts, so a
      body that contains --- is safe. Exit 1 when any file is out of range.

It sends an honest user agent and never pretends to be a search engine crawler. A 403 or 429 is "challenged".
Exit 2 when nothing was checked: a missing path, no front matter, no page URL.
"""
import argparse
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

UA = "seo-check/1.0 (+https://github.com/bhaweshtibrewal/seo-specialist-agent)"


class Stop(Exception):
    """Nothing could be checked: exit 2 and one line that says why."""


def read_text(path):
    """UTF-8 with or without a byte order mark (Excel writes one), or UTF-16 with one."""
    raw = pathlib.Path(path).read_bytes()
    return raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def _headers(items):
    """Lower-case names. A header sent twice keeps both values, because a second X-Robots-Tag can hold the noindex."""
    out = {}
    for k, v in items.items() if items else ():
        out[k.lower()] = f"{out[k.lower()]}, {v}" if k.lower() in out else v
    return out


def fetch(url, timeout=15):
    """One request, no redirect following. Returns (status, headers, body). Network errors: (None, {}, reason)."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            return r.status, _headers(r.headers), r.read(2_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, _headers(e.headers), ""
    except Exception as e:  # noqa: BLE001 - the reason is the evidence
        return None, {}, f"{type(e).__name__}: {e}"


def chain(url, fetcher, max_hops=10):
    """Follow redirects by hand. Returns (hops, final_status, final_headers, body); hops lists (status, url)."""
    hops, u = [], url
    for _ in range(max_hops + 1):
        status, headers, body = fetcher(u)
        hops.append((status, u))
        loc = headers.get("location")
        if status and 300 <= status < 400 and loc:
            u = urllib.parse.urljoin(u, loc)
            continue
        return hops, status, headers, body
    return hops, "loop", {}, ""


class HeadParser(HTMLParser):
    """Reads title, description, robots, canonical and hreflang whatever the attribute order."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self._in_title, self.description, self.robots, self.canonical = "", False, None, "", None
        self.hreflang, self._svg = [], 0

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "svg":
            self._svg += 1
        elif tag == "title":
            self._in_title = not self._svg and not self.title.strip()  # an icon can have a title of its own
        elif tag == "meta":
            name = a.get("name", "").lower()
            if name == "description" and self.description is None:
                self.description = a.get("content", "").strip()
            elif name in ("robots", "googlebot", "bingbot"):
                self.robots += "," + a.get("content", "").lower()
        elif tag == "link":
            rel = a.get("rel", "").lower().split()
            if "canonical" in rel and self.canonical is None:
                self.canonical = a.get("href", "").strip()
            if "alternate" in rel and a.get("hreflang"):
                self.hreflang.append((a["hreflang"], a.get("href", "")))

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag == "svg":
            self._svg = max(0, self._svg - 1)

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def parse_head(html):
    p = HeadParser()
    p.feed(html or "")
    p.title = " ".join(p.title.split())
    return p


def parse_sitemap(xml_text):
    """Return (kind, locs): kind is 'index' for a sitemap index, 'urlset' otherwise."""
    root = ET.fromstring(xml_text.strip().lstrip("\ufeff").encode("utf-8"))
    kind = "index" if root.tag.lower().endswith("sitemapindex") else "urlset"
    locs = [el.text.strip() for entry in root for el in entry if el.tag.lower().endswith("loc") and el.text and el.text.strip()]
    return kind, locs


def robots_sitemaps(robots_text):
    lines = [ln.strip().lstrip("\ufeff") for ln in robots_text.splitlines()]
    return [ln.split(":", 1)[1].split("#")[0].strip() for ln in lines if re.match(r"sitemap\s*:", ln, re.I)]


CRAWLERS = ("googlebot", "bingbot")


def robots_rules(robots_text, agent):
    """[(allowed, path pattern)] for one crawler: its own groups, or the groups for * when it has none."""
    groups, names, open_group = {}, [], False
    for line in robots_text.lstrip("\ufeff").splitlines():
        key, sep, value = line.split("#", 1)[0].partition(":")
        key, value = key.strip().lower(), value.strip()
        if not sep:
            continue
        if key == "user-agent":
            names = names + [value.lower()] if open_group else [value.lower()]
            open_group = True
            groups.setdefault(value.lower(), [])
        elif key in ("allow", "disallow"):
            open_group = False
            for name in names:
                if value:
                    groups[name].append((key == "allow", value))
    return groups[agent] if agent in groups else groups.get("*", [])


def blocked_by(rules, url):
    """The Disallow line that blocks this URL, or None. The longest rule wins and Allow wins a tie, as Google and Bing do."""
    p = urllib.parse.urlsplit(url)
    path = urllib.parse.unquote((p.path or "/") + (f"?{p.query}" if p.query else ""))
    best = None
    for allowed, pattern in rules:
        rx = re.escape(urllib.parse.unquote(pattern)).replace(r"\*", ".*")
        if re.match(rx[:-2] + r"\Z" if rx.endswith(r"\$") else rx, path):
            if best is None or (len(pattern), allowed) > (len(best[1]), best[0]):
                best = (allowed, pattern)
    return best[1] if best and not best[0] else None


def _norm(u):
    p = urllib.parse.urlsplit(u)
    return f"{p.scheme}://{p.netloc.lower()}{p.path.rstrip('/') or '/'}{'?' + p.query if p.query else ''}"


def run_site(base, fetcher, out=None, max_urls=50):
    base = base.rstrip("/")
    raw = pathlib.Path(out) if out else None
    if raw:
        raw.mkdir(parents=True, exist_ok=True)
    findings, rows = [], []
    s, _, robots = fetcher(base + "/robots.txt")
    if raw:
        (raw / "robots.txt").write_text(robots or "", encoding="utf-8")
    if s != 200:
        findings.append(f"robots.txt: status {s}")
    rules = {c: robots_rules(robots or "", c) if s == 200 else [] for c in CRAWLERS}
    closed = [c for c in CRAWLERS if blocked_by(rules[c], base + "/")]
    for c in closed:
        findings.append(f"robots.txt: blocks the home page for {c} (Disallow: {blocked_by(rules[c], base + '/')})")
    maps = robots_sitemaps(robots or "") if s == 200 else []
    if s == 200 and not maps:
        findings.append("robots.txt: no Sitemap line")
    queue, urls, seen = (maps or [base + "/sitemap.xml"]), [], set()
    while queue and len(seen) < 50:
        sm = queue.pop(0)
        if sm in seen:
            continue
        seen.add(sm)
        st, _, body = fetcher(sm)
        if raw:
            (raw / f"sitemap-{len(seen):02d}.xml").write_text(body or "", encoding="utf-8")
        if st != 200:
            findings.append(f"sitemap {sm}: status {st}")
            continue
        try:
            kind, locs = parse_sitemap(body)
        except ET.ParseError as e:
            findings.append(f"sitemap {sm}: not valid XML ({e})")
            continue
        (queue if kind == "index" else urls).extend(locs)
    if queue:
        findings.append(f"sitemaps: {len(queue)} not read, the limit is 50")
    titles, descs = {}, {}
    for u in urls[:max_urls]:
        hops, status, headers, body = chain(u, fetcher)
        head = parse_head(body) if status == 200 else parse_head("")
        tags = re.split(r"[\s,:]+", f"{head.robots},{headers.get('x-robots-tag', '')}".lower())
        noindex = "noindex" in tags or "none" in tags
        final = hops[-1][1]
        rows.append([u, str(status), " > ".join(f"{h[0]} {h[1]}" for h in hops[:-1]), head.title,
                     head.description or "", head.canonical or "", "noindex" if noindex else "",
                     ",".join(h for h, _ in head.hreflang)])
        shut = {}
        for c in CRAWLERS:
            line = blocked_by(rules[c], u)
            if line:
                shut.setdefault(line, []).append(c)
        for line, who in shut.items():
            findings.append(f"{u}: blocked by robots.txt for {' and '.join(who)} (Disallow: {line})")
        if status in (403, 429):
            findings.append(f"{u}: challenged ({status})")
            continue
        if status != 200:
            findings.append(f"{u}: status {status}")
            continue
        if len(hops) > 2:
            findings.append(f"{u}: redirect chain of {len(hops) - 1} hops")
        elif len(hops) == 2:
            findings.append(f"{u}: sitemap lists a redirecting URL")
        if not head.title:
            findings.append(f"{u}: no title")
        if not head.description:
            findings.append(f"{u}: no meta description")
        if not head.canonical:
            findings.append(f"{u}: no canonical")
        elif _norm(urllib.parse.urljoin(final, head.canonical)) != _norm(final):
            findings.append(f"{u}: canonical points elsewhere ({head.canonical})")
        if noindex:
            findings.append(f"{u}: noindex")
        if head.title:
            titles.setdefault(head.title, set()).add(_norm(final))
        if head.description:
            descs.setdefault(head.description, set()).add(_norm(final))
    for label, d in (("title", titles), ("description", descs)):
        for text, us in d.items():
            if len(us) > 1:
                findings.append(f"duplicate {label} on {len(us)} pages: {text[:60]!r}")
    if raw:
        cols = "url\tstatus\tredirects\ttitle\tdescription\tcanonical\tnoindex\threflang\n"
        (raw / "pages.tsv").write_text(cols + "".join("\t".join(r) + "\n" for r in rows), encoding="utf-8")
        (raw / "findings.txt").write_text("\n".join(findings) + "\n", encoding="utf-8")
    return {"sitemap_urls": len(urls), "checked": len(rows), "findings": findings}


def _table(folder):
    path = pathlib.Path(folder) / "pages.tsv"
    if not path.is_file() or not (pathlib.Path(folder) / "findings.txt").is_file():
        raise Stop(f"{folder} is not an earlier run: pages.tsv or findings.txt is missing")
    rows = [ln.split("\t") for ln in read_text(path).split("\n")[1:] if ln.strip()]
    old = [ln for ln in read_text(pathlib.Path(folder) / "findings.txt").splitlines() if ln.strip()]
    return {r[0]: r for r in rows}, old


def compare(before, now):
    """before and now are (pages, findings). Lines to print: NEW, FIXED, NOT READ, STILL OPEN, TITLE, GONE."""
    (old_pages, old), (pages, new) = before, now
    out = [f"NEW         {f}" for f in new if f not in old]
    for f in old:
        if f in new:
            continue
        page = next((u for u in sorted(old_pages, key=len, reverse=True) if f.startswith(u + ":")), None)
        row = pages.get(page) if page else None
        if page and page not in pages:
            out.append(f"NOT READ    {f} (the page was not read this time)")
        elif row and row[1] != "200":
            out.append(f"NOT READ    {f} (the page answers {row[1]} now)")
        elif f.startswith("duplicate") and any(u not in pages or pages[u][1] != "200" for u in old_pages):
            out.append(f"NOT READ    {f} (some pages were not read this time)")
        else:
            out.append(f"FIXED       {f}")
    out += [f"STILL OPEN  {f}" for f in new if f in old]
    for u, r in pages.items():
        was = old_pages.get(u)
        if was and was[3] != r[3] and was[1] == r[1] == "200":
            out.append(f"TITLE       {u}: {was[3][:70]!r} is now {r[3][:70]!r}")
    out += [f"GONE        {u} is no longer in the pages read" for u in old_pages if u not in pages]
    return out


def front_matter(text):
    """The first front matter block only, as a dict of simple key: value lines."""
    m = re.match(r"\A---\s*\n(.*?)\n---\s*(\n|\Z)", text, re.S)
    out = {}
    if m:
        for line in _join_lines(m.group(1)):
            k, sep, v = line.partition(":")
            if sep and not line.startswith((" ", "\t")):
                out[k.strip()] = v.strip().strip("'\"")
    return out


def _join_lines(text):
    """A value that goes on over indented lines (also after > or |) becomes one line, so its real length counts."""
    out = []
    for line in text.splitlines():
        if line.startswith((" ", "\t")) and out and out[-1].partition(":")[2].strip():
            key, _, value = out[-1].partition(":")
            value = value.strip()
            out[-1] = f"{key}: {line.strip()}" if re.fullmatch(r"[>|][+-]?\d?", value) else f"{key}: {value} {line.strip()}"
        else:
            out.append(line)
    return out


def run_frontmatter(root, title_max=70, seo_title_max=60, desc_min=61, desc_max=170, skipped=None):
    """Files out of range. Files without front matter go to skipped. Stops when no file could be checked."""
    root, bad, read = pathlib.Path(root), [], 0
    if not root.exists():
        raise Stop(f"{root} does not exist")
    for p in sorted(root.rglob("*.md*")) if root.is_dir() else [root]:
        if not p.is_file():
            continue
        fm = front_matter(read_text(p).replace("\r\n", "\n"))
        if not fm:
            if skipped is not None:
                skipped.append(str(p))
            continue
        read += 1
        t, s, d = fm.get("title", ""), fm.get("seoTitle", ""), fm.get("description", "")
        flags = [f for f, b in [(f"title>{title_max}", len(t) > title_max), (f"seoTitle>{seo_title_max}", len(s) > seo_title_max),
                                (f"desc<{desc_min}", len(d) < desc_min), (f"desc>{desc_max}", len(d) > desc_max)] if b]
        if flags:
            bad.append((str(p), len(t), len(s), len(d), " ".join(flags)))
    if not read:
        raise Stop(f"no Markdown file with front matter (a first block between --- lines) in {root}")
    print(f"seo_check: front matter of {read} file(s) read", file=sys.stderr)
    return bad


def main(argv=None):
    try:
        return run(argv)
    except (Stop, OSError, UnicodeError) as e:
        print(f"seo_check: nothing was checked: {e}")
        return 2


def run(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("site")
    s.add_argument("base")
    s.add_argument("--out", default="raw")
    s.add_argument("--max", type=int, default=50)
    s.add_argument("--timeout", type=int, default=15)
    s.add_argument("--previous")
    f = sub.add_parser("frontmatter")
    f.add_argument("root")
    f.add_argument("--title-max", type=int, default=70)
    f.add_argument("--seo-title-max", type=int, default=60)
    f.add_argument("--desc-min", type=int, default=61)
    f.add_argument("--desc-max", type=int, default=170)
    a = ap.parse_args(argv)
    if a.cmd == "site":
        before = None
        if a.previous:
            if pathlib.Path(a.previous).resolve() == pathlib.Path(a.out).resolve():
                raise Stop("--previous and --out are the same folder, so the earlier run would be lost")
            before = _table(a.previous)
        r = run_site(a.base, lambda u: fetch(u, a.timeout), a.out, a.max)
        for line in compare(before, _table(a.out)) if before and r["checked"] else r["findings"]:
            print(line)
        print(f"sitemap URLs: {r['sitemap_urls']} | checked: {r['checked']} | findings: {len(r['findings'])} | raw: {a.out}/")
        if r["sitemap_urls"] > r["checked"]:
            print(f"NOT CHECKED: {r['sitemap_urls'] - r['checked']} more URLs in the sitemaps. Raise --max to read them")
        if not r["checked"]:
            raise Stop("no page URL in any sitemap")
        return 1 if r["findings"] else 0
    skipped = []
    bad = run_frontmatter(a.root, a.title_max, a.seo_title_max, a.desc_min, a.desc_max, skipped)
    for row in bad:
        print("\t".join(map(str, row)))
    if skipped:
        print(f"NOT CHECKED: {len(skipped)} file(s) without front matter: {', '.join(skipped[:5])}")
    print(f"{len(bad)} file(s) out of range")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
