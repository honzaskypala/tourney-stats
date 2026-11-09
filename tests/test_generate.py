"""Generator rules (generate.py): excluded events, leagues, rounds, Grand Tournaments, duplicates, factions."""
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


def test_test_and_placeholder_names():
    test_name = lambda s: bool(generate.TEST_NAME.search(s))                  # noqa: E731
    generic = lambda s: bool(generate.GENERIC_NAME.match(generate.common.norm(s)))   # noqa: E731
    assert test_name("Test event") and test_name("Underworlds TEST")
    assert not test_name("Contest of Champions") and not test_name("Testing grounds")
    assert all(generic(n) for n in ("New Tournament", "Nowy turniej", "Event 2", "Untitled"))
    assert not generic("Warhammer Underworlds Tournament")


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
    assert generate.rounds_played(event(fetched=False)) is None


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
    # generic words ("Warhammer Underworlds Tournament") are ignored when comparing the names' words
    assert len(generate.dedupe([event("bcp", "Warhammer Underworlds Tournament Kraków Spring"),
                                event("shadeglass", "Kraków Spring")])[0]) == 1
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
    # the most common spelling names the faction
    assert build_factions({("jawsofitzl", "Jaws of Itzl"): 2, ("jawsofitzl", "The Jaws of Itzl"): 1}) == ["Jaws of Itzl"]


def test_vs_classified():
    classified = lambda k: k in ("kasrkin", "angels")                 # noqa: E731
    events = [{"format": "classified"}, {"format": "declassified"}]
    results = [
        dict(result("kasrkin", w=2, l=1), e=1, opp=[("angels", "w"), ("pathfinders", "w"), ("kasrkin", "l")]),
        dict(result("kasrkin", w=2, t=1), e=0),     # no opponents, Classified event: every game counts
        dict(result("kasrkin", w=2, t=1), e=1),     # no opponents elsewhere: none
    ]
    out = generate.vs_classified(results, events, classified)
    assert out == {"wc": [1, 2, 0], "tc": [0, 1, 0], "lc": [1, 0, 0]}, out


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
