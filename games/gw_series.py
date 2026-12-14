"""Formats of the Warhammer Open and UK National Tournament Series events (run by Games Workshop on BCP), from their
player packs.

The overview page of Warhammer Global Events on cvent lists the coming and recent events. An event's "Player Packs"
page links one PDF per game on Google Drive; an event not listed there (any longer) gets the generic pack of its
game, which the generator uses only when nothing else tells the format. The crawler stores the part of the pack
that states the format with the BCP event (event_extra, kind "rulespack"), so it is downloaded once per event.

The PDFs are read through the Google Drive API (the download addresses of Drive forbid robots) and need an API key
in secrets/drive.key or DRIVE_API_KEY.

`python3 -m games.gw_series` does it for the events already stored.
"""
import datetime as dt
import html
import io
import json
import os
import re
import sys
import unicodedata
import urllib.parse

import common
import formats
from games import gw_worlds
from games import kt_classified

EVENTS = "https://web.cvent.com/event/d0504e1f-b8f2-4d08-a314-2a0e60e5e3ce/"
OVERVIEW = EVENTS + "summary"
GENERIC = EVENTS + "websitePage:9c45ee44-321e-4c52-a46f-f44d15c2a8c5"
DRIVE = "https://www.googleapis.com/drive/v3/files"
KEY_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "secrets", "drive.key")
GAMES = ("age of sigmar", "kill team", "warhammer 40 000", "warhammer underworlds")

# "US Open" was the Warhammer Open's name before it went worldwide; Edmonton 2026 was part of it
NAME = re.compile(r"warhammer open|\b(?:US|Edmonton) Open\b|grand tournament", re.I)
# events of these weekends that the Grand Tournament's player pack is not for
OTHER = re.compile(r"doubles|(?<!kill )team tournament|narrative|casual|friendly|patrol|spearhead|youngblood", re.I)
NOTTINGHAM = re.compile(r"nottingham|warhammer world", re.I)     # Games Workshop's own venue: neither series
# "Warhammer Open Atlanta: November 20-22nd, 2026", "Warhammer NTS Newcastle, UK: January 23rd-24th, 2027"
LISTED = re.compile(r"Warhammer (?:Open|NTS) ([^:,]+)[^:]*:\s*([A-Z][a-z]+) (\d+)\w{0,2}\s*[-–]\s*"
                    r"(?:([A-Z][a-z]+) )?(\d+)\w{0,2},\s*(20\d\d)")


def organisers(db):
    """Who created the BCP events of Games Workshop: a few official events lack Games Workshop as their organiser."""
    events = (json.loads(r[0]) for r in db.execute("SELECT raw FROM events WHERE source = 'bcp' AND raw LIKE ?",
                                                   (f"%{gw_worlds.ORGANIZATION}%",)))
    return {(e.get("owner") or {}).get("id") for e in events
            if (e.get("gameStore") or {}).get("id") == gw_worlds.ORGANIZATION} - {None}


def is_series(event, owners):
    """A Grand Tournament of the Warhammer Open (before: US Open) or the UK National Tournament Series.
    `owners`: see organisers."""
    name = event.get("name") or ""
    if not NAME.search(name) or OTHER.search(name) or gw_worlds.NAME.search(name):
        return False
    place = " ".join(str((event.get("location") or {}).get(k) or "") for k in ("city", "name", "formatted_address"))
    if NOTTINGHAM.search(place):
        return False
    store = (event.get("gameStore") or {}).get("id")
    return store == gw_worlds.ORGANIZATION or not store and (event.get("owner") or {}).get("id") in owners


def parse(text):
    """(game, the part that states the format) of a player pack's text; None for other documents, also for the
    packs of doubles, team and narrative events."""
    text = " ".join(unicodedata.normalize("NFKC", text).split())
    start = text.find("EVENT ESSENTIALS System:")
    end = text.find("Tools of War", start)
    if start < 0 or end < 0 or OTHER.search(text[:200]):
        return None
    section = text[start + len("EVENT ESSENTIALS "):end].strip()
    game = next((g for word, g in gw_worlds.SYSTEMS if word in section[:80].lower()), None)
    if not game:
        return None
    rules = text.rfind("Kill Team Construction") if game == "kill team" else -1
    if rules >= 0:      # Classified is said here, not in the essentials
        section += " " + text[rules:rules + 300]
    return game, section


