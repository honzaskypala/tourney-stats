"""Generator rules (generate.py): excluded events, leagues, rounds, Grand Tournaments, duplicates, factions."""
import os
import re
import types

import generate


def result(fkey="", placing=0, w=0, t=0, l=0, mirrors=0, fname=None):
    return {"fkey": fkey or None, "fname": fname if fname is not None else fkey, "placing": placing, "field": 0,
            "w": w, "t": t, "l": l, "mirrors": mirrors, "dropped": False, "opp": None, "decklist": None}


def event(source="bcp", name="Event", date="2025-06-01", end=None, country="CZ", city="", players=8, results=(),
          fetched=True, rounds_hint=0, league=False):
    return {"source": source, "id": name, "url": "", "name": name, "description": "", "date": date, "end": end or date,
            "city": city, "raw_country": country, "lat": None, "lon": None, "online": False, "players": players,
            "league": league, "test": False, "fetched": fetched, "rounds_hint": rounds_hint, "results": list(results),
            "format_hint": None, "faction_label": None}


def test_aos_default_format():
    # an AoS event naming no points limit counts as 2000 pts when it is a real tournament
    full = generate.is_full_event
    assert full(event(players=8))                                              # 8+ players
    assert full(event(players=4, results=[result("a", w=2, l=1)]))             # 3 rounds played
    assert full(event(players=4, rounds_hint=3))
    assert not full(event(players=6, results=[result("a", w=1, l=1)]))         # small, 2 rounds
    assert not full(dict(event(players=20), format_hint="OTHER"))              # the source names another format


def test_other_game_names():
    other = lambda s: bool(generate.OTHER_GAME.search(s))                     # noqa: E731
    assert other("Turnaj Unmatched ÚDKH") and other("UDKH Unmatched turnaj")   # Prague Unmatched events entered as Underworlds
    assert not other("Warhammer Underworlds Nemesis") and not other("Unmatchedness")
    assert other("Yu-Gi-Oh! - 3v3 Team Challenge #2 - Malvern") and other("Yugioh locals")   # entered as 40K on BCP
    assert other("Digimon Team Event") and other("Magic: the Gathering - Modern 3v3 Team Challenge!")
    assert not other("Mindgames and Magic July '26 RTT") and not other("MTG Osan Tabletop presents MAY 40k RTT")
    mtg, ygo = generate.other_game("Magic: The Gathering"), generate.other_game("Yu-Gi-Oh!")   # a game keeps its own events
    assert not mtg.search("Magic: the Gathering - Modern 3v3") and mtg.search("Yugioh locals")
    assert not ygo.search("Yu-Gi-Oh! locals") and ygo.search("Digimon Team Event")
    # Age of Sigmar: Spearhead is its own game, entered as AoS on ChampionsHub and BCP
    aos, kt = generate.other_game("Warhammer: Age of Sigmar"), generate.other_game("Kill Team")
    assert aos.search("4 Spearhead w Poznańskim Wargamerze!") and aos.search("SPEARHEADY w Dżingwinie")
    assert aos.search("Turnaj Unmatched") and not aos.search("Turniej AoS 2000 pkt")
    for name in ("Aos Speahead League Starkville", "Age of Sigmar Spear Head Tournament", "Spear-Head RTT",
                 "I Liga Age of Sigmar w Paladynat Praga (Spaerhead)", "Wrzeszczhammer III: Age of Sigmar - Spearhed (Randomized)",
                 "AoS Sperhead- Turniej", "Torneo WhAoS Punta de Lanza", "Tournoi Fer de Lance", "Speerspitze Turnier",
                 "Speerspitzen-Turnier", "スピアヘッド大会"):
        assert aos.search(name), name
    for name in ("Grot Gang Age Of Sigmar RTT", "Lanzarote Vulcan II", "Soggy Hobgrot GT", "Spa Headquarters GT"):
        assert not aos.search(name), name
    assert not kt.search("Spearhead Strike")                                   # only for Age of Sigmar
    # Warhammer 40,000: Boarding Actions (also "Boarding Patrol") is its own small game (agreed with the user)
    wh = generate.other_game("Warhammer 40,000")
    for name in ("Boarding Actions: Landing Party 1 @Chimère", "TORNEO ABORDAJES MORADA",
                 "Boarding Patrol Tournament at Titan Games and Hobbies",
                 "2. AoS Skirmish im Outer Rim", "ELBCOAST CUP 16 AGE OF SIGMAR", "Warhammer aos mayo 26",
                 "Easter Warcry Event", "Warcry", "Trench Crusade May 2024", "Old World Event "):
        assert wh.search(name), name
    # Combat Patrol is a 40K format (formats.py), no other game (agreed with the user 2026-11-29)
    for name in ("Combat Patrol - New", "Amcorp 40K Combat Patrol Roulette", "Torneo Patrulla de Combate",
                 "Kampfpatrouille Turnier", "Onslaught 2K", "40K Mox Boarding House RTT", "BgM  11th Ed Strikeforce", "Spearhead Assault 40k",
                 "Chaos Reigns RTT", "OWG September RTT", "40K RTT at Old World Games", "Hobby Trench WH40K RTT - JULY"):
        assert not wh.search(name), name
    assert not aos.search("Combat Patrol") and not kt.search("Combat Patrol")
    assert generate.is_points_game("Warhammer 40,000") and generate.is_points_game("Age of Sigmar")
    assert not generate.is_points_game("Warhammer 40,000: Kill Team")


