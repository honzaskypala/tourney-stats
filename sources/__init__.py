"""Tournament data sources.

Every source is a module with a `SOURCE` object that provides:

    key, label, short        – id stored in the database ("bcp"), display name, abbreviation ("BCP")
    list_games(client)       – the source's game catalogue: [{"id", "name", ...}]
    crawl(db, client, game, start, end, refresh)
                             – download events of `game` in the date range into the database
    load(db, game, start, end)
                             – read the stored events and yield them one by one as normalised events
                               (below; a generator – the generator compacts each event at once)

Normalised event (a dict, the same for every source):

    source, id, url, name, description, format_hint, format_fallback (a format used only when
    nothing else is found, or None), date (YYYY-MM-DD), end (YYYY-MM-DD),
    worlds (optional, BCP: the year of a Games Workshop World Championships event, else None – games/gw_worlds.py),
    rulespack (optional, BCP: {essentials, generic, url} of a GW series event's player pack – games/gw_series.py),
    city, raw_country, lat, lon, online, players (int or None), league (bool, the source
    says so), test (bool), fetched (bool, details downloaded), faction_label (str or None),
    address (optional, New Recruit: the venue as free text, lines kept – the generator finds the town in it
    with countries.text_town when `city` is empty),
    postcode (optional, BCP: the venue's postcode when `city` is empty – the generator takes the town of the other
    events of the country with that postcode, known_towns),
    rounds_hint (optional, BCP: rounds played according to the event status – the generator takes
    the larger of it and the most games one player played; fewer than 2 rounds = a test event),
    standings_hidden (optional, T³: True when the event took place but its standings are not published – the
    generator then does not take the missing results for a test event; `players` are the registrations),
    results: [{fkey, fname, placing, field, w, t, l, dropped, mirrors, opp, decklist}]
             (w/t/l without byes and mirror matches where the source allows telling them apart;
             dropped = the player did not finish the event; mirrors = mirror matches left out;
             opp = None or [(opponent's faction key or None, "w"/"t"/"l")] for the games in w/t/l, where
             the source has pairings (BCP, New Recruit) – used for Kill Team "vs Classified teams";
             decklist = None or {"decks": [deck names chosen in a form], "text": free text / link},
             only Warhammer Underworlds so far – recognised by wu_nemesis.py)

To add a source, write a module like `bcp.py` or `championshub.py` and add it to SOURCES.
"""
import json
import statistics
import sys

import common
import countries
from . import bcp, championshub, newrecruit, shadeglass, t3

SOURCES = [bcp.SOURCE, championshub.SOURCE, shadeglass.SOURCE, newrecruit.SOURCE, t3.SOURCE]


SAMPLE = 9   # venues kept per town for its median position: little memory (the NAS has 256 MB)


def known_towns(db, postcodes=()):
    """The towns the sources name in the whole database (every game), for New Recruit's free-text addresses and
    BCP venues with only a postcode (generate.address_towns): ({ISO2: {countries._town_key names}},
    {(ISO2, key): (lat, lon)} – the median of up to SAMPLE venue positions of the town,
    {(ISO2, postcode key): town} – the most common town of the events with that postcode, alphabetically first on a tie,
    only for the wanted `postcodes` (ISO2, countries.postcode_key)). The events are read one by one: ~1 MB of memory."""
    known, points, by_postcode = {}, {}, {}
    wanted = set(postcodes)
    for src in SOURCES:
        for raw_country, town, lat, lon, postcode in (src.towns(db) if hasattr(src, "towns") else ()):
            iso = countries.lookup(raw_country)
            if not iso:
                continue
            town = countries.local_town(town, iso)
            key = countries._town_key(town)
            known.setdefault(iso, set()).add(key)
            if (iso, countries.postcode_key(postcode)) in wanted:
                count = by_postcode.setdefault((iso, countries.postcode_key(postcode)), {})
                count[town] = count.get(town, 0) + 1
            if lat is not None and lon is not None:
                p = points.setdefault((iso, key), [])
                if len(p) < SAMPLE:
                    p.append((lat, lon))
    coords = {k: (statistics.median(x[0] for x in p), statistics.median(x[1] for x in p)) for k, p in points.items()}
    best = {k: min(c, key=lambda town: (-c[town], town)) for k, c in by_postcode.items()}
    return known, coords, best


def by_key(keys):
    known = {s.key: s for s in SOURCES}
    unknown = [k for k in keys if k not in known]
    if unknown:
        sys.exit(f"Unknown source(s): {', '.join(unknown)}. Available: {', '.join(known)}")
    return [known[k] for k in keys]


def games(db, source, client=None, refresh=False):
    """A source's game catalogue from the database cache; downloaded when empty or refresh=True."""
    have = db.execute("SELECT count(*) FROM games WHERE source = ?", (source.key,)).fetchone()[0]
    if (refresh or not have) and client is not None:
        print(f"[{source.label}] downloading the list of games…")
        t = common.now_iso()
        for g in source.list_games(client):
            db.execute("INSERT OR REPLACE INTO games VALUES (?,?,?,?,?)",
                       (source.key, str(g["id"]), (g.get("name") or "").strip(), json.dumps(g), t))
        db.commit()
    return [dict(json.loads(r[0]), name=r[1]) for r in
            db.execute("SELECT raw, name FROM games WHERE source = ?", (source.key,))]


def resolve(db, query, sources, client=None):
    """Find the game in every source.

    The first source that recognises the query gives the canonical game name; the other
    sources are matched by that name (then by the original query). Returns
    (canonical name, {source key: game dict}); exits when no source knows the game.
    """
    found, canonical, hints = {}, None, []
    for src in sources:
        game, cands = _match(db, src, query, canonical, client)
        if game:
            found[src.key] = game
            canonical = canonical or game["name"]
        hints += [(src.label, name) for name in cands]
    # a source that did not recognise the query may still know the game under its full name
    for src in sources:
        if canonical and src.key not in found:
            game, _ = common.find_game(canonical, games(db, src), fuzzy=False)
            if game:
                found[src.key] = game
    if not found:
        msg = f"Could not find a unique game matching \"{query}\" in any source."
        if hints:
            msg += " Did you mean:\n" + "\n".join(f"  - {name} ({label})" for label, name in hints[:10])
        sys.exit(msg)
    return canonical, found


def _match(db, src, query, canonical, client):
    """(the game of source `src` matching `canonical` (once known) or the query, or None; the names of the candidates
    of the attempts that found none)."""
    cat = games(db, src, client)
    names = []
    for attempt in ([canonical, query] if canonical else [query]):
        # once one source has identified the game, other sources must match it closely
        fuzzy = canonical is None
        game, cands = common.find_game(attempt, cat, fuzzy=fuzzy)
        if not game and client is not None and canonical is None:
            cat = games(db, src, client, refresh=True)   # maybe a new game – refresh the catalogue
            game, cands = common.find_game(attempt, cat, fuzzy=fuzzy)
        if game:
            return game, names
        names += [g["name"] for g in cands or []]
    return None, names
