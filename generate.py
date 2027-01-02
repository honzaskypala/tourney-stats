#!/usr/bin/env python3
"""Generate an offline HTML dashboard (and Excel workbooks) from the crawled data.

Example:
    python3 generate.py --game underworlds --start 2025-01-01 --end 2026-10-31

The output is a folder (default dashboards/<game>_<from>_<to>/) – just open index.html.
The dashboard is bilingual (Czech/English): the language comes from the browser
settings, English is the default. Excel is created in both languages.
"""
import argparse
import bisect
import collections
import contextlib
import datetime as dt
import difflib
import hashlib
import html
import json
import os
import re
import shutil
import sys
import types

import common
import countries
import formats
from games import gw_worlds
from games import kt_classified
import links
import sources
from games import wu_nemesis
from games import wu_news

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "template")
LANGS = ("cs", "en")

# Reasons for excluding events (codes; the dashboard and Excel translate the texts)
SKIP_TEXT = {
    "test": ("testovací turnaj", "test event"),
    "testName": ("slovo „test“ v názvu (i „Test01“, „prueba“…)", "the word \"test\" in the name (also \"Test01\", \"prueba\"…)"),
    "future": ("budoucí turnaj", "future event"),
    "fewPlayers": ("méně než 2 hráči (neuskutečněný turnaj)", "fewer than 2 players (did not take place)"),
    "fewRounds": ("méně než 2 odehraná kola (testovací turnaj)", "fewer than 2 rounds played (test event)"),
    "league": ("liga (dlouhodobá soutěž, ne jednorázový turnaj)", "league (long-running competition, not a single tournament)"),
    "duplicate": ("duplicita – stejný turnaj v jiném zdroji", "duplicate – the same event in another source"),
    "genericName": ("obecný název bez obsahu (např. „New Tournament“)", "a generic placeholder name (e.g. \"New Tournament\")"),
    "otherGame": ("jiná hra v názvu (např. „Unmatched“, u AoS „Spearhead“)", "another game in the name (e.g. \"Unmatched\", for AoS \"Spearhead\")"),
}

# Events of another game entered under this one: a Prague group ran its Unmatched tournaments on BCP as
# Warhammer Underworlds events ("Turnaj Unmatched ÚDKH"); Age of Sigmar Spearhead (its own game, own armies)
# is entered as Age of Sigmar on ChampionsHub and often on BCP too ("4 Spearhead w Poznańskim Wargamerze!");
# card game events on BCP as Warhammer 40,000 ("Yu-Gi-Oh! - 3v3 Team Challenge #2 - Malvern", "Digimon Team Event",
# "Magic: the Gathering - Modern 3v3 Team Challenge!"; not "MTG Osan Tabletop presents MAY 40k RTT" – a shop's name)
OTHER_GAMES = [r"unmatched", r"yu[- ]?gi[- ]?oh", r"digimon", r"magic:?\s+the\s+gathering"]
OTHER_GAME = re.compile(r"\b(?:%s)\b" % "|".join(OTHER_GAMES), re.IGNORECASE)


def is_aos(name):
    return common.norm(name) in ("age of sigmar", "warhammer age of sigmar")


def points_default(name):
    """The standard points limit (format key, formats.py) of a game whose formats are the points limit:
    Age of Sigmar, Warhammer 40,000 and The Old World 2000, Horus Heresy 3000 (agreed with the user); None for other
    games."""
    if is_aos(name) or common.is_40k(name):
        return "2000"
    return {"horus heresy": "3000", "warhammer the old world": "2000"}.get(common.norm(name))


def is_points_game(name):
    """Games whose formats are the points limit (points_default)."""
    return points_default(name) is not None


# Events of a points game that name no points limit are most likely the standard size (points_default) – when they are
# real tournaments (at least 8 players or 3 rounds) and the source does not name another format (ChampionsHub "OTHER":
# Path to Glory…); agreed with the user
DEFAULT_MIN_PLAYERS, DEFAULT_MIN_ROUNDS = 8, 3


def is_full_event(e):
    return not e.get("format_hint") and ((e["players"] or len(e["results"])) >= DEFAULT_MIN_PLAYERS
                                         or rounds_known(e) >= DEFAULT_MIN_ROUNDS)


# Age of Sigmar Spearhead: also Polish "Spearheady", misspelt "Spear Head", "Spaerhead", "Spearhed", "Sperhead",
# "Speahead"; GW's own names: Spanish "Punta de lanza", French "Fer de Lance", German "Speerspitze", Japanese
# "スピアヘッド" (Italian keeps "Spearhead"; GW translates it into no other language)
SPEARHEAD = re.compile(r"\bsp(?:ea|ae|e|a)r\s*-?\s*h(?:ea|ae|e)d\w*|\bspeahead\w*|\bpunta\s+de\s+lanza\b"
                       r"|\bfer\s+de\s+lance\b|\bspeerspitze\w*|スピアヘッド", re.IGNORECASE)
OTHER_GAME_BY_GAME = [(is_aos, SPEARHEAD),
                      # Warhammer 40,000 Boarding Actions (also "Boarding Patrol", its 500 pts games): its own small
                      # game (agreed with the user); Combat Patrol is a 40K format (formats.py)
                      (common.is_40k, re.compile(r"\bboarding\s+(?:actions?|patrols?)"
                                                 r"|\babordaje\w*|\babbordaggio"
                                                 # Age of Sigmar events entered as 40K on BCP ("ELBCOAST CUP 16 AGE OF SIGMAR")
                                                 r"|\baos\b|\bage\s+of\s+sigmar"
                                                 # Warcry, Trench Crusade and The Old World events entered as 40K on BCP
                                                 # ("Easter Warcry Event", "Old World Event"); not the shop "Old World Games"
                                                 r"|\bwarcry\b|\btrench\s+crusade\b|\bold\s+world\b(?!\s+games)", re.IGNORECASE))]


# A game also entered under another one ("host"): its events are looked for in the host game's data already in the
# database (not crawled for it) by their names. Their factions are the host game's (Age of Sigmar armies, not Spearhead
# armies), so they count in event statistics but not in faction statistics (agreed with the user).
HOST_GAMES = [(common.is_spearhead, "Age of Sigmar", SPEARHEAD)]


def host_game(game_name):
    """(host game name, name regex) of a game also entered under another game, else (None, None)."""
    return next(((host, rx) for applies, host, rx in HOST_GAMES if applies(game_name)), (None, None))


def resolve_host(db, game_name, selected):
    """{source key: game} of the host game in the database (no API: only games the crawler knows), and its name
    regex; ({}, None) for other games."""
    host, rx = host_game(game_name)
    if not host:
        return {}, None
    found = {}
    for src in selected:
        g, _ = common.find_game(host, sources.games(db, src), fuzzy=False)
        if g:
            found[src.key] = g
    return found, rx


def other_game(game_name):
    """Regex of names of other games entered under `game_name`."""
    own = [g for g in OTHER_GAMES if re.search(g, game_name, re.IGNORECASE)]   # a Magic dashboard keeps "Magic: the Gathering"
    names = [r"\b(?:%s)\b" % "|".join(g for g in OTHER_GAMES if g not in own)]
    extra = [p.pattern for applies, p in OTHER_GAME_BY_GAME if applies(game_name)]
    return re.compile("|".join(names + extra), re.IGNORECASE)

# Events named e.g. "test", "Warhammer Underworlds Test", "Fake Tester Tournament", "Test01", "PS_TEST", "testtt",
# "Testi", Spanish "Prueba" / "Torneo Prueba" / "Testeo", or "Testing 123" are not real tournaments. Digits and
# underscores separate words here; "Contest", "testujemy format BO2" and "Testing grounds" / "Renegade Testing RTT" stay.
# A name that is a single word starting with "test" ("Testklero", "TestEvent", "Testevent4") is a test as well, except
# real words ("Testament", "Testify", "Testosterone", "Testudo"…); in longer names such words stay ("Świąteczne Testy w BH").
TEST_NAME = re.compile(r"^test(?!ament|arossa|if[iy]|igo|imon|osteron|udo)[^\W\d_]*\d*$|"
                       r"(?<![^\W\d_])(?:test(?:t*|\d*|i|er|eo)|prueba|testing(?=\W*(?:\d|$)))(?![^\W\d_])", re.IGNORECASE)
# A name with a test word that says what was tried ("Terrain Test RTT", "11th Ed Test Event", "New Mission Test") or has
# another meaning ("Test Your List", "Test & Tune") is a real tournament when it has enough players and rounds. A name
# of the tested thing alone ("Test format", "Beta Test": under three words) is a test, and so is "Test Run" without a
# word saying of what ("BCP Test Run"), not "40k Duos Test Run".
_TESTED = (r"(?:terrain|missions?|formats?|rules?(?:\s*(?:packs?|sets?))?|rulespacks?|rulepacks?|rulesets?|ghb\d*|"
           r"\d+(?:st|nd|rd|th)\s+ed(?:ition)?|new\s+edition|chess\s*clocks?)")