def test_test_and_placeholder_names():
    test_name = lambda s: bool(generate.TEST_NAME.search(s))                  # noqa: E731
    generic = lambda s: bool(generate.GENERIC_NAME.match(generate.common.norm(s)))   # noqa: E731
    assert test_name("Test event") and test_name("Underworlds TEST")
    assert not test_name("Contest of Champions") and not test_name("Testing grounds")
    assert test_name("Prueba") and test_name("Torneo Prueba") and test_name("prueba de bley")   # Spanish "test"
    assert not test_name("Pruebas de Fuego")
    assert test_name("Fake Tester Tournament")
    assert all(test_name(n) for n in ("Test01", "Test1111", "R4A Test1", "Testi", "testtt", "PS_TEST", "testing",
                                      "Testing 123 Squad ops", "WU Testeo 2.0"))
    assert not any(test_name(n) for n in ("Fresh Meat Contest", "CONTEST OF EQUALS", "Renegade Testing RTT",
                                          "Warsaw Master - Lokal (testujemy format BO1)"))
    # the whole name is one word starting with "test" (BCP "Testklero", Kill Team 2027-01-01)
    assert all(test_name(n) for n in ("Testklero", "TestEvent", "Testevent4", "Tests", "teste"))
    assert not any(test_name(n) for n in ("Testament", "Testarossa", "Testify", "Testigos", "Testimonial", "Testosterone",
                                          "Testudo", "MDN I SED TESTIGOS", "Battle Tested! An MESBG Event"))
    # a real event where new rules were tried (BCP, Kill Team 2026-12-29)
    assert not test_name("Świąteczne Testy w BH")
    assert all(generic(n) for n in ("New Tournament", "Nowy turniej", "Event 2", "Untitled"))
    assert not generic("Warhammer Underworlds Tournament")


def test_trial_names():
    # real tournaments with a test word in the name: it says what was tried, or "test" means something else
    trial = lambda s: bool(generate.TRIAL_NAME.search(s))                      # noqa: E731
    assert all(trial(n) for n in (
        "40k Chess Clock Test Tournament", "Realm War: Neo GhB Beta Test", "BattlePub 10th Edition Test Drive",
        "Waisted Potential: Terrain Test RTT", "December WTC Format Test RTT", "WARPHammer (New Mission Test)",
        "40k Duos Test Run", "LUDIC NIGHT BO1 test", "Rank & File Rumble | 2 Round Tourney Test",
        "Rolling Zeros - Blitz Test II", "11th Ed Test Event", "TRÓJMIASTO TURNIEJ LOKALNY - 800 pkt test dmp",
        "Test Your List", "Test & Tune RTT", "Kootenay Komanders - Endurance Test!", "DemiBato 1000pts Test",
        "DemiBato 1000pt Test", "Club GHB2025 Test", "Chess Clocks Test RTT", "11th Edition Test-Drive"))
    assert not any(trial(n) for n in ("Test", "Test Run", "Test Run beta", "BCP Test Run", "My test run",
                                      "Test test run", "Test format", "Test rules", "Beta Test", "GHB Test", "Test BO2", "Realmshift warmup test", "Test event",
                                      "Test scoring", "Testklero", "Team Test", "Prueba", "PS_TEST"))
    skip = lambda **k: generate.skip_reason(event(**k), "2099-01-01", re.compile("^$"))   # noqa: E731
    assert skip(name="11th Ed Test Event", players=10, rounds_hint=3) is None
    assert skip(name="11th Ed Test Event", players=4, results=[result("a", w=1, l=1)] * 4) is None
    assert skip(name="11th Ed Test Event", players=3, rounds_hint=3) == "testName"      # too few players
    assert skip(name="11th Ed Test Event", players=10, rounds_hint=1) == "testName"     # too few rounds
    placed = [result("a", placing=p) for p in range(1, 11)]
    assert skip(name="11th Ed Test Event", players=10, results=placed) == "testName"    # final standings only: rounds unknown
    assert skip(name="Test Event", players=10, rounds_hint=3) == "testName"
    assert skip(name="Knights GHB Test", players=14, rounds_hint=6, end="2025-08-01") == "league"   # other rules still apply


