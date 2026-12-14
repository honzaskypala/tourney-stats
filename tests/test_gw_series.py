"""Formats of the Warhammer Open / UK National Tournament Series from their player packs (games/gw_series.py)."""
import json
import os
import tempfile

import common
import generate
from games import gw_series, gw_worlds

GW = gw_worlds.ORGANIZATION
KT_ESSENTIALS = "System: Warhammer 40,000: Kill Team - Matched Play Missions: Selected from the Approved Ops pack"
KT_PACK = (f"GRAND TOURNAMENT 2026 WARHAMMER OPENS: KILL TEAM GRAND TOURNAMENT 1.0 EVENT ESSENTIALS {KT_ESSENTIALS} "
           "Tools of War : dice 3.1 Kill Team Construction Players should bring one Kill Team. Only Classiﬁed Kill "
           "Teams (as listed in the Approved Ops Tournament Companion) are legal for play.")


def _event(name="Kill Team Grand Tournament - Warhammer Open Atlanta", store=GW, owner="x", city="Atlanta",
           day="2026-11-20", id="e1", description=""):
    return {"id": id, "name": name, "description": description, "gameStore": {"id": store} if store else None,
            "owner": {"id": owner}, "location": {"city": city}, "dates": {"start": day + "T08:00:00Z"}}


def test_series_events():
    for name in ("Kill Team Grand Tournament - Warhammer Open Atlanta", "US Open Austin Warhammer 40,000",
                 "Warhammer 40,000 GT: US Open Tacoma", "Warhammer 40,000 Grand Tournament - Epsom Downs",
                 "Underworlds Grand Clash - Warhammer Open Tacoma",
                 "Warhammer 40,000: Edmonton Open 2026"):
        assert gw_series.is_series(_event(name), set()), name
    for name in ("AoS Doubles: Warhammer Open Dallas", "Warhammer 40,000 Grand Narrative - Warhammer Open",
                 "US Open Kansas City Age of Sigmar Team Tournament", "Combat Patrol US Open Dallas",
                 "US Open Chicago: Warhammer 40,000 Friendly - Pod 1",
                 "Kill Team - 2026 World Championships of Warhammer"):
        assert not gw_series.is_series(_event(name), set()), name


def test_organiser_and_venue():
    assert not gw_series.is_series(_event(city="Nottingham"), set())
    assert not gw_series.is_series(_event(store="aShop", owner="gwStaff"), {"gwStaff"})
    assert gw_series.is_series(_event(store=None, owner="gwStaff"), {"gwStaff"})     # official, organiser not filled
    assert not gw_series.is_series(_event(store=None, owner="somebody"), {"gwStaff"})


def test_parse_player_pack():
    game, section = gw_series.parse(KT_PACK)
    assert game == "kill team" and "Only Classified Kill Teams" in section
    uw = ("GRAND CLASH 2026 EVENT ESSENTIALS System: Warhammer Underworlds Format: Nemesis Format Tools of War")
    assert gw_series.parse(uw)[0] == "warhammer underworlds"
    assert gw_series.parse("WARHAMMER 40,000 DOUBLES " + uw) is None
    assert gw_series.parse("Narrative EVENT ESSENTIALS System: Warhammer 40,000 - Narrative Play Tools of War") is None


OVERVIEW = (b'<a href="https://cvent.me/atl"><img alt="x"></a><p>Warhammer Open Atlanta: November 20-22nd, 2026</p>'
            b'<a href="https://cvent.me/new"><img></a> Warhammer NTS Newcastle, UK: January 31st - February 1st, 2027')


def test_overview_and_matching():
    events = gw_series.listed(OVERVIEW.decode())
    assert [(p, str(a), str(b)) for p, a, b, _ in events] == [("Atlanta", "2026-11-20", "2026-11-22"),
                                                              ("Newcastle", "2027-01-31", "2027-02-01")]
    assert gw_series.page_of(events, _event()) == "https://cvent.me/atl"
    assert gw_series.page_of(events, _event(city="Dallas", name="Grand Tournament")) is None
    assert gw_series.page_of(events, _event(day="2026-07-20")) is None


class _Client:
    """cvent pages and Drive files by address; records what was asked."""

    def __init__(self, answers):
        self.answers, self.asked = answers, []

    def request(self, url, query=None, headers=None, binary=False):
        self.asked.append(url)
        return self.answers.get(url)


def test_stored_once_and_only_when_needed():
    drive = "drive.google.com/file/d/" + "a" * 25
    answers = {gw_series.OVERVIEW: OVERVIEW, gw_series.GENERIC: f'<a href="https://{drive}/view">KT</a>'.encode(),
               gw_series.DRIVE + "/" + "a" * 25: b"%PDF"}
    with tempfile.TemporaryDirectory() as tmp:
        db = common.open_db(os.path.join(tmp, "t.sqlite"))
        client = _Client(answers)
        gw_series.update(db, client, "Kill Team", [_event(store="aShop"), _event(description="Classified only"),
                                                   _event(day="2099-01-01")])
        assert client.asked == []
        key, parsed = os.environ.get("DRIVE_API_KEY"), gw_series.Packs._file
        os.environ["DRIVE_API_KEY"] = "test-key"
        gw_series.Packs._file = lambda self, file_id: gw_series.parse(KT_PACK)
        try:
            gw_series.update(db, client, "Kill Team", [_event(city="Krakow", name="Warhammer Open: Krakow Kill Team")])
            client.asked = []
            gw_series.update(db, client, "Kill Team", [_event(city="Krakow", name="Warhammer Open: Krakow Kill Team")])
            assert client.asked == []
        finally:
            gw_series.Packs._file = parsed
            if key is None:
                del os.environ["DRIVE_API_KEY"]
        row = json.loads(db.execute("SELECT raw FROM event_extra WHERE kind = 'rulespack'").fetchone()[0])
        assert row["generic"] and "Classified" in row["essentials"]
        db.close()


def test_no_pack_before_the_underworlds_2nd_edition():
    with tempfile.TemporaryDirectory() as tmp:
        db = common.open_db(os.path.join(tmp, "t.sqlite"))
        old = _event("Warhammer Underworlds Grand Clash US Open Dallas", day="2024-05-18")
        new = _event("Underworlds Grand Clash - Warhammer Open Dallas", day="2025-05-24")
        assert gw_series._needed(db, "warhammer underworlds", [old, new]) == [new]
        db.close()


def test_generic_pack_is_the_last_resort():
    section = gw_series.parse(KT_PACK)[1]
    rules = generate.Rules(None, None, True, None, None, None)
    event = {"name": "Warhammer Open: Krakow Kill Team", "description": "", "date": "2026-09-11", "results": []}
    for generic in (True, False):
        e = dict(event, rulespack={"essentials": section, "generic": generic})
        assert generate.event_format(e, rules) == ("classified", False)
    # teams that are not Classified tell more than the generic pack, less than the event's own one

    class Never:
        def at(self, team, day):
            return False
    rules = generate.Rules(None, None, True, Never(), None, None)
    results = [{"fname": "Kasrkin"}, {"fname": "Kasrkin"}]
    e = dict(event, results=results, rulespack={"essentials": section, "generic": True})
    assert generate.event_format(e, rules)[0] == "declassified"
    e["rulespack"]["generic"] = False
    assert generate.event_format(e, rules)[0] == "classified"