_TEST, _GAP = r"(?:test(?:ing|eo|\d+)?|prueba)", r"\W+(?:\w+\W+){0,2}?"
TRIAL_NAME = re.compile(
    r"^(?=\W*\w+(?:\W+\w+){2}).*(?:"
    rf"\b{_TESTED}{_GAP}{_TEST}\b|\b{_TEST}{_GAP}{_TESTED}\b|"
    r"\b(?:beta|blitz|endurance|bo\s?[1-5]|\d+\s*(?:pts?|pkt|points?)|\d+\s+round\s+\w+)\W+test\b|\btest[\s-]+drive\b|"
    r"\b(?!(?:a|an|my|the|our|bcp|app|beta|first|second|another|just|test\w*)\b)[^\W\d_]+\W+test[\s-]+run\b)|"
    r"\btest\s+your\s+lists?\b|\btest\s*(?:&|and|n|\+)\s*tune\b", re.IGNORECASE)
TRIAL_MIN_PLAYERS, TRIAL_MIN_ROUNDS = 4, 2
# Events whose whole name is a placeholder ("New Tournament", "Nowy turniej", "Event 2") – organisers'
# trial events; "Warhammer Underworlds Tournament" is a real name and does not match.
GENERIC_NAME = re.compile(r"^(?:(?:new|nuevo|nueva|nouveau|nowy|neues|novy|nuovo)\s+)?"
                          r"(?:tournament|torneo|tournoi|turniej|turnier|turnaj|event|evento|untitled|tourny)(?:\s+\d+)?$")
# An event whose format the name and description do not tell is a Nemesis event when most players
# entered a decklist and practically all of them are Nemesis decks (Warhammer Underworlds only).
DECKS_PLAYERS_SHARE = 0.75      # share of players with a recognised decklist
DECKS_NEMESIS_SHARE = 0.9       # share of those lists that are Nemesis decks
DECKS_MIN = 3

# Faction statistics only use events with at least this many players: in tiny events one result
# moves the percentile and win rate too much (the winner of 3 players = the winner of 100).
MIN_FACTION_FIELD = 6
# an event where at least this share of players (and this many) has one faction is left out of faction statistics:
# a faction not filled in (BCP then shows the game's first faction – Age of Sigmar "Beasts of Chaos", after it left
# "Blades of Khorne") or a themed event ("Deathwatch Deathmatch"); agreed with the user
SAME_FACTION_SHARE, SAME_FACTION_MIN = 0.75, 5
# What a game calls its factions when the sources say only "Faction" (normalised game name → label;
# the dashboard translates the label: Team → Tým / Týmy, Teams)
FACTION_LABEL = {"kill team": "Team"}
# The dashboard's title when the sources' name is not the right one (normalised game name → title; agreed with the user)
GAME_TITLE = {"middle earth": "Middle-earth SBG", "middle earth strategy battle game": "Middle-earth SBG"}
# The rolling "last N months" periods make sense where Games Workshop changes the meta often (quarterly balance
# updates: 40K, AoS, Spearhead, Kill Team, Underworlds – 1, 3 and 6 months); other games (normalised name → months)
# get fewer or none, only calendar years (agreed with the user)
ROLLING_MONTHS = {"warcry": [], "blood bowl": [], "horus heresy": [], "middle earth": [],
                  "middle earth strategy battle game": [], "warhammer the old world": [3, 6]}
# games with so few events that most months have fewer than 5: the monthly average players per event is drawn for
# every month with an event (agreed with the user)
FEW_EVENTS = {"warcry", "blood bowl"}
# Czech names of the labels for the Czech Excel workbook
FACTION_LABEL_CS = {"Warband": "Warbanda", "Faction": "Frakce", "Army": "Armáda", "Team": "Tým", "Alliance": "Aliance"}

# Data rows that fit on one Excel sheet (1,048,576 rows including the header)
EXCEL_MAX_ROWS = 1048575

# Excel workbook texts: key -> (Czech, English)
XL = {
    "info": ("Info", "Info"), "game": ("Hra", "Game"), "from": ("Období od", "Period from"),
    "to": ("Období do", "Period to"), "generated": ("Vygenerováno", "Generated"), "source": ("Zdroj", "Source"),
    "sourceVal": ("{sources} (neoficiální API)", "{sources} (unofficial API)"),
    "note": ("Poznámka", "Note"),
    "noteVal": ("Účast = počet hráčů zapsaných na turnaji. Percentil 100 = vítěz, 0 = poslední.",
                "Attendance = players registered at an event. Percentile 100 = winner, 0 = last place."),
    "events": ("Turnaje", "Events"), "months": ("Měsíce", "Months"), "countries": ("Země", "Countries"),
    "results": ("Výsledky", "Results"),
    "date": ("Datum", "Date"), "month": ("Měsíc", "Month"), "event": ("Turnaj", "Event"), "city": ("Město", "City"),
    "country": ("Země", "Country"), "continent": ("Kontinent", "Continent"), "players": ("Hráčů", "Players"),
    "hasResults": ("Výsledky", "Results"), "link": ("Odkaz", "Link"), "yes": ("ano", "yes"), "no": ("ne", "no"),
    "eventCount": ("Turnajů", "Events"), "attendance": ("Účastí hráčů", "Attendance"),
    "avgPlayers": ("Ø hráčů na turnaj", "Avg players per event"),
    "wins": ("Výher", "Wins"), "draws": ("Remíz", "Draws"), "losses": ("Proher", "Losses"),
    "winRate": ("Win rate %", "Win rate %"), "avgPct": ("Ø percentil", "Avg percentile"),
    "firsts": ("1. místa", "1st places"), "top3": ("Pódium", "Podium"), "placing": ("Umístění", "Placing"),
    "placedPlayers": ("Hráčů s umístěním", "Players with placing"),
    "format": ("Formát", "Format"), "formats": ("Formáty", "Formats"), "unknownFormat": ("Neznámý", "Unknown"),
    "sharePct": ("Podíl %", "Share %"),
    "cut": ("Omezení", "Limit"),
    "cutVal": ("Jen turnaje od {date}: starší se nevejdou do limitu řádků Excelu.",
               "Only events since {date}: older ones do not fit in Excel's row limit."),
}


LEAGUE_WORD = re.compile(r"\b(?:leagues?|liga|ligy|ligi|ligii|lize|ligue|lega|liiga|ligaen|ligan|ліга|лига)\b", re.IGNORECASE)


def rounds_played(e):
    """Rounds with results: the most games one player played (a bye is not a game), or more when the
    source's event status says so (BCP `rounds_hint` – team events and old events have no per-player
    games). None = nothing is known (details not downloaded, or the source says the standings are not published –
    `standings_hidden`, T³ events without results) or the event has placings – the organiser
    may have entered only the final standings, so it is kept. Two or more players all placed equal are no
    standings: BCP and ChampionsHub put everyone 1st in an event that never started (an empty second copy
    of BCP "Thunderworlds Clash! - July")."""
    placings = [r["placing"] for r in e["results"] if r["placing"]]
    if not e["fetched"] or e.get("standings_hidden") or len(placings) == 1 or len(set(placings)) > 1:
        return None
    return rounds_known(e)


def rounds_known(e):
    """Rounds played as far as the data tells: the most games one player played (a bye is not a game)
    or the BCP event status (`rounds_hint`); 0 = unknown (e.g. only the final standings were entered)."""
    games = max((r["w"] + r["t"] + r["l"] + (r.get("mirrors") or 0) for r in e["results"]), default=0)
    return max(games, e.get("rounds_hint") or 0)


GT_MIN_PLAYERS, GT_MIN_ROUNDS = 16, 4


def is_gt(e):
    """Grand Tournament = at least 16 players and at least 4 rounds played (unknown rounds = not a GT)."""
    return (e["players"] or len(e["results"])) >= GT_MIN_PLAYERS and rounds_known(e) >= GT_MIN_ROUNDS


def is_league(e):
    """Leagues are not single tournaments. Sources rarely flag them (BCP never does in practice),
    so a long event counts as a league, and so does an event of 3+ days with "league" in its name;
    a one-day "4th round of the Czech league" stays a tournament."""
    days = (common.parse_date(e["end"]) - common.parse_date(e["date"])).days if e["end"] >= e["date"] else 0
    return e["league"] or days >= 7 or (days >= 3 and bool(LEAGUE_WORD.search(e["name"])))


def _results_count(e):
    return sum(1 for r in e["results"] if r["placing"])


SAME_PLACE_KM = 10       # events with known places this far apart are never duplicates
# generic words left out when the names of two events are compared
NAME_STOP_WORDS = {"warhammer", "underworlds", "tournament", "torneo", "turniej", "turnaj", "tournoi", "turnier",
                   "clash", "event", "the", "of", "de", "del", "la", "el", "and", "y"}


def _name_words(e):
    return [w for w in common.norm(e["name"]).split() if w not in NAME_STOP_WORDS and len(w) > 1]