def test_leagues():
    assert generate.is_league(event(name="Summer Cup", date="2025-06-01", end="2025-06-08"))       # ≥7 days
    assert generate.is_league(event(name="Liga Underworlds", date="2025-06-01", end="2025-06-04"))  # ≥3 days + word
    assert generate.is_league(event(name="Ліга", date="2025-06-01", end="2025-06-04"))
    assert generate.is_league(event(name="X", league=True))                                       # source flag
    assert not generate.is_league(event(name="4. kolo 🇨🇿 ligy"))         # one day: a normal tournament
    assert not generate.is_league(event(name="Cup", date="2025-06-01", end="2025-06-04"))
    assert not generate.is_league(event(name="Liga", date="2025-06-01", end="2025-05-30"))        # end before start


def test_rounds():
    # BCP "Not Real": 8 players, round 1, never ended → rounds_hint 0, no games → a test event
    not_real = event(players=8, results=[result("a")] * 8, rounds_hint=0)
    assert generate.rounds_played(not_real) == 0
    # byes are not games; mirror matches are
    assert generate.rounds_known(event(results=[result("a", w=2, l=1, mirrors=1), result("b", w=1)])) == 4
    assert generate.rounds_known(event(results=[result("a", w=1)], rounds_hint=5)) == 5   # BCP event status
    assert generate.rounds_played(event(results=[result("a", placing=1)])) is None   # final standings only: kept
    assert generate.rounds_played(event(results=[result("a", placing=p) for p in (1, 2, 3)])) is None
    # everyone 1st and no games: an event that never started (empty copy of BCP "Thunderworlds Clash! - July")
    assert generate.rounds_played(event(players=3, results=[result("a", placing=1)] * 3, rounds_hint=0)) == 0
    assert generate.rounds_played(event(fetched=False)) is None
    # downloaded but no placings at all: no games → a test event ...
    assert generate.rounds_played(event(players=12)) == 0
    assert generate.skip_reason(event(name="Kill Team Open", players=12), "2099-01-01", re.compile("^$")) == "fewRounds"
    # ... unless the source says the standings are not published (T³ "no tournament results yet"): kept
    hidden = dict(event(source="t3", name="Kill Team Open", players=12), standings_hidden=True)
    assert generate.rounds_played(hidden) is None
    assert generate.skip_reason(hidden, "2099-01-01", re.compile("^$")) is None


def test_grand_tournament():
    games = [result("a", w=3, l=1)]
    assert generate.is_gt(event(players=16, results=games))
    assert not generate.is_gt(event(players=15, results=games))
    assert not generate.is_gt(event(players=16, results=[result("a", w=2, l=1)]))
    assert not generate.is_gt(event(players=40, results=[]))                   # unknown rounds = not a GT
    assert generate.is_gt(event(players=None, results=[result("a", w=4)] * 16))   # players from the results


