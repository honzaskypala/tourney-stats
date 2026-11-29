"""Warhammer Underworlds Nemesis decks: card catalogue and decklist recognition.

Nemesis format
    2nd edition (Embergard, since 2024-11-16): a deck is built only from the cards of two different
    Rivals decks (`Nemesis decks` below).
    1st edition: the warband's own cards plus one universal Rivals deck.
    Cards with the same name are the same card (only the art differs) and a deck may contain a
    card name only once, so a name found in several Rivals decks can come from any of them.

Card catalogue (table `cards`, one row per card and edition) comes from UnderworldsDB:
    2nd edition  https://www.underworldsdb.com/dbdata.php?query=y&decktype=nemesis&warband=
                 → the cards of all Nemesis-legal Rivals decks; downloaded on every crawl, so a new
                   deck appears as soon as UnderworldsDB lists it
    1st edition  https://www.underworldsdb.com/1.0/dbdata.php?query=y&decktype=relic&warband=
                 → every 1st-edition card; the edition is finished, so it is downloaded only when the
                   table has none (not with --refresh: the page is ~23 MB, ~90 MB of RAM to parse)
A 1st-edition Rivals deck counts as a Nemesis deck when all its cards are universal.

Decklists come from the sources as {"decks": [deck names]} (the player chose decks in a form) or
{"text": free text}. `Catalog.parse` turns them into decks and, when known, the complete card list:
  1. UnderworldsDB links (shared.php?deck=0,ES2,EK3,… – card codes), or card codes at the start of lines;
  2. card names, one per line (counts, bullets and glory values around them are ignored);
     only lists with at least 30 recognised cards count for the card statistics;
  3. deck names or their abbreviations ("Blazing Assault + Countdown to Cataclysm", "BA+CtC", "BARF",
     "DS/EoK"), distinctive deck words also misspelt ("Cauntdown to Cataclism", "Void cursed"), and the
     Spanish names seen in the data (`_ALIASES`); a text with other words names only its full deck names.
A card list is a Nemesis deck when its cards can be covered by two Nemesis decks (1st edition: by
the warband's cards plus one universal deck); with several possible pairs the pair covering the most
cards by its own exclusive cards wins, and a list fully inside one deck is a Rivals deck.
"""
import collections
import difflib
import html
import itertools
import re
import urllib.parse

import common

GAME = "warhammer underworlds"
SECOND_EDITION = "2024-11-16"
UDB = "https://www.underworldsdb.com"
CATALOG_URL = {2: f"{UDB}/dbdata.php?query=y&decktype=nemesis&warband=",
               1: f"{UDB}/1.0/dbdata.php?query=y&decktype=relic&warband="}
TYPES = ("Objective", "Ploy", "Upgrade")
MIN_CARDS = 10            # fewer recognised card names = not a card list
# a Nemesis deck has at least 12 objectives + 20 power cards; shorter lists (only objectives, a few
# unrecognised names) tell the decks but are left out of the card statistics
COMPLETE_CARDS = 30
# words left out of deck abbreviations ("Countdown to Cataclysm" → CC, also CtC)
_SMALL = {"to", "and", "of", "the", "a", "in"}
# filler around deck names in free text ("BA + RF", "undefined" written by some list forms)
_FILLER = {"undefined", "null", "none", "nemesis", "nemezis", "deck", "decks", "rivals", "rival", "and", "y", "e", "i",
           "und", "et", "with", "plus", "w", "faction", "warband", "list", "decklist", "format", "the", "of", "a",
           "mazo", "mazos", "rivales", "de", "del", "el", "la", "al", "para", "con"}
# deck words too common to identify a deck on their own ("power cards"); ignored in free text
_GENERIC = {"power", "edge"}
# names used by Spanish players (seen in BCP lists), per 2nd-edition deck; one word = a deck word
_ALIASES = {
    "Blazing Assault": ["asalto implacable", "asalto"],
    "Countdown to Cataclysm": ["cuenta atras al cataclismo", "cuenta atras para el cataclismo", "cataclismo"],
    "Pillage and Plunder": ["pillaje y saqueo", "saqueo y pillaje", "pillaje", "saqueo"],
    "Emberstone Sentinels": ["centinelas de piedrascua", "centinelas ascuaoscura", "centinelas"],
    "Realmstone Raiders": ["incursores de piedra del reino", "incursores"],
    "Reckless Fury": ["furia"],
}


