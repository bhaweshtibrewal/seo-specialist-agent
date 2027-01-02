import importlib.util
import json
import pathlib
import tempfile

P = pathlib.Path(__file__).resolve().parents[1] / "skills/seo-specialist-agent/scripts/search_jobs.py"
spec = importlib.util.spec_from_file_location("search_jobs", P)
sj = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sj)

XML = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
<url><loc>https://example.com/blog/a</loc><lastmod>2027-01-02</lastmod></url>
<url><loc>https://example.com/blog/b</loc><lastmod>2027-01-05</lastmod></url>
<url><loc>https://example.com/pricing</loc></url>
</urlset>"""


def test_parse_and_prefix():
    allu = sj.parse_sitemap(XML)
    assert len(allu) == 3 and allu["https://example.com/pricing"] == ""
    blog = sj.parse_sitemap(XML, "/blog/")
    assert sorted(blog) == ["https://example.com/blog/a", "https://example.com/blog/b"]


def test_changed_new_and_lastmod():
    cur = sj.parse_sitemap(XML, "/blog/")
    state = {"https://example.com/blog/a": "2027-01-02", "https://example.com/blog/b": "2027-01-01"}
    assert sj.changed(cur, state) == ["https://example.com/blog/b"]
    assert sj.changed(cur, {}) == sorted(cur)


def test_dry_run_writes_no_state():
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "s.xml").write_text(XML)
    rc = sj.main(["indexnow", "--sitemap", str(d / "s.xml"), "--state", str(d / "state.json"),
                  "--host", "example.com", "--key", "abc"])
    assert rc == 0 and not (d / "state.json").exists()
    body = sj.payload("example.com", "abc", ["https://example.com/blog/a"])
    assert json.loads(json.dumps(body))["urlList"] == ["https://example.com/blog/a"]


def test_cannibal_flags_split_queries():
    rows = [
        {"query": "invoice template", "page": "/a", "clicks": "10", "impressions": "400"},
        {"query": "invoice template", "page": "/b", "clicks": "3", "impressions": "300"},
        {"query": "invoice template", "page": "/c", "clicks": "0", "impressions": "20"},
        {"query": "late fees", "page": "/a", "clicks": "5", "impressions": "500"},
        {"query": "late fees", "page": "/d", "clicks": "0", "impressions": "10"},
        {"query": "tiny", "page": "/a", "clicks": "0", "impressions": "5"},
        {"query": "tiny", "page": "/b", "clicks": "0", "impressions": "5"},
    ]
    out = sj.cannibal(rows, 0.2, 50)
    assert [q for q, _, _ in out] == ["invoice template"]
    assert [p for p, _, _, _ in out[0][2]] == ["/a", "/b"]


def _in_empty_dir(body):
    import os
    import tempfile
    old = os.getcwd()
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        try:
            assert not os.path.exists(".crew")
            body(tmp)
        finally:
            os.chdir(old)


def test_scripts_run_with_no_crew_folder():
    import os
    import subprocess
    import sys as _sys
    scripts = sorted((pathlib.Path(__file__).resolve().parents[1] / "skills").glob("*/scripts/*.py"))
    assert scripts
    def body(tmp):
        for s in scripts:
            r = subprocess.run([_sys.executable, "-I", str(s), "--help"], capture_output=True, text=True, cwd=tmp,
                               timeout=60)
            assert r.returncode == 0, (s.name, r.stderr)
        assert not os.path.exists(".crew")
    _in_empty_dir(body)


def test_cannibal_reads_a_german_export():
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d, "q.csv")
        p.write_text("Häufigste Suchanfragen;Seite;Klicks;Impressionen\nrampe planen;/a;10;400\nrampe planen;/b;3;300\n", encoding="utf-8-sig")
        rows, bad = sj.read_rows(p)
    assert not bad and [q for q, _, _ in sj.cannibal(rows, 0.2, 50)] == ["rampe planen"]