def test_duplicates():
    a = event("bcp", "Grand Clash Brno", city="Brno", results=[result("x", placing=1)])
    b = event("championshub", "Grand Clash Brno 2025", date="2025-06-02", city="Brno",
              results=[result("x", placing=1), result("y", placing=2)])
    keep, dropped = generate.dedupe([a, b])
    assert keep == [b] and dropped == [(a, b)]          # neighbouring day, similar name; more results wins
    # a copy with played games wins over one with only the final standings (T³), even with fewer results
    games = event("bcp", "Fight For The Glass Vol 1", country="FR", results=[result("x", placing=1, w=3),
                                                                              result("y", placing=2, w=2, l=1)])
    standings = event("t3", "Fight For The Glass Vol. 1", country="FR",
                      results=[result("x", placing=p) for p in (1, 2, 3, 4)])
    for order in ([games, standings], [standings, games]):
        assert generate.dedupe(order) == ([games], [(standings, games)])
    # BCP with hidden placings: no per-player games, but the event status says rounds were played – it wins, also
    # after compact() (which keeps rounds_hint for this)
    hidden = event("bcp", "Fight For The Glass Vol 1", country="FR", players=12, rounds_hint=4)
    assert generate.dedupe([standings, hidden]) == ([hidden], [(standings, hidden)])
    rules = generate.Rules(game_formats=None, catalog=None, kill_team=False, classified=None, default_format=None,
                           faction_map={})
    small = lambda e: generate.compact(e, rules)  # noqa: E731
    kept, dropped = generate.dedupe([small(standings), small(hidden)])
    assert [e["source"] for e in kept] == ["bcp"], kept
    # without games on either side, more results still wins
    few = event("bcp", "Fight For The Glass Vol 1", country="FR", results=[result("x", placing=1)])
    assert generate.dedupe([few, standings]) == ([standings], [(few, standings)])
    # generic words ("Warhammer Underworlds Tournament") are ignored when comparing the names' words
    assert len(generate.dedupe([event("bcp", "Warhammer Underworlds Tournament Kraków Spring"),
                                event("shadeglass", "Kraków Spring")])[0]) == 1
    # names alike only in their generic part: two events (the whole names are 90 % alike)
    assert len(generate.dedupe([event("bcp", "Warhammer Underworlds Grand Clash Kraków"),
                                event("shadeglass", "Warhammer Underworlds Grand Clash Warszawa")])[0]) == 2
    # known places ≥10 km apart: two events, however alike the names (Brno–Praha: 2 of 4 words shared = Jaccard 0.5)
    brno = dict(event("bcp", "Underworlds Store Championship Brno", city="Brno"), lat=49.195, lon=16.608)
    praha = dict(event("shadeglass", "Underworlds Store Championship Praha", city="Praha"), lat=50.087, lon=14.421)
    assert len(generate.dedupe([brno, praha])[0]) == 2
    # a town without coordinates is placed by CITY_COORDS: a BCP venue in Gliwice vs Shadeglass "Kraków"
    assert len(generate.dedupe([dict(event("bcp", "Silesian Clash", country="PL", city="Gliwice"), lat=50.29, lon=18.67),
                                event("shadeglass", "Silesian Clash", country="PL", city="Kraków")])[0]) == 2
    # the same place: still one event (Shadeglass "Copenhagen" = CITY_COORDS, BCP venue in København)
    assert len(generate.dedupe([dict(event("bcp", "CPH Monthly", country="DK", city="København", players=8),
                                     lat=55.68, lon=12.57),
                                event("shadeglass", "CPH Monthly", country="DK", city="Copenhagen", players=8)])[0]) == 1
    # an unknown place does not keep events apart (ChampionsHub "Polska" as the town)
    assert len(generate.dedupe([event("shadeglass", "Hexensnacht", country="PL", city="Mielec"),
                                event("championshub", "Hexensnacht", country="PL", city="Polska")])[0]) == 1
    # names made only of generic words are compared whole
    assert len(generate.dedupe([event("bcp", "Warhammer Underworlds Tournament"),
                                event("shadeglass", "Underworlds Tournament")])[0]) == 1
    # same name in another country, two days apart, or in the same source: not merged
    assert len(generate.dedupe([a, event("championshub", "Grand Clash Brno", country="PL")])[0]) == 2
    assert len(generate.dedupe([a, event("championshub", "Grand Clash Brno", date="2025-06-03")])[0]) == 2
    assert len(generate.dedupe([a, event("bcp", "Grand Clash Brno")])[0]) == 2
    # different names: same player count ≥4 and the same city, or a ≥60 % identical faction field
    c = event("shadeglass", "Friday night", city="Brno", players=6)
    assert len(generate.dedupe([event("bcp", "Monthly", city="brno", players=6), c])[0]) == 1
    field = [result(f) for f in "abcde"]
    assert len(generate.dedupe([event("bcp", "Monthly", players=5, results=field),
                                event("shadeglass", "Other", players=5, results=field[:4] + [result("z")])])[0]) == 1


def test_duplicates_connecticut_left_unmerged():
    # SG "Tabletop Gaming Center Underworlds" (Connecticut) vs BCP Newington, 2024-07-14: the same player count,
    # but another town and BCP has no results – intentionally two events
    bcp = event("bcp", "Warhammer Underworlds Tournament", date="2024-07-14", country="US", city="Newington", players=6)
    sg = event("shadeglass", "Tabletop Gaming Center Underworlds", date="2024-07-14", end="2024-07-16", country="USA",
               city="Connecticut", players=6,
               results=[result(f, placing=i) for i, f in enumerate(["crimsoncourt", "daggoksstabladz", "dreadpageant",
                                                                    "grysellesarenai", "hedkrakkasmadmob",
                                                                    "xandirestruthseekers"], 1)])
    keep, dropped = generate.dedupe([bcp, sg])
    assert len(keep) == 2 and not dropped