def _similar_names(a, b):
    wa, wb = _name_words(a), _name_words(b)
    jacc = len(set(wa) & set(wb)) / len(set(wa) | set(wb)) if wa and wb else 0
    # string similarity without the generic words too: "Warhammer Underworlds Grand Clash Kraków" and
    # "… Warszawa" are 90 % alike as a whole, but "grand krakow" and "grand warszawa" are not
    # (names made only of generic words are compared whole)
    ratio = difflib.SequenceMatcher(None, " ".join(wa) if wa and wb else common.norm(a["name"]),
                                    " ".join(wb) if wa and wb else common.norm(b["name"])).ratio()
    return jacc >= 0.5 or ratio >= 0.75


def _similar_field(a, b):
    """Differently named copies: the same number of players and the same city or a similar field of factions."""
    if not (a["players"] and a["players"] == b["players"] and a["players"] >= 4):
        return False
    if a["city"] and common.norm(a["city"]) == common.norm(b["city"]):
        return True
    fa = collections.Counter(r["fkey"] for r in a["results"] if r["fkey"])
    fb = collections.Counter(r["fkey"] for r in b["results"] if r["fkey"])
    return bool(fa and fb and sum((fa & fb).values()) / sum((fa | fb).values()) >= 0.6)


def _same_event(a, b, position):
    """True when `a` and `b` look like one event (`position`: {id(event): its place or None})."""
    # events held in different places are different events, whatever their names
    pa, pb = position[id(a)], position[id(b)]
    if pa and pb and countries.km(pa, pb) >= SAME_PLACE_KM:
        return False
    return _similar_names(a, b) or _similar_field(a, b)


def dedupe(events):
    """The same tournament may be published in more than one source. Events of different sources
    on the same or neighbouring day, in the same country, with a similar name are one event – unless
    their known places are SAME_PLACE_KM or more apart; the copy with played games is kept (a source that runs the
    event – pairings, results of rounds – over one with only the final standings, e.g. T³), then the one with more
    results, then more players (on a tie the source listed first in sources.SOURCES)."""
    order = {s.key: i for i, s in enumerate(sources.SOURCES)}
    position = dict(zip(map(id, events), countries.event_positions(events)))
    keep, dropped = [], []
    by_day = collections.defaultdict(list)
    for e in sorted(events, key=lambda e: (rounds_known(e) == 0, -_results_count(e), -(e["players"] or 0),
                                           order[e["source"]])):
        day = common.parse_date(e["date"])
        country = countries.lookup(e["raw_country"])
        dup = next((k for d in (-1, 0, 1) for k in by_day[day + dt.timedelta(days=d)]
                    if k["source"] != e["source"] and countries.lookup(k["raw_country"]) == country
                    and _same_event(k, e, position)), None)
        if dup:
            dropped.append((e, dup))
            continue
        keep.append(e)
        by_day[day].append(e)
    return sorted(keep, key=lambda e: e["date"]), dropped


def address_towns(events, db=None):
    """Towns before the duplicates are looked for: the local name of every town ("Moscow" → Москва,
    countries.local_town); an event that has only a postcode (BCP) gets the most common town of the database's
    events of its country with that postcode (sources.known_towns: "602 00" → Brno-střed), otherwise none;
    an event that has only a free-text address (New Recruit) gets countries.text_town with
    the towns named in the whole database (sources.known_towns, every game – Olomouc is in no other source of The
    Old World), in this run and in CITY_COORDS; their positions in the whole database go to countries.KNOWN_COORDS
    (a Leganés event must not merge with one in Málaga)."""
    known = collections.defaultdict(set)
    postcodes = {}
    for e in events:
        if e.get("postcode"):
            postcodes[id(e)] = (countries.lookup(e["raw_country"]), countries.postcode_key(e.pop("postcode")))
    if db is not None and (postcodes or any(e.get("address") for e in events)):
        _database_towns(db, events, postcodes, known)
    for iso, town in countries.CITY_COORDS:
        known[iso].add(town)
    for e in events:
        if e["city"]:
            iso = countries.lookup(e["raw_country"])
            e["city"] = countries.local_town(e["city"], iso)
            known[iso].add(countries._town_key(e["city"]))
    _address_towns(events, known)


def _database_towns(db, events, postcodes, known):
    """The towns of the whole database into `known`, their positions into countries.KNOWN_COORDS, and the town of
    every event with only a postcode (`postcodes`: {id(event): (ISO2, postcode key)})."""
    db_towns, db_coords, postcode_towns = sources.known_towns(db, postcodes.values())
    for iso, towns in db_towns.items():
        known[iso] |= towns
    countries.KNOWN_COORDS.update(db_coords)      # positions of these towns for dedupe and the map
    for e in events:
        if id(e) in postcodes:
            e["city"] = postcode_towns.get(postcodes[id(e)], "")


def _address_towns(events, known):
    """The town of every event with only a free-text address: one of the `known` towns of its country named in it."""
    for e in events:
        address = e.pop("address", None)
        if address:
            iso = countries.lookup(e["raw_country"])
            e["city"] = countries.text_town(address, iso, known[iso]) or ""


def deck_format(e):
    """'nemesis' when the event's decklists show a Nemesis event (see DECKS_*), otherwise None."""
    lists = [r["nem"] for r in e["results"] if r.get("nem")]
    nem = sum(1 for x in lists if x["nemesis"])
    players = e["players"] or len(e["results"])
    if nem >= DECKS_MIN and len(lists) >= DECKS_PLAYERS_SHARE * players and nem >= DECKS_NEMESIS_SHARE * len(lists):
        return "nemesis"
    return None


# What compact() needs to know about the game (see load)
Rules = collections.namedtuple("Rules", "game_formats catalog kill_team classified default_format faction_map rulespacks",
                               defaults=[None])


def load(db, found, start, end, game_formats, catalog=None, kill_team=False, classified=None, other=OTHER_GAME,
         default_format=None, faction_map=None, host=None, host_match=None, rulespacks=None):
    """Load the events of every source, drop the ones that do not count and convert them to a compact form.
    `host` ({source key: game}, resolve_host) adds the events of the host game whose names match `host_match` –
    in event statistics, not in faction statistics.
    `catalog` (wu_nemesis.Catalog, Warhammer Underworlds only) recognises the players' decklists;
    Kill Team (`kill_team`) detects Classified tournaments with `classified` (kt_classified.Classified or None).
    `faction_map` (common.faction_map_40k) renames sub-factions to their parent army or drops them, or
    (common.faction_map_blood_bowl, faction_map_horus_heresy, faction_map_old_world) renames Blood Bowl teams,
    Horus Heresy and The Old World factions to their official names."""
    rules = Rules(game_formats, catalog, kill_team, classified, default_format, faction_map, rulespacks)
    kept, skipped, faction_label = _read_events(db, found, host or {}, host_match, start, end, rules, other)
    address_towns(kept, db)
    kept, dropped = dedupe(kept)
    if dropped:
        skipped["duplicate"] += len(dropped)
    events, results, faction_out, deck_stats = _split_results(kept)
    return events, results, faction_label, skipped, dropped, faction_out, deck_stats


def _read_events(db, found, host, host_match, start, end, rules, other):
    """The events that count, compacted at once as the sources yield them one by one (the host game's ones marked
    `host`), the excluded ones counted by reason, and the faction label of the game's own events."""
    today = dt.date.today().isoformat()
    skipped = collections.Counter()
    kept = []
    faction_label = None
    for games, from_host in ((found, False), (host, True)):
        for src in sources.SOURCES:
            if src.key not in games:
                continue
            for e in (src.load(db, games[src.key], start, end, only=host_match.search) if from_host
                      else src.load(db, games[src.key], start, end)):
                reason = skip_reason(e, today, other)
                if reason:
                    skipped[reason] += 1
                else:
                    kept.append(dict(compact(e, rules), host=from_host))
                    if not from_host:
                        faction_label = faction_label or e["faction_label"]
    return kept, skipped, faction_label


def is_trial(e):
    """A real tournament where rules, missions, a format or terrain were tried (TRIAL_NAME), not a test entry.
    Unknown rounds (only final standings) are not enough: the name alone does not tell it from a test."""
    return bool(TRIAL_NAME.search(e["name"])) and (e["players"] or len(e["results"])) >= TRIAL_MIN_PLAYERS \
        and rounds_known(e) >= TRIAL_MIN_ROUNDS


def skip_reason(e, today, other):
    """Why the event does not count (a SKIP_TEXT key), None when it counts; `other`: other_game()."""
    if e["test"]:
        return "test"
    if TEST_NAME.search(e["name"]) and not is_trial(e):
        return "testName"
    if GENERIC_NAME.match(common.norm(e["name"])):
        return "genericName"
    if other.search(e["name"]):
        return "otherGame"
    if e["date"] > today:
        return "future"
    if is_league(e):
        return "league"
    if e["players"] is not None and e["players"] < 2:
        return "fewPlayers"
    if rounds_played(e) is not None and rounds_played(e) < 2:
        return "fewRounds"
    return None


