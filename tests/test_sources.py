"""Sources: raw data → normalised events (W/D/L without byes and mirrors, placings, towns), on an in-memory database."""
import base64
import json
import os
import sqlite3
import tempfile
import time
import urllib.error

import common
from sources import bcp, championshub, newrecruit, shadeglass


def database():
    db = sqlite3.connect(":memory:")
    db.executescript(common.SCHEMA)
    return db


def store(db, source, event_id, game_id, start, event, details=None, **extra):
    db.execute("INSERT INTO events VALUES (?,?,?,?,?,?,'')", (source, event_id, game_id, start, "v", json.dumps(event)))
    if details is not None:
        db.execute("INSERT INTO event_details VALUES (?,?,?,?,'')", (source, event_id, "v", json.dumps(details)))
    for kind, raw in extra.items():
        db.execute("INSERT INTO event_extra VALUES (?,?,?,?,?,'')", (source, event_id, kind, "v", json.dumps(raw)))


def wtl(r):
    return (r["w"], r["t"], r["l"], r["mirrors"])


# ---------------------------------------------------------------- Best Coast Pairings

def bcp_player(pid, faction, placing, **kw):
    return dict({"id": pid, "placing": placing, "faction": {"name": "Sub " + faction, "parentFaction": {"name": faction}}}, **kw)


def test_bcp_pairings():
    db = database()
    players = [bcp_player("p1", "Orks", 1, listId="L1"), bcp_player("p2", "Necrons", 3),
               bcp_player("p3", "Kasrkin", 2, dropped=True), bcp_player("p4", "Kasrkin", 4)]
    pairs = [{"round": 1, "p1": "p1", "p2": "p2", "r1": 2, "r2": 0},
             {"round": 1, "p1": "p3", "p2": "p4", "r1": 2, "r2": 0},      # mirror: left out of W/D/L
             {"round": 2, "p1": "p1", "p2": None, "r1": 2, "r2": None},   # bye: left out
             {"round": 2, "p1": "p3", "p2": "p2", "r1": 1, "r2": 1},      # draw
             {"round": 3, "p1": "p1", "p2": "p4", "r1": None, "r2": None}]   # not played
    event = {"id": "E1", "name": " BCP GT ", "dates": {"start": "2025-06-01T09:00:00Z", "end": "2025-06-02T18:00:00Z"},
             "location": {"city": "", "country": "UK", "formatted_address": "Unit 3, Addlestone KT15 2GB, UK",
                          "zip": "KT15 2GB", "point": {"latitude": 51.37, "longitude": -0.49}},
             "status": {"currentRound": 3, "ended": False}, "playerCounts": {"total": 9}, "gameSystem": {"id": "G"}}
    store(db, "bcp", "E1", "G", "2025-06-01T09:00:00Z", event, {"active": players}, pairings=pairs,
          lists={"L1": {"text": "BA+CC", "type": "text"}})
    [e] = bcp.SOURCE.load(db, {"id": "G", "name": "Kill Team"}, "2025-06-01", "2025-06-01")
    assert (e["name"], e["date"], e["end"], e["city"], e["players"]) == ("BCP GT", "2025-06-01", "2025-06-02", "Addlestone", 4), e
    assert e["rounds_hint"] == 2              # round 3 is current and the event has not ended
    r = {x["placing"]: x for x in e["results"]}
    assert r[1]["fname"] == "Orks" and wtl(r[1]) == (1, 0, 0, 0) and r[1]["opp"] == [("necrons", "w")]
    assert wtl(r[2]) == (0, 1, 0, 1) and r[2]["dropped"]
    assert wtl(r[3]) == (0, 1, 1, 0) and wtl(r[4]) == (0, 0, 0, 1)
    assert r[1]["decklist"] == {"text": "BA+CC"} and r[2]["decklist"] is None
    assert all(x["field"] == 4 for x in e["results"])
    # per-game opponents only for Kill Team (Classified statistics): other games do not need them
    [e] = bcp.SOURCE.load(db, {"id": "G", "name": "Age of Sigmar"}, "2025-06-01", "2025-06-01")
    assert all(x["opp"] is None for x in e["results"]) and wtl(e["results"][0]) == (1, 0, 0, 0)


def test_bcp_automatic_placings_without_games():
    # BCP "asdfa" (Warcry, 2026-09-04): 2 players placed 1st and 2nd by BCP itself, round 1 of 3, no game played,
    # all scores 0 – no standings, so the generator drops it as "fewer than 2 rounds played"
    zero = [{"name": "Wins", "value": 0}]
    event = {"id": "E1", "name": "asdfa", "dates": {"start": "2026-09-04T14:00:00Z"}, "location": {},
             "status": {"currentRound": 1, "ended": False}, "gameSystem": {"id": "G"}}

    def load(**kw):
        db = database()
        players = [bcp_player("p1", "Orks", 1, metrics=zero, games=[], **kw), bcp_player("p2", "Necrons", 2, metrics=zero, games=[])]
        store(db, "bcp", "E1", "G", "2026-09-04T14:00:00Z", event, {"active": players})
        [e] = bcp.SOURCE.load(db, {"id": "G", "name": "Warcry"}, "2026-09-04", "2026-09-04")
        return sorted(r["placing"] for r in e["results"])

    assert load() == [0, 0]
    assert load(manualPlacing=True) == [1, 2]                          # set by hand: final standings only, kept
    assert load(total_metrics=[{"name": "Wins", "value": 2}]) == [1, 2]   # a score entered