def applies(game_name):
    """Deck statistics exist only for Warhammer Underworlds."""
    return common.norm(game_name) == GAME


# Warbands legal at tournaments (Rivals and Nemesis formats) according to the Organised Play format
# rules of February 2026: every warband with the Embergard or Spitewood season icon plus 13 free
# downloads (Farstriders, Spiteclaw's Swarm, …). Names as on https://www.underworldsdb.com/warbands.php,
# which marks the same warbands with data-warbandOPLegal="Yes". All other warbands are Legacy.
LEGAL_WARBANDS = [
    "Spiteclaw's Swarm", "The Wurmspat", "The Dread Pageant", "Khagra's Ravagers", "Skittershank's Clawpack",
    "Gorechosen of Dromm", "Gnarlspirit Pack", "Ephilim's Pandaemonium", "The Thricefold Discord",
    "Zikkit's Tunnelpack", "Grandfather's Gardeners", "Kamandora's Blades", "Blood of the Bull",
    "Sepulchral Guard", "Thorns of the Briar Queen", "The Grymwatch", "The Crimson Court", "Kainan's Reapers",
    "The Exiled Dead", "Sons of Velmorn", "The Headsmen's Curse", "Zondara's Gravebreakers", "The Skinnerkin",
    "Thanatek's Tithe", "Zarbag's Gitz", "Mollog's Mob", "Rippa's Snarlfangs", "Hrothgorn's Mantrappers",
    "Morgok's Krushas", "Da Kunnin' Krew", "Blackpowder's Buccaneers", "Grinkrak's Looncourt",
    "Daggok's Stab-ladz", "Borgit's Beastgrabbaz", "The Farstriders", "Thundrik's Profiteers",
    "Ylthari's Guardians", "Ironsoul's Condemners", "Myari's Purifiers", "The Starblood Stalkers",
    "Elathain's Soulraid", "Xandire's Truthseekers", "The Shadeborn", "Hexbane's Hunters", "Cyreni's Razors",
    "Brethren of the Bolt", "The Emberwatch", "Jaws of Itzl", "Knives of the Crone", "Kurnoth's Heralds",
    "Thyrielle's Zephyrites",
]
LEGACY_WARBANDS = [
    "Garrek's Reavers", "Magore's Fiends", "Eyes of the Nine", "Godsworn Hunt", "Grashrak's Despoilers",
    "Skabbik's Plaguepack", "Lady Harrow's Mournflight", "Drepur's Wraithcreepers", "Ironskull's Boyz",
    "Hedkrakka's Madmob", "Steelheart's Champions", "The Chosen Axes", "Stormsire's Cursebreakers",
    "Skaeth's Wild Hunt", "Morgwaeth's Blade-coven", "Storm of Celestus", "Gryselle's Arenai",
    "Domitan's Stormcoven",
]


def warband_legal(name):
    """True = legal at tournaments, False = Legacy, None = not a known warband. Spelling differences
    between sources ("Condemnors", "Skittershanks's", "Hedrakka's") are matched by similarity."""
    key = common.name_key(name)
    known = [(common.name_key(w), True) for w in LEGAL_WARBANDS] + [(common.name_key(w), False) for w in LEGACY_WARBANDS]
    best = max(known, key=lambda kw: difflib.SequenceMatcher(None, key, kw[0]).ratio())
    return best[1] if difflib.SequenceMatcher(None, key, best[0]).ratio() >= 0.85 else None


# ---------------------------------------------------------------- catalogue download

