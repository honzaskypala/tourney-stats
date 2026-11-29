"""Game format detection from an event's name and description.

Each supported game lists its formats with regular expressions for the format
name, including language variants and common misspellings. Detection order:

0. the event name mentions a format marked `first` (Combat Patrol, Battle March,
   Zone Mortalis) → that format;
1. the source's own format field (`hint`, e.g. ChampionsHub "Nemezis" or "2000") names
   exactly one format → that format;
2. the event name mentions exactly one format → that format;
3. the description mentions exactly one format in an explicit context
   ("Format: Nemesis", "formato Némesis", "Nemesis format", …) → that format;
4. the description mentions exactly one format anywhere (only for formats whose
   name is not an ordinary word, see `bare`) → that format;
5. otherwise the format is unknown (None).

Text matching a game's `noise` patterns is removed first – e.g. Underworlds
"Rivals decks" are card decks used in every format, and Spanish "rival" means
"opponent".

To add a game, add an entry to GAMES keyed by the normalised game name
(lower case, only letters, digits and spaces – see common.norm).
"""
import re

# Words that mark an explicit format statement, in the languages seen on BCP.
_FORMAT_WORD = (r"(?:format\w*|formát\w*|modalidad|modalit[aà]|modo(?:\s+de\s+juego)?|game\s*mode|"
                r"spielmodus|tryb\w*|play\w*\s+in)")
_PTS = r"\s?(?:pts?|points?|punti|puntos|punkte|bodů|bodu|body|pkt|punkty)\b"
# Between a format name and the format word: punctuation, or "and/or <another word>"
# ("Nemesis and Rivals formats" counts as an explicit mention of both).
_GLUE = r"[\s*_\"'“”»)\-]*(?:(?:and|or|y|o|e|a|und|oder|et|ou|/|&|,)\s*\w+[\s*_\"'“”»)\-]*)?"


def _f(key, label, terms, bare=True, until=None, since=None, first=False):
    """A format: `terms` are regexes (case-insensitive); `bare` = a plain mention in the
    description counts; `until`/`since` = ISO dates limiting when the format existed; `first` = named in the event
    name it wins over the other formats (Horus Heresy "Zone Mortalis 1500 pts")."""
    return {"key": key, "label": label, "re": re.compile(r"(?<!\w)(?:" + "|".join(terms) + r")(?!\w)", re.I),
            "bare": bare, "until": until, "since": since, "first": first}


def _pts_range(lo, hi):
    """Regexes for a points limit from `lo` to `hi` ("800 pts", "1,000 points", "1.000 pkt")."""
    nums = "|".join(str(n) for n in range(hi, lo - 1, -1) if n < 1000)
    big = "|".join(r"%d[ .,]?%03d" % divmod(n, 1000) for n in range(hi, max(lo, 1000) - 1, -1))
    return ["(?:%s)" % "|".join(x for x in (big, nums) if x) + _PTS]


# Warhammer Underworlds 2nd edition (Embergard) was released on 2024-11-16 and kept
# only Rivals and Nemesis; Championship and Relic exist only in the 1st edition.
WHU_2ND_EDITION = "2024-11-16"
# The Old World Battle March: first rules in Arcane Journal: The War of Settra's Fury
TOW_BATTLE_MARCH = "2025-10-18"