def test_bcp_40k_own_faction():
    # Warhammer 40,000: BCP's parent faction is only a group ("Space Marines (Astartes)" for Dark Angels and Blood
    # Angels, "Imperium", "Chaos") – the player's own faction counts, so this game is no mirror match
    db = database()
    players = [{"id": "a", "placing": 1, "faction": {"name": "Dark Angels", "parentFaction": {"name": "Space Marines (Astartes)"}}},
               {"id": "b", "placing": 2, "faction": {"name": "Blood Angels", "parentFaction": {"name": "Space Marines (Astartes)"}}},
               {"id": "c", "placing": 3, "faction": {"name": "Orks"}},
               {"id": "d", "placing": 4, "faction": {"name": "Chaos", "parentFaction": {"name": "Chaos"}}}]   # only the group
    pairs = [{"round": 1, "p1": "a", "p2": "b", "r1": 2, "r2": 0}, {"round": 2, "p1": "a", "p2": "c", "r1": 2, "r2": 0}]
    event = {"id": "E4", "name": "40k RTT", "dates": {"start": "2026-07-04T09:00:00Z"}, "location": {"country": "US"},
             "status": {"currentRound": 2, "ended": True}, "playerCounts": {"total": 3}}
    store(db, "bcp", "E4", "G", "2026-07-04T09:00:00Z", event, {"active": players}, pairings=pairs)
    [e] = bcp.SOURCE.load(db, {"id": "G", "name": "Warhammer 40,000"}, "2026-07-04", "2026-07-04")
    r = {x["placing"]: x for x in e["results"]}
    assert (r[1]["fname"], r[2]["fname"], r[3]["fname"], r[4]["fname"]) == ("Dark Angels", "Blood Angels", "Orks", "")
    assert wtl(r[1]) == (2, 0, 0, 0) and wtl(r[2]) == (0, 0, 1, 0)
    # other games keep the parent faction (there it is the faction, the own name a sub-faction)
    [e] = bcp.SOURCE.load(db, {"id": "G", "name": "Age of Sigmar"}, "2026-07-04", "2026-07-04")
    r = {x["placing"]: x for x in e["results"]}
    assert r[1]["fname"] == "Space Marines (Astartes)" and wtl(r[1]) == (1, 0, 0, 1)


def test_bcp_subfaction_in_name():
    # BCP Age of Sigmar 3rd edition (2022–2024): the sub-faction in the name, no parent – "Barak-Nar" and
    # "Barak-Zon" are both Kharadron Overlords (the similarity merge used to join one skyport into another)
    db = database()
    players = [{"id": "a", "placing": 1, "faction": {"name": "Kharadron Overlords: Barak-Nar"}},
               {"id": "b", "placing": 2, "faction": {"name": "Kharadron Overlords: Barak-Zon"}},
               {"id": "c", "placing": 3, "faction": {"name": "Sons of Behemat: Taker Tribe"}},
               {"id": "d", "placing": 4, "faction": {"name": "Seraphon"}}]
    pairs = [{"round": 1, "p1": "a", "p2": "b", "r1": 2, "r2": 0}, {"round": 1, "p1": "c", "p2": "d", "r1": 2, "r2": 0},
             {"round": 2, "p1": "a", "p2": "c", "r1": 2, "r2": 0}]
    event = {"id": "E5", "name": "AoS RTT", "dates": {"start": "2023-05-06T09:00:00Z"}, "location": {"country": "US"},
             "status": {"currentRound": 2, "ended": True}, "playerCounts": {"total": 4}}
    store(db, "bcp", "E5", "G", "2023-05-06T09:00:00Z", event, {"active": players}, pairings=pairs)
    [e] = bcp.SOURCE.load(db, {"id": "G", "name": "Age of Sigmar"}, "2023-05-06", "2023-05-06")
    r = {x["placing"]: x for x in e["results"]}
    assert [r[i]["fname"] for i in (1, 2, 3, 4)] == ["Kharadron Overlords", "Kharadron Overlords", "Sons of Behemat", "Seraphon"]
    assert wtl(r[1]) == (1, 0, 0, 1) and wtl(r[2]) == (0, 0, 0, 1)    # Barak-Nar vs Barak-Zon is a mirror match


def test_bcp_spearhead_armies():
    # BCP "Age of Sigmar: Spearhead": the faction is the Spearhead army, with no parent faction – kept whole
    db = database()
    players = [{"id": "a", "placing": 1, "faction": {"name": "Skaven: Crixxit's Kill-Pack"}},
               {"id": "b", "placing": 2, "faction": {"name": "Skaven: Gnawfeast Clawpack"}}]
    event = {"id": "S1", "name": "Spearhead RTT", "dates": {"start": "2025-05-06T09:00:00Z"}, "location": {"country": "US"},
             "status": {"currentRound": 3, "ended": True}, "playerCounts": {"total": 2}}
    store(db, "bcp", "S1", "SH", "2025-05-06T09:00:00Z", event, {"active": players})
    [e] = bcp.SOURCE.load(db, {"id": "SH", "name": "Age of Sigmar: Spearhead"}, "2025-05-06", "2025-05-06")
    assert [r["fname"] for r in e["results"]] == ["Skaven – Crixxit’s Kill-Pack", "Skaven – Gnawfeast Clawpack"]
    assert len({r["fkey"] for r in e["results"]}) == 2


