"""Links between the dashboards (links.py): the "other dashboards" drop-down."""
import json
import os
import tempfile

import links


def _make(root, key, name, start, end, index=True):
    os.makedirs(os.path.join(root, key))
    links.write_about(os.path.join(root, key), name, start, end)
    if index:
        with open(os.path.join(root, key, "index.html"), "w") as fh:
            fh.write('<script src="dashboards.js?v=0123456789"></script>')


def _items(text):
    line = text.split("\n")[0]
    assert line.startswith("window.TOURNEY_LINKS = ") and line.endswith(";") and text.endswith(";\n")
    return json.loads(line[len("window.TOURNEY_LINKS = "):-1])


def _footer(text):
    """window.TOURNEY_FOOTER of dashboards.js, None when it has none."""
    for line in text.split("\n"):
        if line.startswith("window.TOURNEY_FOOTER = "):
            return json.loads(line[len("window.TOURNEY_FOOTER = "):-1])
    return None


def test_local_list_skips_itself_and_shows_period_only_for_repeated_game():
    with tempfile.TemporaryDirectory() as root:
        _make(root, "wu", "Warhammer Underworlds", "2018-01-01", "2026-10-31")
        _make(root, "wu_2024", "Warhammer Underworlds", "2024-01-01", "2026-10-31")
        _make(root, "kt", "Kill Team", "2018-01-01", "2026-10-31")
        _make(root, "old", "Old", "2018-01-01", "2026-10-31", index=False)    # no index.html: skipped
        os.makedirs(os.path.join(root, "nothing"))                            # no about.json: skipped
        entries = links.scan(root)
        assert [e["key"] for e in entries] == ["kt", "wu", "wu_2024"]
        assert _items(links.content(entries, "kt")) == [
            {"label": "Warhammer Underworlds 2018-01-01 – 2026-10-31", "href": "../wu/index.html"},
            {"label": "Warhammer Underworlds 2024-01-01 – 2026-10-31", "href": "../wu_2024/index.html"}]
        # the current dashboard counts when deciding about the period: its sibling of the same game has it
        assert [i["label"] for i in _items(links.content(entries, "wu"))] == [
            "Kill Team", "Warhammer Underworlds 2024-01-01 – 2026-10-31"]


def test_write_local_refreshes_the_other_folders_and_their_index_version():
    with tempfile.TemporaryDirectory() as root:
        _make(root, "a", "Game A", "2020-01-01", "2026-01-01")
        _make(root, "b", "Game B", "2020-01-01", "2026-01-01")
        links.write_local(os.path.join(root, "a"), root)
        with open(os.path.join(root, "a", "dashboards.js"), encoding="utf-8") as fh:
            assert _items(fh.read()) == [{"label": "Game B", "href": "../b/index.html"}]
        with open(os.path.join(root, "b", "dashboards.js"), encoding="utf-8") as fh:
            assert _items(fh.read()) == [{"label": "Game A", "href": "../a/index.html"}]
        with open(os.path.join(root, "b", "index.html"), encoding="utf-8") as fh:
            assert "?v=0123456789" not in fh.read()
        # a folder outside the dashboards folder gets an empty list and touches no other one
        with tempfile.TemporaryDirectory() as other:
            links.write_local(other, root)
            with open(os.path.join(other, "dashboards.js"), encoding="utf-8") as fh:
                assert _items(fh.read()) == []


def test_write_local_into_emptied_folder_without_index():
    # daily.py empties the folder before generating: it has about.json but no index.html yet (the 2026-11-18 failure)
    with tempfile.TemporaryDirectory() as root:
        _make(root, "a", "Game A", "2020-01-01", "2026-01-01", index=False)
        _make(root, "b", "Game B", "2020-01-01", "2026-01-01")
        links.write_local(os.path.join(root, "a"), root)
        with open(os.path.join(root, "a", "dashboards.js"), encoding="utf-8") as fh:
            assert _items(fh.read()) == [{"label": "Game B", "href": "../b/index.html"}]
        with open(os.path.join(root, "b", "dashboards.js"), encoding="utf-8") as fh:
            assert _items(fh.read()) == [{"label": "Game A", "href": "../a/index.html"}]


