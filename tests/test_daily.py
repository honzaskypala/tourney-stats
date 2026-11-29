"""Daily run: a dashboard is generated again only when its data (or code) changed – the data fingerprint."""
import json

import daily
from sources import championshub
from test_sources import database, store


def test_fingerprint_host_game():
    # the Spearhead dashboard also uses Spearhead events entered as Age of Sigmar: their data is part of its fingerprint
    db = database()
    for gid, name in (("SH", "Age of Sigmar: Spearhead"), ("A", "Age of Sigmar")):
        db.execute("INSERT INTO games VALUES ('bcp',?,?,?,'')", (gid, name, json.dumps({"id": gid, "name": name})))
    store(db, "bcp", "A1", "A", "2026-11-07", {"name": "AoS Spearhead RTT"})
    spearhead = daily.fingerprint({"game": "spearhead", "start": "2024-07-13"}, db)
    assert "host" in spearhead and "host" not in daily.fingerprint({"game": "Age of Sigmar", "start": "2024-07-13"}, db)
    store(db, "bcp", "A2", "A", "2026-11-08", {"name": "Another"})
    assert daily.fingerprint({"game": "spearhead", "start": "2024-07-13"}, db)["host"] != spearhead["host"]


def test_fingerprint_past_event():
    # an announced event that has taken place since changes the fingerprint even when the stored data did not
    # (generate.py leaves out future events): the day of the newest past event is part of it
    import datetime as dt
    db = database()
    db.execute("INSERT INTO games VALUES ('bcp','W','Warcry',?,'')", (json.dumps({"id": "W", "name": "Warcry"}),))
    store(db, "bcp", "P", "W", "2026-11-07", {"name": "Past"})
    store(db, "bcp", "F", "W", "2026-11-20", {"name": "Announced"})
    found = {"bcp": {"id": "W"}}
    assert daily.newest_past_event(db, found, dt.date(2026, 11, 19)) == "2026-11-07"
    assert daily.newest_past_event(db, found, dt.date(2026, 11, 20)) == "2026-11-20"
    assert daily.newest_past_event(db, {}, dt.date(2026, 11, 20)) is None
    assert daily.fingerprint({"game": "Warcry", "start": "2019-01-01"}, db)["past"] == "2026-11-20"


def test_data_hash():
    db = database()
    store(db, "bcp", "B1", "uw", "2026-11-07", {"name": "Danger World"}, {"players": [1, 2]},
          pairings=[{"round": 1}])
    store(db, "bcp", "B2", "uw", "2026-11-08", {"name": "Grand Clash"})
    store(db, "bcp", "K1", "kt", "2026-11-08", {"name": "Kill Team RTT"})
    store(db, "championshub", "C1", "wh_uw", "2026-11-07", {"name": "Krasnale"}, {"submission": {}})
    found = {"bcp": {"id": "uw"}, "championshub": {"id": "wh_uw"}}
    before = daily.data_hash(db, found)

    def after(sql, *args):
        db.execute(sql, args)
        return daily.data_hash(db, found)

    # downloaded again with the same content: no change (fetched_at is not part of the data)
    assert after("UPDATE events SET fetched_at = '2026-11-12T04:00:00Z'") == before
    assert after("UPDATE event_details SET fetched_at = '2026-11-12T04:00:00Z'") == before
    # another game changed: no change for this one
    assert after("UPDATE events SET raw = '{}' WHERE id = 'K1'") == before
    # an organiser added something – an event, its details, its pairings – or a new event appeared
    for sql in ("UPDATE events SET raw = '{\"name\": \"Danger World!\"}' WHERE id = 'B1'",
                "UPDATE event_details SET raw = '{\"players\": [1, 2, 3]}' WHERE event_id = 'B1'",
                "UPDATE event_extra SET raw = '[{\"round\": 2}]' WHERE event_id = 'B1'",
                "UPDATE events SET version = 'v2' WHERE id = 'C1'"):
        db.execute("SAVEPOINT s")
        assert after(sql) != before, sql
        db.execute("ROLLBACK TO s")
        db.execute("RELEASE s")
    assert daily.data_hash(db, found) == before
    store(db, "bcp", "B3", "uw", "2026-11-09", {"name": "New"})
    assert daily.data_hash(db, found) != before