def test_bcp_middle_earth_alignment_is_no_faction():
    # BCP "Middle Earth": only "Good" / "Evil" – no faction, and Good vs Good is not a mirror (the game counts)
    db = database()
    players = [{"id": "a", "placing": 1, "faction": {"name": "Good"}}, {"id": "b", "placing": 2, "faction": {"name": "Good"}}]
    pairs = [{"round": 1, "p1": "a", "p2": "b", "r1": 2, "r2": 0}]
    event = {"id": "M1", "name": "MESBG RTT", "dates": {"start": "2025-05-06T09:00:00Z"}, "location": {"country": "US"},
             "status": {"currentRound": 1, "ended": True}, "playerCounts": {"total": 2}}
    store(db, "bcp", "M1", "ME", "2025-05-06T09:00:00Z", event, {"active": players}, pairings=pairs)
    [e] = bcp.SOURCE.load(db, {"id": "ME", "name": "Middle Earth"}, "2025-05-06", "2025-05-06")
    assert [(r["fname"], r["fkey"]) for r in e["results"]] == [("", None), ("", None)]
    assert e["alignment_only"]          # counted as "alignmentOnly" in the footer's faction exclusions
    assert wtl(e["results"][0]) == (1, 0, 0, 0)


def test_bcp_crawl_skips_server_error():
    """An event the server keeps failing on (HTTP 500 after all retries) is skipped with a warning, not stored
    (the next run tries again), and the crawl goes on with the other events."""
    class Client:
        delay = 0

        def request(self, url, *, query=None, **kw):
            if url.endswith("/v2/events"):
                return {"data": [{"id": i, "name": i, "gameSystem": {"id": "G"}, "updated_at": "v",
                                  "dates": {"start": "2025-06-01T09:00:00Z"}} for i in ("BAD", "OK")]}
            if url.endswith("/BAD/players") or (query or {}).get("eventId") == "BAD":
                raise common.ServerError("Server is not responding: " + url)
            return {"data": []}

    import contextlib
    import io
    db, err = database(), io.StringIO()
    with contextlib.redirect_stderr(err):
        bcp.SOURCE.crawl(db, Client(), {"id": "G", "name": "Necromunda"}, common.parse_date("2025-06-01"),
                         common.parse_date("2025-06-01"), False)
    assert [r[0] for r in db.execute("SELECT event_id FROM event_details")] == ["OK"]
    assert [r[0] for r in db.execute("SELECT event_id FROM event_extra")] == ["OK"]
    assert err.getvalue().count("WARNING: [Best Coast Pairings] skipped BAD") == 2, err.getvalue()


def test_bcp_lists_skip_server_error():
    """An army list BCP keeps failing on (HTTP 500 after all retries, or e.g. 410 for a deleted list) is skipped with a
    warning, not stored (the next run tries again); the other lists are downloaded. A token exchange that keeps
    failing makes the lists unavailable (a warning), not the BCP crawl failed."""
    import contextlib
    import io

    class Client:
        delay = 0

        def __init__(self, token_down=False):
            self.token_down = token_down

        def request(self, url, **kw):
            if url.endswith("/oauth/token"):
                if self.token_down:
                    raise common.ServerError("Server is not responding: " + url)
                return {"accessToken": "A"}
            if url.endswith("/BAD"):
                raise common.ServerError("Server is not responding: " + url)
            if url.endswith("/GONE"):
                raise urllib.error.HTTPError(url, 410, "Gone", {}, None)
            return {"armyListText": "list " + url.rsplit("/", 1)[1]}

    old = os.environ.get("BCP_TOKEN")
    os.environ["BCP_TOKEN"] = "R"
    try:
        db, err = database(), io.StringIO()
        store(db, "bcp", "E1", "uw", "2025-06-01", {"name": "E1"},
              {"active": [{"listId": "L1"}, {"listId": "BAD"}, {"listId": "GONE"}, {"listId": "L2"}]})
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            bcp.SOURCE._crawl_lists(db, Client(), [{"id": "E1"}], False)
        lists = json.loads(db.execute("SELECT raw FROM event_extra WHERE kind = 'lists'").fetchone()[0])
        assert sorted(lists) == ["L1", "L2"]
        assert "skipped list BAD of event E1" in err.getvalue() and "skipped list GONE" in err.getvalue()
        try:
            bcp.SOURCE._access_token(Client(token_down=True))
            assert False, "ListsUnavailable expected"
        except bcp.ListsUnavailable:
            pass
    finally:
        if old is None:
            del os.environ["BCP_TOKEN"]
        else:
            os.environ["BCP_TOKEN"] = old


class SkipClient:
    """Fake API of New Recruit, ChampionsHub and Shadeglass: two events, "BAD" fails after all retries."""
    delay = 0

    def request(self, url, *, body=None, **kw):
        params = (body or {}).get("params") or []
        if "BAD" in url or "BAD" in params or (body or {}).get("EntityGuid") == "BAD":
            raise common.ServerError("Server is not responding: " + url)
        if "m=tournamentList" in url:      # New Recruit: one page of events, then an empty one
            return [{"_id": i, "name": i, "start": "2025-06-01T09:00:00Z"} for i in ("BAD", "OK")] if params[3] == 1 else []
        if url.endswith("event-management/list"):
            return {"data": [{"id": i, "name": i, "startsAt": "2025-06-01T09:00:00Z", "country": "PL"}
                             for i in ("BAD", "OK")], "hasMore": False}
        if url.endswith("ApiTournament/List"):
            return [{"EntityGuid": i, "Name": i, "StartDate": "2025-06-01T09:00:00", "Status": shadeglass.FINISHED}
                    for i in ("BAD", "OK")]
        return {} if "m=" in url or "championshub" in url else []