def test_web_list_from_dashboards_json():
    config = [{"slug": "wu", "game": "underworlds", "start": "2018-01-01", "url": "http://wu.example/", "name": "Warhammer Underworlds"},
              {"slug": "kt", "game": "kill team", "start": "2018-01-01", "url": "http://kt.example/"},
              {"slug": "40k", "game": "warhammer 40,000", "start": "2016-01-01", "url": "http://40k.example/", "name": "Warhammer 40,000"}]
    with tempfile.TemporaryDirectory() as root:
        entries = links.web_entries(config, root)
        assert _items(links.content(entries, "40k")) == [
            {"label": "kill team", "href": "http://kt.example/"},            # no name, no about.json: the game
            {"label": "Warhammer Underworlds", "href": "http://wu.example/"}]
        _make(root, "kt", "Kill Team", "2018-01-01", "2026-01-01")           # the name from the generated dashboard
        assert [i["label"] for i in _items(links.content(links.web_entries(config, root), "40k"))] == [
            "Kill Team", "Warhammer Underworlds"]


def test_web_overrides_point_index_to_the_web_list():
    config = [{"slug": "a", "game": "a", "start": "2020-01-01", "url": "http://a.example/", "name": "A"},
              {"slug": "b", "game": "b", "start": "2020-01-01", "url": "http://b.example/", "name": "B"}]
    with tempfile.TemporaryDirectory() as root:
        _make(root, "a", "A", "2020-01-01", "2026-01-01")
        over = links.web_overrides("a", os.path.join(root, "a"), {"dashboards": config}, root)
        assert _items(over["dashboards.js"].decode("utf-8")) == [{"label": "B", "href": "http://b.example/"}]
        assert b"?v=0123456789" not in over["index.html"]
        assert _footer(over["dashboards.js"].decode("utf-8")) is None
        assert links.web_overrides("a", os.path.join(root, "missing"), {"dashboards": config}, root) == {}


GLOBAL = {"en": "Not affiliated with Games Workshop", "cs": "Nesouvisí s Games Workshop"}
OWN = {"en": "Own line"}


def test_load_config_reads_both_forms():
    entry = {"slug": "a", "game": "a", "start": "2020-01-01", "url": "http://a.example/"}
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "dashboards.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump([entry], fh)                                   # the older form: a bare list
        assert links.load_config(path) == {"footer": None, "description": None, "banner": None, "analytics": None, "owner": None, "sitemap_extra": [],
                                           "dashboards": [entry]}
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"footer": GLOBAL, "description": None, "dashboards": [entry]}, fh)
        assert links.load_config(path) == {"footer": GLOBAL, "description": None, "banner": None, "analytics": None, "owner": None, "sitemap_extra": [],
                                           "dashboards": [entry]}
        missing = os.path.join(tmp, "none.json")
        assert links.load_config(missing, required=False) == {"footer": None, "description": None, "banner": None, "analytics": None, "owner": None,
                                                              "sitemap_extra": [], "dashboards": []}
        try:
            links.load_config(missing)
            assert False, "a missing required config must fail"
        except OSError:
            pass


def test_footer_own_beats_global_and_none_without_both():
    config = {"footer": GLOBAL, "dashboards": [{"slug": "a", "footer": OWN}, {"slug": "b"}]}
    assert links.footer_for(config, "a") == OWN                     # its own one, not the global one
    assert links.footer_for(config, "b") == GLOBAL                  # no own one: the global one
    assert links.footer_for(config, "unknown") == GLOBAL
    assert links.footer_for({"footer": None, "dashboards": [{"slug": "b"}]}, "b") is None
    assert links.footer_for({"footer": GLOBAL, "dashboards": [{"slug": "c", "footer": None}]}, "c") is None   # own null: no line
    assert links.footer_for({"footer": None, "dashboards": [{"slug": "a", "footer": OWN}]}, "a") == OWN


