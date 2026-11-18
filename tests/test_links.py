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
    assert text.startswith("window.TOURNEY_LINKS = ") and text.endswith(";\n")
    return json.loads(text[len("window.TOURNEY_LINKS = "):-2])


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
        over = links.web_overrides("a", os.path.join(root, "a"), config, root)
        assert _items(over["dashboards.js"].decode("utf-8")) == [{"label": "B", "href": "http://b.example/"}]
        assert b"?v=0123456789" not in over["index.html"]
        assert links.web_overrides("a", os.path.join(root, "missing"), config, root) == {}