def test_crawl_skips_server_error():
    """New Recruit, ChampionsHub and Shadeglass like BCP: an event the server keeps failing on is skipped with a
    warning, not stored (the next run tries again), and the crawl goes on with the other events."""
    import contextlib
    import io
    day = common.parse_date("2025-06-01")
    for src, game in ((newrecruit.SOURCE, {"id": "g", "name": "Necromunda", "systems": [{"id": 1, "name": "N"}]}),
                      (championshub.SOURCE, {"id": "wh40k", "name": "Warhammer 40,000"}),
                      (shadeglass.SOURCE, shadeglass.GAME)):
        db, err = database(), io.StringIO()
        old = os.environ.get("SHADEGLASS_TOKEN")
        os.environ["SHADEGLASS_TOKEN"] = "T"       # Shadeglass: a token whose expiry cannot be read is used as is
        try:
            with contextlib.redirect_stderr(err):
                src.crawl(db, SkipClient(), game, day, day, False)
        finally:
            if old is None:
                del os.environ["SHADEGLASS_TOKEN"]
            else:
                os.environ["SHADEGLASS_TOKEN"] = old
        assert [r[0] for r in db.execute("SELECT event_id FROM event_details")] == ["OK"], src.key
        assert err.getvalue().count(f"WARNING: [{src.label}] skipped BAD") == 1, err.getvalue()


def test_spearhead_army_names():
    # always "<AoS faction> – <Spearhead army>" (agreed with the user), whatever BCP's separator
    for raw, name in (("Skaven: Crixxit's Kill-Pack", "Skaven – Crixxit’s Kill-Pack"),
                      ("Ossiarch Bonereapers; Mortisan Elite", "Ossiarch Bonereapers – Mortisan Elite"),
                      ("Blades of Khorne – Fangs of the Blood God", "Blades of Khorne – Fangs of the Blood God"),
                      ("Khazalite Hold - Drakkblud's Clanguard", "Khazalite Hold – Drakkblud’s Clanguard"),
                      ("Orruk warclans: Swampskulka Gang", "Orruk Warclans – Swampskulka Gang"),
                      ("Lumineth Realm-Lords: Hurakan Vanguard", "Lumineth Realm-Lords – Hurakan Vanguard"),
                      ("Kavalos Vanguard", "Ossiarch Bonereapers – Kavalos Vanguard"),       # BCP without the faction
                      ("Zenestra's Zealots", "Cities of Sigmar – Zenestra’s Zealots"),
                      ("Helsmiths of Hashut", "Helsmiths of Hashut – Helforge Host"),        # its only army
                      ("Skaven", ""), ("", "")):                                              # a bare AoS faction: no army
        assert common.spearhead_army(raw) == name, raw


def test_load_only():
    # `only`: events whose names fail the test are left out (the Spearhead dashboard reads Age of Sigmar data)
    db = database()
    for i, name in enumerate(("AoS Spearhead RTT", "AoS 2000 GT")):
        store(db, "bcp", "B%d" % i, "A", "2025-06-01T09:00:00Z", {"id": "B%d" % i, "name": name,
              "dates": {"start": "2025-06-01T09:00:00Z"}, "location": {}, "playerCounts": {"total": 8}})
        store(db, "championshub", "C%d" % i, "aos", "2025-06-01T09:00:00.000Z",
              {"id": "C%d" % i, "name": name, "startsAt": "2025-06-01T09:00:00.000Z", "country": "PL", "type": "TOURNAMENT"})
        store(db, "newrecruit", "N%d" % i, "age-of-sigmar", "2025-06-01T09:00:00Z",
              {"_id": "N%d" % i, "name": name, "start": "2025-06-01T09:00:00Z"})
    only = lambda name: "Spearhead" in name     # noqa: E731
    for src, game in ((bcp, {"id": "A", "name": "Age of Sigmar"}), (championshub, {"id": "aos"}),
                      (newrecruit, {"id": "age-of-sigmar"})):
        assert len(list(src.SOURCE.load(db, game, "2025-06-01", "2025-06-01"))) == 2, src
        assert [e["name"] for e in src.SOURCE.load(db, game, "2025-06-01", "2025-06-01", only=only)] == ["AoS Spearhead RTT"], src


def test_bcp_without_pairings_and_town_from_region():
    db = database()
    games = [{"gameResult": 2}, {"gameResult": 1}, {"gameResult": 0}, {"gameResult": 2}]
    event = {"id": "E2", "name": "Praha", "dates": {"start": "2025-06-01T09:00:00Z"},
             "location": {"country": "Czechia", "state": "Hlavní město Praha", "formatted_address": "Vinohrady, Praha 2, Czechia"},
             "status": {"currentRound": 4, "ended": True}, "playerCounts": {"total": 2}}
    store(db, "bcp", "E2", "G", "2025-06-01T09:00:00Z", event, {"active": [bcp_player("a", "Orks", 1, total_games=games)]})
    store(db, "bcp", "E3", "G", "2025-06-01T09:00:00Z", dict(event, id="E3"))      # details not downloaded
    # the town field names a Prague district (Warhammer 40,000, GoldenAxe): the city region wins
    store(db, "bcp", "E4", "G", "2025-06-01T09:00:00Z", dict(event, id="E4", location=dict(event["location"], city="Praha 14")))
    e2, e3, e4 = bcp.SOURCE.load(db, {"id": "G"}, "2025-06-01", "2025-06-01")
    assert e4["city"] == "Praha"
    assert wtl(e2["results"][0]) == (2, 1, 1, 0) and e2["results"][0]["opp"] is None
    assert e2["city"] == "Praha" and e2["rounds_hint"] == 4
    assert not e3["fetched"] and e3["players"] == 2 and e3["results"] == []