def test_footer_owner_and_marks_placeholders():
    # one template for all dashboards: "[owner]" and "[marks]" come from dashboards.json (the entry, else the global owner)
    template = {"en": "Unofficial. [marks] are TM of [owner].", "cs": "Neoficiální. [marks] jsou TM [owner]."}
    config = {"footer": template, "owner": "Games Workshop Limited", "dashboards": [
        {"slug": "a", "marks": "Warhammer, Blood Bowl"},
        {"slug": "b", "marks": "Other Game", "owner": "Other Company"},
        {"slug": "c", "marks": "X", "footer": {"en": "Own [marks] of [owner]"}},
        {"slug": "d"}]}
    assert links.footer_for(config, "a") == {"en": "Unofficial. Warhammer, Blood Bowl are TM of Games Workshop Limited.",
                                             "cs": "Neoficiální. Warhammer, Blood Bowl jsou TM Games Workshop Limited."}
    assert links.footer_for(config, "b")["en"] == "Unofficial. Other Game are TM of Other Company."      # the entry's owner wins
    assert links.footer_for(config, "c") == {"en": "Own X of Games Workshop Limited"}                    # an own footer is filled too
    assert links.footer_for(config, "d")["en"] == "Unofficial. [game] are TM of Games Workshop Limited."  # no marks: the game's name
    assert config["footer"] == template                                                                  # the config is not changed


def test_footer_in_web_and_local_dashboards_js():
    config = {"footer": GLOBAL, "dashboards": [
        {"slug": "a", "game": "a", "start": "2020-01-01", "url": "http://a.example/", "name": "A", "footer": OWN},
        {"slug": "b", "game": "b", "start": "2020-01-01", "url": "http://b.example/", "name": "B"}]}
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(tmp, "dashboards")
        _make(root, "a", "A", "2020-01-01", "2026-01-01")
        _make(root, "b", "B", "2020-01-01", "2026-01-01")
        over = links.web_overrides("b", os.path.join(root, "b"), config, root)
        js = over["dashboards.js"].decode("utf-8")
        assert _footer(js) == GLOBAL and _items(js) == [{"label": "A", "href": "http://a.example/"}]
        assert links.set_version(over["index.html"].decode("utf-8"), over["dashboards.js"]) == over["index.html"].decode("utf-8")
        # locally: dashboards.json beside the dashboards folder, a folder's name is the slug
        with open(os.path.join(tmp, "dashboards.json"), "w", encoding="utf-8") as fh:
            json.dump(config, fh)
        links.write_local(os.path.join(root, "a"), root)
        for key, footer in (("a", OWN), ("b", GLOBAL)):
            with open(os.path.join(root, key, "dashboards.js"), encoding="utf-8") as fh:
                assert _footer(fh.read()) == footer


def test_config_without_any_footer():
    # no "footer" anywhere in dashboards.json: no footer line, neither on the web nor locally
    entries = [{"slug": "a", "game": "a", "start": "2020-01-01", "url": "http://a.example/", "name": "A"},
               {"slug": "b", "game": "b", "start": "2020-01-01", "url": "http://b.example/", "name": "B"}]
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "dashboards.json"), "w", encoding="utf-8") as fh:
            json.dump({"dashboards": entries}, fh)
        config = links.load_config(os.path.join(tmp, "dashboards.json"))
        assert config == {"footer": None, "description": None, "banner": None, "analytics": None, "owner": None, "sitemap_extra": [],
                          "dashboards": entries}
        assert links.footer_for(config, "a") is None and links.footer_for(config, "unknown") is None
        root = os.path.join(tmp, "dashboards")
        _make(root, "a", "A", "2020-01-01", "2026-01-01")
        _make(root, "b", "B", "2020-01-01", "2026-01-01")
        js = links.web_overrides("a", os.path.join(root, "a"), config, root)["dashboards.js"].decode("utf-8")
        assert "TOURNEY_FOOTER" not in js and _items(js) == [{"label": "B", "href": "http://b.example/"}]
        links.write_local(os.path.join(root, "a"), root)
        for key in ("a", "b"):
            with open(os.path.join(root, key, "dashboards.js"), encoding="utf-8") as fh:
                assert "TOURNEY_FOOTER" not in fh.read()
        with tempfile.TemporaryDirectory() as other:                     # a folder outside dashboards/
            links.write_local(other, root)
            with open(os.path.join(other, "dashboards.js"), encoding="utf-8") as fh:
                assert fh.read() == "window.TOURNEY_LINKS = [];\n"


