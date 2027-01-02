#!/usr/bin/env python3
"""Two search jobs: an IndexNow ping for changed URLs and a keyword cannibalisation check.

    python3 search_jobs.py indexnow --sitemap https://example.com/sitemap.xml --state state.json \
        --host example.com --key <key> [--prefix /blog/] [--send]
    python3 search_jobs.py cannibal --csv query-page.csv [--min-share 0.2] [--min-impressions 50]

indexnow: reads the sitemap (a URL or a local file), lists URLs that appeared or got a different <lastmod> compared with the
state file, and prints them. Nothing is sent without --send. With --send it first checks that https://<host>/<key>.txt
serves the key, then posts the list to the IndexNow endpoint. The state file is written only after a 200 or 202 reply,
so a failed run is tried again next time. Only addresses on the host of --host are listed and sent, with or without www. The
sitemap and the key are opened on the host you gave, also after a redirect.

cannibal: reads a query-by-page export (columns query, page, clicks, impressions). A query is flagged when two or more
pages each earn at least --min-share of its impressions and the query has at least --min-impressions in total.
Flagged queries print largest first, because those cost the most. /page, /page/ and /page#part count as one page.

Exit codes: 0 done, 1 a row could not be read or the send failed, 2 nothing was checked (a missing or empty file, an
unknown column, a sitemap index instead of a sitemap, no URL that matches --prefix).

Standard library only.
"""
import argparse
import csv
import http.client
import io
import ipaddress
import json
import pathlib
import re
import socket
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from urllib.error import HTTPError

INDEXNOW_URL = "https://api.indexnow.org/indexnow"
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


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


def on_host(url, host):
    """Is this address on that host, with or without www.?"""
    try:
        return _host(url)[0] == _host(f"https://{host}")[0]
    except ValueError:
        return False


def parse_sitemap(xml_text, prefix="", hosts=()):
    """Return {url: lastmod or ""} for every <url> entry whose path contains prefix."""
    try:
        root = ET.fromstring(xml_text.strip().lstrip("\ufeff"))
    except ET.ParseError as e:
        raise Stop(f"the sitemap is empty or not valid XML ({e})") from None
    kind = root.tag.rsplit("}", 1)[-1].lower()
    if kind == "sitemapindex":
        children = [(n.text or "").strip() for n in root.iter() if n.tag.rsplit("}", 1)[-1] == "loc"]
        own = [c for c in children if any(on_host(c, h) for h in hosts)]
        other = f". {len(children) - len(own)} more on other hosts or with a broken address are left out" if len(own) < len(children) else ""
        raise Stop("this is a sitemap index. Run once per sitemap in it: " + " ".join(own) + other)
    ns = root.tag[:-len("urlset")] if kind == "urlset" else NS  # some sites use https or no namespace
    out = {}
    for node in root.iter(f"{ns}url"):
        loc = (node.findtext(f"{ns}loc") or "").strip()
        mod = (node.findtext(f"{ns}lastmod") or "").strip()
        if loc and (not prefix or prefix in loc):
            out[loc] = mod
    return out


def changed(current, state):
    """URLs that appeared since the last run or carry a different lastmod."""
    fresh = []
    for link, stamp in current.items():
        if state.get(link, None) != stamp or link not in state:
            fresh.append(link)
    return sorted(fresh)


def payload(host, key, urls, key_location=None):
    body = {"host": host, "key": key, "urlList": urls}
    if key_location:
        body["keyLocation"] = key_location
    return body


def _http(url, body=None):
    """GET (or POST a JSON body). Returns (status code, text)."""
    if body is None:
        status, _, raw = safe_get(url, url, "search-jobs/1.0")
        return status, raw.decode("utf-8", "ignore")
    request = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
    try:
        resp = urllib.request.urlopen(request, timeout=20)
    except HTTPError as err:
        return err.code, ""
    with resp:
        return resp.getcode(), resp.read(1_000_000).decode("utf-8", "ignore")