# ---------------------------------------------------------------- Shadeglass

SG_GAME = {"id": "wh_uw", "factions": [{"Code": "SC", "Name": "Steelheart's Champions"}, {"Code": "MF", "Name": "Magore's Fiends"}],
           "decks": [{"EntityGuid": "g1", "Name": "Blazing Assault"}, {"EntityGuid": "g2", "Name": "Reckless Fury"}]}


def sg_details(tie_breaker):
    return {"TieBreaker": tie_breaker, "NumberGamesInRound": 1, "Players": [
        {"uid": "a", "name": "A", "band": "SC", "points": 6, "oponentsPoints": 3, "glory": 10, "DeckA": "g1", "DeckB": "g2"},
        {"uid": "b", "name": "B", "band": "SC", "points": 6, "oponentsPoints": 9, "glory": 2},
        {"uid": "c", "name": "C", "band": "Unknown", "points": 3, "dnf": True, "deckUrl": "https://udb/x"},
        {"uid": "d", "name": "D", "band": "MF", "points": 0}],
        "Rounds": [{"pairs": [{"A": "a", "B": "b", "Winner1": "A"},           # mirror (same warband)
                              {"A": "c", "B": "d", "Winner1": "R"},           # draw
                              {"A": "d", "B": None, "Winner1": "A"}]},        # bye: not a game
                   {"pairs": [{"A": "a", "B": "d", "Winner1": "A"}, {"A": "b", "B": "c", "Winner1": "B"},
                              {"A": "a", "B": "c", "Winner1": None}]}]}       # not played


def test_shadeglass():
    db = database()
    event = {"EntityGuid": "S1", "Name": "SG", "StartDate": "2025-06-01T00:00:00", "Status": 3, "City": "Polska - Kraków", "PlayFormat": 6}
    store(db, "shadeglass", "S1", "wh_uw", "2025-06-01T00:00:00", event, sg_details(2))
    store(db, "shadeglass", "S2", "wh_uw", "2025-06-01T00:00:00", dict(event, EntityGuid="S2", City="Vassal - Online", PlayFormat=1),
          sg_details(1))
    store(db, "shadeglass", "S3", "wh_uw", "2025-06-01T00:00:00", dict(event, EntityGuid="S3", Status=2))   # not finished
    s1, s2 = shadeglass.SOURCE.load(db, SG_GAME, "2025-06-01", "2025-06-01")
    # ranked by points, then the tie-breaker: 2 = opponents' points (B before A), otherwise glory (A before B)
    assert [r["placing"] for r in s1["results"]] == [1, 2, 3, 4]
    assert [r["fname"] for r in s1["results"]][:2] == ["Steelheart's Champions"] * 2
    b, a, c, d = s1["results"]
    assert wtl(a) == (1, 0, 0, 1) and wtl(b) == (0, 0, 1, 1) and wtl(c) == (1, 1, 0, 0) and wtl(d) == (0, 1, 1, 0)
    assert c["fname"] == "" and c["fkey"] is None and c["dropped"]          # "Unknown" = no warband
    assert a["decklist"] == {"decks": ["Blazing Assault", "Reckless Fury"], "text": ""}
    assert c["decklist"] == {"decks": [], "text": "https://udb/x"} and d["decklist"] is None
    assert (s1["raw_country"], s1["city"], s1["online"], s1["format_hint"]) == ("Polska", "Kraków", False, "Nemesis")
    assert [r["fname"][:1] for r in s2["results"]] == ["S", "S", "", "M"]   # glory: A (10) before B (2)
    assert s2["results"][0]["w"] == 1 and s2["online"] and s2["raw_country"] is None
    assert (s2["format_hint"], s2["format_fallback"]) == (None, "Championship")


def sg_jwt(exp):
    part = base64.urlsafe_b64encode(json.dumps({"exp": exp}).encode()).decode().rstrip("=")
    return "h." + part + ".s"


class SgClient:
    """Fake Shadeglass API: accepts only `valid` tokens, logs in to `new_token` with the right password."""

    delay = 0

    def __init__(self, valid, new_token="NEW", password="pw", empty_list=False):
        self.valid, self.new_token, self.password, self.calls = set(valid), new_token, password, []
        self.empty_list = empty_list     # an accepted old token gets an empty event list (as logged out)

    def request(self, url, *, body=None, headers=None, **kw):
        self.calls.append(url.rsplit("/api/", 1)[1])
        if url.endswith("/api/ApiToken/"):
            if body == {"Email": "me@x", "Password": self.password, "FbId": None}:
                self.valid.add(self.new_token)
                return {"Token": self.new_token, "User": {"DisplayName": "Me"}}
            return {"Token": None, "User": None}
        token = headers["Authorization"][len("Bearer "):]
        if token not in self.valid:
            raise urllib.error.HTTPError(url, 401, "Unauthorized", {}, None)
        if self.empty_list and token != self.new_token and url.endswith("ApiTournament/List"):
            return []
        return [{"EntityGuid": "X", "StartDate": "2000-01-01"}] if url.endswith("ApiTournament/List") else None