GAMES = {
    "warhammer underworlds": {
        "formats": [
            _f("nemesis", "Nemesis", [r"n[eé]m[eé][sz]{1,2}[iy]s?", r"немез\w*"]),
            _f("rivals", "Rivals", [r"rivals?", r"rivales", r"rivali", r"rivaux", r"rivalen", r"rywal\w*",
                                    r"соперник\w*"], bare=False),
            _f("championship", "Championship", [r"championship", r"campeonato"], bare=False, until=WHU_2ND_EDITION),
            _f("relic", "Relic", [r"relic", r"reliquia", r"reliquie", r"relikt\w*"], until=WHU_2ND_EDITION),
        ],
        "noise": [
            r"rival\w*\s+(?:deck\w*|dec[kc]k?\w*|mazo\w*|mazz\w*|baraj\w*|paquet\w*|tali\w*|balíč\w*|stapel\w*)",
            r"(?:deck\w*|mazo\w*|mazz\w*|baraj\w*|paquet\w*|tali\w*|balíč\w*)\s+(?:de\s+|di\s+)?(?:los\s+)?rival\w*",
            r"\b(?:el|al|del|tu|su|los|sus|tus|un|il|le|ton|son|les|des|ihr\w*|sein\w*|dein\w*)\s+rival\w*",
            r"rival\w*\s+(?:universal\w*|automáticamente|tendr\w*|gana\w*)",
            r"world\s+championship\w*", r"championship\w*\s+(?:qualifier|bracket|trophy)",
            r"(?:store|national|regional|european|state|city|club|country|nordic|polish|spanish|italian|"
            r"german|french|uk|us|canadian|australian)\s+championship\w*",
        ],
    },
    # Warhammer 40,000 like Age of Sigmar: the points limit (agreed with the user); Boarding Actions is another game
    # (generate.OTHER_GAME_BY_GAME). Combat Patrol (small games, since the 10th edition of 2023 fixed armies of one
    # box; in the 9th a battle size of 500 pts) a format of its own at any date: named in the event name it wins over
    # the points; also misspelt "Comat/Combt Patrol", Spanish "Patrulla de combate", Italian "Pattuglia da
    # combattimento", French "Patrouille de combat", German "Kampfpatrouille", Japanese "コンバットパトロール", and a
    # plain "Patrol(s)" / Spanish "Patrulla(s)" / Portuguese "Patrulha"; a bare "CP" is no Combat Patrol ("Flipside CP"
    # is the shop in Clifton Park, "Where's my CP?" the command points); in the description only explicitly ("Format:
    # Combat Patrol"), as many ordinary events mention a Combat Patrol side event there (agreed with the user 2026-11-29)
    "warhammer 40 000": {
        "formats": [
            _f("combatpatrol", "Combat Patrol", [r"com\w{0,3}t\s?patrol\w*", r"patrulla\w*\s+de\s+combate",
                                                 r"pattuglia\w*\s+da\s+combattimento", r"patrouille\w*\s+de\s+combat",
                                                 r"kampfpatrouille\w*", r"コンバット\s?パトロール\w*",
                                                 r"patrol\w*", r"patrull?[ah]\w*", r"patrouille\w*"], bare=False, first=True),
            _f("2000", "2000 pts", [r"2[ .,]?000" + _PTS, r"2k", r"strike\s?force"]),
            _f("1000", "1000 pts", [r"1[ .,]?000" + _PTS, r"1k", r"incursi[oó]n\w*"]),
            _f("1500", "1500 pts", [r"1[ .,]?500" + _PTS]),
        ],
        "noise": [],
    },
    "star wars unlimited": {
        "formats": [
            _f("premier", "Premier", [r"premier"], bare=False),
            _f("twinsuns", "Twin Suns", [r"twin\s?suns", r"soles\s+gemelos"]),
            _f("trilogy", "Trilogy", [r"trilogy", r"trilog[ií]a"]),
            _f("sealed", "Sealed", [r"sealed", r"sellado", r"scell[ée]"]),
            _f("draft", "Draft", [r"draft"]),
        ],
        "noise": [],
    },
    "lorcana": {
        "formats": [
            _f("core", "Core Constructed", [r"core\s+constructed", r"core\s+format"]),
            _f("infinity", "Infinity Constructed", [r"infinity(?:\s+constructed)?"]),
            _f("sealed", "Sealed", [r"sealed", r"sellado", r"scell[ée]"]),
            _f("draft", "Draft", [r"draft"]),
        ],
        "noise": [],
    },
    "x wing": {
        "formats": [
            _f("standard", "Standard", [r"standard"], bare=False),
            _f("extended", "Extended", [r"extended"], bare=False),
            _f("epic", "Epic", [r"epic"], bare=False),
        ],
        "noise": [],
    },
    "blood bowl": {
        "formats": [
            _f("sevens", "Sevens", [r"sevens", r"7s", r"bb7", r"blood\s+bowl\s+7", r"siete", r"sette"]),
            _f("dungeonbowl", "Dungeon Bowl", [r"dungeon\s?bowl"]),
        ],
        "noise": [],
    },
    "star wars legion": {
        "formats": [
            _f("recon", "Recon (600)", [r"recon", r"600" + _PTS]),
            _f("standard", "Standard (1000)", [r"1[ .,]?000" + _PTS], bare=True),
            _f("fullscale", "Full Scale War (2000)", [r"full\s+scale\s+war", r"grand\s+army", r"2[ .,]?000" + _PTS]),
        ],
        "noise": [],
    },
    "pokemon": {
        "formats": [
            _f("standard", "Standard", [r"standard", r"est[aá]ndar"], bare=False),
            _f("expanded", "Expanded", [r"expanded", r"expandido"], bare=False),
            _f("glc", "Gym Leader Challenge", [r"gym\s+leader\s+challenge", r"glc"]),
        ],
        "noise": [],
    },
    "yu gi oh": {
        "formats": [
            _f("advanced", "Advanced", [r"advanced", r"avanzado"], bare=False),
            _f("traditional", "Traditional", [r"traditional", r"tradicional"], bare=False),
            _f("genesys", "Genesys", [r"genesys"]),
            _f("goat", "GOAT", [r"goat"], bare=False),
            _f("edison", "Edison", [r"edison"], bare=False),
        ],
        "noise": [],
    },
    "magic the gathering": {
        "formats": [
            _f("standard", "Standard", [r"standard"], bare=False),
            _f("pioneer", "Pioneer", [r"pioneer"]),
            _f("modern", "Modern", [r"modern"], bare=False),
            _f("premodern", "Premodern", [r"premodern"]),
            _f("legacy", "Legacy", [r"legacy"], bare=False),
            _f("vintage", "Vintage", [r"vintage"], bare=False),
            _f("pauper", "Pauper", [r"pauper"]),
            _f("commander", "Commander", [r"commander", r"edh", r"cedh"]),
            _f("draft", "Draft", [r"draft"]),
            _f("sealed", "Sealed", [r"sealed"]),
        ],
        "noise": [],
    },
    # Age of Sigmar: the army's points limit – 2000 is the standard (General's Handbook / tournament packs),
    # 1000 smaller and doubles events, 1500 occasional; Spearhead is a separate game (generate.OTHER_GAME_BY_GAME)
    "age of sigmar": {
        "formats": [
            _f("2000", "2000 pts", [r"2[ .,]?000" + _PTS, r"2k"]),
            _f("1000", "1000 pts", [r"1[ .,]?000" + _PTS, r"1k"]),
            _f("1500", "1500 pts", [r"1[ .,]?500" + _PTS]),
        ],
        "noise": [],
    },
    # Horus Heresy: the points limit – 3000 the standard (the core rules' default, most events), Zone Mortalis
    # (fights in confined corridors, usually smaller armies) a format of its own: named in the event name it wins over
    # the points (agreed with the user)
    "horus heresy": {
        "formats": [
            _f("zonemortalis", "Zone Mortalis", [r"zone\s?mortalis"], first=True),
            _f("3000", "3000 pts", [r"3[ .,]?000" + _PTS, r"3k"]),
            _f("3500", "3500 pts", [r"3[ .,]?500" + _PTS]),
            _f("2500", "2500 pts", [r"2[ .,]?500" + _PTS]),
            _f("2000", "2000 pts", [r"2[ .,]?000" + _PTS, r"2k"]),
            _f("1500", "1500 pts", [r"1[ .,]?500" + _PTS]),
            _f("1000", "1000 pts", [r"1[ .,]?000" + _PTS, r"1k"]),
        ],
        "noise": [],
    },
    # The Old World: the points limit – 2000 the standard (most events naming it; agreed with the user); Battle March
    # (small games of 500–750 pts by its own army rules, the same factions) a format of its own: named in the event name
    # it wins over the points; also "Battlemarch", misspelt "Battle Mach(t)", Spanish "Marcha a/por la batalla",
    # Warhammer World's "March to Battle"; first published in Arcane Journal: The War of Settra's Fury on 2025-10-18
    # (the General's Companion of 2026-07-18 is its second version) (agreed with the user)
    "warhammer the old world": {
        "formats": [
            _f("battlemarch", "Battle March", [r"battle\s*-?\s*(?:march\w*|macht?)", r"marcha\s+(?:a|por)\s+la\s+batalla",
                                               r"march\s+to\s+battle"], since=TOW_BATTLE_MARCH, first=True),
            _f("2000", "2000 pts", [r"2[ .,]?000" + _PTS, r"2k"]),
            _f("2500", "2500 pts", [r"2[ .,]?500" + _PTS]),
            _f("1500", "1500 pts", [r"1[ .,]?500" + _PTS]),
            _f("1250", "1250 pts", [r"1[ .,]?250" + _PTS]),
            _f("1000", "1000 pts", [r"1[ .,]?000" + _PTS, r"1k"]),
        ],
        "noise": [],
    },
    # Middle-earth: the points limit varies a lot (800, 500, 600, 700, 650… none prevails), so ranges, no standard size
    # (agreed with the user)
    "middle earth": {
        "formats": [
            _f("upto500", "≤500 pts", _pts_range(100, 500)),
            _f("501to700", "501–700 pts", _pts_range(501, 700)),
            _f("701to850", "701–850 pts", _pts_range(701, 850)),
            _f("851plus", "851+ pts", _pts_range(851, 3000)),
        ],
        "noise": [],
    },
    # Kill Team: Classified tournaments allow only Classified kill teams. Only the names live here – the
    # detection (text that often names both formats, and the teams played) is kt_classified.detect_format.
    "kill team": {
        "formats": [
            _f("classified", "Classified", [r"classified"]),
            _f("declassified", "Declassified", [r"declassified", r"unclassified"]),
        ],
        "noise": [],
    },
}


