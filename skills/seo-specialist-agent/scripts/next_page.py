#!/usr/bin/env python3
"""The one page worth an hour this week, from your own Search Console export.

    python3 next_page.py Queries.csv [--pages raw/pages.tsv] [--brand yourname] [--min-impressions 100] [--top 3]

The export: Search Console, Performance, last 3 months, tab Queries, Export, CSV. Columns query, clicks, impressions and position
(also the names of the German, French, Spanish, Italian, Portuguese and Dutch console). A column page helps and is not needed:
then --pages (written by seo_check.py site) is used to guess the page by the words of its title.

It compares your queries only with YOUR OWN other queries at the same height, never with a chart from the internet:
  TITLE     people see you and click clearly less than on your other results at that position. Work on title and description
  CONTENT   position 11 to 20: page two. Work on the text of the page
"Clearly less" means more than chance explains (two times the square root of the expected clicks). It reads files only, no network.
--brand: names to leave out, a comma between two names ("harborline, harbor line"). Each name counts only as whole words.
It does not see: queries the console hides, what else stands on the results page (answers, maps, ads) or whether the visitor buys.
Exit 0: something found. Exit 1: nothing worth it or too little data. Exit 2: nothing was read.
"""
import argparse
import csv
import io
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seo_check  # noqa: E402

NAMES = {
    "query": ("query", "queries", "top queries", "häufigste suchanfragen", "suchanfrage", "requêtes les plus fréquentes", "requête", "consultas principales",
              "consulta", "query principali", "principais consultas", "populairste zoekopdrachten", "zoekopdracht"),
    "page": ("page", "pages", "top pages", "seite", "url", "página", "pagina"),
    "clicks": ("clicks", "klicks", "clics", "clic", "cliques", "klikken"),
    "impressions": ("impressions", "impressionen", "impresiones", "impressioni", "impressões", "vertoningen"),
    "position": ("position", "average position", "posición", "posizione", "posição", "positie")}
BANDS = ((1, 3.5), (3.5, 6.5), (6.5, 10.5), (10.5, 20.5))
ENOUGH = (300, 5)  # impressions and clicks on your other queries of one height: our rule of thumb


def die(text):
    print("next_page: " + text, file=sys.stderr)
    raise SystemExit(2)


def number(text):
    t = (text or "").strip().replace("\u00a0", "").replace("\u202f", "").replace(" ", "")
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", t):
        return float(re.sub(r"[.,]", "", t))
    if re.fullmatch(r"\d+([.,]\d+)?", t):
        return float(t.replace(",", "."))
    return None


def read(path):
    """(rows, lines that could not be read). A position such as 1.234 is not possible, so there the dot is a decimal point."""
    try:
        text = seo_check.read_text(path)
    except (OSError, UnicodeError) as err:
        die(f"{path} could not be read: {type(err).__name__}")
    first = text.split("\n", 1)[0]
    table = list(csv.reader(io.StringIO(text), delimiter=max(",;\t", key=first.count)))
    head = [h.strip().lower() for h in table[0]] if table else []
    at = {k: next((i for i, h in enumerate(head) if h in names), None) for k, names in NAMES.items()}
    missing = [k for k in ("query", "clicks", "impressions", "position") if at[k] is None]
    if missing:
        die(f"{path} has no column for {', '.join(missing)}. Found: {', '.join(head) or 'nothing'}")
    rows, bad = [], []
    for n, line in enumerate(table[1:], 2):
        if not any(c.strip() for c in line):
            continue
        cell = lambda k: line[at[k]] if at[k] is not None and at[k] < len(line) else ""  # noqa: E731, B023
        spot = cell("position").strip().replace(",", ".")
        got = (number(cell("clicks")), number(cell("impressions")), float(spot) if re.fullmatch(r"\d+(\.\d+)?", spot) else None)
        if not cell("query").strip() or None in got:
            bad.append(n)
        else:
            rows.append({"query": cell("query").strip().lower(), "page": cell("page").strip(), "clicks": got[0], "seen": got[1], "at": got[2]})
    return rows, bad


def words(text):
    return list(dict.fromkeys(re.findall(r"[^\W_]{3,}", text.lower())))


def has(word, others):
    """truck and trucks, booking and bookings, schedule and scheduling count as the same word."""
    return any(word.startswith(o) or o.startswith(word) or (len(word) > 6 and word[:6] == o[:6]) for o in others)


def band(at):
    return next((b for b in BANDS if b[0] <= at < b[1]), None)