DESC = {"en": "[game] statistics from [sources]", "cs": "Statistiky hry [game] z [sources]"}
PAGE = ('<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>T</title>\n')


def test_or_list_like_intl_list_format():
    assert links.or_list([], "en") == "" and links.or_list(["A"], "cs") == "A"
    assert links.or_list(["A", "B"], "en") == "A or B" and links.or_list(["A", "B", "C"], "en") == "A, B, or C"
    assert links.or_list(["A", "B"], "cs") == "A nebo B" and links.or_list(["A", "B", "C"], "cs") == "A, B nebo C"


def test_description_own_beats_global():
    config = {"description": DESC, "dashboards": [{"slug": "a", "description": OWN}, {"slug": "b"},
                                                  {"slug": "c", "description": None}]}
    assert links.description_for(config, "a") == OWN
    assert links.description_for(config, "b") == DESC and links.description_for(config, "unknown") == DESC
    assert links.description_for(config, "c") is None
    assert links.description_for({"description": None, "dashboards": []}, "a") is None


def test_description_meta_with_game_and_sources():
    about = {"name": "Kill Team", "sources": ["BCP", "Shadeglass & co"]}
    page = links.set_description(PAGE, DESC, about)
    assert ('<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '<meta name="description" content="Kill Team statistics from BCP or Shadeglass &amp; co"'
            ' data-cs="Statistiky hry Kill Team z BCP nebo Shadeglass &amp; co"'
            ' data-en="Kill Team statistics from BCP or Shadeglass &amp; co">\n<title>') in page
    assert links.set_description(page, DESC, about) == page                    # replaced, not added twice
    assert 'name="description"' not in links.set_description(page, None, about)   # no description: none in the page
    assert links.set_description(PAGE, None, {}) == PAGE                       # nor anything else without a name
    only_cs = links.set_description(PAGE, {"cs": "Jen [game]"}, about)         # no English: the first language
    assert '<meta name="description" content="Jen Kill Team" data-cs="Jen Kill Team">' in only_cs


def test_title_open_graph_and_canonical():
    about = {"name": "Kill Team & co", "sources": ["BCP"]}
    page = links.set_description(PAGE, DESC, about, "http://kt.example/")
    assert ('<title>Kill Team &amp; co – tournament stats</title>\n'
            '<meta property="og:type" content="website">\n'
            '<meta property="og:title" content="Kill Team &amp; co – tournament stats">\n'
            '<meta property="og:description" content="Kill Team &amp; co statistics from BCP">\n'
            '<meta property="og:url" content="http://kt.example/">\n'
            '<link rel="canonical" href="http://kt.example/">\n') in page
    assert links.set_description(page, DESC, about, "http://kt.example/") == page   # replaced, not added twice
    bare = links.set_description(page, None, about)                  # no description, no URL (a local-only dashboard)
    assert "og:title" in bare and "og:description" not in bare and "og:url" not in bare and "canonical" not in bare
    assert links.url_for({"dashboards": [{"slug": "a", "url": "http://a/"}]}, "a") == "http://a/"
    assert links.url_for({"dashboards": [{"slug": "a"}]}, "a") is None and links.url_for({"dashboards": []}, "b") is None


