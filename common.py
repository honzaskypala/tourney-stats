"""Shared code: rate-limited HTTP client, the local database and name matching.

Database model (one database for all sources and games):

    games          (source, id, name, raw, fetched_at)         – each source's game catalogue
    events         (source, id, game_id, start, version, raw, fetched_at)
                                                               – event list entries as returned by the source
    event_details  (source, event_id, version, raw, fetched_at)
                                                               – players / results of one event
    event_extra    (source, event_id, kind, version, raw, fetched_at)
                                                               – further per-event data a source needs,
                                                                 e.g. BCP round pairings (kind "pairings")
                                                                 and army lists (kind "lists")
    cards          (edition, code, name, type, deck, warband, fetched_at)
                                                               – Warhammer Underworlds card catalogue
                                                                 from UnderworldsDB (see wu_nemesis.py)

`raw` columns keep the source's own JSON, so the generator can be improved
without downloading again. `version` tells the crawler whether an event has
changed since its details were downloaded.
"""
import datetime as dt
import difflib
import http.client
import json
import os
import re
import sqlite3
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_DB = "data/tourney.sqlite"
LEGACY_DB = "data/bcp.sqlite"   # BCP-only database from earlier versions, migrated automatically
LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")


class _Tee:
    """Writes to the console and to a log file at the same time."""

    def __init__(self, stream, log):
        self.stream, self.log = stream, log

    def write(self, text):
        self.stream.write(text)
        self.log.write(text)
        self.log.flush()

    def flush(self):
        self.stream.flush()
        self.log.flush()


def start_log(script, game):
    """Copy everything the script prints (stdout and stderr) to logs/<script>-<time>-<game>.log."""
    os.makedirs(LOG_DIR, exist_ok=True)
    name = f"{script}-{time.strftime('%Y%m%d-%H%M%S')}-{slugify(game) or 'game'}.log"
    log = open(os.path.join(LOG_DIR, name), "a", encoding="utf-8")
    sys.stdout, sys.stderr = _Tee(sys.stdout, log), _Tee(sys.stderr, log)
    print(f"Log: {os.path.relpath(log.name)}  |  command: {' '.join(sys.argv)}")


def parse_date(s):
    """date from "YYYY-MM-DD…" (date.fromisoformat needs Python 3.7; the code supports 3.6)."""
    return dt.datetime.strptime(s[:10], "%Y-%m-%d").date()


class SourceUnavailable(Exception):
    """A source cannot be used right now (e.g. a missing or expired token); other sources still run."""


class ServerError(RuntimeError):
    """The server keeps failing (5xx, timeouts) after all retries."""


# ---------------------------------------------------------------- HTTP client

class Client:
    """JSON over HTTP with at most one request every `delay` seconds (shared by all sources)."""

    def __init__(self, delay=2.0):
        self.delay = delay
        self._last = 0.0
        self.calls = 0

    def request(self, url, *, query=None, body=None, headers=None, raw=False, binary=False):
        query = {k: v for k, v in (query or {}).items() if v is not None}
        if query:
            url += "?" + urllib.parse.urlencode(query)
        data = json.dumps(body).encode() if body is not None else None
        hdrs = {"User-Agent": "tourney-stats/1.0", **(headers or {})}
        if data is not None:
            hdrs["Content-Type"] = "application/json"
        for attempt in range(5):
            req = urllib.request.Request(url, data=data, headers=hdrs, method="POST" if data is not None else "GET")
            try:
                return self._send(req, raw, binary)
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return None
                # 520–526: Cloudflare's own errors (e.g. 525 SSL handshake failed), passing like 502/503
                if e.code not in (429, 500, 502, 503, 504) and not 520 <= e.code <= 526:
                    raise
                err = e
            # OSError: on Python 3.6 socket.timeout is not a TimeoutError, and urlopen does not wrap errors
            # while waiting for the response (timeout, ConnectionResetError, RemoteDisconnected) in URLError;
            # HTTPException: a response cut short (IncompleteRead)
            except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
                err = e
            if attempt == 4:      # the last attempt: no point in waiting
                print(f"  ! {err}", file=sys.stderr)
                break
            backoff = self.delay * 2 ** (attempt + 1)
            print(f"  ! {err} – retrying in {backoff:.0f} s", file=sys.stderr)
            time.sleep(backoff)
        raise ServerError(f"Server is not responding: {url}")

    def _send(self, req, raw, binary):
        """One request, at least `delay` seconds after the previous one."""
        wait = self._last + self.delay - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()
        self.calls += 1
        with urllib.request.urlopen(req, timeout=60) as r:
            payload = r.read()
            if binary:      # e.g. a PDF
                return payload
            return payload.decode("utf-8", "replace") if raw else json.loads(payload)