def _read(src):
    if src.startswith(("http://", "https://")):
        status, text = _http(src)
        if status != 200:
            raise Stop(f"{src} replied {status}")
        return text
    return read_text(src)


def run_indexnow(a):
    text = _read(a.sitemap)
    found = parse_sitemap(text, a.prefix, [a.host] + [urllib.parse.urlsplit(a.sitemap).netloc] * a.sitemap.startswith(("http://", "https://")))
    current = {u: day for u, day in found.items() if on_host(u, a.host)}
    if len(current) < len(found):
        print(f"LEFT OUT {len(found) - len(current)} addresses that are not on {a.host}")
    if found and not current:
        raise Stop(f"none of the {len(found)} URLs in the sitemap is on {a.host}")
    if not current:
        total = len(parse_sitemap(text))
        raise Stop(f"none of the {total} URLs in the sitemap contains {a.prefix}" if total else "the sitemap lists no URL")
    state_path = pathlib.Path(a.state)
    state = json.loads(read_text(state_path)) if state_path.exists() else {}
    todo = changed(current, state)
    for link in todo:
        print(f"CHANGED {link}")
    print(f"{len(todo)} changed of {len(current)} in the sitemap")
    if not a.send or not todo:
        return 0
    key_url = a.key_location or f"https://{a.host}/{a.key}.txt"
    key_status, key_text = _http(key_url)
    if key_status != 200 or key_text.strip() != a.key:
        print(f"KEY FILE PROBLEM at {key_url}: status {key_status}")
        return 1
    reply, _ = _http(INDEXNOW_URL, payload(a.host, a.key, todo, a.key_location))
    print(f"IndexNow replied {reply}")
    if reply not in (200, 202):
        return 1
    for link in todo:
        state[link] = current[link]
    state_path.write_text(json.dumps(state, indent=1, sort_keys=True))
    return 0


# Also the German, French, Spanish, Italian, Portuguese and Dutch console, as in next_page.py.
COLUMNS = {"query": ("query", "queries", "top queries", "search query", "häufigste suchanfragen", "suchanfrage", "requêtes les plus fréquentes",
                     "requête", "consultas principales", "consulta", "query principali", "principais consultas", "populairste zoekopdrachten",
                     "zoekopdracht"),
           "page": ("page", "pages", "top pages", "url", "landing page", "seite", "página", "pagina"),
           "impressions": ("impressions", "impressionen", "impresiones", "impressioni", "impressões", "vertoningen"),
           "clicks": ("clicks", "klicks", "clics", "clic", "cliques", "klikken")}


def number(text):
    """1500, 1,500, 1.500, 1 500 and 12.5 as a number. Raises ValueError for anything else."""
    t = re.sub(r"[\s'" + chr(0xA0) + chr(0x202F) + "]", "", str(text))
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?|\d{1,3}(\.\d{3})+", t):
        t = t.replace(",", "") if "," in t else t.replace(".", "")
    if not re.fullmatch(r"\d+(\.\d+)?", t):
        raise ValueError(text)
    return float(t)


def share(text):
    """0.2, 20% and 20 all mean one fifth."""
    try:
        value = float(text.strip().rstrip("%"))
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a number") from None
    if "%" in text or value >= 1:
        value /= 100
    if not 0 <= value <= 0.5:
        raise argparse.ArgumentTypeError(f"{text!r} must be between 0 and 0.5 (50%): two pages can never both have more")
    return value


def page_key(page):
    """The same page with a fragment, a last slash or a host in capitals is one page."""
    p = urllib.parse.urlsplit(page.strip())
    return urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/") or "/", p.query, ""))


