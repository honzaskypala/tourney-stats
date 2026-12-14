"""Kill Team: Classified kill teams and Classified tournaments.

Classified kill teams are the ones allowed in Classified format tournaments; the others are
Declassified. Games Workshop publishes the list in the newest "Approved Ops … Tournament
Companion" PDF on the Kill Team downloads page of Warhammer Community:

    POST https://www.warhammer-community.com/api/search/downloads/   (what the page itself calls)
         → every Kill Team download with its category, creation and last-update date and file
    GET  https://assets.warhammer-community.com/<file>               → the PDF

The PDF's "CLASSIFIED ROTATION" page lists the teams in a table (names split over lines and,
in the extracted text, sometimes glued together), followed by "+ FUTURE KILL TEAMS": teams
released after the PDF are Classified too. So a team is Classified when
  1. its name (letters only) is on the PDF's Classified page, or
  2. its rules were published on the downloads page ("team-rules") after the PDF was last
     updated (a new release), or
  3. (decided by the generator from the tournament data, see `new_in_data`) it was first played
     after the PDF was last updated and became popular at once – a new release whose rules
     are not on the downloads page.

Teams rotate out (become Declassified) only with a new Approved Ops companion, and none has come back
so far. A team's status on an event's day (`Classified.at`) uses the day it rotated out: `ROTATIONS`
(the starting state, written by hand) and the rotations `load` notices itself when a team drops off a new
companion's list – recorded in the database (table `kt_rotations`) with the new companion's update day, so
nothing has to be written by hand when the next companion comes out. Before the 2024 edition (`EDITION_START`)
there were no Classified teams.

`load(db, client)` downloads the list (one API call, plus the PDF only when it changed) and keeps
it in data/kt_classified.json, which is used when the site cannot be reached.

`detect_format(name, description, teams, date, classified)` tells a Classified tournament (only Classified
teams allowed) from a Declassified one (all teams allowed) by the event's name and description, and by the
teams played (a team Declassified on the event's day cannot play in a Classified tournament). Events before
the 2024 edition have no format.
"""
import datetime as dt
import io
import json
import os
import re
import unicodedata

import common

DOWNLOADS_API = "https://www.warhammer-community.com/api/search/downloads/"
ASSETS = "https://assets.warhammer-community.com/"
CACHE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "kt_classified.json")
COMPANION = re.compile(r"approved\s+ops.*tournament\s+companion", re.I)
# a team first played after the PDF counts as a new (Classified) release only when it is this popular
NEW_TEAM_MIN_ENTRIES = 20
# … and only when the data starts at least this long before the PDF (otherwise every team looks new)
NEW_TEAM_DATA_BEFORE_DAYS = 90
# an event whose text says nothing is Declassified when at least this many players used teams Declassified that day
DECLASSIFIED_TEAMS_MIN = 2
# Kill Team 2024 edition (Hivestorm): the Classified format exists from this day
EDITION_START = "2024-10-05"
# Teams that rotated out before the rotations were recorded automatically (the starting state; later ones are in the
# database table kt_rotations): (first day they are Declassified, companion, teams). Only the teams that had 3rd
# edition rules and were Classified before; teams never on the list (2021 edition names) are always Declassified.
ROTATIONS = [
    # Approved Ops 2025 (September 2025): Octarius season teams "will no longer be Classified following the World
    # Championships of Warhammer in November 2025" (6–9 November 2025); the January 2026 update no longer lists them
    ("2025-11-10", "Approved Ops 2025", ["Kommandos", "Novitiates", "Pathfinders", "Blooded", "Warpcoven",
                                         "Gellerpox Infected", "Corsair Voidscarred", "Void-Dancer Troupe",
                                         "Hunter Clade", "Legionaries", "Phobos Strike Team", "Wyrmblade",
                                         "Elucidian Starstriders", "Death Korps"]),
    # Approved Ops 2026 (published 9 December 2026): Gallowdark season teams are no longer listed
    ("2026-12-09", "Approved Ops 2026", ["Imperial Navy Breachers", "Kasrkin", "Hierotek Circle", "Fellgor Ravagers",
                                         "Hand of the Archon", "Exaction Squad", "Hearthkyn Salvagers",
                                         "Farstalker Kinband"]),
]