ALIASES = {"warhammer age of sigmar": "age of sigmar",
           "middle earth strategy battle game": "middle earth"}   # other sources' names of the same game


def for_game(norm_name):
    """Format definitions for a game (by normalised name), or None if formats are not tracked."""
    g = GAMES.get(ALIASES.get(norm_name, norm_name))
    if not g:
        return None
    return {"formats": g["formats"], "noise": [re.compile(p, re.I) for p in g["noise"]]}


def _valid(f, date):
    return (not f["until"] or date < f["until"]) and (not f["since"] or date >= f["since"])


def detect(game_def, name, description, date, hint=None):
    """Return the format key for an event, or None when it cannot be determined."""
    formats = [f for f in game_def["formats"] if _valid(f, date)]
    name, desc = _clean(game_def, name), _clean(game_def, description)
    # a format named in the event name that wins over the others wins over the source's format field too
    # (ChampionsHub enters "Combat Patrol" events with its default points limit "2000")
    for f in formats:
        if f["first"] and f["re"].search(name):
            return f["key"]
    if hint:
        hint = str(hint).strip()
        if re.fullmatch(r"\d[\d .,]*", hint):   # a bare points limit, e.g. "2000"
            hint += " pts"
        found = {f["key"] for f in formats if f["re"].search(_clean(game_def, hint))}
        if len(found) == 1:
            return found.pop()
    found = {f["key"] for f in formats if f["re"].search(name)}
    if len(found) == 1:
        return found.pop()
    return _from_description(formats, desc)


def _clean(game_def, text):
    """The text without the game's noise (words that look like a format but are not)."""
    text = text or ""
    for p in game_def["noise"]:
        text = p.sub(" ", text)
    return text


def _from_description(formats, desc):
    """The format the description names: one named explicitly ("format: …"), else the only bare one."""
    explicit = set()
    for f in formats:
        for m in f["re"].finditer(desc):
            before, after = desc[max(0, m.start() - 25):m.start()], desc[m.end():m.end() + 25]
            if re.search(_FORMAT_WORD + r"[\s:*_\-–\"'“”«»(]*$", before, re.I) or \
               re.match(_GLUE + _FORMAT_WORD, after, re.I):
                explicit.add(f["key"])
                break
    if len(explicit) == 1:
        return explicit.pop()
    if explicit:
        return None
    bare = {f["key"] for f in formats if f["bare"] and f["re"].search(desc)}
    return bare.pop() if len(bare) == 1 else None