def sg_crawl(token, login, client):
    """Crawl with the given token / login files (None = no file); returns (raised exception, saved token)."""
    tmp = tempfile.mkdtemp()
    old = shadeglass.TOKEN_FILE, shadeglass.LOGIN_FILE, os.environ.pop("SHADEGLASS_TOKEN", None)
    shadeglass.TOKEN_FILE, shadeglass.LOGIN_FILE = os.path.join(tmp, "t"), os.path.join(tmp, "l")
    try:
        if token is not None:
            open(shadeglass.TOKEN_FILE, "w").write(token)
        if login is not None:
            open(shadeglass.LOGIN_FILE, "w").write(login)
        err = None
        try:
            shadeglass.Shadeglass().crawl(database(), client, shadeglass.GAME, common.parse_date("2025-01-01"),
                                          common.parse_date("2025-12-31"), False)
        except common.SourceUnavailable as e:
            err = e
        saved = open(shadeglass.TOKEN_FILE).read().strip() if os.path.exists(shadeglass.TOKEN_FILE) else None
        return err, saved
    finally:
        shadeglass.TOKEN_FILE, shadeglass.LOGIN_FILE = old[0], old[1]
        if old[2] is not None:
            os.environ["SHADEGLASS_TOKEN"] = old[2]


def test_shadeglass_token_renewal():
    login = json.dumps({"email": "me@x", "password": "pw"})
    expired, valid = sg_jwt(time.time() - 3600), sg_jwt(time.time() + 3600)
    # an expired (or missing) token is renewed before the first call and saved
    c = SgClient([])
    err, saved = sg_crawl(expired, login, c)
    assert saved == "NEW" and c.calls[:2] == ["ApiToken/", "ApiTournament/List"]
    _, saved = sg_crawl(None, login, SgClient([]))
    assert saved == "NEW"
    # a token refused before its expiry: log in once and repeat the call
    c = SgClient([])
    _, saved = sg_crawl(valid, login, c)
    assert saved == "NEW" and c.calls[:3] == ["ApiTournament/List", "ApiToken/", "ApiTournament/List"]
    # a valid token: no login
    c = SgClient([valid])
    _, saved = sg_crawl(valid, login, c)
    assert saved == valid and "ApiToken/" not in c.calls
    # without a login file: skipped as before
    err, _ = sg_crawl(expired, None, SgClient([]))
    assert "refused" in str(err)
    err, _ = sg_crawl(None, None, SgClient([]))
    assert "no access token" in str(err)
    # a wrong password or a broken login file: skipped, the old token is kept
    err, saved = sg_crawl(expired, login, SgClient([], password="other"))
    assert "logging in failed" in str(err) and saved == expired
    err, _ = sg_crawl(expired, "{}", SgClient([]))
    assert "must be" in str(err)
    # an empty event list (what a logged-out user gets) also means the token is not accepted
    c = SgClient([valid], empty_list=True)
    _, saved = sg_crawl(valid, login, c)
    assert saved == "NEW" and c.calls[:3] == ["ApiTournament/List", "ApiToken/", "ApiTournament/List"]


# ---------------------------------------------------------------- New Recruit

def test_new_recruit_horus_heresy_books():
    # Horus Heresy books: the faction is the last part, without the legion number
    for book, faction in [("LA -   IV: Iron Warriors", "Iron Warriors"), ("                         XIV - Death Guard", "Death Guard"),
                          ("LI - Solar Auxilia", "Solar Auxilia"), ("Daemons - Daemons of the Ruinstorm", "Daemons of the Ruinstorm"),
                          ("Mechanicum", "Mechanicum")]:
        assert newrecruit.faction_name(book, last=True) == faction, book
    assert newrecruit.faction_name("Blades of Khorne - Gorechosen Champions") == "Blades of Khorne"
    # The Old World: an Army of Infamy is a faction of its own, "Renegades v2.0" lists are the army (agreed with the user)
    for book, faction in [("Dwarfen Mountain Holds - Royal Clan", "Royal Clan"), ("Skaven - Renegades v2.0", "Skaven"),
                          ("Lizardmen - Renegades 2.0", "Lizardmen"), ("Realms of Man - Renegade Crowns", "Renegade Crowns"),
                          ("Grand Cathay", "Grand Cathay")]:
        assert newrecruit.faction_name(book, last=True) == faction, book
    assert newrecruit.faction_name("Chaos - Renegades & Heretics", last=True) == "Renegades & Heretics"   # 40K army