def _parse_table(text):
    """Rows of UnderworldsDB's card table: code, name, warband, type, set."""
    out = []
    for row in re.split(r"<tr\b", text)[2:]:
        code = re.search(r'<th[^>]*scope="row"[^>]*>([^<]+)</th>', row)
        if not code:
            continue
        sort = [re.search(r'data-sort="([^"]*)"', attrs) for attrs, _ in re.findall(r"<td\b([^>]*)>(.*?)</td>", row, re.S)]
        sort = [html.unescape(m.group(1)).strip() if m else None for m in sort]
        if len(sort) < 7:
            continue
        # columns: name, warband, type, description, glory, restricted, set, …
        out.append({"code": code.group(1).strip(), "name": sort[0], "warband": sort[1], "type": sort[2], "set": sort[6]})
    return out


def update_catalog(db, client):
    """Download the card catalogue into the `cards` table (see the module docstring)."""
    for edition in (2, 1):
        have = db.execute("SELECT count(*) FROM cards WHERE edition = ?", (edition,)).fetchone()[0]
        if edition == 1 and have:
            continue
        print(f"[UnderworldsDB] downloading the {'2nd' if edition == 2 else '1st'}-edition card catalogue…")
        try:
            rows = _parse_table(client.request(CATALOG_URL[edition], raw=True))
        except Exception as e:  # noqa: BLE001 – the stored catalogue is still usable
            print(f"  ! could not download the card catalogue ({e}); using the stored one ({have} cards)")
            continue
        if len(rows) < 100:
            print(f"  ! the card catalogue looks incomplete ({len(rows)} cards); keeping the stored one")
            continue
        t = common.now_iso()
        db.execute("DELETE FROM cards WHERE edition = ?", (edition,))
        db.executemany("INSERT OR REPLACE INTO cards VALUES (?,?,?,?,?,?,?)",
                       [(edition, r["code"], r["name"], r["type"], r["set"], r["warband"], t) for r in rows])
        db.commit()
        decks = len({r["set"] for r in rows if _is_rivals_deck(r["set"])})
        print(f"  {len(rows)} cards, {decks} Rivals decks")


def _is_rivals_deck(set_name):
    return bool(re.search(r"\b(?:rivals|universal) deck$", set_name or "", re.I))


def deck_name(set_name):
    """'Blazing Assault Rivals Deck' → 'Blazing Assault'."""
    return re.sub(r"\s+(?:rivals|universal)\s+deck$", "", set_name or "", flags=re.I).strip()


# ---------------------------------------------------------------- decklist recognition

def _initials(words):
    return "".join(w[0] for w in words)