def links(page):
    """[(address, the text from the link to the next one)] of an HTML page."""
    page = re.sub(r"<(script|style)\b.*?</\1>", " ", page, flags=re.S)
    page = re.sub(r"""<a\b[^>]*?href="([^"]*)"[^>]*>""", lambda m: "\0" + m.group(1) + "\1", page)
    page = unicodedata.normalize("NFKC", html.unescape(re.sub(r"<[^>\0\1]+>", " ", page)))
    return [(url, " ".join(text.split())) for url, _, text in (p.partition("\1") for p in page.split("\0")[1:])]


def listed(page):
    """[(place, first day, last day, address)] of the events on the overview page."""
    events = []
    for url, text in links(page):
        m = LISTED.search(text)
        if m:
            place, month, day, month2, day2, year = m.groups()
            first = dt.datetime.strptime(f"{day} {month} {year}", "%d %B %Y").date()
            last = dt.datetime.strptime(f"{day2} {month2 or month} {year}", "%d %B %Y").date()
            events.append((place.strip(), first, last, url))
    return events


def page_of(events, event):
    """The cvent address of a BCP event: listed for its days (±1) and its place; None otherwise."""
    day = dt.date.fromisoformat(event["dates"]["start"][:10])
    loc = event.get("location") or {}
    where = " ".join(str(x or "") for x in (event.get("name"), loc.get("city"), loc.get("name"),
                                            loc.get("formatted_address"))).lower()
    one = dt.timedelta(days=1)
    return next((url for place, first, last, url in events
                 if first - one <= day <= last + one and place.lower() in where), None)


class Packs:
    """The player packs behind the cvent pages; every page and file is read once."""

    def __init__(self, client, key):
        self.client, self.key = client, key
        self._pages, self._files = {}, {}

    def page(self, url):
        if url not in self._pages:
            self._pages[url] = (self.client.request(url, binary=True) or b"").decode("utf-8", "replace")
        return self._pages[url]

    def _drive(self, path="", **kwargs):
        # the key goes in a header: addresses appear in error messages and logs
        return self.client.request(DRIVE + path, headers={"X-Goog-Api-Key": self.key}, **kwargs)

    def _file(self, file_id):
        """parse() of a PDF on Drive."""
        if file_id not in self._files:
            data = self._drive("/" + file_id, query={"alt": "media"}, binary=True)
            found = None
            if data and data.startswith(b"%PDF"):
                import pypdf
                found = parse("\n".join(p.extract_text() or "" for p in pypdf.PdfReader(io.BytesIO(data)).pages))
            self._files[file_id] = found
        return self._files[file_id]

    def of(self, url, game):
        """(part stating the format, address of the PDF) of the game's pack on the player packs page `url`."""
        ids = []
        for link, _ in links(self.page(url)):
            ids += re.findall(r"drive\.google\.com/file/d/([\w-]{20,})", link)
            for folder in re.findall(r"drive\.google\.com/drive/folders/([\w-]{20,})", link):
                got = self._drive(query={"q": f"'{folder}' in parents", "fields": "files(id,name)"}) or {}
                ids += [f["id"] for f in got.get("files") or []]
        for file_id in dict.fromkeys(ids):
            found = self._file(file_id)
            if found and found[0] == game:
                return found[1], f"https://drive.google.com/file/d/{file_id}"
        return None

    def of_event(self, url, game):
        """of() for the event page `url`: its "Player Packs" page."""
        for link, text in links(self.page(url)):
            if text.startswith("Player Packs"):
                return self.of(urllib.parse.urljoin(url, link), game)
        return None