def compact(e, rules):
    """What the rest needs of an event (its format decided here, while the description is at hand): the sources'
    full events of a big game (Warhammer 40,000: 300,000 results with descriptions and decklists) did not fit
    a small server's memory."""
    _map_factions(e, rules)
    fmt, from_decks = event_format(e, rules)
    out = {k: e[k] for k in ("source", "url", "name", "date", "city", "raw_country", "lat", "lon", "online",
                             "players", "fetched")}
    if e.get("address") and not e["city"] and not e["online"]:
        out["address"] = e["address"]
    if e.get("postcode") and not e["city"] and not e["online"]:
        out["postcode"] = e["postcode"]
    if e.get("rounds_hint"):
        out["rounds_hint"] = e["rounds_hint"]       # dedupe: a copy with played games wins (rounds_known)
    out.update(format=fmt, from_decks=from_decks, has_results=any(r["placing"] for r in e["results"]), gt=is_gt(e),
               gt_unknown=(e["players"] or len(e["results"])) >= GT_MIN_PLAYERS and not rounds_known(e),
               mirrors=sum(r.get("mirrors") or 0 for r in e["results"]), alignment_only=bool(e.get("alignment_only")),
               decklists=[(r["nem"]["how"] if r["nem"] else "unrecognised", bool(r["nem"] and r["nem"]["nemesis"]))
                          for r in e["results"] if r.get("decklist")],
               # at most 10 keys: a bigger dict takes almost twice the memory
               results=[{"fkey": r["fkey"], "fname": r["fname"], "placing": r["placing"], "field": r["field"],
                         "w": r["w"], "t": r["t"], "l": r["l"], "opp": r.get("opp"), "nem": r["nem"],
                         "dropped": bool(r.get("dropped"))} for r in e["results"]])
    return out


def _map_factions(e, rules):
    """The event's results with their factions renamed (`faction_map`) and decklists recognised (`catalog`, as "nem")."""
    for r in e["results"]:
        if rules.faction_map and r["fkey"] in rules.faction_map:
            parent = rules.faction_map[r["fkey"]]
            r["fkey"], r["fname"] = parent if parent else (None, "")
        r["nem"] = rules.catalog.parse(r.get("decklist"), e["date"], r["fname"]) if rules.catalog and r.get("decklist") else None


def event_format(e, rules):
    """(the event's format key or None, True when the decklists told it)."""
    game_formats = rules.game_formats
    # the Worlds' rulespack (gw_worlds.py): right after the event's own name and description
    pack = (rules.rulespacks or {}).get(e.get("worlds"))
    # the event's own player pack (gw_series.py) goes the same way; the generic one only when nothing else tells
    series = e.get("rulespack") or {}
    generic = series.get("essentials") if series.get("generic") else None
    pack = pack or (None if generic else series.get("essentials"))
    if rules.kill_team:
        def detect(description, teams):
            return kt_classified.detect_format(e["name"], description, teams, e["date"], rules.classified)
        fmt = detect(e["description"], [])
        if fmt is None and pack:
            fmt = detect(pack, [])
        if fmt is None:
            fmt = detect(e["description"], [r["fname"] for r in e["results"]])
        if fmt is None and generic:
            fmt = detect(generic, [])
    else:
        fmt = formats.detect(game_formats, e["name"], e["description"], e["date"], e["format_hint"]) if game_formats else None
        if fmt is None and game_formats and pack:
            fmt = formats.detect(game_formats, "", pack, e["date"])
    from_decks = False
    if fmt is None and game_formats and rules.catalog:
        fmt = deck_format(e)
        from_decks = bool(fmt)
    if fmt is None and game_formats and e.get("format_fallback"):
        fmt = formats.detect(game_formats, "", "", e["date"], e["format_fallback"])
    if fmt is None and game_formats and generic:
        fmt = formats.detect(game_formats, "", generic, e["date"])
    if fmt is None and rules.default_format and is_full_event(e):
        fmt = rules.default_format
    return fmt, from_decks


def _split_results(kept):
    """The events, and apart the results that count in faction statistics (`e` = the index of their event); the
    results left out of them (the events themselves still count) are counted by reason, the decklists by
    (source, how recognised, Nemesis)."""
    faction_out = collections.Counter()
    deck_stats = collections.Counter()
    events, results = [], []
    for idx, e in enumerate(kept):
        e_results = e.pop("results")
        alignment_only = e.pop("alignment_only")
        for how in e.pop("decklists"):
            deck_stats[(e["source"],) + how] += 1
        if e.pop("from_decks"):
            deck_stats["formatFromDecks"] += 1
        # events whose details are not downloaded yet still count (events, attendance) – reported separately
        events.append(e)
        faction_out["mirrors"] += e.pop("mirrors")
        reason = _faction_exclusion(e, e_results, alignment_only)
        if reason:
            faction_out[reason] += len(e_results)
            continue
        for r in e_results:
            if r.pop("dropped"):
                faction_out["dropped"] += 1
            else:
                r["e"] = idx
                results.append(r)
    return events, results, faction_out, deck_stats


def _faction_exclusion(e, e_results, alignment_only):
    """Why all results of the event are left out of the faction statistics, None when they count."""
    if not e_results:
        return None
    if e["host"]:
        return "hostGame"
    if alignment_only:      # Middle-earth on BCP: only Good / Evil, no army
        return "alignmentOnly"
    if (e["players"] or len(e_results)) < MIN_FACTION_FIELD:
        return "smallEvent"
    same = same_faction(e_results)
    if same:
        e["same_faction"] = same
        return "sameFaction"
    return None


def same_faction(results):
    """"Beasts of Chaos 35/35" when nearly every player of the event has that faction (SAME_FACTION_SHARE), else None."""
    top = collections.Counter(r["fkey"] for r in results if r["fkey"]).most_common(1)
    if not top or top[0][1] < SAME_FACTION_MIN or top[0][1] < SAME_FACTION_SHARE * len(results):
        return None
    name = next(r["fname"] for r in results if r["fkey"] == top[0][0])
    return f"{name} {top[0][1]}/{len(results)}"


def vs_classified(results, events, classified):
    """Kill Team: wins / draws / losses of every result counting only games against teams Classified on the
    event's day (`wc`, `tc`, `lc`). Without per-game opponents (ChampionsHub, BCP events without pairings) all
    games count in a Classified tournament (every opponent was Classified) and none elsewhere."""
    out = {"wc": [], "tc": [], "lc": []}
    for r in results:
        if r.get("opp") is not None:
            day = events[r["e"]]["date"]
            games = [o for k, o in r["opp"] if k and classified.at(k, day)]
        elif events[r["e"]]["format"] == "classified":
            games = ["w"] * r["w"] + ["t"] * r["t"] + ["l"] * r["l"]
        else:
            games = []
        out["wc"].append(games.count("w")); out["tc"].append(games.count("t")); out["lc"].append(games.count("l"))
    return out


def build_nemesis(events, results, catalog):
    """Nemesis decks of players at Nemesis events (columnar; `r` = index into the results arrays).
    Lists with only the decks known have no cards (c = 0)."""
    rows = [(j, r["nem"]) for j, r in enumerate(results)
            if r.get("nem") and r["nem"]["nemesis"] and events[r["e"]]["format"] == "nemesis"]
    if not rows:
        return None
    deck_count = collections.Counter(d for _, n in rows for d in n["decks"])
    decks = sorted(deck_count, key=lambda d: (catalog.edition_of[d], d))
    didx = {d: i for i, d in enumerate(decks)}
    # a card is (edition, name): 1st- and 2nd-edition cards of the same name may differ
    card_keys = sorted({(n["edition"], k) for _, n in rows for k in n["cards"] or []},
                       key=lambda ek: (catalog.cards[ek[0]][ek[1]]["name"], ek[0]))
    cidx = {k: i for i, k in enumerate(card_keys)}
    types = {"Objective": 0, "Ploy": 1, "Upgrade": 2}
    cards = {"name": [], "type": [], "decks": []}
    for ed, k in card_keys:
        c = catalog.cards[ed][k]
        cards["name"].append(c["name"]); cards["type"].append(types.get(c["type"], 1))
        cards["decks"].append(sorted(didx[d] for d in c["decks"] if d in didx))
    return {"decks": decks, "abbr": [catalog.abbr[d] for d in decks], "edition": [catalog.edition_of[d] for d in decks],
            "cards": cards,
            "lists": {"r": [j for j, _ in rows], "d": [[didx[d] for d in n["decks"]] for _, n in rows],
                      "c": [[cidx[n["edition"], k] for k in n["cards"]] if n["cards"] else 0 for _, n in rows]}}