def test_crawl_start():
    import datetime as dt
    db = database()
    found = {"bcp": {"id": "uw"}, "championshub": {"id": "wh_uw"}}
    today = dt.date(2026, 11, 17)

    def start(floor="2024-01-01"):
        return daily.crawl_start(db, found, floor, 7, today)

    assert start() == "2024-01-01"                      # nothing stored: the dashboard's start
    store(db, "bcp", "B1", "uw", "2026-11-01", {"name": "A"})
    store(db, "championshub", "C1", "wh_uw", "2026-10-20", {"name": "B"})
    store(db, "bcp", "K1", "kt", "2026-11-10", {"name": "another game"})
    assert start() == "2026-10-25"                      # newest of this game (all its sources) - 7 days
    store(db, "bcp", "B2", "uw", "2026-12-05", {"name": "announced"})
    assert start() == "2026-10-25"                      # future events are ignored
    store(db, "bcp", "B3", "uw", "2026-11-17T00:00:00.000Z", {"name": "today"})
    assert start() == "2026-11-10"                      # an event of today counts
    assert start("2026-11-14") == "2026-11-14"          # never before the dashboard's start


def test_changed_parts():
    import os
    import tempfile
    tmp = tempfile.mkdtemp()
    old_dir = daily.STATE_DIR
    daily.STATE_DIR = tmp
    try:
        out = os.path.join(tmp, "dash")
        parts = {"data": "a", "code": "b"}
        assert daily.changed_parts("x", parts, out) == ["first run"]
        with open(os.path.join(tmp, "x.json"), "w") as fh:
            json.dump({"parts": parts}, fh)
        assert daily.changed_parts("x", parts, out) == ["no dashboard"]
        os.makedirs(out)
        open(os.path.join(out, "index.html"), "w").close()
        assert daily.changed_parts("x", parts, out) == []
        assert daily.changed_parts("x", dict(parts, code="c"), out) == ["code"]
    finally:
        daily.STATE_DIR = old_dir


def test_championshub_stable_admins():
    # the API returns the event's admins in any order (seen on "Krasnale, skaveni, wykolejeńcy", 2026-11-07)
    a = {"name": "Krasnale", "admins": [{"id": "10ac", "displayName": "Viktor"}, {"id": "013f", "displayName": "pjaras"}]}
    b = dict(a, admins=list(reversed(a["admins"])))
    assert json.dumps(championshub._stable(a)) == json.dumps(championshub._stable(b))
    assert championshub._stable({"name": "no admins"}) == {"name": "no admins"}


def _run_pipeline(games, crawl_fails=()):
    # fake crawl/build with short sleeps; records (what, item, start, end)
    import threading
    import time
    log, lock = [], threading.Lock()

    def step(what, item, seconds):
        start = time.time()
        time.sleep(seconds)
        with lock:
            log.append((what, item, start, time.time()))

    def crawl(item, relay):
        relay.say("crawling " + str(item))
        step("crawl", item, 0.05)
        if item in crawl_fails:
            raise RuntimeError("source down")
        return "data " + str(item)

    got = {}

    def build(item, crawled):
        got[item] = crawled
        step("build", item, 0.2)
        return item

    items = list(range(len(games)))
    assert daily.pipeline(items, crawl, build, daily.crawl_waits(games)) == items
    return log, got


def _overlap(a, b):
    return a[2] < b[3] and b[2] < a[3]


