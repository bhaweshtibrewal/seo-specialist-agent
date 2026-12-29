#!/usr/bin/env python3
"""Two search jobs: an IndexNow ping for changed URLs and a keyword cannibalisation check.

    python3 search_jobs.py indexnow --sitemap https://example.com/sitemap.xml --state state.json \
        --host example.com --key <key> [--prefix /blog/] [--send]
    python3 search_jobs.py cannibal --csv query-page.csv [--min-share 0.2] [--min-impressions 50]

indexnow: reads the sitemap (a URL or a local file), lists URLs that appeared or got a different <lastmod> compared with the
state file, and prints them. Nothing is sent without --send. With --send it first checks that https://<host>/<key>.txt
serves the key, then posts the list to the IndexNow endpoint. The state file is written only after a 200 or 202 reply,
so a failed run is tried again next time.

cannibal: reads a query-by-page export (columns query, page, clicks, impressions). A query is flagged when two or more
pages each earn at least --min-share of its impressions and the query has at least --min-impressions in total.
Flagged queries print largest first, because those cost the most.

Standard library only.
"""
import argparse
import csv
import json
import pathlib
import sys
import urllib.request
import xml.etree.ElementTree as ET
from urllib.error import HTTPError

INDEXNOW_URL = "https://api.indexnow.org/indexnow"
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


def parse_sitemap(xml_text, prefix=""):
    """Return {url: lastmod or ""} for every <url> entry whose path contains prefix."""
    root = ET.fromstring(xml_text)
    out = {}
    for node in root.iter(f"{NS}url"):
        loc = (node.findtext(f"{NS}loc") or "").strip()
        mod = (node.findtext(f"{NS}lastmod") or "").strip()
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
    request = urllib.request.Request(url, headers={"User-Agent": "search-jobs/1.0"})
    if body is not None:
        request = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                         headers={"Content-Type": "application/json"})
    try:
        resp = urllib.request.urlopen(request, timeout=20)
    except HTTPError as err:
        return err.code, ""
    with resp:
        return resp.getcode(), resp.read().decode("utf-8", "ignore")


def _read(src):
    if src.startswith(("http://", "https://")):
        return _http(src)[1]
    return pathlib.Path(src).read_text(encoding="utf-8")


def run_indexnow(a):
    current = parse_sitemap(_read(a.sitemap), a.prefix)
    state_path = pathlib.Path(a.state)
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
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


def cannibal(rows, min_share=0.2, min_impressions=50):
    """Return [(query, total_impressions, [(page, impressions, share, clicks), ...])] for flagged queries."""
    by_q = {}
    for row in rows:
        q = (row.get("query") or "").strip().lower()
        page = (row.get("page") or "").strip()
        if not q or not page:
            continue
        imp = float(row.get("impressions") or 0)
        clk = float(row.get("clicks") or 0)
        pages = by_q.setdefault(q, {})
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
    with open(a.csv, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    flagged = cannibal(rows, a.min_share, a.min_impressions)
    for q, total, pages in flagged:
        print(f"QUERY '{q}' impressions {int(total)}")
        for p, i, share, c in pages:
            print(f"  {share:5.0%}  {int(i):>7} impressions  {int(c):>5} clicks  {p}")
    print(f"{len(flagged)} queries split across two or more pages")
    print("Note: query-level rows leave out queries the console hides, so query totals run below page totals.")
    return 0


def main(argv=None):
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
    c.add_argument("--min-share", type=float, default=0.2)
    c.add_argument("--min-impressions", type=float, default=50)
    a = ap.parse_args(argv)
    return run_indexnow(a) if a.cmd == "indexnow" else run_cannibal(a)


if __name__ == "__main__":
    sys.exit(main())