def skipped(tag, event_id, label, err):
    """Warning for one event the server keeps failing on (ServerError): it must not stop the crawl; it is not
    stored, so the next run tries again."""
    print(f"WARNING: {tag} skipped {event_id} {label} – {err}", file=sys.stderr)


def progress(db, client, tag, what, todo, note, label, calls=1):
    """Yield the events in `todo` one by one for the caller to download, with the usual output:
    "<tag> downloading <what>: N events (<note>), estimated <time>" first (`calls` API calls per event),
    then every 10 events (and after the last) a commit and "<tag>   i/N  <label(event)>"."""
    eta = dt.timedelta(seconds=round(len(todo) * calls * client.delay))
    print(f"{tag} downloading {what}: {len(todo)} events ({note}), estimated {eta}")
    for i, item in enumerate(todo, 1):
        yield item
        if i % 10 == 0 or i == len(todo):
            db.commit()
            print(f"{tag}   {i}/{len(todo)}  {label(item)}")
    db.commit()


# ---------------------------------------------------------------- database

SCHEMA = """
CREATE TABLE IF NOT EXISTS games (
    source TEXT, id TEXT, name TEXT, raw TEXT, fetched_at TEXT, PRIMARY KEY (source, id));
CREATE TABLE IF NOT EXISTS events (
    source TEXT, id TEXT, game_id TEXT, start TEXT, version TEXT, raw TEXT, fetched_at TEXT,
    PRIMARY KEY (source, id));
CREATE INDEX IF NOT EXISTS events_game_start ON events (source, game_id, start);
CREATE TABLE IF NOT EXISTS event_details (
    source TEXT, event_id TEXT, version TEXT, raw TEXT, fetched_at TEXT, PRIMARY KEY (source, event_id));
CREATE TABLE IF NOT EXISTS event_extra (
    source TEXT, event_id TEXT, kind TEXT, version TEXT, raw TEXT, fetched_at TEXT,
    PRIMARY KEY (source, event_id, kind));
CREATE TABLE IF NOT EXISTS cards (
    edition INTEGER, code TEXT, name TEXT, type TEXT, deck TEXT, warband TEXT, fetched_at TEXT,
    PRIMARY KEY (edition, code));
CREATE TABLE IF NOT EXISTS kt_rotations (
    team TEXT PRIMARY KEY, day TEXT, companion TEXT, recorded_at TEXT);
CREATE TABLE IF NOT EXISTS rulespacks (
    game TEXT, year TEXT, essentials TEXT, url TEXT, fetched_at TEXT, PRIMARY KEY (game, year));
"""


def open_db(path, create=True):
    if not create and not os.path.exists(path) and not (path == DEFAULT_DB and os.path.exists(LEGACY_DB)):
        sys.exit(f"Database {path} does not exist – run crawl.py first.")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    fresh = not os.path.exists(path)
    db = sqlite3.connect(path, timeout=120)   # wait for another running crawler to finish writing
    # WAL: a reader (a generator in the middle of a long load) does not block a writer (a parallel crawler), and back
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript(SCHEMA)
    if fresh and path == DEFAULT_DB and os.path.exists(LEGACY_DB):
        _migrate_legacy(db, LEGACY_DB)
    return db