def test_description_in_local_and_web_index():
    config = {"description": DESC, "dashboards": [
        {"slug": "a", "game": "a", "start": "2020-01-01", "url": "http://a.example/", "name": "A", "description": OWN},
        {"slug": "b", "game": "b", "start": "2020-01-01", "url": "http://b.example/", "name": "B"}]}
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(tmp, "dashboards")
        for key, name in (("a", "Game A"), ("b", "Game B")):
            os.makedirs(os.path.join(root, key))
            links.write_about(os.path.join(root, key), name, "2020-01-01", "2026-01-01", ["X", "Y"])
            with open(os.path.join(root, key, "index.html"), "w", encoding="utf-8") as fh:
                fh.write(PAGE)
        with open(os.path.join(tmp, "dashboards.json"), "w", encoding="utf-8") as fh:
            json.dump(config, fh)
        page = links.web_overrides("b", os.path.join(root, "b"), config, root)["index.html"].decode("utf-8")
        assert 'content="Game B statistics from X or Y" data-cs="Statistiky hry Game B z X nebo Y"' in page
        assert '<link rel="canonical" href="http://b.example/">' in page and "<title>Game B –" in page
        links.write_local(os.path.join(root, "a"), root)
        with open(os.path.join(root, "a", "index.html"), encoding="utf-8") as fh:
            assert '<meta name="description" content="Own line" data-en="Own line">' in fh.read()
        with open(os.path.join(root, "b", "index.html"), encoding="utf-8") as fh:
            assert 'content="Game B statistics from X or Y"' in fh.read()
        with open(os.path.join(root, "a", "index.html"), "w", encoding="utf-8") as fh:
            fh.write(PAGE)                                                     # as generate.write_index leaves it
        links.write_description(os.path.join(root, "a"), root)
        with open(os.path.join(root, "a", "index.html"), encoding="utf-8") as fh:
            text = fh.read()
            assert 'content="Own line"' in text and '<link rel="canonical" href="http://a.example/">' in text


def test_robots_and_sitemap_for_the_web_root():
    config = {"dashboards": [
        {"slug": "a", "remote": "/www/a", "url": "https://stats.example/a/"},
        {"slug": "b", "remote": "/www/bee", "url": "https://stats.example/bee/"},
        {"slug": "c", "remote": "/elsewhere/c", "url": "https://other.example/c/"},   # another web root
        {"slug": "d", "remote": "/www/d"}]}                                            # no public URL
    with tempfile.TemporaryDirectory() as root:
        links.write_about(_mkdir(root, "a"), "Game A", "2020-01-01", "2026-11-27")
        links.write_about(_mkdir(root, "b"), "Game B", "2020-01-01", None)              # no end: no lastmod
        files = links.web_root_files("a", config, root)
        assert files["robots.txt"] == b"User-agent: *\nAllow: /\n\nSitemap: https://stats.example/sitemap.xml\n"
        assert files["sitemap.xml"].decode("utf-8") == (
            '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            '  <url><loc>https://stats.example/a/</loc><lastmod>2026-11-27</lastmod></url>\n'
            '  <url><loc>https://stats.example/bee/</loc></url>\n</urlset>\n')
        assert links.web_root_files("d", config, root) == {} and links.web_root_files("x", config, root) == {}
        assert b"other.example/c/" in links.web_root_files("c", config, root)["sitemap.xml"]