def applies(game_name):
    return common.norm(game_name) == "kill team"


def _letters(s):
    """Upper-case letters only: "Hand of the Archon" → "HANDOFTHEARCHON"."""
    return re.sub(r"[^A-Z]", "", unicodedata.normalize("NFKD", s or "").upper())


def _date(s):
    """"26/08/2026" → "2026-08-26"."""
    d, m, y = s.split("/")
    return f"{y}-{m}-{d}"


def _classified_page(pdf_bytes):
    """Letters of the PDF pages with the Classified list (the "CLASSIFIED ROTATION" pages)."""
    from pypdf import PdfReader
    pages = [_letters(p.extract_text() or "") for p in PdfReader(io.BytesIO(pdf_bytes)).pages]
    return "".join(p for p in pages if "CLASSIFIEDROTATION" in p)


def load(db, client=None):
    """The Classified list: {"companion": {title, file, updated}, "page": letters, "releases": [{title, created}],
    "checked": date, "rotated": {letters: day}}. Downloaded when possible, otherwise taken from the cache (None
    without a cache). Teams that dropped off since the cached list are recorded in `db` (kt_rotations) first;
    "rotated" holds every rotation recorded there."""
    cache = None
    if os.path.exists(CACHE):
        with open(CACHE, encoding="utf-8") as fh:
            cache = json.load(fh)
        cache.pop("rotated", None)      # kept in the cache by an older version; the database has them now
    try:
        info = _download(client or common.Client(), cache)
        # into the database before the cache moves on to the new list: otherwise the change would be lost
        record_rotations(db, rotated_out(cache, info), info["companion"]["title"])
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, "w", encoding="utf-8") as fh:
            json.dump(info, fh, ensure_ascii=False, indent=1)
    except Exception as e:  # noqa: BLE001 – any failure: fall back to the last list we have
        if not cache:
            print(f"  ! Kill Team Classified list could not be downloaded ({e}) – Classified statistics are left out")
            return None
        print(f"  ! Kill Team Classified list could not be updated ({e}) – using the one from {cache['checked']}")
        info = cache
    return dict(info, rotated=recorded_rotations(db))


def _download(client, cache):
    """The Classified list from Warhammer Community (the PDF only when it changed since the `cache`)."""
    hits = client.request(DOWNLOADS_API, body={"index": "downloads_v2", "searchTerm": "", "gameSystem": "kill-team",
                                               "language": "english"})["hits"]
    companions = [h for h in hits if COMPANION.search(h.get("title") or "")]
    if not companions:
        raise RuntimeError("no Approved Ops Tournament Companion on the downloads page")
    newest = max(companions, key=lambda h: (_date(h["id"]["last_updated"]), h.get("date") or 0))
    companion = {"title": newest["title"], "file": newest["id"]["file"], "updated": _date(newest["id"]["last_updated"])}
    # the list is read again whenever the PDF changes – a new file or the same file updated – so teams
    # added to the rotation become Classified and teams rotated out become Declassified
    if cache and cache["companion"] == companion and cache.get("page"):
        page = cache["page"]
    else:
        print(f"  Kill Team: downloading {companion['title']} ({companion['updated']})…")
        page = _classified_page(client.request(ASSETS + companion["file"], binary=True))
        if not page:
            raise RuntimeError("the Classified list was not found in the Tournament Companion PDF")
    releases = [{"title": h["title"], "created": _date(h["id"]["created_at"])}
                for h in hits if "team-rules" in (h.get("download_categories") or [])]
    return {"companion": companion, "page": page, "releases": releases, "checked": dt.date.today().isoformat()}


