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

It opens only the address you name, with or without www. A sitemap, page or redirect on another host or in a private
network is a finding, not opened. --out must be a new or empty folder, so no earlier run is lost.
It sends an honest user agent and never pretends to be a search engine crawler. A 403 or 429 is "challenged".
Exit 2 when nothing was checked: a missing path, no front matter, no page URL.
"""
import argparse
import codecs
import datetime
import http.client
import ipaddress
import pathlib
import re
import socket
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from html.parser import HTMLParser

UA = "seo-check/1.0 (+https://github.com/bhaweshtibrewal/seo-specialist-agent)"


class Stop(Exception):
    """Nothing could be checked: exit 2 and one line that says why."""


def read_text(path):
    """UTF-8 with or without a byte order mark (Excel writes one), or UTF-16 with one."""
    raw = pathlib.Path(path).read_bytes()
    return raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")


class Refused(ValueError):
    """An address this script does not open or an answer it does not read."""


def _host(url):
    """(host without www., port). Refuses what is no plain http or https address."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https") or not re.fullmatch(r"[\w.:\[\]-]+", parts.netloc) or re.search(r"[\x00-\x20\x7f\\]", url):
        raise Refused(f"not opened, no plain http or https address: {url[:200]!r}")
    name = (parts.hostname or "").rstrip(".").removeprefix("www.")
    return (name if name.isascii() else name.encode("idna").decode()), parts.port or (443 if parts.scheme == "https" else 80)


def _public(address, *rest):
    """Connect to a name, but only when every address behind it is public. It connects to the address it has checked."""
    found = [i[4][0] for i in socket.getaddrinfo(*address, type=socket.SOCK_STREAM)]
    for ip in found:
        ip = ipaddress.ip_address(ip.split("%")[0])
        if not (getattr(ip, "ipv4_mapped", None) or ip).is_global:
            raise Refused(f"not opened, {address[0]} leads into a private network")
    for n, ip in enumerate(found, 1):
        try:
            return socket.create_connection((ip, address[1]), *rest)
        except OSError:
            if n == len(found):
                raise


class _Door(urllib.request.HTTPSHandler):
    local = False

    def _go(self, kind, req, **more):
        def made(host, **kw):
            conn = kind(host, **kw)
            if not self.local and req.host == urllib.parse.urlsplit(req.full_url).netloc:  # through a proxy the proxy looks up the name
                conn._create_connection = _public
            return conn
        return self.do_open(made, req, **more)

    def http_open(self, req):
        return self._go(http.client.HTTPConnection, req)

    def https_open(self, req):
        return self._go(http.client.HTTPSConnection, req, context=self._context)

    http_request = urllib.request.HTTPSHandler.https_request


def safe_get(url, named, agent, timeout=20, limit=50_000_000, hops=5):
    """(status, headers, body) of an address that a page, a robots.txt or a sitemap gave us. Only http and https and only the host the user
    named, with or without www., checked again after each redirect. Nothing in a private network, unless the user typed localhost
    or a number himself. At most limit bytes and 2 minutes. hops=0 gives a redirect back instead of following it."""
    home, port = _host(named)
    door, opener, end = _Door(), urllib.request.OpenerDirector(), time.monotonic() + 120
    door.local = home == "localhost" or home.replace(".", "").isdigit() or ":" in home
    opener.add_handler(urllib.request.ProxyHandler())
    opener.add_handler(door)
    for _ in range(hops + 1):
        host, at = _host(url)
        if host != home or at not in ((port,) if door.local else (port, 80, 443)):
            raise Refused(f"not opened, it is on another host than {home}: {url[:200]!r}")
        with opener.open(urllib.request.Request(url, headers={"User-Agent": agent}), timeout=timeout) as r:
            if hops and r.status in (301, 302, 303, 307, 308) and r.headers.get("location"):
                url = urllib.parse.urljoin(url, r.headers["location"])
                continue
            parts, size = [], 0
            while chunk := r.read1(65536):
                parts.append(chunk)
                size += len(chunk)
                if size > limit or time.monotonic() > end:
                    raise Refused(f"not read, larger than {limit // 1_000_000} MB" if size > limit else "not read, it took longer than 2 minutes")
            if r.length:
                raise Refused("not read, the answer broke off")
            return r.status, r.headers, b"".join(parts)
    raise Refused("not opened, too many redirects")


