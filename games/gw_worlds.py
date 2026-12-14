"""Formats of the World Championships of Warhammer (run by Games Workshop on BCP), from the event rulespacks.

The BCP events name no format. The Warhammer Community article links one rulespack PDF per game, which states it in
its "Event essentials" section. The crawler downloads them when it meets a Worlds event whose name and description
tell no format, and stores that section for good: next year's rulespacks replace these on the site.
A rulespack is taken for the game and year it names itself, never for what its file is called.
"""
import io
import re
import sys
import unicodedata
import urllib.parse

import common
import formats
from games import kt_classified

ORGANIZATION = "OlkMrRfxrN"     # Games Workshop on BCP
PAGE = ("https://www.warhammer-community.com/en-gb/articles/jwrtgdna/"
        "world-championships-of-warhammer-everything-you-need-to-know/")
NAME = re.compile(r"world championships? of warhammer", re.I)
YEAR = re.compile(r"qualifying for the (20\d\d) World Championships of Warhammer", re.I)
SYSTEM = re.compile(r"System: (.*?) (?:Battle Size|Missions|Board):", re.I)
# a word of the rulespack's "System:" → the game's normalised name; Kill Team first ("Warhammer 40,000: Kill Team")
SYSTEMS = (("kill team", "kill team"), ("underworlds", "warhammer underworlds"),
           ("age of sigmar", "age of sigmar"), ("40,000", "warhammer 40 000"))


def worlds_year(event):
    """The year of a Worlds event (BCP event JSON) run by Games Workshop, None for any other event."""
    name = event.get("name") or ""
    if (event.get("gameStore") or {}).get("id") != ORGANIZATION or not NAME.search(name):
        return None
    year = re.search(r"\b20\d\d\b", name)
    return year.group(0) if year else event["dates"]["start"][:4]


def parse(text):
    """(game, year, essentials section) of a rulespack's text, None when it is not a Worlds rulespack."""
    text = " ".join(unicodedata.normalize("NFKC", text).split())     # NFKC: "Classiﬁed" is written with a ligature
    year = YEAR.search(text)
    start = text.find("EVENT ESSENTIALS System:")
    end = text.find("Tools of War", start)
    if not year or start < 0 or end < 0:
        return None
    section = text[start + len("EVENT ESSENTIALS "):end].strip()
    system = SYSTEM.search(section)
    game = system and next((g for word, g in SYSTEMS if word in system.group(1).lower()), None)
    return (game, year.group(1), section) if game else None


def load(db, game_name):
    """{year: essentials section} of the game's stored rulespacks."""
    return dict(db.execute("SELECT year, essentials FROM rulespacks WHERE game = ?", (common.norm(game_name),)))


def tells_no_format(game, event):
    """The name and description of a BCP event (of a game with formats) tell no format."""
    name, description, day = event.get("name") or "", event.get("description") or "", event["dates"]["start"][:10]
    if kt_classified.applies(game):
        return not kt_classified.detect_format(name, description, [], day, None)
    game_formats = formats.for_game(game)
    return bool(game_formats) and not formats.detect(game_formats, name, description, day)


def _needs_rulespack(game, event):
    """The year of a Worlds event whose own name and description tell no format, else None."""
    year = worlds_year(event)
    return year if year and tells_no_format(game, event) else None


def update(db, client, game_name, events):
    """Download the rulespacks needed by the Worlds among `events` (BCP event JSON) and not stored yet.
    A failure is only a warning: the next crawl that meets the event tries again."""
    game = common.norm(game_name)
    missing = {_needs_rulespack(game, e) for e in events} - {None} - set(load(db, game))
    if not missing:
        return
    try:
        _download(db, client)
    except Exception as e:  # noqa: BLE001 – the rulespack must never stop the crawl
        print(f"WARNING: [Worlds rulespacks] not downloaded – {e}", file=sys.stderr)
    for year in sorted(missing - set(load(db, game))):
        print(f"WARNING: [Worlds rulespacks] no {year} rulespack found for {game_name} at {PAGE}", file=sys.stderr)


def _download(db, client):
    """Store every Worlds rulespack the article links that is not stored yet (all games: the PDFs are told apart
    only by their content)."""
    page = (client.request(PAGE, binary=True) or b"").decode("utf-8", "replace").replace("\\/", "/")
    links = sorted(set(re.findall(r"""(?:https?://|/)[^\s"'<>\\]+\.pdf""", page, re.I)))
    known = {r[0] for r in db.execute("SELECT url FROM rulespacks")}
    for link in links:
        url = urllib.parse.urljoin(PAGE, link)
        if url in known:
            continue
        data = client.request(url, binary=True)
        if not data:
            continue
        import pypdf
        found = parse("\n".join(p.extract_text() or "" for p in pypdf.PdfReader(io.BytesIO(data)).pages))
        if found:
            game, year, section = found
            db.execute("INSERT OR REPLACE INTO rulespacks VALUES (?,?,?,?,?)",
                       (game, year, section, url, common.now_iso()))
            db.commit()
            print(f"[Worlds rulespacks] stored {year} {game}")
