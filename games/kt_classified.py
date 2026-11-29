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

`load(client)` downloads the list (one API call, plus the PDF only when it changed) and keeps
it in data/kt_classified.json, which is used when the site cannot be reached.

`detect_format(event, classified)` tells a Classified tournament (only Classified teams allowed)
from a Declassified one (all teams allowed) by the event's name and description, and by the
teams played (a Declassified team cannot play in a Classified tournament).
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
# an event whose text says nothing is Declassified when at least this many players used Declassified teams
DECLASSIFIED_TEAMS_MIN = 2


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


def load(client=None):
    """The Classified list: {"companion": {title, file, updated}, "page": letters, "releases": [{title, created}],
    "checked": date}. Downloaded when possible, otherwise taken from the cache (None without a cache)."""
    cache = None
    if os.path.exists(CACHE):
        with open(CACHE, encoding="utf-8") as fh:
            cache = json.load(fh)
    try:
        info = _download(client or common.Client(), cache)
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, "w", encoding="utf-8") as fh:
            json.dump(info, fh, ensure_ascii=False, indent=1)
        return info
    except Exception as e:  # noqa: BLE001 – any failure: fall back to the last list we have
        if cache:
            print(f"  ! Kill Team Classified list could not be updated ({e}) – using the one from {cache['checked']}")
            return cache
        print(f"  ! Kill Team Classified list could not be downloaded ({e}) – Classified statistics are left out")
        return None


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


def detect_format(name, description, team_names, classified):
    """"classified", "declassified" or None for an event. Text first (a Declassified statement wins:
    "Classified and Declassified teams allowed"), then the teams played: a Declassified team means the
    event allowed all teams."""
    text = f"{name}\n{description or ''}"
    if _open_signal(text):
        return "declassified"
    if _CLASSIFIED_NAME.search(name) or _CLASSIFIED.search(text) or _negated_open(text):
        return "classified"
    # one Declassified team may be a wrongly entered team (even World Championship qualifiers have one)
    if classified and sum(1 for n in team_names if n and not classified(n)) >= DECLASSIFIED_TEAMS_MIN:
        return "declassified"
    return None