def test_events_without_downloaded_results_are_counted():
    import json
    import sqlite3
    db = sqlite3.connect(":memory:")
    db.executescript(generate.common.SCHEMA)
    players = [{"id": p, "placing": i, "manualPlacing": True, "faction": {"name": "Orks"}} for i, p in enumerate(("p", "q"), 1)]
    for eid, details in (("E1", {"active": players}), ("E2", None)):
        raw = {"id": eid, "name": "Cup " + eid, "dates": {"start": "2025-06-01T09:00:00Z"},
               "location": {"country": "CZ", "city": "Brno"}, "playerCounts": {"total": 8}, "status": {"currentRound": 4, "ended": True}}
        db.execute("INSERT INTO events VALUES ('bcp',?,'G','2025-06-01T09:00:00Z','v',?,'')", (eid, json.dumps(raw)))
        if details:
            db.execute("INSERT INTO event_details VALUES ('bcp',?,'v',?,'')", (eid, json.dumps(details)))
    events, _, _, skipped, _, _, _ = generate.load(db, {"bcp": {"id": "G"}}, "2025-06-01", "2025-06-01", None)
    assert [(e["name"], e["fetched"]) for e in events] == [("Cup E1", True), ("Cup E2", False)], events
    assert "notFetched" not in skipped and not skipped, skipped       # not reported as excluded


def test_same_faction():
    # BCP "Halloween Achievements 2025": factions not filled in, everyone shows the first one (Beasts of Chaos)
    boc = result("beastsofchaos", fname="Beasts of Chaos")
    assert generate.same_faction([boc] * 35) == "Beasts of Chaos 35/35"
    # "Halloween Game Day" 2026: 15 of 17 with the new first faction, two filled in
    assert generate.same_faction([result("bladesofkhorne", fname="Blades of Khorne")] * 15 + [result("skaven")] * 2)
    assert generate.same_faction([boc] * 7 + [result("skaven")] * 3) is None             # 70 %: kept
    assert generate.same_faction([boc] * 4) is None                                       # too few players
    assert generate.same_faction([result()] * 10) is None                                 # no factions at all
    # left out of faction statistics, the event itself still counts
    db = __import__("sqlite3").connect(":memory:")
    db.executescript(generate.common.SCHEMA)
    src = type("Src", (), {"key": "bcp", "load": lambda self, *a: [event(name="Halloween Achievements 2025", players=10, results=[dict(boc, placing=i) for i in range(1, 11)])]})()
    orig = generate.sources.SOURCES
    generate.sources.SOURCES = [src]
    try:
        events, results, _, _, _, out, _ = generate.load(db, {"bcp": {}}, "2025-01-01", "2025-12-31", None)
    finally:
        generate.sources.SOURCES = orig
    assert len(events) == 1 and not results and out["sameFaction"] == 10 and events[0]["same_faction"] == "Beasts of Chaos 10/10"


def test_spearhead_from_age_of_sigmar():
    # the Spearhead dashboard adds Spearhead events entered as Age of Sigmar (already in the database, not crawled for
    # it): in event statistics, not in faction statistics (AoS factions, not Spearhead armies) – agreed with the user
    import json
    import sqlite3
    db = sqlite3.connect(":memory:")
    db.executescript(generate.common.SCHEMA)
    for source, gid, name in (("bcp", "SH", "Age of Sigmar: Spearhead"), ("bcp", "A", "Age of Sigmar"),
                              ("championshub", "aos", "Warhammer: Age of Sigmar"), ("championshub", "wh_uw", "Warhammer Underworlds")):
        db.execute("INSERT INTO games VALUES (?,?,?,?,'')", (source, gid, name, json.dumps({"id": gid, "name": name})))
    found = generate.sources.resolve(db, "spearhead", generate.sources.SOURCES)[1]
    assert {k: g["id"] for k, g in found.items()} == {"bcp": "SH"}       # only BCP has the game: only it is crawled
    host, match = generate.resolve_host(db, "Age of Sigmar: Spearhead", generate.sources.SOURCES)
    assert {k: g["id"] for k, g in host.items()} == {"bcp": "A", "championshub": "aos"}
    assert generate.resolve_host(db, "Age of Sigmar", generate.sources.SOURCES) == ({}, None)

    armies = ("Skaven: Crixxit's Kill-Pack", "Skaven: Gnawfeast Clawpack")
    field = [dict(result(generate.common.name_key(armies[i % 2]), fname=armies[i % 2]), placing=i) for i in range(1, 9)]
    aos_field = [dict(result("skaven" if i % 2 else "seraphon"), placing=i) for i in range(1, 9)]
    own = [event(name="Spearhead: Hour of Ruin", results=field)]
    aos = {"bcp": [event(name="4 Spearhead w Poznańskim Wargamerze!", results=aos_field), event(name="AoS 2000 GT"),
                   event(name="Liga Spearhead", end="2025-09-01"), event(name="Spearhead test")],
           "championshub": [event("championshub", "Krolm Spearhead I", country="DE", results=aos_field)]}

    class Src:
        def __init__(self, key):
            self.key = key

        def load(self, db, game, start, end, only=None):
            return [e for e in (own if game["id"] == "SH" else aos[self.key]) if not only or only(e["name"])]

    orig = generate.sources.SOURCES
    generate.sources.SOURCES = [Src("bcp"), Src("championshub")]
    try:
        events, results, _, skipped, _, out, _ = generate.load(db, found, "2025-01-01", "2025-12-31", None,
                                                               host=host, host_match=match)
    finally:
        generate.sources.SOURCES = orig
    assert sorted(e["name"] for e in events) == ["4 Spearhead w Poznańskim Wargamerze!", "Krolm Spearhead I",
                                                 "Spearhead: Hour of Ruin"], events
    assert dict(skipped) == {"league": 1, "testName": 1}, skipped        # the ordinary AoS event is not counted at all
    assert {r["fname"] for r in results} == set(armies) and out["hostGame"] == 16, (results, out)