def test_pipeline_order():
    # the next dashboards are crawled while the previous one is generated; never two crawls or two builds at once
    games = [({"underworlds"}, "underworlds"), ({"kill team"}, "kill team"), ({"age of sigmar"}, "age of sigmar"),
             ({"spearhead", "age of sigmar"}, "spearhead")]
    log, got = _run_pipeline(games)
    crawls = [e for e in log if e[0] == "crawl"]
    builds = [e for e in log if e[0] == "build"]
    assert [e[1] for e in crawls] == [0, 1, 2, 3] and [e[1] for e in builds] == [0, 1, 2, 3]
    for steps in (crawls, builds):
        assert not any(_overlap(a, b) for a in steps for b in steps if a is not b)
    assert all(builds[i][2] >= crawls[i][3] for i in range(4))       # a build only after its own crawl
    assert _overlap(crawls[1], builds[0])                             # crawl #2 runs beside build #1
    assert got == {i: "data " + str(i) for i in range(4)}


def test_pipeline_same_game_waits():
    # a crawl of a game an earlier dashboard reads waits until that dashboard is generated
    assert daily.crawl_waits([({"underworlds"}, "underworlds"), ({"kill team"}, "kill team"),
                              ({"underworlds"}, "underworlds")]) == [[], [], [0]]
    assert daily.crawl_waits([({"age of sigmar"}, "age of sigmar"), ({"spearhead", "age of sigmar"}, "spearhead")]) \
        == [[], []]
    assert daily.crawl_waits([({"spearhead", "age of sigmar"}, "spearhead"), ({"age of sigmar"}, "age of sigmar")]) \
        == [[], [0]]
    log, _ = _run_pipeline([({"a"}, "a"), ({"a"}, "a")])
    crawl2 = next(e for e in log if e[:2] == ("crawl", 1))
    build1 = next(e for e in log if e[:2] == ("build", 0))
    assert crawl2[2] >= build1[3]


def test_pipeline_crawl_fails():
    # a crawl that raised: its dashboard is still built (on the data already stored), nothing hangs
    import contextlib
    import io
    with contextlib.redirect_stderr(io.StringIO()) as err:      # the traceback goes to the daily log
        _, got = _run_pipeline([({"a"}, "a"), ({"b"}, "b")], crawl_fails=(0,))
    assert "source down" in err.getvalue()
    assert got == {0: None, 1: "data 1"}


def test_pipeline_build_fails():
    # a build that raised (e.g. "database is locked", lftp missing): the next dashboards are still built
    import contextlib
    import io

    def build(item, crawled):
        if item == 0:
            raise OSError("database is locked")
        return True

    with contextlib.redirect_stderr(io.StringIO()) as err:
        got = daily.pipeline([0, 1], lambda item, relay: True, build, [[], []])
    assert "database is locked" in err.getvalue()
    assert got == [False, True]


def test_relay():
    # a crawl's output is kept until its dashboard's turn comes, then shown in order and passed straight through
    import contextlib
    import io
    out, console = io.BytesIO(), io.StringIO()
    relay = daily.Relay(out)
    with contextlib.redirect_stdout(console):
        relay.say("since")
        relay.write(b"crawler 1\n")
        relay.write(b"crawler 2\n")
        assert console.getvalue() == "" and out.getvalue() == b""
        relay.go_live()
        assert console.getvalue() == "since\n" and out.getvalue() == b"crawler 1\ncrawler 2\n"
        relay.write(b"crawler 3\n")
        relay.say("peak")
    assert out.getvalue() == b"crawler 1\ncrawler 2\ncrawler 3\n" and console.getvalue() == "since\npeak\n"


def test_pipeline_live_when_previous_built():
    # the first crawl prints at once; a later one as soon as the previous dashboard is built, not after its end
    import time
    live = {}

    def crawl(item, relay):
        live[item, "start"] = relay._live
        time.sleep(0.4 if item else 0.05)
        live[item, "end"] = relay._live
        return True

    daily.pipeline([0, 1], crawl, lambda item, crawled: time.sleep(0.1), [[], []])
    # (0, "start") may come before this thread's go_live – what was held is shown at once then
    assert (live[0, "end"], live[1, "start"], live[1, "end"]) == (True, False, True)