def clean(text):
    """Text from a page as one line without hidden characters or terminal codes, so it cannot write lines of its own."""
    return "".join(c for c in " ".join((text or "").split()) if c.isprintable())


def _headers(items):
    """Lower-case names. A header sent twice keeps both values, because a second X-Robots-Tag can hold the noindex."""
    out = {}
    for k, v in items.items() if items else ():
        out[k.lower()] = f"{out[k.lower()]}, {v}" if k.lower() in out else v
    return out


def body_text(raw, headers, limit=50_000_000):
    """The answer as text. A gzip file (a sitemap.xml.gz) is unpacked, at most limit bytes. The charset of the header counts."""
    if raw[:2] == b"\x1f\x8b":
        z = zlib.decompressobj(wbits=31)
        try:
            out = z.decompress(raw, limit)
        except zlib.error as e:
            raise Refused(f"not read, a broken gzip file ({e})") from None
        if z.unconsumed_tail:
            raise Refused(f"not read, larger than {limit // 1_000_000} MB unpacked")
        raw = out
    code = re.search(r"charset=[\"']?([\w.:-]+)", (headers or {}).get("content-type", ""), re.I)
    return raw.decode(web_charset(code.group(1) if code else ""), "replace")


# Charsets a web page may name. Anything else (punycode, idna, utf-7, unicode_escape and the like) is read as UTF-8,
# so a site can not pick a slow or odd decoder for this script.
WEB_CHARSETS = {"utf-8", "ascii", "utf-16", "utf-16-le", "utf-16-be", "shift_jis", "euc_jp", "gb18030", "gb2312", "gbk",
                "big5", "euc_kr", "koi8-r", "koi8-u"} | {f"iso8859-{n}" for n in range(1, 17)} | {f"cp{n}" for n in range(1250, 1259)}


def web_charset(name):
    try:
        found = codecs.lookup(name).name
    except (LookupError, TypeError, ValueError):
        return "utf-8"
    return found if found in WEB_CHARSETS else "utf-8"


def fetch(url, timeout=15, named=None):
    """One request, no redirect following. Returns (status, headers, body). Network errors: (None, {}, reason).
    An address that is not opened: ("not opened", {}, reason)."""
    try:
        status, headers, raw = safe_get(url, named or url, UA, timeout, hops=0)
        headers = _headers(headers)
        return status, headers, body_text(raw, headers) if status == 200 else ""
    except Refused as e:
        return "not opened", {}, str(e)
    except Exception as e:  # noqa: BLE001 - the reason is the evidence
        return None, {}, f"{type(e).__name__}: {e}"


def chain(url, fetcher, max_hops=10):
    """Follow redirects by hand. Returns (hops, final_status, final_headers, body); hops lists (status, url)."""
    hops, u = [], url
    for _ in range(max_hops + 1):
        status, headers, body = fetcher(u)
        hops.append((status, u))
        loc = headers.get("location")
        if isinstance(status, int) and 300 <= status < 400 and loc:
            u = urllib.parse.urljoin(u, clean(loc))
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
    p.title, p.description, p.canonical = clean(p.title), p.description and clean(p.description), p.canonical and clean(p.canonical)
    p.hreflang = [(clean(a), clean(b)) for a, b in p.hreflang]
    return p


def parse_sitemap(xml_text):
    """Return (kind, locs): kind is 'index' for a sitemap index, 'urlset' otherwise."""
    root = ET.fromstring(xml_text.strip().lstrip("\ufeff").encode("utf-8"))
    kind = "index" if root.tag.lower().endswith("sitemapindex") else "urlset"
    locs = [clean(el.text) for entry in root for el in entry if el.tag.lower().endswith("loc") and el.text and el.text.strip()]
    return kind, locs


def robots_sitemaps(robots_text):
    lines = [ln.strip().lstrip("\ufeff") for ln in robots_text.splitlines()]
    return [clean(ln.split(":", 1)[1].split("#")[0]) for ln in lines if re.match(r"sitemap\s*:", ln, re.I)]


CRAWLERS = ("googlebot", "bingbot")