def event_rows(db, source, game_id, start=None, end=None, size=200):
    """(event raw, details raw) of one game's events in order of start, read in batches of `size` events: a cursor
    open for the whole generation (minutes) kept the database read-locked on the small server."""
    where, params = "e.source = ? AND e.game_id = ?", [source, game_id]
    if start is not None:
        where += " AND substr(e.start,1,10) BETWEEN ? AND ?"
        params += [start, end]
    ids = [r[0] for r in db.execute("SELECT e.id FROM events e WHERE " + where + " ORDER BY e.start", params).fetchall()]
    for i in range(0, len(ids), size):
        part = ids[i:i + size]
        yield from db.execute(
            "SELECT e.raw, d.raw FROM events e LEFT JOIN event_details d ON d.source = e.source AND d.event_id = e.id "
            "WHERE e.source = ? AND e.id IN (" + ",".join("?" * len(part)) + ") ORDER BY e.start",
            [source] + part).fetchall()


def _migrate_legacy(db, legacy_path):
    """Copy the data of the old BCP-only database (data/bcp.sqlite) into the new model. The old file is kept."""
    print(f"Migrating {legacy_path} into the new multi-source database…")
    db.execute("ATTACH DATABASE ? AS old", (legacy_path,))
    db.execute("INSERT OR IGNORE INTO games SELECT 'bcp', id, name, raw, fetched_at FROM old.game_systems")
    db.execute("INSERT OR IGNORE INTO events SELECT 'bcp', id, game_system_id, start, updated_at, raw, fetched_at FROM old.events")
    db.execute("INSERT OR IGNORE INTO event_details SELECT 'bcp', event_id, event_updated_at, raw, fetched_at FROM old.event_players")
    db.commit()
    db.execute("DETACH DATABASE old")
    n = db.execute("SELECT count(*) FROM events").fetchone()[0]
    print(f"  migrated {n} events")


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# ---------------------------------------------------------------- names

def norm(s):
    """Lower case, no accents, only letters/digits separated by single spaces; 40k -> 40000."""
    s = unicodedata.normalize("NFKD", (s or "").casefold())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"(\d+)k\b", lambda m: m.group(1) + "000", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def is_40k(name):
    """Warhammer 40,000 itself (not Kill Team or other spin-offs)."""
    return norm(name) == "warhammer 40 000"


def is_spearhead(name):
    """Age of Sigmar: Spearhead (BCP's own game; elsewhere entered as Age of Sigmar)."""
    return norm(name) == "age of sigmar spearhead"


# Spearhead armies BCP lists without their Age of Sigmar faction (army key → faction)
SPEARHEAD_ARMY_FACTION = {"kavalosvanguard": "Ossiarch Bonereapers", "zenestraszealots": "Cities of Sigmar"}
# Age of Sigmar factions with a single Spearhead army: the bare faction is that army (agreed with the user)
SPEARHEAD_ONLY_ARMY = {"helsmithsofhashut": "Helforge Host"}
SPEARHEAD_SEPARATOR = re.compile(r"\s*[:;]\s*|\s+[–—-]\s+")


def spearhead_army(name):
    """A Spearhead army always as "<AoS faction> – <army>" (agreed with the user): BCP writes "Skaven: Crixxit's
    Kill-Pack", "Ossiarch Bonereapers; Mortisan Elite", "Blades of Khorne – Fangs of the Blood God", "Khazalite Hold -
    Drakkblud's Clanguard" or only "Kavalos Vanguard". A bare Age of Sigmar faction is no army ("" – "Skaven" may be
    any of three), unless the faction has a single Spearhead army ("Helsmiths of Hashut" = Helforge Host)."""
    name = re.sub(r"['`´‘]", "’", (name or "").strip())
    parts = SPEARHEAD_SEPARATOR.split(name, 1)
    if len(parts) == 2 and parts[0] and parts[1]:
        # "Orruk warclans" → "Orruk Warclans"
        faction = " ".join(w if w in ("of", "to", "the") else w[:1].upper() + w[1:] for w in parts[0].split())
        return f"{faction} – {parts[1]}"
    key = name_key(name)
    if key in SPEARHEAD_ARMY_FACTION:
        return f"{SPEARHEAD_ARMY_FACTION[key]} – {name}"
    if key in SPEARHEAD_ONLY_ARMY:
        return f"{name} – {SPEARHEAD_ONLY_ARMY[key]}"
    return ""     # a bare Age of Sigmar faction (or a new army missing in SPEARHEAD_ARMY_FACTION)


