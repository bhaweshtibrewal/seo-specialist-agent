"""Hard inputs that once gave a false "all good"."""
import contextlib
import importlib.util
import io
import pathlib
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1] / "skills/seo-specialist-agent/scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sc, sj = _load("seo_check"), _load("search_jobs")
XMLNS = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
B = "https://www.example.com"


def run(mod, files, *args):
    with tempfile.TemporaryDirectory() as d:
        for name, body in files.items():
            pathlib.Path(d, name).write_bytes(body if isinstance(body, bytes) else body.encode("utf-8"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                code = mod.main([a.replace("@", d + "/") for a in args])
            except SystemExit as e:
                code = e.code
        return code, out.getvalue()


def cannibal(body, *args):
    return run(sj, {"q.csv": body}, "cannibal", "--csv", "@q.csv", *args)


SPLIT = "Query,Page,Clicks,Impressions\ndock software,/a,1,500\ndock software,/b,1,500\n"


def test_export_with_capitals_a_mark_or_semicolons():
    for body in (SPLIT, SPLIT.encode("utf-8-sig"), SPLIT.encode("utf-16"), SPLIT.replace(",", ";"), SPLIT.replace("Query", "Top queries")):
        code, text = cannibal(body)
        assert code == 0 and "1 queries split" in text, (body, text)


def test_missing_column_or_no_rows():
    for body in ("", "Query,Page,Clicks,Impressions\n", ",,,\n", "Keyword,Page,Impressions\na,b,1\n"):
        code, text = cannibal(body)
        assert code == 2 and "nothing was checked" in text, (body, text)
    assert run(sj, {}, "cannibal", "--csv", "@gone.csv")[0] == 2


def test_numbers_with_separators_and_unreadable_ones():
    code, text = cannibal('query,page,clicks,impressions\nx,/a,1,"1,500"\nx,/b,1,1 500\n')
    assert code == 0 and "impressions 3000" in text, text
    code, text = cannibal(SPLIT + "x,/c,1,many\n,/d,1,5\n")
    assert code == 1 and "NOT READ row 4" in text and "NOT READ row 5" in text and "1 queries split" in text, text


def test_one_page_in_three_spellings_does_not_compete():
    code, text = cannibal("query,page,clicks,impressions\nx,https://e.org/1,1,100\nx,https://e.org/1#faq,1,100\nx,https://E.org/1/,1,100\n")
    assert code == 0 and "0 queries split" in text, text


def test_min_share_as_a_percentage():
    for value in ("20", "20%", "0.2"):
        assert "1 queries split" in cannibal(SPLIT, "--min-share", value)[1], value
    for value in ("60", "-1", "many"):
        assert cannibal(SPLIT, "--min-share", value)[0] == 2, value


def test_small_queries_are_counted():
    code, text = cannibal("query,page,clicks,impressions\nx,/a,1,10\nx,/b,1,10\n")
    assert code == 0 and "NOT CHECKED: 1 of 1 queries" in text, text


def indexnow(xml, *args):
    return run(sj, {"s.xml": xml}, "indexnow", "--sitemap", "@s.xml", "--state", "@st.json", "--host", "e.org", "--key", "k", *args)


def test_sitemap_index_and_broken_sitemaps():
    code, text = indexnow(f"<sitemapindex {XMLNS}><sitemap><loc>https://e.org/a.xml</loc></sitemap></sitemapindex>")
    assert code == 2 and "sitemap index" in text and "https://e.org/a.xml" in text, text
    for xml in ("", "<html>", f"<urlset {XMLNS}></urlset>"):
        code, text = indexnow(xml)
        assert code == 2 and "nothing was checked" in text, (xml, text)
    one = f"<urlset {XMLNS}><url><loc>https://e.org/a</loc></url></urlset>"
    assert indexnow(one, "--prefix", "/blog/")[0] == 2
    assert indexnow(one.replace("http://www", "https://www"))[1].startswith("CHANGED https://e.org/a")


def site(robots, page="", headers=None, urls=("/p",)):
    head = '<title>T{0}</title><meta name="description" content="D{0}"><link rel="canonical" href="{0}">'
    locs = "".join(f"<url><loc>{B}{u}</loc></url>" for u in urls)
    web = {B + "/robots.txt": (200, {}, robots + f"\nSitemap: {B}/s.xml\n"), B + "/s.xml": (200, {}, f"<urlset {XMLNS}>{locs}</urlset>")}
    web.update({B + u: (200, headers or {}, head.format(u) + page) for u in urls})
    return sc.run_site(B, lambda u: web.get(u, (404, {}, "")))


def test_robots_that_blocks_the_site_is_a_finding():
    for robots in ("User-agent: *\nDisallow: /", "user-agent: *\ndisallow: /  # soon", "User-agent: Bingbot\nUser-agent: Googlebot\nDisallow: /*"):
        found = "\n".join(site(robots)["findings"])
        assert "blocks the home page for googlebot" in found and "/p: blocked by robots.txt for googlebot and bingbot" in found, found


def test_robots_that_blocks_one_page_only():
    found = site("User-agent: *\nDisallow: /p$\nDisallow: /cart", urls=("/p", "/p2"))["findings"]
    assert len(found) == 1 and "/p: blocked by robots.txt" in found[0], found


def test_robots_that_blocks_nothing_that_matters():
    for robots in ("User-agent: *\nDisallow:", "User-agent: *\nDisallow: /\nUser-agent: Googlebot\nAllow: /\nUser-agent: bingbot\nDisallow: /cart",
                   "User-agent: OtherBot\nDisallow: /", "User-agent: *\nDisallow: /p\nAllow: /p"):
        assert site(robots)["findings"] == [], (robots, site(robots)["findings"])


def test_every_kind_of_noindex():
    for page, headers in (('<meta name="robots" content="none">', {}), ('<meta name="googlebot" content="noindex">', {}), ("", {"x-robots-tag": "none"})):
        assert any("noindex" in f for f in site("User-agent: *\nAllow: /", page, headers)["findings"]), (page, headers)

    class Twice:
        def items(self):
            return [("X-Robots-Tag", "noindex"), ("X-Robots-Tag", "noarchive")]
    assert "noindex" in sc._headers(Twice())["x-robots-tag"]


def test_canonical_to_another_query_is_elsewhere():
    assert sc._norm(B + "/p?id=1") != sc._norm(B + "/p?id=2") and sc._norm(B + "/p/") == sc._norm(B + "/p")


def test_image_entries_do_not_use_up_the_url_budget():
    xml = f'<urlset {XMLNS} xmlns:i="http://www.google.com/schemas/sitemap-image/1.1"><url><loc>{B}/p</loc><i:image><i:loc>{B}/x.png</i:loc></i:image></url></urlset>'
    assert sc.parse_sitemap(xml) == ("urlset", [B + "/p"])


LONG = "A title that is far too long " * 3
DESC = "A description of the page that is long enough to pass the lower limit here."


def test_frontmatter_that_read_nothing():
    for files, path in (({}, "@gone"), ({"a.txt": "x"}, "@"), ({"a.md": "# no front matter\n"}, "@")):
        code, text = run(sc, files, "frontmatter", path)
        assert code == 2 and "nothing was checked" in text, (files, text)


def test_frontmatter_hard_files():
    good = f"---\ntitle: Short\ndescription: {DESC}\n---\n"
    for body in (f"---\ntitle: {LONG}\ndescription: {DESC}\n---\n".encode("utf-8-sig"), f"---\r\ntitle: {LONG}\r\ndescription: {DESC}\r\n---\r\n".encode(),
                 f"---\ntitle: >\n  {LONG}\ndescription: {DESC}\n---\n".encode(), f"---\ntitle: Short\n  {LONG}\ndescription: {DESC}\n---\n".encode()):
        code, text = run(sc, {"a.md": body, "b.md": good, "c.md": "no block"}, "frontmatter", "@")
        assert code == 1 and "title>70" in text and "1 file(s) out of range" in text and "NOT CHECKED: 1 file(s)" in text, (body, text)
        assert run(sc, {"a.md": body}, "frontmatter", "@a.md")[0] == 1
    assert run(sc, {"b.md": good}, "frontmatter", "@")[0] == 0