def robots_rules(robots_text, agent):
    """[(allowed, path pattern)] for one crawler: its own groups, or the groups for * when it has none."""
    groups, names, open_group = {}, set(), False
    for line in robots_text.lstrip("\ufeff").splitlines():
        key, sep, value = line.split("#", 1)[0].partition(":")
        key, value = key.strip().lower(), value.strip()
        if not sep:
            continue
        if key == "user-agent":
            names = names if open_group else set()
            open_group = True
            if value.lower() in (agent, "*"):
                names.add(value.lower())
                groups.setdefault(value.lower(), [])
        elif key in ("allow", "disallow"):
            open_group = False
            for name in names:
                if value:
                    groups[name].append((key == "allow", value))
    return groups[agent] if agent in groups else groups.get("*", [])


def fits(pattern, path):
    """A robots.txt pattern: * is any text, $ at the end is the end. Piece by piece, so no pattern can make it slow."""
    end = pattern.endswith("$")
    first, *rest = pattern[:len(pattern) - end].split("*")
    if not path.startswith(first):
        return False
    at = len(first)
    if not rest:
        return not end or at == len(path)
    for piece in rest[:-1]:
        at = path.find(piece, at)
        if at < 0:
            return False
        at += len(piece)
    return len(path) - len(rest[-1]) >= at and path.endswith(rest[-1]) if end else path.find(rest[-1], at) >= 0


def blocked_by(rules, url):
    """The Disallow line that blocks this URL, or None. The longest rule wins and Allow wins a tie, as Google and Bing do."""
    p = urllib.parse.urlsplit(url)
    path = urllib.parse.unquote((p.path or "/") + (f"?{p.query}" if p.query else ""))
    best = None
    for allowed, pattern in rules:
        if fits(urllib.parse.unquote(pattern), path):
            if best is None or (len(pattern), allowed) > (len(best[1]), best[0]):
                best = (allowed, pattern)
    return best[1] if best and not best[0] else None


def _norm(u):
    p = urllib.parse.urlsplit(u)
    return f"{p.scheme}://{p.netloc.lower()}{p.path.rstrip('/') or '/'}{'?' + p.query if p.query else ''}"


def _state(status, reason):
    return reason if status == "not opened" else f"status {status}"


def run_site(base, fetcher, out=None, max_urls=50):
    base = base.rstrip("/")
    raw = pathlib.Path(out) if out else None
    if raw:
        raw.mkdir(parents=True, exist_ok=True)
        if any(not p.name.startswith(".") for p in raw.iterdir()):
            raise Stop(f"{out} is not empty and nothing in it is written over. Give this run its own folder: --out checks/{datetime.date.today()}/raw")
    findings, rows = [], []
    s, _, robots = fetcher(base + "/robots.txt")
    why, robots = _state(s, robots), (robots or "")[:2_000_000] if s == 200 else ""
    if raw:
        (raw / "robots.txt").write_text(robots or "", encoding="utf-8", errors="replace")
    if s != 200:
        findings.append(f"robots.txt: {why}")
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
            (raw / f"sitemap-{len(seen):02d}.xml").write_text(body if st == 200 else "", encoding="utf-8", errors="replace")
        if st != 200:
            findings.append(f"sitemap {sm}: {_state(st, body)}")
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
        head = parse_head(body[:2_000_000]) if status == 200 else parse_head("")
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
            findings.append(f"{u}: {_state(status, body)}")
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
            findings.append(f"{u}: canonical points elsewhere ({head.canonical[:300]})")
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
    no_robots = any(re.match(r"robots\.txt: (status|not )", f) for f in new)
    for f in old:
        if f in new:
            continue
        page = next((u for u in sorted(old_pages, key=len, reverse=True) if f.startswith(u + ":")), None)
        row = pages.get(page) if page else None
        if no_robots and "robots.txt" in f:
            out.append(f"NOT READ    {f} (robots.txt was not read this time)")
        elif page and page not in pages:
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
    first = re.match(r"---[ \t]*\n", text)
    last = first and re.compile(r"^---[ \t]*$", re.M).search(text, first.end())
    out = {}
    if last:
        for line in _join_lines(text[first.end():last.start()]):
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
        flags = [f for f, b in [("no-title", not (t or s).strip()), (f"title>{title_max}", len(t) > title_max), (f"seoTitle>{seo_title_max}", len(s) > seo_title_max),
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
        r = run_site(a.base, lambda u: fetch(u, a.timeout, a.base), a.out, a.max)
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