class Catalog:
    """Cards and Nemesis decks of both editions, read from the `cards` table."""

    def __init__(self, db):
        self.code = {}                                              # UnderworldsDB code → (edition, name key)
        self.cards = {1: {}, 2: {}}                                 # name key → {"name", "type", "decks": set}
        self.decks = {1: {}, 2: {}}                                 # Nemesis deck → set of card name keys
        self._read_cards(db.execute("SELECT edition, code, name, type, deck, warband FROM cards").fetchall())
        self.edition_of = {d: ed for ed in (1, 2) for d in self.decks[ed]}
        # names and abbreviations used to find decks in free text, per edition
        self._deck_terms = {1: [], 2: []}
        self._deck_abbr = {1: collections.defaultdict(set), 2: collections.defaultdict(set)}
        self._deck_word = {1: {}, 2: {}}
        for ed in (1, 2):
            self._deck_names(ed)
        self.abbr = self._abbreviations()

    def _read_cards(self, rows):
        warband_sets = collections.defaultdict(set)
        for ed, code, name, typ, deck, warband in rows:
            if warband != "Universal":
                warband_sets[ed].add(deck)
        for ed, code, name, typ, deck, warband in rows:
            key = common.name_key(name)
            if not key:
                continue
            self.code[code.upper()] = (ed, key)
            c = self.cards[ed].setdefault(key, {"name": name, "type": "Ploy" if typ == "Spell" else typ,
                                                "decks": set(), "warband": False})
            # 1st edition: a Rivals deck is a Nemesis deck when all its cards are universal;
            # 2nd edition: UnderworldsDB's Nemesis list contains only Nemesis decks
            if _is_rivals_deck(deck) and (ed == 2 or deck not in warband_sets[ed]):
                d = deck_name(deck)
                c["decks"].add(d)
                self.decks[ed].setdefault(d, set()).add(key)
            if warband != "Universal":
                c["warband"] = True

    def _deck_names(self, ed):
        """The names, abbreviations and single words that mean the decks of edition `ed` in free text."""
        for d in self.decks[ed]:
            words = common.norm(d).split()
            big = [w for w in words if w not in _SMALL]
            for term in {" ".join(words), " ".join(big)}:
                self._deck_terms[ed].append((term, d))
            for abbr in {_initials(words), _initials(big), _initials([w for w in words if w not in ("the", "a")]),
                         _initials(["n" if w == "and" else w for w in words])}:          # EK, EoK, EotK; PP, PnP
                if len(abbr) >= 2:
                    self._deck_abbr[ed][abbr].add(d)
        self._deck_word[ed] = self._deck_words(ed)
        if ed == 2:
            for d, names in _ALIASES.items():
                if d not in self.decks[ed]:
                    continue
                for n in names:
                    if " " in n:
                        self._deck_terms[ed].append((n, d))
                    else:
                        self._deck_word[ed][n] = d
        self._deck_terms[ed].sort(key=lambda t: -len(t[0]))     # longest names first

    def _deck_words(self, ed):
        """A deck written as one of its words ("Toxic" = Toxic Terrors) when no other deck has it."""
        word_decks = collections.defaultdict(set)
        for d in self.decks[ed]:
            for w in common.norm(d).split():
                if w not in _SMALL and w not in _GENERIC and len(w) >= 4:
                    word_decks[w].add(d)
        return {w: next(iter(ds)) for w, ds in word_decks.items() if len(ds) == 1}

    def _abbreviations(self):
        """Short deck names for the dashboard: initials of the main words ("BA", "CC"); a deck whose
        initials are taken by a newer deck gets more letters of its first word ("BeA")."""
        out, used = {}, set()
        for ed in (2, 1):
            for d in sorted(self.decks[ed]):
                words = [w for w in re.sub(r"[^\w\s']", " ", d).split() if w.lower() not in _SMALL]
                abbr = _initials(words).upper()
                n = 1
                while abbr in used and n < len(words[0]):
                    n += 1
                    abbr = (words[0][:n].capitalize() + _initials(words[1:]).upper())
                used.add(abbr)
                out[d] = abbr
        return out

    def deck(self, name, edition=None):
        """A deck name typed by a person ('Real Stone Raiders', 'pillage & plunder') → catalogue name."""
        key = common.norm(name)
        if not key:
            return None
        editions = [edition, 3 - edition] if edition else [2, 1]
        for ed in editions:
            for term, d in self._deck_terms[ed]:
                if key == term:
                    return d
        for ed in editions:
            close = difflib.get_close_matches(key, [t for t, _ in self._deck_terms[ed]], n=1, cutoff=0.8)
            if close:
                return dict(self._deck_terms[ed])[close[0]]
        return None

    # ------------------------------------------------------------ parsing

    def parse(self, decklist, date, warband=None):
        """Recognise a decklist (see the module docstring). Returns None, or
        {"edition", "decks": [names], "cards": [name keys] (complete lists only) or None,
         "how": method, "nemesis": bool}."""
        if not decklist:
            return None
        edition = 2 if date >= SECOND_EDITION else 1
        text = urllib.parse.unquote(decklist.get("text") or "")      # links with "%2C" instead of commas
        found = self._from_codes(text) or self._from_names(text, edition)
        if found:
            ed, cards, how = found
            res = self.classify(cards, ed)
            if res:
                return dict(res, how=how, cards=res["cards"] if len(res["cards"]) >= COMPLETE_CARDS else None)
        chosen = [d for d in (self.deck(x, edition) for x in decklist.get("decks") or []) if d]
        if chosen:
            return self._from_decks(sorted(set(chosen)), "form")
        mentioned = self._mentions(text, edition, warband)
        if mentioned:
            return self._from_decks(mentioned, "names")
        return None

    def _from_decks(self, decks, how):
        ed = self.edition_of[decks[0]]
        if any(self.edition_of[d] != ed for d in decks):
            return None
        # 2nd edition: two decks; 1st edition: the warband's cards + one universal deck
        ok = len(decks) == 2 if ed == 2 else len(decks) == 1
        return {"edition": ed, "decks": decks, "cards": None, "how": how, "nemesis": ok}

    def _from_codes(self, text):
        """UnderworldsDB link (shared.php?deck=0,ES2,EK3,…), or lines starting with UnderworldsDB codes
        ("ES1 - Sally Forth", "DC129 - Blood Curse") – the codes do not depend on the language."""
        text = re.sub(r"\b([A-Z]{1,3}) (\d)", r"\1\2", text)     # "BL 2" (an encoded space in the link)
        m = re.search(r"underworldsdb\.com/(?:1\.0/)?\S*?deck=([0-9A-Za-z,]+)", text)
        codes = m.group(1).split(",") if m else re.findall(r"(?m)^[\s*•·-]*([A-Z]{1,3}\d{1,3})\s*[-–:]", text)
        if not m and len(codes) < MIN_CARDS:
            return None
        hits = [self.code[c.upper()] for c in codes if c.upper() in self.code]
        if not hits:
            return None
        ed = collections.Counter(e for e, _ in hits).most_common(1)[0][0]
        return ed, [k for e, k in hits if e == ed], "link" if m else "codes"

    # bullets, counts ("1x"), card codes ("DC129 - "), glory values ("(1)") and "x2" around a card name
    _LINE_NOISE = re.compile(r"^[\s\-–•*·>#]*(?:\d+\s*[x×]\s*)?(?:[A-Z]{1,3}\d{1,3}\s*[-–:]\s*)?|\s*[\(\[]\s*\d+\s*(?:glory|g)?\s*[\)\]]\s*$|\s+[x×]\s*\d+\s*$", re.I)

    def _from_names(self, text, edition):
        """Card names, one per line (or separated by commas / semicolons)."""
        parts = [p for line in text.splitlines() for p in re.split(r"[;,]|\s{3,}", line)]
        best = None
        for ed in (edition, 3 - edition):
            cards = self.cards[ed]
            hits = []
            for p in parts:
                p = self._LINE_NOISE.sub("", p)
                p = re.sub(r"\s*[\(\[].*?[\)\]]\s*", " ", p)   # "(Surge)", "[Ploy]"
                # "Branching Fate - Blazing Assault - Surge": the card is one of the pieces
                key = next((k for k in map(common.name_key, [p] + re.split(r"\s+[-–]\s+", p)) if k in cards), None)
                if key:
                    hits.append(key)
            if len(set(hits)) >= MIN_CARDS and (not best or len(set(hits)) > len(set(best[1]))):
                best = (ed, list(dict.fromkeys(hits)), "cards")
        return best

    def _mentions(self, text, edition, warband=None):
        """Deck names in free text: full names ("Blazing Assault + Countdown to Cataclysm"), abbreviations
        in a short text ("BA+CtC", "BARF", "BAxCC"), distinctive deck words, also misspelt ("Toxic Wurmspat"
        = Toxic Terrors with the Wurmspat warband, "Cauntdown to Cataclism", "Void cursed"). Words that are
        not decks make the text unclear: then only the full names count (or nothing)."""
        text = re.sub(r"https?://\S+", " ", text)
        text = re.sub(r"\b([A-Za-z])\s*&\s*([A-Za-z])\b", r"\1\2", text)     # "P&P" → "PP"
        full, norm = self._full_names(f" {common.norm(text)} ", edition)
        skip = _FILLER | _GENERIC | set(common.norm(warband).split())
        tokens = [tk for tk in norm.split() if tk not in skip and not tk.isdigit()]
        found, unclear = self._token_decks(tokens, edition, list(full))
        if unclear:
            return sorted(full) or None
        return sorted(found) or None

    def _full_names(self, norm, edition):
        """(the decks named in full in the normalised text, the text without them); longest names first."""
        full = []
        for term, d in self._deck_terms[edition]:
            if f" {term} " in norm:
                full += [d] if d not in full else []
                norm = norm.replace(f" {term} ", " ")
        return full, norm

    def _token_decks(self, tokens, edition, found):
        """(`found` + the decks the words name, True when a word is not a deck); abbreviations only in a short text."""
        short, unclear, i = len(tokens) <= 4, False, 0
        while i < len(tokens):
            tk = tokens[i]
            got = self._one(tk, edition, short)
            if got is None and i + 1 < len(tokens) and len(tk + tokens[i + 1]) >= 6:
                got = self._one(tk + tokens[i + 1], edition, short)            # "void cursed" = Voidcursed
                i += 1 if got else 0
            if got is None and short:
                got = self._joined(tk, edition)
            if got is None and len(tk) > 2:                              # stray letters ("od", "n") do not matter
                unclear = True
            found += [d for d in got or [] if d not in found]
            i += 1
        return found, unclear

    def _one(self, tk, edition, short):
        """The deck a word names: an abbreviation (`short` text only), a deck word, or one misspelt; None = none."""
        abbr, words = self._deck_abbr[edition], self._deck_word[edition]
        a = abbr.get(tk) if short else None
        if a:
            return [next(iter(a))] if len(a) == 1 else None
        if tk in words:
            return [words[tk]]
        close = difflib.get_close_matches(tk, words, n=1, cutoff=0.8) if len(tk) >= 4 else []
        return [words[close[0]]] if close else None

    def _joined(self, tk, edition):
        """Two abbreviations written together: "BARF" = BA + RF, "BAxCC" = BA x CC."""
        abbr = self._deck_abbr[edition]
        for i in range(2, len(tk) - 1):
            a, b = tk[:i], tk[i:]
            if b[0] == "x" and b[1:] in abbr:
                b = b[1:]
            if a in abbr and b in abbr and self._one(a, edition, True) and self._one(b, edition, True):
                return self._one(a, edition, True) + self._one(b, edition, True)
        return None

    def classify(self, cards, edition):
        """Which Nemesis decks a complete card list is built from (None = not a Nemesis deck)."""
        info = self.cards[edition]
        cards = [k for k in dict.fromkeys(cards) if k in info]
        if len(cards) < MIN_CARDS:
            return None
        return self._classify_first(cards) if edition == 1 else self._classify_second(cards)

    def _classify_first(self, cards):
        info = self.cards[1]
        universal = [k for k in cards if not info[k]["warband"]]
        if not universal:                                   # only warband cards: a Rivals deck
            return {"edition": 1, "decks": [], "cards": cards, "nemesis": False}
        decks = set.intersection(*(info[k]["decks"] for k in universal))
        if not decks:
            return {"edition": 1, "decks": [], "cards": cards, "nemesis": False}
        # a card in several universal decks: the deck holding most of the list
        d = max(sorted(decks), key=lambda d: len(self.decks[1][d] & set(universal)))
        return {"edition": 1, "decks": [d], "cards": cards, "nemesis": True}

    def _classify_second(self, cards):
        info = self.cards[2]
        pool = sorted(self.decks[2])
        unknown = [k for k in cards if not info[k]["decks"]]
        if unknown:
            return {"edition": 2, "decks": [], "cards": cards, "nemesis": False}
        single = [d for d in pool if all(d in info[k]["decks"] for k in cards)]
        if single:
            return {"edition": 2, "decks": single[:1], "cards": cards, "nemesis": False}   # a Rivals deck
        pairs = [(a, b) for a, b in itertools.combinations(pool, 2)
                 if all(a in info[k]["decks"] or b in info[k]["decks"] for k in cards)]
        if not pairs:
            return {"edition": 2, "decks": [], "cards": cards, "nemesis": False}
        # several pairs possible: the one whose decks contribute the most cards on their own
        def score(pair):
            own = [sum(1 for k in cards if info[k]["decks"] & set(pair) == {d}) for d in pair]
            return (min(own), sum(own))
        return {"edition": 2, "decks": list(max(pairs, key=score)), "cards": cards, "nemesis": True}
