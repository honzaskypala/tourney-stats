"""Daily run: a dashboard is generated again only when its data (or code) changed – the data fingerprint."""
import json

import daily
from sources import championshub
from test_sources import database, store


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