# Faction names that differ too much to be matched automatically (key → key of the official name).
FACTION_ALIASES = {
    "garreksbloodreavers": "garreksreavers",
    "wraithcreepers": "drepurswraithcreepers",     # Underworlds: T³'s short name of Drepur's Wraithcreepers (user)
    "legionaries": "legionary",        # Kill Team: New Recruit "Legionaries" = BCP "Legionary"
    # Kill Team: older or shorter names of the same team (confirmed by the user)
    "orkkommandos": "kommandos",
    "intercession": "intercessionsquad",
    "gellerpox": "gellerpoxinfected",              # "The Gellerpox"
    "chaoscultists": "chaoscult",
    "killteamjustinian": "strikeforcejustian",
    "starstriders": "elucidianstarstriders",
    "bloodedtraitors": "blooded",
    "troupe": "voiddancertroupe",
    # Kill Team: T³'s names (agreed with the user; "Troupes" 2018–2022 too, for the quality of the recent statistics)
    "troupes": "voiddancertroupe",
    "cadremercenaries": "cadremercenary",
    "spacemarinescouts": "scoutsquad",
    "veteranguardsmen": "deathkorps",             # KT 2021 name; BCP kept it for the KT 2024 team "Death Korps" (agreed with the user)
    "hernkynyaegir": "hernkynyaegirs",            # BCP's singular; one key for the official spelling below
    # Age of Sigmar: the 4th edition split Orruk Warclans – "Orruk Warclans - Ironjawz" is Ironjawz (confirmed by the user)
    "orrukwarclansironjawz": "ironjawz",
    "orrukwarclanskruleboyz": "kruleboyz",
    "agentsoftheimperium": "imperialagents",       # New Recruit "Imperium - Agents of the Imperium"
    "executoiners": "executioners",                # Warhammer 40,000: BCP's typo, the more common spelling (confirmed by the user)
    "slaanesh": "emperorschildren",                # BCP's January 2025 entry for Emperor's Children (no parent faction)
    "kharadronoverloards": "kharadronoverlords",   # Warcry: BCP's typo (agreed with the user)
}

# Warhammer 40,000 only: BCP has the codex chapters as one faction "Space Marines (Astartes)", ChampionsHub and
# New Recruit name the chapter (agreed with the user); chapters with their own codex stay apart. Not in other
# games: Horus Heresy's Ultramarines, Salamanders… are separate legions (set_40k_aliases).
FACTION_ALIASES_40K = {
    "spacemarines": "spacemarinesastartes",
    "ultramarines": "spacemarinesastartes",
    "imperialfists": "spacemarinesastartes",
    "salamanders": "spacemarinesastartes",
    "ravenguard": "spacemarinesastartes",
    "ironhands": "spacemarinesastartes",
    "whitescars": "spacemarinesastartes",
}
_aliases_40k = True


def set_40k_aliases(on):
    """Use FACTION_ALIASES_40K in name_key (on for Warhammer 40,000; generate.py sets it for the game it builds)."""
    global _aliases_40k
    _aliases_40k = bool(on)


# Faction keys that look alike (≥ 90 % similar) but are different factions – never merged as typos.
FACTION_DISTINCT = {
    frozenset({"huntercadre", "hunterclade"}),   # Kill Team: T'au Hunter Cadre ≠ Adeptus Mechanicus Hunter Clade
}


def name_key(s):
    """Key for matching the same name across sources ("Borgit’s Beastgrabbaz" = "Borgit's Beastgrabbaz",
    "The Jaws of Itzl" = "Jaws of Itzl")."""
    key = re.sub(r"^the ", "", norm(re.sub(r"[’‘`´']", "", s or ""))).replace(" ", "")
    if _aliases_40k and key in FACTION_ALIASES_40K:
        return FACTION_ALIASES_40K[key]
    return FACTION_ALIASES.get(key, key)