def test_new_recruit():
    db = database()
    game = {"id": "kill-team", "books": {"10": "Kasrkin", "11": "Pathfinders - Something", "12": "Legionaries [LEGENDS]"}}
    rep = lambda m, p1, b1, p2, b2, s1, s2: {"id_match": m, "players": [{"id_participant": p1, "id_book": b1},   # noqa: E731
                                                                     {"id_participant": p2, "id_book": b2}], "score": [s1, s2]}
    details = {"tourny": {"participant_list": [{"_id": p, "lists": [{"list_key": "k" + p}]} for p in ("p1", "p2", "p3", "p4")],
                          "matches": [{"_id": "w", "walkover": True}], "rounds": [{"dropouts": ["p4"]}], "rankings": {},
                          "cost_limits": [{"typeId": "points", "value": 0}], "end": "2025-06-02T18:00:00Z"},
               "lists": [{"list_key": "kp4", "id_book": 12, "text": "my list"}],
               "reports": [rep("m1", "p1", 10, "p2", 11, 15, 10), rep("m2", "p3", 10, "p4", 12, 12, 12),   # win, draw
                           rep("m3", "p1", 10, "p3", 10, 20, 0),       # mirror: left out
                           rep("w", "p2", 11, "p4", 12, 20, 0),        # walkover: left out
                           dict(rep("m4", "p2", 11, "p3", 10, 5, 4), ignore=True)]}
    store(db, "newrecruit", "N1", "kill-team", "2025-06-01T08:00:00Z",
          {"_id": "N1", "name": "NR", "start": "2025-06-01T08:00:00Z", "country": {"code": "PL"}}, details)
    [e] = newrecruit.SOURCE.load(db, game, "2025-06-01", "2025-06-01")
    r = {x["fname"] + str(x["placing"]): x for x in e["results"]}
    # ranked by points (win = 1, draw = ½), then the total score: p1 1 win; p3 draw 12 pts; p4 draw 12 pts; p2 loss
    assert sorted(r) == ["Kasrkin1", "Kasrkin2", "Legionaries3", "Pathfinders4"], sorted(r)
    assert wtl(r["Kasrkin1"]) == (1, 0, 0, 1) and r["Kasrkin1"]["opp"] == [("pathfinders", "w")]
    assert wtl(r["Legionaries3"]) == (0, 1, 0, 0) and r["Legionaries3"]["dropped"]
    assert r["Legionaries3"]["decklist"] == {"text": "my list"}
    assert (e["raw_country"], e["end"], e["format_hint"], e["players"]) == ("PL", "2025-06-02", None, 4)
    # "Afghanistan" is the first item of New Recruit's form = no country (an Osnabrück event had it)
    store(db, "newrecruit", "N2", "kill-team", "2025-06-08T08:00:00Z",
          {"_id": "N2", "name": "NR 2", "start": "2025-06-08T08:00:00Z",
           "country": {"name": "Afghanistan", "code": "AF"}}, details)
    [e] = newrecruit.SOURCE.load(db, game, "2025-06-08", "2025-06-08")
    assert e["raw_country"] is None
    # the venue (Location) as lines of plain text – the generator finds the town in it (countries.text_town)
    store(db, "newrecruit", "N3", "kill-team", "2025-06-15T08:00:00Z",
          {"_id": "N3", "name": "NR 3", "start": "2025-06-15T08:00:00Z", "country": {"code": "CZ"},
           "address": "<p>Hradec Králové - Hnízdo snů</p><p>Adresa: Úzká 208/5,&nbsp;500 03 Hradec Králové 3</p><p><br></p>"},
          details)
    [e] = newrecruit.SOURCE.load(db, game, "2025-06-15", "2025-06-15")
    assert e["city"] == "" and e["address"] == "Hradec Králové - Hnízdo snů\nAdresa: Úzká 208/5, 500 03 Hradec Králové 3", e["address"]


# ---------------------------------------------------------------- ChampionsHub

def test_championshub_local_date():
    # local midnight stored as UTC: 16 Oct 22:00Z = 17 Oct in Poland; daytime stays on its day
    assert championshub._local_date("2026-10-16T22:00:00.000Z", "PL") == "2026-10-17"
    assert championshub._local_date("2026-10-17T09:00:00.000Z", "Polska") == "2026-10-17"
    assert championshub._local_date("2026-10-17T04:00:00.000Z", "US") == "2026-10-17"
    assert championshub._local_date(None, "PL") is None


def test_championshub():
    db = database()
    people = [{"status": "APPROVED", "army": {"name": "Orks "}, "finalResult": {"place": 1, "wins": 3, "draws": 0, "loss": 1},
               "metadata": {"deck1": "Blazing Assault", "deck2": "Reckless Fury"}},
              {"status": "APPROVED", "army": {"name": "Necrons"}, "finalResult": {"place": 2, "wins": 2, "loss": 2}},
              {"status": "REJECTED", "army": {"name": "Tau"}, "finalResult": {}},
              {"status": "APPROVED", "army": {"name": "Grand Alliance Order"}, "finalResult": {"place": 3, "wins": 1, "loss": 3}}]
    event = {"id": "C1", "name": "CH", "startsAt": "2025-05-31T22:00:00.000Z", "country": "PL", "city": {"name": "Gliwice"},
             "pointsLimit": "Nemezis", "type": "TOURNAMENT", "submissionsCount": 3}
    store(db, "championshub", "C1", "wh_uw", event["startsAt"], event,
          {"event": {"description": "<p>Turniej &amp; pizza</p>"}, "submission": {"people": people}})
    [e] = championshub.SOURCE.load(db, {"id": "wh_uw"}, "2025-06-01", "2025-06-01")
    assert (e["date"], e["city"], e["players"], e["format_hint"]) == ("2025-06-01", "Gliwice", 3, "Nemezis")   # only APPROVED
    assert e["description"].split() == ["Turniej", "&", "pizza"]
    orks = e["results"][0]
    assert orks["fname"] == "Orks" and wtl(orks) == (3, 0, 1, 0) and orks["field"] == 3
    # a grand alliance is no warband (Underworlds "Grand Alliance Order")
    assert (e["results"][2]["fname"], e["results"][2]["fkey"]) == ("", None)
    assert orks["decklist"] == {"decks": ["Blazing Assault", "Reckless Fury"]} and e["results"][1]["decklist"] is None


# ---------------------------------------------------------------- download progress

def test_progress():
    class Db:
        commits = 0

        def commit(self):
            Db.commits += 1

    class Client:
        delay = 2.0

    import contextlib
    import io
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        done = [x for x in common.progress(Db(), Client(), "[T]", "results", list(range(25)), "up to date: 3", str, calls=2)]
    assert done == list(range(25)) and Db.commits == 4      # after 10, 20, the last one and at the end
    lines = out.getvalue().splitlines()
    assert lines == ["[T] downloading results: 25 events (up to date: 3), estimated 0:01:40",
                     "[T]   10/25  9", "[T]   20/25  19", "[T]   25/25  24"], lines


