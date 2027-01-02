"""next_page.py on the example, on other consoles' exports and on hard inputs. seo_check.py --previous."""
import contextlib
import importlib.util
import io
import pathlib
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills/seo-specialist-agent/scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


np, sc = load("next_page"), load("seo_check")


def run(*args, mod=np):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            code = mod.main([str(a) for a in args])
        except SystemExit as stop:
            code = stop.code
    return code, out.getvalue()


def text_run(text, *args, code="utf-8"):
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d, "q.csv")
        p.write_bytes(text.encode(code))
        return run(p, *args)


def test_example_sums():
    code, text = run(ROOT / "examples/Queries.csv", "--pages", ROOT / "examples/pages.tsv", "--brand", "harborline")
    # others at that height: 66 + 38 clicks of 1200 + 700 seen = 5.47%; 1600 x 5.47% = 87.6 expected, 14 real, 74 missed
    assert code == 0 and "about 74 clicks missed" in text and "it shares scheduling" in text and "1 with your name left out" in text, text


def test_chance_is_not_a_finding():
    head = "query,clicks,impressions,position\n"
    code, text = text_run(head + "a b c,20,400,5\nd e f,14,400,5\ng h i,19,400,5\n")
    assert code == 1 and "Nothing clear" in text
    code, text = text_run(head + "a b c,20,400,5\nd e f,2,400,5\ng h i,19,400,5\n")
    assert code == 0 and "'d e f'" in text and "'a b c'" not in text


def test_too_little_data_says_so():
    code, text = text_run("query,clicks,impressions,position\nx,1,30,5\n")
    assert code == 1 and "Too little data" in text


def test_german_export_with_semicolon_and_comma():
    body = "Häufigste Suchanfragen;Klicks;Impressionen;CTR;Position\nlager buchen;66;1.200;5,5 %;4,6\nrampe planen;14;1.600;0,9 %;5,2\n"
    for code_page in ("utf-8-sig", "utf-16"):
        code, text = text_run(body, code=code_page)
        assert code == 0 and "1600 times seen at position 5.2" in text, text


def test_bad_rows_are_named_and_bad_files_stop():
    code, text = text_run("query,clicks,impressions,position\nx,many,30,5\ny,1,\"1,234.50\",5\nz,60,900,5\n")
    assert "NOT READ: lines 2, 3" in text
    assert text_run("")[0] == 2 and text_run("query,clicks\nx,1\n")[0] == 2 and text_run("query,clicks,impressions,position\n")[0] == 2
    assert run("gone.csv")[0] == 2
    assert run(ROOT / "examples/Queries.csv", "--pages", ROOT / "examples/Queries.csv")[0] == 2


def row(url, status="200", title="T"):
    return [url, status, "", title, "", "", "", ""]


def test_compare_never_calls_an_unread_page_fixed():
    a, b, c = "https://x.example/a", "https://x.example/b", "https://x.example/c"
    old = ({u: row(u) for u in (a, b, c)}, [f"{a}: noindex", f"{b}: noindex", f"{c}: no title", "robots.txt: status 500"])
    new = ({a: row(a, title="New"), b: row(b, "503")}, [f"{b}: status 503"])
    text = "\n".join(sc.compare(old, new))
    assert f"FIXED       {a}: noindex" in text and "FIXED       robots.txt" in text
    assert f"NOT READ    {b}: noindex" in text and f"NOT READ    {c}: no title" in text and f"GONE        {c}" in text
    assert f"NEW         {b}: status 503" in text and "'T' is now 'New'" in text


def test_previous_run_is_kept_and_must_exist():
    with tempfile.TemporaryDirectory() as d:
        assert run("site", "https://x.example", "--out", d, "--previous", d, mod=sc)[0] == 2
        code, text = run("site", "https://x.example", "--out", d + "/new", "--previous", d, mod=sc)
        assert code == 2 and "not an earlier run" in text


def test_brand_counts_only_as_whole_words():
    head = "query,clicks,impressions,position\n"
    body = head + "windows dock app,2,1600,5\ncold store booking,66,1200,5\ntruck booking app,38,700,5\n"
    code, text = text_run(body, "--brand", "wind")
    assert "0 with your name left out" in text and "'windows dock app'" in text, text
    code, text = text_run(body + "harbor line,90,300,1\n", "--brand", "harborline, harbor line")
    assert "1 with your name left out" in text, text


def test_noindex_comes_first_and_page_two_alone_is_named():
    with tempfile.TemporaryDirectory() as d:
        tsv = pathlib.Path(d, "pages.tsv")
        tsv.write_text(pathlib.Path(ROOT / "examples/pages.tsv").read_text().replace(
            "https://www.harborline.example/blog/truck-wait\t200\t\tWhy trucks wait at your gate | Harborline\tx\t\t",
            "https://www.harborline.example/blog/truck-wait\t200\t\tWhy trucks wait at your gate | Harborline\tx\t\tnoindex"))
        code, text = run(ROOT / "examples/Queries.csv", "--pages", tsv, "--brand", "harborline")
    part = text.split("truck-wait", 1)[1].split("\n3.", 1)[0]
    assert "FIRST: this page answered noindex" in part, text
    code, text = text_run("query,clicks,impressions,position\nx y z,1,900,14\na b,40,800,5\nc d,30,700,7\n")
    assert code == 0 and "No query is clearly below your own rate" in text and "TITLE" not in text, text
