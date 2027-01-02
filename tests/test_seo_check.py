import importlib.util
import pathlib
import tempfile

P = pathlib.Path(__file__).resolve().parents[1] / "skills/seo-specialist-agent/scripts/seo_check.py"
spec = importlib.util.spec_from_file_location("seo_check", P)
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)

B = "https://www.example.com"
PAGE = '<html><head><title>\n  Pricing\n  plans</title><link href="{c}" rel="canonical"><meta content="Plans for teams of every size, billed monthly or yearly." name="description"></head></html>'
SITE = {
    B + "/robots.txt": (200, {}, "User-agent: *\nAllow: /\nSitemap: " + B + "/sitemap_index.xml\n"),
    B + "/sitemap_index.xml": (200, {}, '<?xml version="1.0"?><sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><sitemap><loc>' + B + '/sitemap-pages.xml</loc></sitemap></sitemapindex>'),
    B + "/sitemap-pages.xml": (200, {}, '<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>' + B + '/pricing</loc></url><url><loc>' + B + '/old</loc></url><url><loc>' + B + '/copy</loc></url><url><loc>' + B + '/hidden</loc></url></urlset>'),
    B + "/pricing": (200, {}, PAGE.format(c=B + "/pricing")),
    B + "/old": (301, {"location": "/older"}, ""),
    B + "/older": (301, {"location": B + "/pricing"}, ""),
    B + "/copy": (200, {}, PAGE.format(c=B + "/pricing")),
    B + "/hidden": (200, {"x-robots-tag": "noindex"}, PAGE.format(c="/hidden").replace("Pricing", "Hidden")),
}


def fake(u):
    return SITE.get(u, (404, {}, ""))


def test_head_parser_attribute_order_and_multiline_title():
    h = sc.parse_head(PAGE.format(c="https://x.example/a"))
    assert h.title == "Pricing plans"
    assert h.canonical == "https://x.example/a"
    assert h.description.startswith("Plans for teams")


def test_sitemap_index_detected():
    kind, locs = sc.parse_sitemap(SITE[B + "/sitemap_index.xml"][2])
    assert kind == "index" and locs == [B + "/sitemap-pages.xml"]


def test_run_site_findings_and_raw_files():
    with tempfile.TemporaryDirectory() as d:
        r = sc.run_site(B, fake, d)
        f = "\n".join(r["findings"])
        assert r["sitemap_urls"] == 4
        assert "/old: redirect chain of 2 hops" in f
        assert "/copy: canonical points elsewhere" in f
        assert "/hidden: noindex" in f
        assert "duplicate title on 2 pages" in f
        assert "/pricing: " not in f.replace("/pricing)", "")
        assert (pathlib.Path(d) / "pages.tsv").read_text().count("\n") == 5


def test_front_matter_body_with_dashes():
    txt = '---\ntitle: "A short title"\ndescription: short\n---\nBody\n---\nmore: not front matter\n'
    fm = sc.front_matter(txt)
    assert fm == {"title": "A short title", "description": "short"}
    with tempfile.TemporaryDirectory() as d:
        (pathlib.Path(d) / "a.md").write_text(txt)
        bad = sc.run_frontmatter(d)
        assert len(bad) == 1 and "desc<61" in bad[0][4]


def test_front_matter_without_a_title_is_flagged():
    with tempfile.TemporaryDirectory() as d:
        (pathlib.Path(d) / "a.md").write_text("---\ndescription: " + "a long enough description of the page " * 3 + "\n---\nBody\n")
        bad = sc.run_frontmatter(d)
        assert len(bad) == 1 and "no-title" in bad[0][4], bad


def test_gzip_sitemap_is_unpacked_and_capped():
    import gzip
    xml = b'<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://x.example/a</loc></url></urlset>'
    assert sc.parse_sitemap(sc.body_text(gzip.compress(xml), {})) == ("urlset", ["https://x.example/a"])
    assert "café" in sc.body_text("café".encode("latin-1"), {"content-type": "text/html; charset=ISO-8859-1"})
    for odd in ("punycode", "idna", "utf-7", "unicode_escape", "raw_unicode_escape", "rot13", "nonsense"):
        assert sc.body_text(b"caf\xc3\xa9 \\u0041", {"content-type": "text/html; charset=" + odd}) == "café \\u0041", odd
    assert sc.web_charset("Windows-1252") == "cp1252" and sc.web_charset("latin1") == "iso8859-1"
    try:
        sc.body_text(gzip.compress(b"a" * 5000), {}, limit=1000)
        raise AssertionError("no limit")
    except sc.Refused as e:
        assert "unpacked" in str(e)