def build(events, results, game_formats):
    """Build the dashboard data structure (columnar format to keep it small)."""
    unknown = countries.resolve_all(events)
    places, no_place = countries.places(events)
    used = sorted({e["iso"] for e in events})
    country_info = {iso: list(countries.describe(iso)) + [countries.POPULATION.get(iso)] for iso in used}  # [cs, en, continent, population in millions]
    factions, fidx = merge_factions(results)
    src_keys = [s.key for s in sources.SOURCES if any(e["source"] == s.key for e in events)]
    ev = _event_columns(events, src_keys)
    fmt_labels = _format_columns(ev, events, game_formats)
    res = {k: [] for k in ("e", "f", "p", "n", "w", "l", "t")}
    for r in results:
        res["e"].append(r["e"]); res["f"].append(fidx.get(r["fkey"], -1)); res["p"].append(r["placing"])
        res["n"].append(r["field"]); res["w"].append(r["w"]); res["l"].append(r["l"]); res["t"].append(r["t"])
    return {"countries": country_info, "continents": {k: list(v) for k, v in countries.CONTINENTS.items()},
            "sources": [s.label for s in sources.SOURCES if s.key in src_keys],
            "sourcesShort": [s.short for s in sources.SOURCES if s.key in src_keys],
            "factions": factions, "formats": fmt_labels, "places": places, "events": ev, "results": res}, unknown, no_place


def merge_factions(results):
    """(faction names, {faction key: index}): key = name normalised across sources, name = most common spelling,
    sorted by name; similar keys merged (_faction_aliases) – the results get the merged keys."""
    alias = _faction_aliases(results)
    names = collections.defaultdict(collections.Counter)
    for r in results:
        if r["fkey"]:
            r["fkey"] = alias[r["fkey"]]
            names[r["fkey"]][r["fname"]] += 1
    for f, fixed in common.FACTION_SPELLING.items():
        if f in names:
            names[f] = collections.Counter({fixed: 1})
    fids = sorted(names, key=lambda f: names[f].most_common(1)[0][0].casefold())
    return [names[f].most_common(1)[0][0] for f in fids], {f: i for i, f in enumerate(fids)}


def _faction_aliases(results):
    """{faction key: the key it is merged into}. Keys that differ only by a typo ("condemners" / "condemnors") or by
    a plural "s" also in short names ("kasrkin" / "kasrkins", "fellgorravager" / "fellgorravagers") are merged into
    the more common one, except pairs in common.FACTION_DISTINCT ("Hunter Cadre" ≠ "Hunter Clade")."""
    counts = collections.Counter(r["fkey"] for r in results if r["fkey"])
    alias, merged = {}, []
    for k in sorted(counts, key=lambda k: -counts[k]):
        target = next((t for t in alias.values() if t == alias.get(t) and frozenset({k, t}) not in common.FACTION_DISTINCT
                       and (k.rstrip("s") == t.rstrip("s") or len(k) > 8
                            and difflib.SequenceMatcher(None, k, t).ratio() >= 0.9)), None)
        alias[k] = target or k
        if target and target != k:
            merged.append((k, target))
    if merged:
        print("  similar faction names merged: " + ", ".join(f"{k} → {t}" for k, t in merged))
    return alias


def _event_columns(events, src_keys):
    """The events as columns (`src` = index into `src_keys`)."""
    ev = {k: [] for k in ("src", "url", "name", "date", "city", "country", "place", "players", "results")}
    for e in events:
        ev["src"].append(src_keys.index(e["source"])); ev["url"].append(e["url"])
        ev["name"].append(e["name"]); ev["date"].append(e["date"])
        ev["city"].append(e["city"]); ev["country"].append(e["iso"]); ev["place"].append(e["place"])
        ev["players"].append(e["players"]); ev["results"].append(1 if e["has_results"] else 0)
    ev["gt"] = [int(e["gt"]) for e in events]   # Grand Tournament: 16+ players, 4+ rounds
    return ev


def _format_columns(ev, events, game_formats):
    """The labels of the formats in the data, and `ev["format"]` (index into them, -1 = unknown) – only when the data
    contains at least two different known formats, else no labels."""
    fmt_keys = [f["key"] for f in game_formats["formats"] if any(e["format"] == f["key"] for e in events)] if game_formats else []
    if len(fmt_keys) < 2:
        return []
    labels = {f["key"]: f["label"] for f in game_formats["formats"]}
    ev["format"] = [fmt_keys.index(e["format"]) if e["format"] in fmt_keys else -1 for e in events]
    return [labels[k] for k in fmt_keys]


class StreamingXmlfile:
    """What openpyxl's sheet writer needs from et_xmlfile.xmlfile, written as it goes. Without lxml, et_xmlfile 1.x
    (the newest for Python 3.6) only pretends: it builds the whole sheet in memory (AoS: 614 MB)."""

    def __init__(self, out, **_):
        self._close = isinstance(out, str)
        self._out = open(out, "wb") if self._close else out

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        if self._close:
            self._out.close()

    @contextlib.contextmanager
    def element(self, tag, attrib=None, nsmap=None, **extra):
        from xml.sax.saxutils import escape
        attrs = "".join(f' {k}="{escape(str(v), {chr(34): "&quot;"})}"' for k, v in dict(attrib or {}, **extra).items())
        self._out.write(f"<{tag}{attrs}>".encode())
        yield
        self._out.write(f"</{tag}>".encode())

    def write(self, arg):
        from xml.sax.saxutils import escape
        self._out.write((escape(arg) if isinstance(arg, str) else self._xml(arg)).encode())

    @classmethod
    def _xml(cls, el):
        """An element as XML text – ElementTree's tostring per cell took half of the generator's time."""
        from xml.etree.ElementTree import tostring
        from xml.sax.saxutils import escape
        if "{" in el.tag or any("{" in k for k in el.attrib):      # namespaced: let ElementTree declare them
            return tostring(el, encoding="unicode")
        attrs = "".join(f' {k}="{escape(str(v), {chr(34): "&quot;"})}"' for k, v in el.attrib.items())
        inner = (escape(el.text) if el.text else "") + "".join(cls._xml(c) for c in el)
        return (f"<{el.tag}{attrs}>{inner}</{el.tag}>" if inner else f"<{el.tag}{attrs} />") + (escape(el.tail) if el.tail else "")


def write_excel(path, data, meta, lang):
    """The Excel workbook of the dashboard data in language `lang`."""
    book = ExcelBook(data, meta, lang)
    if book.since:
        print(f"{os.path.basename(path)}: only events since {book.since} (Excel row limit)")
    for part in (book.info, book.events, book.formats, book.months, book.countries, book.factions, book.results):
        part()
    book.wb.save(path)


def excel_first_event(data, max_rows):
    """The index of the first event of the Excel export: the oldest whole days are left out until both the events and
    the results fit in `max_rows` rows."""
    dates, res_e = data["events"]["date"], data["results"]["e"]   # both ordered by event date
    first = max(len(dates) - max_rows, 0)
    if len(res_e) > max_rows:
        first = max(first, res_e[len(res_e) - max_rows - 1] + 1)
    while 0 < first < len(dates) and dates[first] == dates[first - 1]:
        first += 1
    return first


def _openpyxl():
    """The parts of openpyxl the Excel export needs (exits when it is not installed)."""
    try:
        from openpyxl import Workbook
        from openpyxl.cell import WriteOnlyCell
        from openpyxl.styles import Font, PatternFill
        from openpyxl.utils import get_column_letter
        from openpyxl.worksheet import _writer as sheet_writer
        from openpyxl.xml import LXML
    except ImportError:
        sys.exit("The Excel export needs the openpyxl library: run via .venv/bin/python, "
                 "install it (pip install openpyxl), or use --no-excel.")
    if not LXML:
        sheet_writer.xmlfile = StreamingXmlfile
    return types.SimpleNamespace(Workbook=Workbook, WriteOnlyCell=WriteOnlyCell, Font=Font, PatternFill=PatternFill,
                                 get_column_letter=get_column_letter)