def rotated_out(old, new):
    """The teams on the `old` PDF's list that the `new` list does not make Classified: {letters: the new
    companion's update day} ({} when the companion did not change)."""
    if not old or old.get("companion") == new["companion"]:
        return {}
    before, now = Classified(old), Classified(new)
    # the PDF page has no separators between names: the candidates are the teams with published rules
    return {k: new["companion"]["updated"] for k in sorted({_letters(r["title"]) for r in old.get("releases") or []})
            if before.why(k) == "pdf" and not now(k)}


def record_rotations(db, rotated, companion):
    """Record the teams that rotated out ({letters: day}) in the database; a team recorded before keeps its day."""
    for k, day in sorted(rotated.items()):
        if db.execute("INSERT OR IGNORE INTO kt_rotations (team, day, companion, recorded_at) VALUES (?, ?, ?, ?)",
                      (k, day, companion, common.now_iso())).rowcount:
            print(f"  Kill Team: {k} is no longer Classified ({companion}) – Declassified since {day}")
    db.commit()


def recorded_rotations(db):
    """{letters: the first day Declassified} of every rotation recorded in the database."""
    return dict(db.execute("SELECT team, day FROM kt_rotations ORDER BY team"))


def _one(letters):
    """_letters of a name without its plural ending: BCP's "Legionary" is the rules' "Legionaries"."""
    return re.sub(r"IES$", "Y", letters).rstrip("S")


class Classified:
    """Which kill teams are Classified, by the list from `load`."""

    def __init__(self, info):
        self.info = info
        self.page = info["page"]
        self.since = info["companion"]["updated"]
        # teams whose rules were published after the PDF: new releases ("+ future kill teams")
        self.new_releases = {_letters(r["title"]): r for r in info["releases"]
                             if r["created"] > self.since and _letters(r["title"]) not in self.page}
        self.from_data = set()      # added by new_in_data
        # the first day each rotated-out team is Declassified: what load recorded, and ROTATIONS (the earlier day wins)
        self.rotated = dict(info.get("rotated") or {})
        for day, _, teams in ROTATIONS:
            for t in teams:
                self.rotated[_letters(t)] = min(day, self.rotated.get(_letters(t), day))

    def why(self, name):
        """"pdf", "release", "data" (Classified for that reason) or None (Declassified)."""
        k = _letters(name)
        if not k:
            return None
        if k in self.page:          # also covers singular names: "HERNKYNYAEGIR" in "…HERNKYNYAEGIRS…"
            return "pdf"
        if any(k.rstrip("S") == r.rstrip("S") for r in self.new_releases):
            return "release"
        if k in self.from_data:
            return "data"
        return None

    def __call__(self, name):
        return self.why(name) is not None

    def rotated_on(self, name):
        """The first day a rotated-out team is Declassified, else None."""
        k = _letters(name)
        return next((d for r, d in self.rotated.items() if k and _one(k) == _one(r)), None)

    def at(self, name, day):
        """Was the team Classified on that day? Classified now, or rotated out after the day; never before the
        2024 edition."""
        if day < EDITION_START:
            return False
        if self(name):
            return True
        out = self.rotated_on(name)
        return bool(out) and day < out

    def new_in_data(self, first_seen, entries, data_start):
        """Teams first played after the PDF and popular at once (≥ NEW_TEAM_MIN_ENTRIES entries) are probably
        new releases, i.e. Classified. Only when the data starts well before the PDF. Returns those names."""
        if (common.parse_date(self.since) - common.parse_date(data_start)).days < NEW_TEAM_DATA_BEFORE_DAYS:
            return []
        new = [n for n, d in first_seen.items() if d > self.since and entries.get(n, 0) >= NEW_TEAM_MIN_ENTRIES
               and not self(n)]
        self.from_data |= {_letters(n) for n in new}
        return new


# ---------------------------------------------------------------- Classified tournaments