def test_client_retries_cloudflare_errors():
    # a Cloudflare 525 (SSL handshake failed) is passing like 502/503: retried, not fatal for the source
    import contextlib
    import io
    import urllib.request
    calls = []

    class Response(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def urlopen(req, timeout=None):
        calls.append(req.full_url)
        if len(calls) == 1:
            raise urllib.error.HTTPError(req.full_url, 525, "", {}, None)
        return Response(b'{"ok": 1}')

    old = urllib.request.urlopen
    urllib.request.urlopen = urlopen
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            assert common.Client(delay=0).request("https://example.invalid/x") == {"ok": 1}
    finally:
        urllib.request.urlopen = old
    assert len(calls) == 2


def test_client_no_wait_after_last_attempt():
    # a server that keeps failing: 5 attempts, a wait only between them (not after the last), then ServerError
    import contextlib
    import io
    import urllib.request
    sleeps = []

    def urlopen(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 503, "", {}, None)

    old_open, old_sleep = urllib.request.urlopen, common.time.sleep
    urllib.request.urlopen, common.time.sleep = urlopen, sleeps.append
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            common.Client(delay=2).request("https://example.invalid/x")
        assert False, "ServerError expected"
    except common.ServerError:
        pass
    finally:
        urllib.request.urlopen, common.time.sleep = old_open, old_sleep
    assert [s for s in sleeps if s >= 4] == [4, 8, 16, 32], sleeps


def test_known_towns():
    """Towns of the whole database (every game) for New Recruit's free-text addresses (generate.address_towns)."""
    import sources
    db = database()
    store(db, "bcp", "B1", "40k", "2025-01-01", {"name": "x", "location": {"city": "Olomouc", "country": "CZ",
                                                                          "point": {"latitude": 49.6, "longitude": 17.25}}})
    store(db, "bcp", "B2", "aos", "2025-01-01", {"name": "y", "location": {"state": "Hlavní město Praha", "city": "Praha 14",
                                                                          "country": "Czechia"}})
    store(db, "bcp", "B3", "aos", "2025-01-01", {"name": "z", "location": None})
    store(db, "championshub", "C1", "kt", "2025-01-01", {"city": {"name": "Wrocław", "country": "PL"}, "country": "PL"})
    store(db, "shadeglass", "S1", "wu", "2025-01-01", {"City": "POL - Kraków"})
    store(db, "shadeglass", "S2", "wu", "2025-01-01", {"City": "Online - Discord"})
    assert sources.known_towns(db) == ({"CZ": {"olomouc", "praha"}, "PL": {"wroclaw", "krakow"}},
                                       {("CZ", "olomouc"): (49.6, 17.25)}, {})


def test_postcode_towns():
    """A BCP venue with a postcode but neither a town nor an address ("Kotlářská 51a, 602 00, Jihomoravský kraj,
    Česko") gets the most common town of the database's events of that country with that postcode."""
    import generate
    import sources
    db = database()
    for i, (town, country, postcode) in enumerate([("Brno-střed", "Česko", "602 00"), ("Brno-střed", "CZ", "60200"),
                                                    ("Brno-střed-Veveří", "CZ", "602 00"), ("Ostrava", "CZ", "702 00"),
                                                    ("Kassel", "DE", "60200")]):
        store(db, "bcp", "B%d" % i, "40k", "2025-01-01",
              {"name": "x", "location": {"city": town, "country": country, "zip": postcode}})
    store(db, "bcp", "B9", "40k", "2025-01-01",          # a town only in the address counts too (bcp.venue_town)
          {"name": "x", "location": {"country": "Česko", "zip": "602 00",
                                     "formatted_address": "Kotlářská 51a, 602 00 Brno-střed, Česko"}})
    assert sources.known_towns(db, [("CZ", "60200")])[2] == {("CZ", "60200"): "Brno-střed"}

    def venue(country, postcode):
        return {"source": "bcp", "city": "", "raw_country": country, "postcode": postcode, "online": False}
    brno, unknown, german = venue("Česko", "602 00"), venue("CZ", "11000"), venue("DE", "602 00")
    generate.address_towns([brno, unknown, german], db)
    assert brno["city"] == "Brno-střed" and unknown["city"] == "" and german["city"] == "Kassel"   # the country's postcode
    assert "postcode" not in brno


def test_bcp_venue_without_country_is_a_test_event():
    # a test venue (no country, e.g. "Hahaha" at a point in the Atlantic) makes a test event; an online event has no venue
    db = database()
    base = {"name": "Rockport RTT", "dates": {"start": "2021-05-29T12:30:00Z"}, "playerCounts": {"total": 8}}
    store(db, "bcp", "T1", "A", "2021-05-29T12:30:00Z", dict(base, id="T1", location={"name": "Hahaha", "country": ""}))
    store(db, "bcp", "T2", "A", "2021-05-29T12:30:00Z", dict(base, id="T2", location={"name": "Gym", "country": "PL"}))
    store(db, "bcp", "T3", "A", "2021-05-29T12:30:00Z", dict(base, id="T3", location={}, isOnlineEvent=True))
    flags = {e["id"]: e["test"] for e in bcp.SOURCE.load(db, {"id": "A", "name": "Age of Sigmar"}, "2021-05-29", "2021-05-29")}
    assert flags == {"T1": True, "T2": False, "T3": False}, flags
