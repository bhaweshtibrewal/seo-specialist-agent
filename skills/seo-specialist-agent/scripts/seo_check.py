#!/usr/bin/env python3
"""Weekly technical SEO check and front matter lengths. Standard library only.

  seo_check.py site https://www.example.com [--out raw] [--max 50] [--timeout 15]
      robots.txt, every sitemap (sitemap index files included), then per URL: the redirect chain, final status,
      title, meta description, canonical, noindex (meta robots and X-Robots-Tag) and hreflang. Flags non-200
      pages, chains of more than one hop, missing or foreign canonicals, noindex, missing titles or descriptions
      and duplicate titles or descriptions. Saves raw files to --out. Exit 1 when there are findings.
  seo_check.py frontmatter content/ [--title-max 70] [--seo-title-max 60] [--desc-min 61] [--desc-max 170]
      lengths of title, seoTitle and description in Markdown front matter. Only the first block counts, so a
      body that contains --- is safe. Exit 1 when any file is out of range.

It sends an honest user agent and never pretends to be a search engine crawler. A 403 or 429 is "challenged".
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


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def fetch(url, timeout=15):
    """One request, no redirect following. Returns (status, headers, body). Network errors: (None, {}, reason)."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read(2_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        hdrs = {k.lower(): v for k, v in (e.headers or {}).items()}
        return e.code, hdrs, ""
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
        self.hreflang = []

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            name = a.get("name", "").lower()
            if name == "description" and self.description is None:
                self.description = a.get("content", "").strip()
            elif name == "robots":
                self.robots += " " + a.get("content", "").lower()
        elif tag == "link":
            rel = a.get("rel", "").lower().split()
            if "canonical" in rel and self.canonical is None:
                self.canonical = a.get("href", "").strip()
            if "alternate" in rel and a.get("hreflang"):
                self.hreflang.append((a["hreflang"], a.get("href", "")))

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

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
    root = ET.fromstring(xml_text.strip().encode("utf-8"))
    kind = "index" if root.tag.lower().endswith("sitemapindex") else "urlset"
    locs = [el.text.strip() for el in root.iter() if el.tag.lower().endswith("loc") and el.text]
    return kind, locs


def robots_sitemaps(robots_text):
    return [ln.split(":", 1)[1].strip() for ln in robots_text.splitlines() if ln.lower().startswith("sitemap:")]


def _norm(u):
    p = urllib.parse.urlsplit(u)
    return f"{p.scheme}://{p.netloc.lower()}{p.path.rstrip('/') or '/'}"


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
    titles, descs = {}, {}
    for u in urls[:max_urls]:
        hops, status, headers, body = chain(u, fetcher)
        head = parse_head(body) if status == 200 else parse_head("")
        noindex = "noindex" in head.robots or "noindex" in headers.get("x-robots-tag", "").lower()
        final = hops[-1][1]
        rows.append([u, str(status), " > ".join(f"{h[0]} {h[1]}" for h in hops[:-1]), head.title,
                     head.description or "", head.canonical or "", "noindex" if noindex else "",
                     ",".join(h for h, _ in head.hreflang)])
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


def front_matter(text):
    """The first front matter block only, as a dict of simple key: value lines."""
    m = re.match(r"\A---\s*\n(.*?)\n---\s*(\n|\Z)", text, re.S)
    out = {}
    if m:
        for line in m.group(1).splitlines():
            k, sep, v = line.partition(":")
            if sep and not line.startswith((" ", "\t")):
                out[k.strip()] = v.strip().strip("'\"")
    return out


def run_frontmatter(root, title_max=70, seo_title_max=60, desc_min=61, desc_max=170):
    bad = []
    for p in sorted(pathlib.Path(root).rglob("*.md*")):
        fm = front_matter(p.read_text(encoding="utf-8", errors="replace"))
        if not fm:
            continue
        t, s, d = fm.get("title", ""), fm.get("seoTitle", ""), fm.get("description", "")
        flags = [f for f, b in [(f"title>{title_max}", len(t) > title_max), (f"seoTitle>{seo_title_max}", len(s) > seo_title_max),
                                (f"desc<{desc_min}", len(d) < desc_min), (f"desc>{desc_max}", len(d) > desc_max)] if b]
        if flags:
            bad.append((str(p), len(t), len(s), len(d), " ".join(flags)))
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("site")
    s.add_argument("base")
    s.add_argument("--out", default="raw")
    s.add_argument("--max", type=int, default=50)
    s.add_argument("--timeout", type=int, default=15)
    f = sub.add_parser("frontmatter")
    f.add_argument("root")
    f.add_argument("--title-max", type=int, default=70)
    f.add_argument("--seo-title-max", type=int, default=60)
    f.add_argument("--desc-min", type=int, default=61)
    f.add_argument("--desc-max", type=int, default=170)
    a = ap.parse_args(argv)
    if a.cmd == "site":
        r = run_site(a.base, lambda u: fetch(u, a.timeout), a.out, a.max)
        for line in r["findings"]:
            print(line)
        print(f"sitemap URLs: {r['sitemap_urls']} | checked: {r['checked']} | findings: {len(r['findings'])} | raw: {a.out}/")
        return 1 if r["findings"] else 0
    bad = run_frontmatter(a.root, a.title_max, a.seo_title_max, a.desc_min, a.desc_max)
    for row in bad:
        print("\t".join(map(str, row)))
    print(f"{len(bad)} file(s) out of range")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