class ExcelBook:
    """An Excel workbook of the dashboard data (write_excel): one method per sheet, in their order."""

    def __init__(self, data, meta, lang):
        self.xl = _openpyxl()
        self.L = LANGS.index(lang)
        self.t = {k: v[self.L] for k, v in XL.items()}
        self.wb = self.xl.Workbook(write_only=True)   # rows go straight to the file: a full workbook took ~170 MB (too much for a small server)
        self.head_font = self.xl.Font(bold=True, color="FFFFFF")
        self.head_fill = self.xl.PatternFill("solid", fgColor="2E2E32")
        self.data, self.meta = data, meta
        self.ev, self.res = data["events"], data["results"]
        # the events and results written: all of them, or only the newest that fit on a sheet
        first, count = excel_first_event(data, EXCEL_MAX_ROWS), len(self.ev["date"])
        self.since = self.ev["date"][first] if first else None
        self.event_rows = range(first, count)
        self.result_rows = range(bisect.bisect_left(self.res["e"], first), len(self.res["e"]))
        self.fl = FACTION_LABEL_CS.get(meta["factionLabel"], meta["factionLabel"]) if lang == "cs" else meta["factionLabel"]

    def cname(self, iso):
        return self.data["countries"][iso][self.L]

    def contname(self, iso):
        return self.data["continents"][self.data["countries"][iso][2]][self.L]

    def fmtname(self, i):
        f = self.ev["format"][i]
        return self.data["formats"][f] if f >= 0 else self.t["unknownFormat"]

    def sheet(self, title, header, rows, widths):
        ws = self.wb.create_sheet(title)
        # write-only: column widths and frozen panes before the first row
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[self.xl.get_column_letter(i)].width = w
        ws.freeze_panes = "A2"
        cells = [self.xl.WriteOnlyCell(ws, value=h) for h in header]
        for c in cells:
            c.font, c.fill = self.head_font, self.head_fill
        ws.append(cells)
        n = 1
        for r in rows:
            ws.append(r)
            n += 1
        ws.auto_filter.ref = f"A1:{self.xl.get_column_letter(len(header))}{n}"

    def info(self):
        t, meta = self.t, self.meta
        ws = self.wb.create_sheet(t["info"])
        ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 16, 80
        for row in [(t["game"], meta["game"]), (t["from"], self.since or meta["start"]), (t["to"], meta["end"]),
                    (t["generated"], meta["generated"]),
                    (t["source"], t["sourceVal"].format(sources=", ".join(self.data["sources"]))), (t["note"], t["noteVal"])]:
            ws.append(row)
        if self.since:
            ws.append((t["cut"], t["cutVal"].format(date=self.since)))

    def events(self):
        t, ev, fmts = self.t, self.ev, self.data["formats"]
        self.sheet(t["events"],
                   [t["date"], t["month"], t["event"], t["city"], t["country"], t["continent"], t["players"]]
                   + ([t["format"]] if fmts else []) + [t["hasResults"], t["source"], t["link"]],
                   [(ev["date"][i], ev["date"][i][:7], ev["name"][i], ev["city"][i], self.cname(ev["country"][i]),
                     self.contname(ev["country"][i]), ev["players"][i]) + ((self.fmtname(i),) if fmts else ())
                    + (t["yes"] if ev["results"][i] else t["no"], self.data["sources"][ev["src"][i]], ev["url"][i])
                    for i in self.event_rows],
                   [11, 9, 45, 18, 20, 16, 8] + ([20] if fmts else []) + [9, 20, 60])

    def formats(self):
        t, ev, fmts = self.t, self.ev, self.data["formats"]
        if not fmts:
            return
        by_fmt = collections.defaultdict(lambda: [0, 0, 0])
        for i in self.event_rows:
            a = by_fmt[self.fmtname(i)]
            a[0] += 1
            if ev["players"][i]:
                a[1] += ev["players"][i]; a[2] += 1
        order = fmts + [t["unknownFormat"]]
        self.sheet(t["formats"], [t["format"], t["eventCount"], t["sharePct"], t["attendance"], t["avgPlayers"]],
                   [(k, a[0], round(100 * a[0] / len(self.event_rows), 1), a[1], round(a[1] / a[2], 1) if a[2] else None)
                    for k, a in sorted(by_fmt.items(), key=lambda kv: order.index(kv[0]))],
                   [22, 10, 10, 14, 20])

    def months(self):
        t, ev = self.t, self.ev
        by_month = collections.defaultdict(lambda: [0, 0])
        for i in self.event_rows:
            k = (ev["date"][i][:7], self.contname(ev["country"][i]))
            by_month[k][0] += 1
            by_month[k][1] += ev["players"][i] or 0
        self.sheet(t["months"], [t["month"], t["continent"], t["eventCount"], t["attendance"]],
                   [(m, c, v[0], v[1]) for (m, c), v in sorted(by_month.items())], [9, 18, 10, 14])

    def countries(self):
        t, ev = self.t, self.ev
        by_country = collections.defaultdict(lambda: [0, 0, 0])
        for i in self.event_rows:
            a = by_country[ev["country"][i]]
            a[0] += 1
            if ev["players"][i]:
                a[1] += ev["players"][i]; a[2] += 1
        self.sheet(t["countries"], [t["country"], t["continent"], t["eventCount"], t["attendance"], t["avgPlayers"]],
                   sorted(((self.cname(k), self.contname(k), a[0], a[1], round(a[1] / a[2], 1) if a[2] else None)
                           for k, a in by_country.items()), key=lambda r: -r[2]),
                   [22, 18, 10, 14, 20])

    def factions(self):
        t, fl = self.t, self.fl
        self.sheet(fl[:31],
                   [fl, t["players"], t["eventCount"], t["wins"], t["draws"], t["losses"], t["winRate"], t["avgPct"],
                    t["firsts"], t["top3"]],
                   sorted(self.faction_rows(), key=lambda r: -r[1]), [32, 8, 9, 8, 8, 8, 11, 13, 10, 8])

    def faction_rows(self):
        """Per faction: name, players, events, W, D, L, win rate %, average percentile, 1st places, podiums."""
        res = self.res
        agg = collections.defaultdict(lambda: {"n": 0, "w": 0, "l": 0, "t": 0, "pct": [], "first": 0, "top3": 0, "ev": set()})
        for j in self.result_rows:
            f = res["f"][j]
            if f < 0:
                continue
            a = agg[f]
            a["n"] += 1; a["ev"].add(res["e"][j])
            a["w"] += res["w"][j]; a["l"] += res["l"][j]; a["t"] += res["t"][j]
            p, n = res["p"][j], res["n"][j]
            if p and n >= 2:
                a["pct"].append(100 * (n - p) / (n - 1))
                a["first"] += p == 1
                a["top3"] += p <= 3
        return [(self.data["factions"][f], a["n"], len(a["ev"]), a["w"], a["t"], a["l"],
                 round(100 * (a["w"] + a["t"] / 2) / (a["w"] + a["l"] + a["t"]), 1) if a["w"] + a["l"] + a["t"] else None,
                 round(sum(a["pct"]) / len(a["pct"]), 1) if a["pct"] else None, a["first"], a["top3"])
                for f, a in agg.items()]

    def results(self):
        t, ev, res = self.t, self.ev, self.res
        self.sheet(t["results"],
                   [t["date"], t["event"], t["country"], self.fl, t["placing"], t["placedPlayers"], t["wins"], t["draws"],
                    t["losses"]],
                   [(ev["date"][res["e"][j]], ev["name"][res["e"][j]], self.cname(ev["country"][res["e"][j]]),
                     self.data["factions"][res["f"][j]] if res["f"][j] >= 0 else None, res["p"][j] or None, res["n"][j],
                     res["w"][j], res["t"][j], res["l"][j]) for j in self.result_rows],
                   [11, 45, 20, 32, 9, 20, 7, 7, 7])


def fill_header(page, meta, data):
    """index.html `page` with the game's name in <h1 id="title"> and the subtitle "start – end · BCP+CH" (all the
    sources in its tooltip) – the same in every language, so they are in the HTML for crawlers, not made by app.js –,
    and the Nemesis tab and section only when the data has Nemesis statistics (Warhammer Underworlds)."""
    short = data.get("sourcesShort") or data["sources"]
    subtitle = ('<div class="subtitle" id="subtitle" title="%s">%s – %s<span class="sep"> · </span>'
                '<span class="srcs">%s</span></div>' % (html.escape(" + ".join(data["sources"])), html.escape(meta["start"]),
                                                       html.escape(meta["end"]), html.escape("+".join(short))))
    page = page.replace('<h1 id="title"></h1>', '<h1 id="title">%s</h1>' % html.escape(meta["game"]), 1)
    if data.get("nemesis"):
        page = page.replace(' id="tab-nemesis" hidden>', ' id="tab-nemesis">', 1)
    else:
        page = re.sub(r'\n *<button data-view="nemesis" id="tab-nemesis"[^\n]*</button>', "", page, count=1)
        page = re.sub(r'\n *<!-- NEMESIS[^\n]*-->\n *<section class="view" data-view="nemesis".*?\n  </section>', "", page,
                      count=1, flags=re.S)
    return page.replace('<div class="subtitle" id="subtitle"></div>', subtitle, 1)


# STR.en of i18n.js is JSON apart from unquoted keys, trailing commas and // comments
JS_TOKEN = re.compile(r'("(?:[^"\\]|\\.)*")|//[^\n]*|\b([A-Za-z_]\w*)\s*:|,(?=\s*[}\]])')


def english_texts():
    """The English texts of the dashboard (STR.en of template/i18n.js) as a dict."""
    with open(os.path.join(TEMPLATE, "i18n.js"), encoding="utf-8") as fh:
        src = fh.read()
    block = src[src.index("    en: {") + len("    en: "):src.index("\n    cs: {")].rstrip().rstrip(",")
    return json.loads(JS_TOKEN.sub(lambda m: m.group(1) or ('"%s":' % m.group(2) if m.group(2) else ""), block))


def fill_texts(page, en, faction_label):
    """index.html `page` with the English texts in place (data-i18n elements – with the phone variant of a key +
    "Short" as i18n.apply makes it –, data-i18n-ph placeholders, the factions tab with its data-i18n-faction), so crawlers see them; i18n.js
    switches them to the reader's language."""
    def text(m):
        key = m.group(3)
        short = en.get(key + "Short")
        inner = (html.escape(en[key], quote=False) if not isinstance(short, str) else
                 '<span class="long">%s</span><span class="short">%s</span>' % (html.escape(en[key]), html.escape(short)))
        return m.group(1) + inner + m.group(4)
    page = re.sub(r'(<(\w+)\b[^>]*\bdata-i18n="(\w+)"[^>]*>)(</\2>)', text, page)
    page = re.sub(r'data-i18n-ph="(\w+)"', lambda m: '%s placeholder="%s"' % (m.group(0), html.escape(en[m.group(1)])), page)
    tab = en["factionPlural"].get(faction_label, faction_label)
    return page.replace('id="tab-factions"></button>', 'id="tab-factions" data-i18n-faction="%s">%s</button>'
                        % (html.escape(faction_label), html.escape(tab, quote=False)), 1)