# Warhammer 40,000: BCP's 9th-edition faction list names sub-factions, chapters, regiments and warbands as factions
# (no parent faction in the data). Each is counted as its parent army (parent name → children, agreed with the user).
# T³'s outdated catalogue too: "Eldar", "The Inquisition", Forge World lists ("Death Korps of Krieg", "Renegades of
# Vraks"…) and 7th-edition armies ("Khorne Daemonkin", "Tau Farsight Enclave") – agreed with the user 2026-12-01.
_MERGE_40K = {
    "Tyranids": ["Hive Fleet Leviathan", "Hive Fleet Behemoth", "Hive Fleet Kraken", "Hive Fleet Jormungandr",
                 "Hive Fleet Kronos", "Hive Fleet Gorgon", "Hive Fleet Hyrda"],
    "Leagues of Votann": ["Greater Thurian League", "Trans-Hyperian Alliance", "Urani-Surtr Regulates",
                          "Ymyr Conglomerate", "Kronus Hegemony"],
    "Drukhari": ["Kabal of the Black Heart", "Kabal of the Flayed Skull", "Kabal of the Poison Tongue",
                 "Kabal of the Obsidian Rose", "Cult of Strife", "Cult of the Cursed Blade", "Cult of The Red Grief",
                 "Coven of the Twelve", "The Dark Creed", "Prophets of Flesh"],
    "Necrons": ["Sautekh", "Nihilakh", "Maynarkh"],
    "Orks": ["Goffs", "Bad Moons", "Evil Sunz", "Blood Axe", "Deathskulls", "Snakebites", "Freebooterz",
             "Ork Dread Mob"],
    "T'au Empire": ["Farsight Enclaves", "T'au Sept", "Vior'La Sept", "Tau Farsight Enclave"],
    "Astra Militarum": ["Cadian Shock Troops", "Catachan Jungle Fighters", "Death Korps", "Elysian Drop Troops",
                        "Steel Legion", "Tallarn", "Vostroyan", "Militarum Tempestus", "Militarum Auxilia",
                        "Officio Prefctus", "Death Korps of Krieg", "Elysian Regiment", "Armored Battlegroup"],
    "Adeptus Mechanicus": ["Cult Mechanicus", "Skitarii"],
    "Adepta Sororitas": ["Adeptus Ministorum"],
    "Adeptus Custodes": ["Sisters of Silence"],
    "Chaos Space Marines": ["Black Legion", "Iron Warriors", "Alpha Legion", "Night Lords", "Word Bearers", "Red Corsairs",
                            "Khorne Daemonkin", "Renegades and Heretics", "Renegades of Vraks"],
    "Chaos Daemons": ["Khorne Daemons", "Nurgle Daemons", "Tzeentch Daemons", "Slaanesh Daemons"],
    "Chaos Knights": ["Knights Renegades"],
    "Aeldari": ["Asuryani", "Ynnari", "Harlequins", "Ulthwe", "Iyanden", "Alaitoc", "Craftworlds", "Aeldari Library",
                "Eldar", "Eldar Corsairs"],
    "Imperial Agents": ["The Inquisition"],
    "Dark Angels": ["Deathwing", "Ravenwing"],
    "Blood Angels": ["Flesh Tearers"],
    "Space Marines (Astartes)": ["Adeptus Astartes", "Legion of the Damned", "Exorcists", "Sons of Medusa", "Minotaurs",
                                 "Howling Griffons", "Crimson Fists", "Carcharadons", "Charcharodons", "Fire Angels",
                                 "Fire Hawks", "Marines Errant", "Novamarines", "Red Scorpions", "Star Phantoms",
                                 "Executioners", "Mantis Warriors"],
}
# Warhammer 40,000 names that may be several different armies or are not factions at all: no faction
# (the result still counts in the event, like a bare group)
_UNSURE_40K = ["Astral Claws", "Raptors", "Fallen", "Lamenters", "Khorne", "Nurgle", "Tzeentch", "Daemons",
               "Adeptus Titanticus", "Titan Legions", "Chaos Titan Legions", "Aeronautica Imperialis",
               "Adeptus Astra Telepathica", "The Tyrant's Legion"]