# Declassified (all teams allowed). The "un-/non-/de-classified" words count unless negated nearby
# ("NEM lesznek választhatóak (non-classified)" = they will NOT be allowed – a Classified event).
_OPEN_WORD = re.compile(r"\b(?:de-?|un|non-?\s?)classified\b|\bd[ée]classifi[ée]e?s?\b|\bdesclasificad[oa]s?\b", re.I)
# a negation just before the word ("NEM lesznek választhatóak (non-classified)", "no declassified teams")
# or a ban right after it ("declassified teams are not allowed") – only nearby, the next sentence may say "no"
_NEG_BEFORE = re.compile(r"\b(?:not?|nem|nie|niet|sin|without|except)\b[^.!?\n]{0,30}$", re.I)
_NEG_AFTER = re.compile(r"^[^.!?\n]{0,30}\b(?:not\s+(?:be\s+)?(?:allowed|permitted|legal|eligible|accepted)|"
                        r"banned|prohibid\w*|vietat\w*|interdit\w*|ne\s+seront\s+pas|nie\s+s[aą]|excluded)\b", re.I)


def _negated(text, m):
    return bool(_NEG_BEFORE.search(text[max(0, m.start() - 45):m.start()]) or _NEG_AFTER.search(text[m.end():m.end() + 45]))
_OPEN = re.compile(
    r"\bnot\s+(?:be\s+)?(?:using|use|play\w*)\s+(?:the\s+)?classified\s+format|"
    r"\bno\s+classified\s+format|"
    r"\b(?:exited|left|no\s+longer\s+in)\s+the\s+classified|"
    r"\ball\s+(?:the\s+)?(?:kill\s*)?teams?\s+(?:\w+\s+){0,3}?(?:are\s+|will\s+be\s+|is\s+)?"
    r"(?:allowed|valid|eligible|legal|permitted|welcome|accepted)|"
    r"\ball\s+(?:\w+\s+)?kill\s*teams?\s+with\s+(?:valid\s+|current\s+|3rd\s+edition\s+)*rules", re.I)
_CLASSIFIED = re.compile(
    r"\bclassified\s+(?:format|event|tournament|league|teams?\s+only|only|kill\s*team\s+(?:event|tournament)|"
    r"list|rotation|i{1,2}\b)|"
    r"\bonly\s+classified|\bclassified\s+teams?\b|"
    r"\b(?:any|choose|from)\s+(?:of\s+)?the\s+classified|"
    r"\bformat\w*\s*[:=-]?\s*classified|"
    r"\btylko\s+zespo\w+\s+classified|"
    r"\b(?:formato|torneo|liga)\s+clasificad[oa]|\bclasificad[oa]\s*\(classified\)|"
    r"\bteams?\s+(?:\w+\s+){0,3}classificati\b|\bclassificati\s+i{1,2}\b|"
    r"\b[ée]quipes\s+classifi[ée]es", re.I)
# a Classified tournament in the name ("CLASSIFIED: Red Seal Gaming January 2026", "Kill Team Classified Tournament")
_CLASSIFIED_NAME = re.compile(r"(?<![\w-])classified\b", re.I)


def _open_signal(text):
    return any(not _negated(text, m) for m in _OPEN_WORD.finditer(text)) or bool(_OPEN.search(text))


def _negated_open(text):
    """"(non-classified) teams will not be allowed" – a Classified event."""
    return any(_negated(text, m) for m in _OPEN_WORD.finditer(text))


def detect_format(name, description, team_names, day, classified):
    """"classified", "declassified" or None for an event on `day`. None before the 2024 edition (no Classified
    format yet). Text first (a Declassified statement wins: "Classified and Declassified teams allowed"), then
    the teams played: teams Declassified on the event's day mean the event allowed all teams."""
    if day < EDITION_START:
        return None
    text = f"{name}\n{description or ''}"
    if _open_signal(text):
        return "declassified"
    if _CLASSIFIED_NAME.search(name) or _CLASSIFIED.search(text) or _negated_open(text):
        return "classified"
    # one Declassified team may be a wrongly entered team (even World Championship qualifiers have one)
    if classified and sum(1 for n in team_names if n and not classified.at(n, day)) >= DECLASSIFIED_TEAMS_MIN:
        return "declassified"
    return None