def write_index(out, meta, data):
    """index.html with the header (fill_header), the English texts (fill_texts) and ?v=<content hash> on every script, stylesheet and the icon:
    browsers cache them hard, so a changed file needs a new URL (on the web hosting, not only via file://)."""
    def versioned(m):
        with open(os.path.join(out, m.group(2)), "rb") as fh:
            return f'{m.group(1)}="{m.group(2)}?v={hashlib.sha1(fh.read()).hexdigest()[:10]}"'
    with open(os.path.join(TEMPLATE, "index.html"), encoding="utf-8") as fh:
        page = fill_header(re.sub(r'\b(src|href)="([\w.-]+\.(?:js|css|ico))"', versioned, fh.read()), meta, data)
    page = fill_texts(page, english_texts(), meta["factionLabel"])
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(page)


# The latest edition of a game: (applies(game name), release day, label = the edition's number – the dashboard
# writes "4. edice" / "4th Edition" – or a fixed name)
EDITIONS = [(wu_nemesis.applies, wu_nemesis.SECOND_EDITION, 2),                                      # Underworlds: Embergard
            (kt_classified.applies, kt_classified.EDITION_START, "KT24"),                            # Kill Team: Hivestorm
            (is_aos, "2024-07-13", 4),                                                                 # Age of Sigmar 4th
            (lambda n: common.norm(n) == "warhammer 40 000", "2026-06-20", 11),                      # Warhammer 40,000 11th
            (lambda n: common.norm(n) == "warcry", "2022-08-06", 2),                                   # Warcry: Heart of Ghur
            (lambda n: common.norm(n) == "blood bowl", "2025-11-15", "Third Season"),                 # Blood Bowl: Third Season Edition
            (lambda n: common.norm(n) == "horus heresy", "2025-07-26", 3),                           # Horus Heresy: Saturnine
            (lambda n: common.norm(n) in ("middle earth", "middle earth strategy battle game"),
             "2024-12-14", 2)]                                                                         # MESBG: War of the Rohirrim


def edition_start(name, dates):
    """(first day, label: edition number or name) of the current-edition period when the data has events both
    before and since that day, else (None, None)."""
    for applies, start, label in EDITIONS:
        if applies(name) and dates and min(dates) < start <= max(dates):
            return start, label
    return None, None