def build_factions(counts):
    """Faction names after build() for results with the given {(key, name): count}."""
    ev = dict(event(), iso=None, has_results=True, gt=False, format=None)
    results = [dict(result(k, fname=n), e=0) for (k, n), cnt in counts.items() for _ in range(cnt)]
    data, _, _ = generate.build([ev], results, None)
    return sorted(data["factions"])


def test_faction_merge():
    assert build_factions({("kasrkins", "Kasrkins"): 3, ("kasrkin", "Kasrkin"): 1}) == ["Kasrkins"]   # plural
    assert build_factions({("ironsoulscondemners", "Ironsoul's Condemners"): 3,
                           ("ironsoulscondemnors", "Ironsoul's Condemnors"): 1}) == ["Ironsoul's Condemners"]   # typo
    assert build_factions({("orks", "Orks"): 2, ("orcs", "Orcs"): 1}) == ["Orcs", "Orks"]   # short, not a plural
    assert build_factions({("hunterclade", "Hunter Clade"): 5, ("huntercadre", "Hunter Cadre"): 2}) == ["Hunter Cadre", "Hunter Clade"]   # FACTION_DISTINCT
    # the most common spelling names the faction
    assert build_factions({("jawsofitzl", "Jaws of Itzl"): 2, ("jawsofitzl", "The Jaws of Itzl"): 1}) == ["Jaws of Itzl"]


def test_vs_classified():
    # opponents count when Classified on the event's day ("pathfinders" rotated out on 2025-11-10)
    classified = types.SimpleNamespace(at=lambda k, day: k in ("kasrkin", "angels") or
                                       (k == "pathfinders" and day < "2025-11-10"))
    events = [{"format": "classified", "date": "2026-01-10"}, {"format": "declassified", "date": "2026-01-10"},
              {"format": "declassified", "date": "2025-06-01"}]
    results = [
        dict(result("kasrkin", w=2, l=1), e=1, opp=[("angels", "w"), ("pathfinders", "w"), ("kasrkin", "l")]),
        dict(result("kasrkin", w=2, t=1), e=0),     # no opponents, Classified event: every game counts
        dict(result("kasrkin", w=2, t=1), e=1),     # no opponents elsewhere: none
        dict(result("kasrkin", w=2, l=1), e=2, opp=[("angels", "w"), ("pathfinders", "w"), ("kasrkin", "l")]),
    ]
    out = generate.vs_classified(results, events, classified)
    assert out == {"wc": [1, 2, 0, 2], "tc": [0, 1, 0, 0], "lc": [1, 0, 0, 1]}, out


def test_nemesis_format_from_decklists():
    nem = {"nemesis": True}
    lists = [dict(result("a"), nem=nem)] * 6 + [dict(result("a"), nem=None)] * 2
    assert generate.deck_format(event(players=8, results=lists)) == "nemesis"          # 6/8 = 75 % with a list
    assert generate.deck_format(event(players=9, results=lists)) is None              # fewer than 75 %
    rivals = lists[:5] + [dict(result("a"), nem={"nemesis": False})]
    assert generate.deck_format(event(players=6, results=rivals)) is None             # 5/6 < 90 % Nemesis
    assert generate.deck_format(event(players=2, results=lists[:2])) is None          # fewer than 3 lists


def test_generated_at_has_time_zone():
    import re
    assert re.match(r"^\d{4}-\d\d-\d\d \d\d:\d\d (UTC|\S+ \(UTC[+−]\d{1,2}(:\d\d)?\)|UTC[+−]\d{1,2}(:\d\d)?)$",
                    generate.generated_at()), generate.generated_at()