def judge(rows, least):
    found = []
    for r in rows:
        b = band(r["at"])
        if not b or r["seen"] < least:
            continue
        def rate(where):
            others = [o for o in rows if o is not r and band(o["at"]) in where]
            seen, clicks = sum(o["seen"] for o in others), sum(o["clicks"] for o in others)
            return clicks / seen if seen >= ENOUGH[0] and clicks >= ENOUGH[1] else None
        if b == BANDS[3]:
            own = rate(BANDS[1:3])
            if own and r["seen"] * own > r["clicks"]:
                found.append({**r, "kind": "CONTENT", "miss": r["seen"] * own - r["clicks"], "own": own})
            continue
        own = rate((b,))
        if own is None:
            continue
        want = r["seen"] * own
        if want - r["clicks"] > 2 * want ** 0.5:
            found.append({**r, "kind": "TITLE", "miss": want - r["clicks"], "own": own})
    return found


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("export")
    ap.add_argument("--pages")
    ap.add_argument("--brand", default="")
    ap.add_argument("--min-impressions", type=float, default=100)
    ap.add_argument("--top", type=int, default=3)
    args = ap.parse_args(argv)
    rows, bad = read(args.export)
    if not rows:
        die(f"{args.export} has no row that could be read")
    pages, state = {}, {}
    if args.pages:
        try:
            lines = seo_check.read_text(args.pages).split("\n")
        except (OSError, UnicodeError) as err:
            die(f"{args.pages} could not be read: {type(err).__name__}")
        cells = [c for c in (ln.split("\t") for ln in lines[1:]) if len(c) > 3]
        pages = {c[0]: c[3] for c in cells if c[1] == "200"}
        state = {c[0]: (f"status {c[1]}" if c[1] != "200" else "noindex" if len(c) > 6 and c[6] else "") for c in cells}
        if not pages:
            die(f"{args.pages} holds no page. Is it the pages.tsv of seo_check.py site?")
    brand = [re.compile(r"(?<![^\W_])" + r"\s+".join(map(re.escape, n.split())) + r"(?![^\W_])") for n in args.brand.lower().split(",") if n.strip()]
    plain = [r for r in rows if not any(b.search(r["query"]) for b in brand)]
    found = judge(plain, args.min_impressions)
    groups = {}
    for f in found:
        page, how = f["page"], ""
        if not page and pages:
            q = words(f["query"])
            both = {u: [w for w in q if has(w, words(pages[u] + " " + re.sub(r"^https?://[^/]*", "", u)))] for u in pages}
            best = max(both, key=lambda u: (len(both[u]), -len(u)))
            if q and len(both[best]) * 3 >= len(q):
                page, how = best, f" (a guess: it shares {', '.join(both[best])})"
        groups.setdefault(page or f"no page named: look up '{f['query']}' in the console", []).append({**f, "how": how})
    order = sorted(groups, key=lambda g: -sum(f["miss"] for f in groups[g]))
    print(f"{len(rows)} queries read, {len(rows) - len(plain)} with your name left out" + (f", NOT READ: lines {', '.join(map(str, bad[:8]))}" if bad else ""))
    if not brand:
        print("No --brand given: searches for your own name lift the numbers of the others")
    if found and not any(f["kind"] == "TITLE" for f in found):
        print("No query is clearly below your own rate at the same position. Only page two below: work on text, not titles")
    for n, g in enumerate(order[:args.top], 1):
        part = sorted(groups[g], key=lambda f: -f["miss"])
        print(f"\n{n}. {g}{part[0]['how']}: about {sum(f['miss'] for f in part):.0f} clicks missed in this period")
        if state.get(g):
            print(f"   FIRST: this page answered {state[g]}. Fix that before any title")
        title = pages.get(g)
        if title:
            print(f"   title now: {title}")
        for f in part[:5]:
            print(f"   {f['kind']:<8} '{f['query']}': {f['seen']:.0f} times seen at position {f['at']:.1f}, {f['clicks']:.0f} clicks. Your others: {f['own']:.1%}, this one {f['clicks'] / f['seen']:.1%}")
            if title:
                gone = [w for w in words(f["query"]) if not has(w, words(title))]
                if gone:
                    print(f"            not in the title: {', '.join(gone)}")
    if not found:
        big = sum(r["seen"] >= args.min_impressions for r in plain)
        print(f"\nNothing clear. {big} queries were seen {args.min_impressions:g} times or more. "
              + ("Too little data yet: write pages and look again in a month" if big < 5 else "No query is clearly below your own average"))
    print("\nMissed clicks are an estimate from your own rates, not a promise. The console leaves out rare queries.")
    return 0 if found else 1


if __name__ == "__main__":
    sys.exit(main())
