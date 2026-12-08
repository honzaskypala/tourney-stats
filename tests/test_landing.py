"""The landing page (landing.py): whole months only, sums over the games, the footer and the drop-down links."""
import datetime as dt
import json
import os
import tempfile

import landing
import links
import publish


def _data(rows):
    return {"events": {"date": [r[0] for r in rows], "country": [r[1] for r in rows], "players": [r[2] for r in rows],
                       "src": [0] * len(rows)},
            "countries": {"CZ": ["Česko", "Czechia", "EU", 10.9]}, "continents": {"EU": ["Evropa", "Europe"]},
            "sources": ["Best Coast Pairings"], "sourcesShort": ["BCP"], "meta": {"game": "Game"}}


def test_only_whole_months_are_counted():
    assert landing.data_end(dt.date(2026, 12, 7)) == dt.date(2026, 11, 30)
    assert landing.data_end(dt.date(2027, 1, 1)) == dt.date(2026, 12, 31)


def test_collect_sums_games_and_countries():
    a = _data([("2026-11-07", "CZ", 8), ("2026-11-14", "CZ", None), ("2026-12-05", "CZ", 20)])
    b = _data([("2025-03-01", "CZ", 4)])
    data = landing.collect([("a", "A", a), ("b", "B", b)], "2026-11-30")
    assert data["meta"] == {"start": "2025-03-01", "end": "2026-11-30"}
    assert data["games"][0]["months"] == {"2026-11": [2, 8, 1]}          # December is not complete
    assert data["games"][0]["geo"]["2026-11"]["CZ"] == [2, 8, 1] and data["games"][1]["geo"]["2025-03"]["CZ"] == [1, 4, 1]
    assert data["sources"] == ["Best Coast Pairings"] and data["sourcesShort"] == ["BCP"]
    assert data["games"][0]["src"] == {"2026-11": [2]}


def test_footer_lists_the_marks_of_all_games_once():
    config = {"footer": {"en": "[marks] © [owner]"}, "owner": "GW Ltd", "dashboards": [
        {"slug": "a", "marks": "GW, Warhammer 40,000"}, {"slug": "b", "marks": "GW, Kill Team"}]}
    assert landing.footer(config, ["a", "b"]) == {"en": "GW, Warhammer 40,000, Kill Team © GW Ltd"}


def test_build_links_the_games_and_adds_the_landing_page_to_their_menu():
    with tempfile.TemporaryDirectory() as base:
        root = os.path.join(base, "dashboards")
        for key in ("a", "b"):
            folder = os.path.join(root, key)
            os.makedirs(folder)
            links.write_about(folder, key.upper(), "2025-01-01", "2026-11-30")
            with open(os.path.join(folder, "index.html"), "w") as fh:
                fh.write('<script src="dashboards.js"></script>')
            with open(os.path.join(folder, "data.js"), "w") as fh:
                fh.write("window.TOURNEY_DATA = %s;\n" % json.dumps(_data([("2026-11-07", "CZ", 8)])))
        landing.build(os.path.join(root, "landing"), root, dt.date(2026, 12, 7))

        def items(key):
            with open(os.path.join(root, key, "dashboards.js"), encoding="utf-8") as fh:
                return json.loads(fh.readline().split(" = ", 1)[1].rstrip().rstrip(";"))
        assert items("landing") == [{"label": "A", "href": "../a/index.html", "key": "a"},
                                    {"label": "B", "href": "../b/index.html", "key": "b"}]
        assert items("a") == [{"label": "Warhammer Statistics", "href": "../landing/index.html", "home": True},
                              {"label": "B", "href": "../b/index.html"}]
        assert [e["key"] for e in links.scan(root)] == ["a", "b"]      # the landing page is not a game


def test_web_pages_link_the_landing_page_in_the_root():
    with tempfile.TemporaryDirectory() as root:
        os.makedirs(os.path.join(root, "a"))
        with open(os.path.join(root, "a", "data.js"), "w", encoding="utf-8") as fh:
            fh.write("window.TOURNEY_DATA = %s;\n" % json.dumps(_data([("2026-11-07", "CZ", 8)])))
        with open(os.path.join(root, "a", "index.html"), "w", encoding="utf-8") as fh:
            fh.write('<title>x</title>\n<script src="dashboards.js"></script>\n')
        links.write_about(os.path.join(root, "a"), "A", "2026-11-07", "2026-11-07")
        out = os.path.join(root, "landing")
        landing.build(out, root, dt.date(2026, 12, 3))
        config = {"home": {"remote": "/www", "url": "https://x.test/"}, "footer": None,
                  "dashboards": [{"slug": "a", "game": "A", "start": "2026-01-01", "remote": "/www/a", "url": "https://x.test/a/"}]}
        web = landing.web_overrides(out, config, root)
        assert b"https://x.test/a/" in web["dashboards.js"]
        assert b'<link rel="canonical" href="https://x.test/">' in web["index.html"]
        assert b"<title>Warhammer Statistics</title>" in web["index.html"]
        dashboard = links.web_overrides("a", os.path.join(root, "a"), config, root)
        assert b'"https://x.test/"' in dashboard["dashboards.js"]
        for files in (web, dashboard):
            assert b"<loc>https://x.test/</loc><lastmod>%s</lastmod>" % dt.date.today().isoformat().encode() in files["sitemap.xml"]
            assert b"<loc>https://x.test/a/</loc>" in files["sitemap.xml"]
    assert publish.web_index('<script src="world.js?v=1"></script>', "") == '<script src="common/world.js?v=1"></script>'