def read_rows(path):
    """(rows with the columns query, page, clicks and impressions, lines that could not be read)."""
    text = read_text(path)
    first = text.lstrip().split("\n", 1)[0]
    table = csv.reader(io.StringIO(text, newline=""), delimiter=max(",;\t", key=first.count))
    head = [" ".join(h.lower().split()) for h in next(table, [])]
    at = {name: next((head.index(n) for n in names if n in head), None) for name, names in COLUMNS.items()}
    missing = [n for n in ("query", "page", "impressions") if at[n] is None]
    if missing:
        raise Stop(f"{path} has no column {', '.join(missing)} (found: {', '.join(h for h in head if h) or 'nothing'})")
    rows, bad = [], []
    for no, line in enumerate(table, 2):
        if not any(c.strip() for c in line):
            continue
        row = {n: line[i].strip() if i is not None and i < len(line) else "" for n, i in at.items()}
        try:
            number(row["impressions"])
            number(row["clicks"] or 0)
            if not row["query"] or not row["page"]:
                raise ValueError("no query or no page")
            rows.append(row)
        except ValueError as e:
            bad.append(f"row {no}: {e}")
    if not rows and not bad:
        raise Stop(f"{path} has no rows")
    return rows, bad


def cannibal(rows, min_share=0.2, min_impressions=50):
    """Return [(query, total_impressions, [(page, impressions, share, clicks), ...])] for flagged queries."""
    by_q, names = {}, {}
    for row in rows:
        q = (row.get("query") or "").strip().lower()
        page = (row.get("page") or "").strip()
        if not q or not page:
            continue
        imp = number(row.get("impressions") or 0)
        clk = number(row.get("clicks") or 0)
        pages = by_q.setdefault(q, {})
        page = names.setdefault(page_key(page), page)
        i0, c0 = pages.get(page, (0.0, 0.0))
        pages[page] = (i0 + imp, c0 + clk)
    flagged = []
    for q, pages in by_q.items():
        total = sum(i for i, _ in pages.values())
        if total < min_impressions or total == 0:
            continue
        strong = sorted(((p, i, i / total, c) for p, (i, c) in pages.items() if i / total >= min_share),
                        key=lambda x: -x[1])
        if len(strong) >= 2:
            flagged.append((q, total, strong))
    flagged.sort(key=lambda x: -x[1])
    return flagged


def run_cannibal(a):
    rows, bad = read_rows(a.csv)
    flagged = cannibal(rows, a.min_share, a.min_impressions)
    for q, total, pages in flagged:
        print(f"QUERY '{q}' impressions {int(total)}")
        for p, i, share, c in pages:
            print(f"  {share:5.0%}  {int(i):>7} impressions  {int(c):>5} clicks  {p}")
    totals = {}
    for row in rows:
        q = row["query"].lower()
        totals[q] = totals.get(q, 0) + number(row["impressions"])
    small = sum(1 for t in totals.values() if t < a.min_impressions)
    if small:
        print(f"NOT CHECKED: {small} of {len(totals)} queries have fewer than {a.min_impressions:g} impressions")
    for line in bad:
        print(f"NOT READ {line}")
    print(f"{len(flagged)} queries split across two or more pages")
    print("Note: query-level rows leave out queries the console hides, so query totals run below page totals.")
    return 1 if bad else 0


def main(argv=None):
    try:
        return run(argv)
    except (Stop, OSError, ValueError, csv.Error, http.client.HTTPException) as e:
        print(f"search_jobs: nothing was checked: {e}")
        return 2


def run(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("indexnow")
    i.add_argument("--sitemap", required=True)
    i.add_argument("--state", required=True)
    i.add_argument("--host", required=True)
    i.add_argument("--key", required=True)
    i.add_argument("--key-location")
    i.add_argument("--prefix", default="")
    i.add_argument("--send", action="store_true")
    c = sub.add_parser("cannibal")
    c.add_argument("--csv", required=True)
    c.add_argument("--min-share", type=share, default=0.2, help="0.2, 20%% or 20")
    c.add_argument("--min-impressions", type=float, default=50)
    a = ap.parse_args(argv)
    return run_indexnow(a) if a.cmd == "indexnow" else run_cannibal(a)


if __name__ == "__main__":
    sys.exit(main())