def _api_key():
    key = os.environ.get("DRIVE_API_KEY")
    if not key and os.path.isfile(KEY_FILE):
        with open(KEY_FILE, encoding="utf-8") as fh:
            key = fh.read()
    return (key or "").strip()


def _tells_no_format(game, event):
    """The event's own name and description tell no format (and it could have one)."""
    day = event["dates"]["start"][:10]
    if game == "kill team" and day < kt_classified.EDITION_START:
        return False
    # today's pack says nothing about the 1st edition: such an event's format stays unknown
    if game == "warhammer underworlds" and day < formats.WHU_2ND_EDITION:
        return False
    return gw_worlds.tells_no_format(game, event)


def _needed(db, game, events):
    """The series events among `events` (BCP event JSON) that have taken place, tell no format and have no pack."""
    stored = {r[0] for r in db.execute("SELECT event_id FROM event_extra WHERE source = 'bcp' AND kind = 'rulespack'")}
    today = dt.date.today().isoformat()
    owners = None
    todo = []
    for e in events:
        if (e["id"] in stored or e["dates"]["start"][:10] > today or (e.get("flags") or {}).get("testEvent")
                or not NAME.search(e.get("name") or "") or not _tells_no_format(game, e)):
            continue
        owners = organisers(db) if owners is None else owners
        if is_series(e, owners):
            todo.append(e)
    return todo


def update(db, client, game_name, events):
    """Store the player pack of every series event among `events` (BCP event JSON) that needs one.
    A failure is only a warning: the next crawl that meets the event tries again."""
    game = common.norm(game_name)
    todo = _needed(db, game, events) if game in GAMES else []
    if not todo:
        return
    key = _api_key()
    if not key:
        print(f"WARNING: [GW player packs] no Google Drive API key (secrets/drive.key) – {len(todo)} {game_name} "
              "events left without their rulespack", file=sys.stderr)
        return
    try:
        _store(db, Packs(client, key), game, todo)
    except Exception as e:  # noqa: BLE001 – the player packs must never stop the crawl
        print(f"WARNING: [GW player packs] not downloaded – {e}", file=sys.stderr)


def _store(db, packs, game, events):
    overview = listed(packs.page(OVERVIEW))
    if not overview:        # a changed page must not send every event to the generic pack
        raise ValueError(f"no events found on {OVERVIEW}")
    stored, missing = 0, []
    for e in events:
        url = page_of(overview, e)
        found = packs.of_event(url, game) if url else None
        generic = not found
        found = found or packs.of(GENERIC, game)
        if not found:
            missing.append(e["name"])
            continue
        raw = json.dumps({"essentials": found[0], "url": found[1], "generic": generic}, sort_keys=True)
        db.execute("INSERT OR REPLACE INTO event_extra VALUES (?,?,?,?,?,?)",
                   ("bcp", e["id"], "rulespack", "", raw, common.now_iso()))
        db.commit()
        stored += 1
    if stored:
        print(f"[GW player packs] rulespacks stored for {stored} events")
    if missing:
        print(f"WARNING: [GW player packs] no rulespack found for {len(missing)} events, e.g. {missing[0]}",
              file=sys.stderr)


def main():
    """The Worlds and series rulespacks of the events already in the database."""
    db = common.open_db(common.DEFAULT_DB, create=False)
    client = common.Client()
    games = [(i, n) for i, n in db.execute("SELECT id, name FROM games WHERE source = 'bcp'")
             if common.norm(n) in GAMES]
    for game_id, name in games:
        events = [json.loads(r[0]) for r in db.execute(
            "SELECT raw FROM events WHERE source = 'bcp' AND game_id = ? AND (raw LIKE '%Open%' OR raw LIKE "
            "'%Grand Tournament%' OR raw LIKE '%orld%hampionship%') ORDER BY start", (game_id,))]
        print(name)
        gw_worlds.update(db, client, name, [e for e in events if gw_worlds.worlds_year(e)
                                            and e["dates"]["start"][:4] >= "2026"])
        update(db, client, name, events)


if __name__ == "__main__":
    main()