def test_edition_start():
    wu = "Warhammer Underworlds"
    none = (None, None)
    assert generate.edition_start(wu, ["2024-03-01", "2024-11-16"]) == ("2024-11-16", 2)      # events on both sides
    assert generate.edition_start(wu, ["2024-11-16", "2025-06-01"]) == none           # 2nd edition only
    assert generate.edition_start(wu, ["2024-01-01", "2024-11-15"]) == none           # 1st edition only
    assert generate.edition_start(wu, []) == none
    # Kill Team: "KT24" since Hivestorm
    assert generate.edition_start("Kill Team", ["2024-09-01", "2024-10-05"]) == ("2024-10-05", "KT24")
    assert generate.edition_start("Kill Team", ["2024-10-05", "2026-06-01"]) == none
    assert generate.edition_start("Age of Sigmar", ["2024-01-01", "2026-06-01"]) == ("2024-07-13", 4)
    assert generate.edition_start("Warhammer: Age of Sigmar", ["2024-01-01", "2026-06-01"]) == ("2024-07-13", 4)   # ChampionsHub
    assert generate.edition_start("Age of Sigmar: Spearhead", ["2024-01-01", "2026-06-01"]) == none   # not spin-offs
    assert generate.edition_start("Warhammer 40,000", ["2026-01-01", "2026-11-01"]) == ("2026-06-20", 11)
    assert generate.edition_start("Warhammer 40,000: Kill Team", ["2024-01-01", "2026-11-01"]) == none
    assert generate.edition_start("Warcry", ["2019-06-01", "2026-11-01"]) == ("2022-08-06", 2)
    assert generate.edition_start("Warhammer Age of Sigmar: Warcry", ["2019-06-01", "2026-11-01"]) == none   # not AoS 4
    assert generate.edition_start("Blood Bowl", ["2017-06-01", "2026-11-01"]) == ("2025-11-15", "Third Season")
    assert generate.edition_start("Horus Heresy", ["2018-06-01", "2026-11-01"]) == ("2025-07-26", 3)
    assert generate.edition_start("Middle Earth", ["2018-06-01", "2026-11-01"]) == ("2024-12-14", 2)
    assert generate.edition_start("Magic: The Gathering", ["2020-01-01", "2026-06-01"]) == none     # other games


def test_rolling_periods():
    # "last N months" only where GW changes the meta often (agreed with the user): none for Warcry, Blood Bowl,
    # Horus Heresy, Middle-earth; 3 and 6 for The Old World; 1, 3 and 6 for the games with quarterly updates
    rolling = lambda name: generate.ROLLING_MONTHS.get(generate.common.norm(name), [1, 3, 6])   # noqa: E731
    for name in ("Warcry", "Blood Bowl", "Horus Heresy", "Middle Earth", "Middle-earth Strategy Battle Game"):
        assert rolling(name) == [], name
    assert rolling("Warhammer The Old World") == rolling("Warhammer: The Old World") == [3, 6]
    for name in ("Warhammer Underworlds", "Kill Team", "Age of Sigmar", "Age of Sigmar: Spearhead", "Warhammer 40,000"):
        assert rolling(name) == [1, 3, 6], name
    assert generate.FEW_EVENTS == {"warcry", "blood bowl"}


def test_fill_header_puts_name_and_subtitle_into_the_html():
    page = '<h1 id="title"></h1>\n    <div class="subtitle" id="subtitle"></div>\n'
    meta = {"game": "Kill Team & co", "start": "2018-01-01", "end": "2026-11-21"}
    data = {"sources": ["Best Coast Pairings", "Shadeglass"], "sourcesShort": ["BCP", "SG"]}
    assert generate.fill_header(page, meta, data) == (
        '<h1 id="title">Kill Team &amp; co</h1>\n    <div class="subtitle" id="subtitle" title="Best Coast Pairings + Shadeglass">'
        '2018-01-01 – 2026-11-21<span class="sep"> · </span><span class="srcs">BCP+SG</span></div>\n')
    assert '<span class="srcs">Best Coast Pairings</span>' in generate.fill_header(page, meta, {"sources": ["Best Coast Pairings"]})
    tabs = ('<nav class="tabs" id="tabs">\n    <button data-view="factions" id="tab-factions"></button>\n'
            '    <button data-view="nemesis" id="tab-nemesis" hidden>Nemesis</button>\n  </nav>')
    assert generate.fill_header(tabs, meta, data) == (                     # no Nemesis statistics: no Nemesis tab
        '<nav class="tabs" id="tabs">\n    <button data-view="factions" id="tab-factions"></button>\n  </nav>')
    assert '<button data-view="nemesis" id="tab-nemesis">Nemesis</button>' in generate.fill_header(
        tabs, meta, dict(data, nemesis={"lists": {}}))                       # Underworlds: shown from the start
    with open(os.path.join(generate.TEMPLATE, "index.html"), encoding="utf-8") as fh:
        template = fh.read()
    other = generate.fill_header(template, meta, data)                     # nor the Nemesis section
    assert 'data-view="nemesis"' not in other and "nem-combo" not in other and 'id="nem-only"' in other
    assert other.count("<section") == other.count("</section>") and '<footer id="footer">' in other
    wu = generate.fill_header(template, meta, dict(data, nemesis={"lists": {}}))
    assert '<section class="view" data-view="nemesis" hidden>' in wu and 'id="nem-c2-table"' in wu