def faction_map_40k():
    """{name key → (parent key, parent name)} for Warhammer 40,000 sub-factions, {name key → None} for names that
    mean no faction (see _MERGE_40K, _UNSURE_40K)."""
    out = {name_key(c): (name_key(p), p) for p, cs in _MERGE_40K.items() for c in cs}
    out.update({name_key(n): None for n in _UNSURE_40K})
    return out


# Blood Bowl: BCP's short team names and T³'s LRB-era names → the official Games Workshop names (Third Season /
# Teams of Legend); "Chaos Pact" is the older name of the Chaos Renegade team, T³'s "Elves" (LRB Pro Elves) is the
# Elven Union, "Necromancers" the Necromantic Horror, "Nurgle's Rotters" the Nurgle team, "Halfings" a typo
# (agreed with the user)
_BLOOD_BOWL_TEAMS = {
    "Black Orc": ["Black Orks"], "Bretonnian": ["Bretonnians"], "Chaos Chosen": ["Chaos"],
    "Chaos Dwarf": ["Chaos Dwarves"], "Chaos Renegade": ["Chaos Renegades", "Chaos Pact"],
    "Elven Union": ["Elf", "Elves"], "Necromantic Horror": ["Necromantic", "Necromancers"],
    "Shambling Undead": ["Undead"], "Snotling": ["Snotlings"], "Tomb Kings": ["Khemri"],
    "Underworld Denizens": ["Underworld"], "Dark Elf": ["Dark Elves"], "Dwarf": ["Dwarves"], "Wood Elf": ["Wood Elves"],
    "High Elf": ["High Elves"], "Nurgle": ["Nurgle's Rotters"], "Halfling": ["Halfings"],
}


def faction_map_blood_bowl():
    """{name key → (official key, official name)} for Blood Bowl teams (_BLOOD_BOWL_TEAMS); per game, not in
    FACTION_ALIASES: "Chaos", "Elf" or "Undead" mean something else in other games."""
    return {name_key(b): (name_key(o), o) for o, bs in _BLOOD_BOWL_TEAMS.items() for b in bs}


# Horus Heresy: BCP's inexact spellings → the official names, and the names of the same army in the 2nd / 3rd edition
# and in other sources merged (Ordo Reductor and Legio Cybernetica were variants of the Taghmata list; BCP's Talons of
# the Emperor = Custodes + Sisters of Silence, which New Recruit lists apart) – agreed with the user
_HORUS_HERESY_NAMES = {
    "Death Guard": ["Deathguard"], "Imperial Fists": ["Imperial Fist"], "Raven Guard": ["Ravenguard"],
    "Solar Auxilia": ["Solar Auxillia"],
    "Mechanicum Taghmata": ["Thagmata", "Taghmata", "Mechanicum", "Ordo Reductor", "Legio Cybernetica",
                            "Taghmata Omnissiah"],
    "Questoris Knights": ["Questoris Knight Crusade", "Questoris Familia", "Questoris Household"],
    "Talons of the Emperor": ["Custodes", "Legio Custodes", "Sisters of Silence", "Anathema Psykana"],
    "Imperialis Militia": ["Imperialis Militia & Cults", "Imperial Militia and Cults"],
    "Sons of Horus": ["Lunar Wolves"],          # the XVIth Legion's earlier name (T³)
}
# Horus Heresy names that are no particular army: no faction (T³'s generic legion; agreed with the user)
_HORUS_HERESY_NO_FACTION = ["Legiones Astartes (unnamed)"]