def generated_at():
    """Local time with its time zone: "2026-11-09 10:07 CET (UTC+1)", or "… UTC"."""
    now = dt.datetime.now().astimezone()
    zone = now.tzname() or ""
    minutes = int(now.utcoffset().total_seconds() // 60)
    offset = "UTC" + ("+" if minutes >= 0 else "−") + str(abs(minutes) // 60) + (f":{abs(minutes) % 60:02d}" if minutes % 60 else "")
    if zone in ("", "UTC") or zone.startswith(("+", "-")):
        return now.strftime("%Y-%m-%d %H:%M ") + ("UTC" if minutes == 0 else offset)
    return now.strftime("%Y-%m-%d %H:%M ") + f"{zone} ({offset})"


# What load() returns
Loaded = collections.namedtuple("Loaded", "events results faction_label skipped dropped faction_out deck_stats")


def main():
    args = parse_args()
    common.start_log("generate", args.game)
    db = common.open_db(args.db, create=False)
    g = setup_game(db, args)
    got = load_game(db, g)
    data, unknown, no_place = build(got.events, got.results, g.game_formats)
    add_game_data(data, got, g)
    news_date = underworlds_news_date(got, g)
    data["meta"] = meta = build_meta(data, got, g, news_date, unknown, args.no_excel)
    out = args.out or os.path.join("dashboards", f"{common.slugify(g.name)}_{g.start}_{g.end}")
    write_dashboard(out, g, data, meta)
    print_report(out, g, got, data, meta, unknown, no_place)


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game", required=True, help="game name, approximate is fine")
    ap.add_argument("--start", "--startDate", dest="start", required=True, type=common.parse_date, help="YYYY-MM-DD")
    ap.add_argument("--end", "--endDate", dest="end", type=common.parse_date, default=dt.date.today(),
                    help="YYYY-MM-DD (default: today)")
    ap.add_argument("--sources", default=",".join(s.key for s in sources.SOURCES),
                    help="comma-separated sources (default: all – %(default)s)")
    ap.add_argument("--db", default=common.DEFAULT_DB, help=f"SQLite database (default {common.DEFAULT_DB})")
    ap.add_argument("--out", help="output folder")
    ap.add_argument("--no-excel", action="store_true", help="do not create the Excel workbooks")
    return ap.parse_args()


def setup_game(db, args):
    """The game and everything about it the generator needs (a namespace)."""
    g = types.SimpleNamespace(start=args.start.isoformat(), end=args.end.isoformat())
    g.selected = sources.by_key([k.strip() for k in args.sources.split(",") if k.strip()])
    g.name, g.found = sources.resolve(db, args.game, g.selected)  # no API: only games the crawler already knows
    g.game_formats = formats.for_game(common.norm(g.name))
    g.catalog = card_catalog(db, g.name)
    g.rulespacks = gw_worlds.load(db, g.name)      # formats of the Worlds, see gw_worlds.py
    # Kill Team: which teams are Classified (downloaded from Warhammer Community, see kt_classified.py)
    g.kill_team = kt_classified.applies(g.name)
    g.classified = None
    if g.kill_team:
        info = kt_classified.load(db, common.Client(delay=2))
        g.classified = kt_classified.Classified(info) if info else None
    common.set_40k_aliases(common.is_40k(g.name))       # 40K's chapter aliases must not merge Horus Heresy legions
    g.faction_map = faction_map_of(g.name)
    g.host, g.host_match = resolve_host(db, g.name, g.selected)
    return g


def card_catalog(db, name):
    """Warhammer Underworlds: the card catalogue (wu_nemesis.Catalog) when the database has one; None otherwise."""
    if not wu_nemesis.applies(name):
        return None
    catalog = wu_nemesis.Catalog(db)
    if not catalog.decks[2]:
        print("  ! no card catalogue in the database – decklists are not recognised (run crawl.py)")
        return None
    return catalog


def faction_map_of(name):
    """The common.faction_map_* of the game, None when its factions are taken as they are."""
    if common.is_40k(name):
        return common.faction_map_40k()
    return {"blood bowl": common.faction_map_blood_bowl, "horus heresy": common.faction_map_horus_heresy,
            "warhammer the old world": common.faction_map_old_world,
            "warcry": common.faction_map_warcry, "age of sigmar": common.faction_map_aos}.get(common.norm(name), lambda: None)()


def load_game(db, g):
    """load() of the game (Loaded); Kill Team loads again when the data shows new teams (counted as Classified)."""
    def load_all():
        return Loaded(*load(db, g.found, g.start, g.end, g.game_formats, g.catalog, g.kill_team, g.classified,
                            other_game(g.name), points_default(g.name), g.faction_map, g.host, g.host_match,
                            g.rulespacks))
    got = load_all()
    if not got.events:
        sys.exit(f"The database has no {g.name} events for {g.start} – {g.end}. Run crawl.py.")
    if g.classified:
        first, entries = first_played(got, lambda r: [r["fname"]])
        new = g.classified.new_in_data(first, entries, g.start)
        if new:       # a new team changes which events are Classified: load again
            print("  Kill Team: probably new teams (first played after the Classified list, popular at once) – counted as Classified:",
                  ", ".join(new))
            got = load_all()
    return got


def first_played(got, names_of):
    """({name: the first day it was played}, {name: entries}) of the names `names_of(result)` gives."""
    first, entries = {}, collections.Counter()
    for r in got.results:
        date = got.events[r["e"]]["date"]
        for n in names_of(r):
            if n:
                first[n] = min(first.get(n, date), date)
                entries[n] += 1
    return first, entries


def add_game_data(data, got, g):
    """The game's own statistics in `data`: Nemesis decks (Warhammer Underworlds), Classified teams (Kill Team),
    warband legality (Warhammer Underworlds)."""
    if g.catalog:
        data["nemesis"] = build_nemesis(got.events, got.results, g.catalog)
    if g.classified:
        add_classified(data, got, g.classified)
    if wu_nemesis.applies(g.name):
        # 1 = legal at tournaments, 0 = Legacy, null = not a known warband
        data["factionLegal"] = [wu_nemesis.warband_legal(f) for f in data["factions"]]
        unknown_wb = [f for f, ok in zip(data["factions"], data["factionLegal"]) if ok is None]
        if unknown_wb:
            print("  ! warbands not in the legality list (shown only under 'all warbands'):", ", ".join(unknown_wb))
        data["factionLegal"] = [None if ok is None else int(ok) for ok in data["factionLegal"]]


def add_classified(data, got, classified):
    """Kill Team: 1 = Classified, 0 = Declassified per team; W/D/L of every result only against Classified teams."""
    data["factionLegal"] = [int(classified(f)) for f in data["factions"]]
    data["results"].update(vs_classified(got.results, got.events, classified))
    c = classified.info["companion"]
    print(f"  Kill Team: {c['title']} (updated {c['updated']}): "
          f"{sum(data['factionLegal'])} Classified, {data['factionLegal'].count(0)} Declassified teams")
    print("    Declassified: " + ", ".join(f for f, ok in zip(data["factions"], data["factionLegal"]) if not ok))
    if classified.new_releases:
        print("    new releases after the list (Classified): " + ", ".join(r["title"] for r in classified.new_releases.values()))


def underworlds_news_date(got, g):
    """Underworlds: the date of the newest change of the game (wu_news.py) – it decides which rolling periods are
    offered; None for other games or without news."""
    if not wu_nemesis.applies(g.name):
        return None
    first, entries = first_played(got, lambda r: [r["fname"]] + list((r.get("nem") or {}).get("decks") or []))
    news = wu_news.news(wu_news.load(common.Client(delay=2)), first, entries, g.start, g.end)
    if not news:
        return None
    news_date = news[-1][0]
    print("  Underworlds: newest news " + "; ".join(f"{d} {w}" for d, w in news if d == news_date))
    return news_date


def build_meta(data, got, g, news_date, unknown, no_excel):
    """The dashboard's meta data (data.meta)."""
    name, slug = g.name, common.slugify(g.name)
    # the faction label from the game list is more reliable than the one in event search results
    label = FACTION_LABEL.get(common.norm(name)) or (g.found.get("bcp") or {}).get("factionLabel") or got.faction_label
    meta = {"game": GAME_TITLE.get(common.norm(name), name), "factionLabel": label or "Faction", "start": g.start,
            "end": g.end, "generated": generated_at(), "skipped": dict(got.skipped),
            "notFetched": sum(1 for e in got.events if not e["fetched"]),
            "unknownCountries": sorted(unknown),
            "sourceCounts": dict(collections.Counter(data["sources"][i] for i in data["events"]["src"])),
            "factionExcluded": dict(got.faction_out), "minFactionField": MIN_FACTION_FIELD}
    meta.update(game_options(name, g, data["events"]["date"], news_date))
    meta["excel"] = None if no_excel else {lang: f"{slug}_{g.start}_{g.end}_{lang}.xlsx" for lang in LANGS}
    if g.catalog:
        meta["decklists"] = {"recognised": sum(n for k, n in got.deck_stats.items() if isinstance(k, tuple) and k[1] != "unrecognised"),
                             "nemesis": len(data["nemesis"]["lists"]["r"]) if data.get("nemesis") else 0}
    return meta


def game_options(name, g, dates, news_date):
    """The game's settings of the dashboard (part of data.meta)."""
    edition, edition_label = edition_start(name, dates)
    wu = wu_nemesis.applies(name)
    return {
        # the global "<format> only" switch and the kind of the faction legality switch
        "onlyFormat": "Nemesis" if g.catalog else "Classified" if g.kill_team else points_default(name) + " pts" if is_points_game(name) else None,
        "legalKind": "classified" if g.classified else "wu" if wu else None,
        # default minimum entries of "winners & losers" (Underworlds has far fewer events)
        "trendMin": 3 if wu else 10,
        # events per million inhabitants: minimum events of a country in periods shorter than 3 months / longer
        "capitaMin": [2, 5] if wu else [5, 10],
        # the current-edition period, the dashboard's default (EDITIONS): its first day and number or name
        "edition": edition,
        # the rolling "last N months" periods offered (ROLLING_MONTHS) and the fewest events of a month that get a
        # monthly average players per event (FEW_EVENTS)
        "rolling": ROLLING_MONTHS.get(common.norm(name), [1, 3, 6]),
        # Underworlds: the date of the newest news; a rolling period is offered only when it is recent enough
        "newsDate": news_date,
        "avgMinEvents": 1 if common.norm(name) in FEW_EVENTS else 5,
        "editionName": edition_label if isinstance(edition_label, str) else None,
        "editionNumber": edition_label if isinstance(edition_label, int) else None}


def write_dashboard(out, g, data, meta):
    """The dashboard's folder: the template, data.js, about.json, the links to the other dashboards, index.html and
    the Excel workbooks."""
    os.makedirs(out, exist_ok=True)
    for f in ("app.js", "i18n.js", "style.css", "echarts.min.js", "world.js", "favicon.ico"):
        shutil.copy(os.path.join(TEMPLATE, f), out)
    with open(os.path.join(out, "data.js"), "w", encoding="utf-8") as fh:
        fh.write("window.TOURNEY_DATA = ")
        json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write(";\n")
    links.write_about(out, meta["game"], g.start, g.end, data["sources"])
    links.write_local(out)         # before write_index: its ?v= hash of dashboards.js
    write_index(out, meta, data)
    links.write_description(out)   # after write_index: it writes index.html anew from the template
    for lang, xlsx in (meta["excel"] or {}).items():
        write_excel(os.path.join(out, xlsx), data, meta, lang)


def print_report(out, g, got, data, meta, unknown, no_place):
    """What was generated and what was left out, on the console."""
    events = got.events
    print(f"Game: {g.name}  |  events: {len(events)}  |  player records: {len(got.results)}")
    print("  sources: " + ", ".join(f"{k} {v}" for k, v in meta["sourceCounts"].items()))
    if g.host:
        by_host = collections.Counter(e["source"] for e in events if e["host"])
        print(f"  {g.name} events entered as {host_game(g.name)[0]} (not in faction statistics): "
              + (", ".join(f"{k} {by_host[k]}" for k in g.host) if by_host else "none"))
    _print_formats(data, g.game_formats)
    print(f"  Grand Tournaments ({GT_MIN_PLAYERS}+ players, {GT_MIN_ROUNDS}+ rounds): {sum(e['gt'] for e in events)}"
          f" (events with {GT_MIN_PLAYERS}+ players but unknown rounds, not counted: {sum(e['gt_unknown'] for e in events)})")
    _print_exclusions(got, meta)
    if g.catalog:
        _print_decklists(got.deck_stats, data.get("nemesis"))
    for e, kept in got.dropped:
        print(f"    duplicate: {e['date']} {e['source']} \"{e['name'][:50]}\" = {kept['source']} \"{kept['name'][:50]}\"")
    if unknown:
        print("  ! unrecognised countries (estimated from location, or 'Unknown'):", ", ".join(sorted(unknown)))
    if no_place:
        print("  ! towns without coordinates (not on the city map – add them to countries.CITY_COORDS):",
              ", ".join(f"{iso} {town} ({n})" for (iso, town), n in no_place.most_common()))
    print(f"Done: {os.path.join(out, 'index.html')}")


def _print_formats(data, game_formats):
    if data["formats"]:
        counts = collections.Counter(data["events"]["format"])
        print("  formats: " + ", ".join(f"{label} {counts[i]}" for i, label in enumerate(data["formats"]))
              + f", unknown {counts[-1]}")
    elif game_formats:
        print("  formats: fewer than two different formats found – format statistics are not shown")
    else:
        print("  formats: not tracked for this game (see formats.py)")


def _print_exclusions(got, meta):
    for reason, n in got.skipped.items():
        print(f"  excluded – {SKIP_TEXT[reason][1]}: {n}")
    if meta["notFetched"]:
        print(f"  ! results not downloaded yet (the events are counted, run crawl.py): {meta['notFetched']}")
    for reason, n in got.faction_out.items():
        print(f"  left out of faction statistics – {reason}: {n}")
    for e in got.events:
        if e.get("same_faction"):
            print(f"    one faction for (nearly) everyone: {e['date']} {e['source']} \"{e['name']}\" – {e['same_faction']}")


def _print_decklists(deck_stats, nem):
    by_how = collections.Counter()
    for k, n in deck_stats.items():
        if isinstance(k, tuple):
            by_how[k[1], k[2]] += n
    total = sum(by_how.values())
    print(f"  decklists: {total} – " + ", ".join(
        f"{how}{' Nemesis' if nem_ else (' other format' if how != 'unrecognised' else '')} {n}"
        for (how, nem_), n in sorted(by_how.items())))
    print("    by source: " + ", ".join(f"{s} {sum(n for k, n in deck_stats.items() if isinstance(k, tuple) and k[0] == s)}"
                                     for s in sorted({k[0] for k in deck_stats if isinstance(k, tuple)})))
    print(f"  Nemesis format from decklists: {deck_stats['formatFromDecks']} events; Nemesis statistics: "
          + (f"{len(nem['lists']['r'])} decklists ({sum(1 for c in nem['lists']['c'] if c)} with all cards)" if nem else "none"))


if __name__ == "__main__":
    main()