def test_sitemap_extra_pages_stay_in_the_sitemap():
    # agreed with the user (2026-12-01): pages outside Tourney-stats listed in "sitemap_extra" are in every uploaded
    # sitemap of their site (each dashboard upload rewrites it), after the dashboards, once, without <lastmod>
    config = {"sitemap_extra": ["https://stats.example/event/", "https://stats.example/a/", "https://other.example/x/",
                                "https://stats.example/event/"],
              "dashboards": [{"slug": "a", "remote": "/www/a", "url": "https://stats.example/a/"}]}
    with tempfile.TemporaryDirectory() as root:
        sitemap = links.web_root_files("a", config, root)["sitemap.xml"].decode("utf-8")
        assert sitemap.endswith('  <url><loc>https://stats.example/a/</loc></url>\n'
                                '  <url><loc>https://stats.example/event/</loc></url>\n</urlset>\n')
        assert sitemap.count("/a/") == 1 and "other.example" not in sitemap


def test_banner_own_beats_global_and_goes_into_dashboards_js():
    # agreed with the user (2026-12-01): an optional promo strip per dashboard, hidden by app.js after "until"
    banner = {"text": {"en": "Live", "cs": "Živě"}, "url": "https://stats.example/event/", "until": "2026-12-07T00:00:00+01:00"}
    config = {"dashboards": [
        {"slug": "a", "game": "a", "start": "2020-01-01", "url": "http://a.example/", "name": "A", "banner": banner},
        {"slug": "b", "game": "b", "start": "2020-01-01", "url": "http://b.example/", "name": "B"}]}
    assert links.banner_for(config, "a") == banner and links.banner_for(config, "b") is None
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(tmp, "dashboards")
        _make(root, "a", "A", "2020-01-01", "2026-01-01")
        _make(root, "b", "B", "2020-01-01", "2026-01-01")
        js = links.web_overrides("a", os.path.join(root, "a"), config, root)["dashboards.js"].decode("utf-8")
        assert "window.TOURNEY_BANNER = " + json.dumps(banner, ensure_ascii=False) + ";\n" in js
        assert "TOURNEY_BANNER" not in links.web_overrides("b", os.path.join(root, "b"), config, root)["dashboards.js"].decode("utf-8")


def _mkdir(root, key):
    os.makedirs(os.path.join(root, key))
    return os.path.join(root, key)


def test_analytics_tag_only_in_the_uploaded_index():
    config = {"analytics": "G-ABC123", "dashboards": [
        {"slug": "a", "game": "a", "start": "2020-01-01", "url": "http://a.example/"},
        {"slug": "b", "game": "b", "start": "2020-01-01", "url": "http://b.example/", "analytics": None}]}
    assert links.analytics_for(config, "a") == "G-ABC123" and links.analytics_for(config, "b") is None
    page = links.set_analytics("<head>\n<title>T</title>\n</head>\n", "G-ABC123")
    assert page == ('<head>\n<title>T</title>\n'
                    '<script async src="https://www.googletagmanager.com/gtag/js?id=G-ABC123"></script>\n'
                    "<script>window.dataLayer = window.dataLayer || []; function gtag() { dataLayer.push(arguments); }\n"
                    "gtag('js', new Date()); gtag('config', 'G-ABC123');</script>\n</head>\n")
    assert links.set_analytics("<head></head>", None) == "<head></head>"
    assert links.set_analytics("<head></head>", "G-1'); alert(1)//") == "<head></head>"   # not an ID: no tag
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(tmp, "dashboards")
        for key in ("a", "b"):
            folder = _mkdir(root, key)
            links.write_about(folder, key.upper(), "2020-01-01", "2026-01-01")
            with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as fh:
                fh.write(PAGE + "</head>\n")
        with open(os.path.join(tmp, "dashboards.json"), "w", encoding="utf-8") as fh:
            json.dump(config, fh)
        assert b"gtag/js?id=G-ABC123" in links.web_overrides("a", os.path.join(root, "a"), config, root)["index.html"]
        assert b"gtag" not in links.web_overrides("b", os.path.join(root, "b"), config, root)["index.html"]
        links.write_local(os.path.join(root, "a"), root)                   # the local dashboard sends nothing
        with open(os.path.join(root, "a", "index.html"), encoding="utf-8") as fh:
            assert "gtag" not in fh.read()