def faction_map_horus_heresy():
    """{name key → (official key, official name)} for Horus Heresy (_HORUS_HERESY_NAMES), {name key → None} for
    names that mean no faction (_HORUS_HERESY_NO_FACTION)."""
    out = {name_key(b): (name_key(o), o) for o, bs in _HORUS_HERESY_NAMES.items() for b in bs}
    out.update({name_key(n): None for n in _HORUS_HERESY_NO_FACTION})
    return out


# Warcry: T³ splits some factions ("Stormcast Eternals: Vanguard Chamber", "Blades of Khorne: Daemons"), the other
# sources name one warband or faction (agreed with the user)
_WARCRY_NAMES = {
    "Stormcast Eternals": ["Stormcast Eternals: Sacrosanct Chamber", "Stormcast Eternals: Warrior Chamber",
                           "Stormcast Eternals: Vanguard Chamber", "Stormcast Eternals: Thunderstrike Stormcasts"],
    "Questor Soulsworn": ["Stormcast Eternals: Questor Soulsworn"],
    "Khorne Bloodbound": ["Blades of Khorne: Bloodbound"], "Daemons of Khorne": ["Blades of Khorne: Daemons"],
    "Tzeentch Arcanites": ["Disciples of Tzeentch: Arcanites"],
    "Daemons of Tzeentch": ["Disciples of Tzeentch: Daemons"],
    "Hedonites of Slaanesh": ["Hedonites of Slaanesh - Daemons"],
    "Slaanesh Sybarites": ["Hedonites of Slaanesh - Sybarites"],
    "Nurgle Rotbringers": ["Maggotkin of Nurgle: Rotbringers"],
}


def faction_map_warcry():
    """{name key → (official key, official name)} for Warcry (_WARCRY_NAMES)."""
    return {name_key(b): (name_key(o), o) for o, bs in _WARCRY_NAMES.items() for b in bs}


# Age of Sigmar: T³'s outdated army catalogue (agreed with the user) – the 1st/2nd-edition armies later merged into
# today's factions, and old names T³ still offers (Legions of Nagash = Soulblight Gravelords since AoS 3; the Forge
# World Chaos Dwarfs = Helsmiths of Hashut). Old Warhammer armies without a clear successor stay as they are.
_AOS_NAMES = {
    "Skaven": ["Clans Skyre", "Clans Pestilens", "Clans Verminus", "Clans Moulder"],
    "Blades of Khorne": ["Khorne Bloodbound", "Daemons of Khorne"],
    "Maggotkin of Nurgle": ["Nurgle Rotbringers", "Daemons of Nurgle"],
    "Disciples of Tzeentch": ["Daemons of Tzeentch"],
    "Ogor Mawtribes": ["Gutbusters"],
    "Gloomspite Gitz": ["Moonclan Grots", "Spiderfang Grots", "Gitmob Grots"],
    "Cities of Sigmar": ["Dispossessed", "Darkling Covens", "Order Serpentis", "Shadowblades", "Scourge Privateers",
                         "Phoenix Temple", "Order Draconis", "Eldritch Council", "Swifthawk Agents"],
    "Stormcast Eternals": ["Extremis Chambers"],
    "Beasts of Chaos": ["Brayherds", "Warherds"],
    "Soulblight Gravelords": ["Legions of Nagash", "Deathrattle", "Deadwalkers"],
    "Helsmiths of Hashut": ["The Legion of Azgorh", "Tamurkhan's Horde"],
}
# a Grand Alliance is no army (T³ offers "Grand Alliance Order"… – agreed with the user)
_AOS_NO_FACTION = ["Grand Alliance Order", "Grand Alliance Chaos", "Grand Alliance Death", "Grand Alliance Destruction"]


def faction_map_aos():
    """{name key → (official key, official name)} for Age of Sigmar (_AOS_NAMES), {name key → None} for names that
    mean no faction (_AOS_NO_FACTION)."""
    out = {name_key(b): (name_key(o), o) for o, bs in _AOS_NAMES.items() for b in bs}
    out.update({name_key(n): None for n in _AOS_NO_FACTION})
    return out