def test_english_texts_from_i18n_js():
    en = generate.english_texts()
    assert en["overview"] == "Overview" and en["gtOnlyShort"] == "GT" and en["factionPlural"]["Warband"] == "Warbands"
    assert isinstance(en["minEntriesShort"], dict)                       # plural forms, not a phone variant


def test_fill_texts_puts_english_into_the_html():
    page = ('<button data-view="overview" class="on" data-i18n="overview"></button>\n'
            '<span data-i18n="gtOnly"></span><span data-i18n="minEntries"></span>\n'
            '<input class="search" data-i18n-ph="ph">\n<button data-view="factions" id="tab-factions"></button>\n')
    en = {"overview": "Overview & co", "gtOnly": "Grand Tournaments only", "gtOnlyShort": "GT",
          "minEntries": "Minimum entries:", "minEntriesShort": {"one": "{n}"}, "ph": "Search \"x\"",
          "factionPlural": {"Warband": "Warbands"}}
    assert generate.fill_texts(page, en, "Warband") == (
        '<button data-view="overview" class="on" data-i18n="overview">Overview &amp; co</button>\n'
        '<span data-i18n="gtOnly"><span class="long">Grand Tournaments only</span><span class="short">GT</span></span>'
        '<span data-i18n="minEntries">Minimum entries:</span>\n'
        '<input class="search" data-i18n-ph="ph" placeholder="Search &quot;x&quot;">\n'
        '<button data-view="factions" id="tab-factions" data-i18n-faction="Warband">Warbands</button>\n')
    assert 'data-i18n-faction="Kill teams">Kill teams</button>' in generate.fill_texts(page, en, "Kill teams")   # no plural: as it is
    with open(os.path.join(generate.TEMPLATE, "index.html"), encoding="utf-8") as fh:
        filled = generate.fill_texts(fh.read(), generate.english_texts(), "Faction")
    assert not re.search(r'data-i18n="\w+"[^>]*></', filled)                 # every text of the template filled


def test_address_towns():
    # New Recruit's free-text address: the towns named by the other events of the same country are known
    bcp = event("bcp", "A", city="Olomouc")
    nr = dict(event("newrecruit", "B"), address="Olomouc, Stupkova 952/18, místnost 448")
    unknown = dict(event("newrecruit", "C", country="PL"), address="Stupkova 952/18, Olomouc")   # another country
    generate.address_towns([bcp, nr, unknown])
    assert nr["city"] == "Olomouc" and unknown["city"] == "" and "address" not in nr and "address" not in unknown
    moscow = event("bcp", "D", country="RU", city="Moskva")       # every source's town gets its local name
    generate.address_towns([moscow])
    assert moscow["city"] == "Москва"


def test_known_coords_keep_events_apart():
    # a town placed only by the whole database's venues (countries.KNOWN_COORDS) keeps similar names apart:
    # New Recruit "Arca Negra The Old World (21 Septiembre)" in Leganés ≠ BCP "The Old world 2d6 Septiembre" in Málaga
    import countries
    malaga = dict(event("bcp", "The Old world 2d6 Septiembre", country="ES", city="Málaga"), lat=36.71, lon=-4.45)
    leganes = event("newrecruit", "Arca Negra The Old World (21 Septiembre)", country="ES", city="Leganés")
    assert len(generate.dedupe([malaga, leganes])[0]) == 1           # Leganés without a position: merged
    countries.KNOWN_COORDS[("ES", "leganes")] = (40.33, -3.74)
    try:
        assert len(generate.dedupe([malaga, leganes])[0]) == 2
    finally:
        del countries.KNOWN_COORDS[("ES", "leganes")]


def test_excel_keeps_newest_events():
    # Excel's row limit: whole days are left out from the oldest until the events and the results fit
    data = {"events": {"date": ["2025-01-01", "2025-01-02", "2025-01-02", "2025-01-03"]},
            "results": {"e": [0, 0, 1, 1, 2, 3, 3]}}
    assert generate.excel_first_event(data, 7) == 0
    assert generate.excel_first_event(data, 6) == 1      # event 0 does not fit whole
    assert generate.excel_first_event(data, 5) == 1
    assert generate.excel_first_event(data, 4) == 3      # 2025-01-02 only as a whole day
    assert generate.excel_first_event({"events": data["events"], "results": {"e": []}}, 2) == 3   # too many events