# The Old World: the Armies of Infamy are factions of their own (agreed with the user); official names of BCP's
# spellings (official name → other names)
_OLD_WORLD_NAMES = {
    "Grand Cathay": ["Cathay"], "City-State of Nuln": ["City-State ofNuln"],
    "Minotaur Blood Herd": ["Minotaur Brayherds"], "Sea Guard Garrison": ["SeaGuard Garrison"],
    "Chracian Warhost": ["The Chracian Warhost"], "Spirits of the Forest": ["Wood Elf Realms - Spirits of the Forest"],
}


def faction_map_old_world():
    """{name key → (official key, official name)} for The Old World (_OLD_WORLD_NAMES)."""
    return {name_key(b): (name_key(o), o) for o, bs in _OLD_WORLD_NAMES.items() for b in bs}


# Faction spelling shown instead of the most common one when that is a typo (key → name).
FACTION_SPELLING = {"executioners": "Executioners", "kharadronoverlords": "Kharadron Overlords",
                    # Kill Team: the official KT 2024 names, not BCP's more common spellings (agreed with the user)
                    "deathkorps": "Death Korps", "legionary": "Legionaries", "hernkynyaegirs": "Hernkyn Yaegirs",
                    "warpcoven": "Warpcoven"}


def slugify(name):
    return norm(name).replace(" ", "-")


# Established community abbreviations that cannot be derived from the name.
_NICKNAMES = {
    "whu": "warhammer underworlds",
    "kt": "kill team",
    "tow": "warhammer the old world",
    "mtg": "magic the gathering",
    "swu": "star wars unlimited",
    "wh40000": "warhammer 40000",
}


def _acronym(n):
    return "".join(w[0] for w in n.split())


def find_game(query, games, fuzzy=True):
    """Find a game even from an inexact query ("underworlds", "warhammer-underworlds", "AoS", "40k").

    games: list of dicts {id, name, ...}. Returns (game, None) or (None, candidates).
    fuzzy=False skips the last, similarity-based step (used when matching a known game name
    in another source, where "Warhammer The Old World" must not match "Warhammer Underworlds").
    """
    q = norm(query)
    q = _NICKNAMES.get(q.replace(" ", ""), q)
    if not q:
        return None, []
    rows = [(g, norm(g["name"])) for g in games if g.get("name")]
    for cands in _match_steps(query, q, rows):
        if cands:
            return _pick(cands)
    return _close_match(q, rows) if fuzzy else (None, [])


def _match_steps(query, q, rows):
    """The games matching the query (`q` normalised) in each step, the strictest first."""
    q_compact = q.replace(" ", "")
    yield [g for g, n in rows if g["id"] == query.strip() or str(g.get("code")) == query.strip()]
    yield [g for g, n in rows if n.replace(" ", "") == q_compact]          # exact match (ignoring spaces)
    yield [g for g, n in rows if _acronym(n) == q_compact]                  # acronym: aos, whu…
    yield [g for g, n in rows if q_compact in n.replace(" ", "")]           # substring: underworlds
    yield [g for g, n in rows if set(q.split()) <= set(n.split())]          # all words


def _pick(cands):
    """(game, None) when the candidates of a step name one game, else (None, candidates)."""
    cands = sorted({g["id"]: g for g in cands}.values(), key=lambda g: len(norm(g["name"])))
    if len(cands) == 1:
        return cands[0], None
    # "sigmar" → "Age of Sigmar" when it is a prefix of all the others ("Age of Sigmar: Spearhead"…)
    base = norm(cands[0]["name"])
    if all(norm(g["name"]).startswith(base) for g in cands[1:]) and len(norm(cands[1]["name"])) > len(base):
        return cands[0], None
    return None, cands


def _close_match(q, rows):
    """The last, similarity-based step of find_game."""
    names = {n: g for g, n in rows}
    close = difflib.get_close_matches(q, names, n=5, cutoff=0.6)
    if len(close) == 1 or (close and difflib.SequenceMatcher(None, q, close[0]).ratio() >= 0.85):
        return names[close[0]], None
    return None, [names[n] for n in close]
