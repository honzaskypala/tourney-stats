"""Warhammer Underworlds decklists (wu_nemesis.Catalog) on a small made-up card catalogue."""
import sqlite3

import common
from games import wu_nemesis

DECKS_2 = ["Blazing Assault", "Countdown to Cataclysm", "Deadly Synergy", "Edge of the Knife", "Emberstone Sentinels",
           "Hunting Grounds", "Nexus of Power", "Pillage and Plunder", "Raging Slayers", "Realmstone Raiders",
           "Reckless Fury", "Wrack and Ruin"]
SECOND, FIRST = "2025-03-01", "2024-05-01"


def code(deck):
    return "".join(w[0] for w in deck.split()).upper()[:3]


def card_rows():
    rows = []
    for d in DECKS_2:
        for i in range(1, 33):
            typ = "Objective" if i <= 12 else "Ploy" if i <= 22 else "Upgrade"
            rows.append((2, f"{code(d)}{i}", f"{d} card {i}", typ, f"{d} Rivals Deck", "Universal"))
    # the same card name in two decks = one card
    rows.append((2, "BA33", "Shared Card", "Ploy", "Blazing Assault Rivals Deck", "Universal"))
    rows.append((2, "RF33", "Shared Card", "Ploy", "Reckless Fury Rivals Deck", "Universal"))
    # more shared names: in Blazing Assault + Wrack and Ruin, and in Blazing Assault + Reckless Fury
    # (every copy has its own code, as in UnderworldsDB)
    for i in range(1, 6):
        rows += [(2, f"{c}{i}", f"AW card {i}", "Ploy", f"{d} Rivals Deck", "Universal")
                 for c, d in (("AWB", "Blazing Assault"), ("AWW", "Wrack and Ruin"))]
    for i in range(1, 4):
        rows += [(2, f"{c}{i}", f"BR card {i}", "Ploy", f"{d} Rivals Deck", "Universal")
                 for c, d in (("BRB", "Blazing Assault"), ("BRR", "Reckless Fury"))]
    # 1st edition: a warband's own cards, a universal Rivals deck (Nemesis) and one with warband cards (not)
    for i in range(1, 33):
        rows.append((1, f"SC{i}", f"Steelheart card {i}", "Ploy", "Steelheart's Champions", "Steelheart's Champions"))
        rows.append((1, f"PU{i}", f"Power Unbound card {i}", "Objective", "Power Unbound Rivals Deck", "Universal"))
        rows.append((1, f"MX{i}", f"Mixed card {i}", "Ploy", "Mixed Rivals Deck", "Universal" if i > 1 else "Magore's Fiends"))
    return rows


def catalog():
    db = sqlite3.connect(":memory:")
    db.executescript(common.SCHEMA)
    db.executemany("INSERT INTO cards VALUES (?,?,?,?,?,?,'')", card_rows())
    return wu_nemesis.Catalog(db)


CAT = None


def cat():
    global CAT
    CAT = CAT or catalog()
    return CAT


def parse(date=SECOND, warband=None, **decklist):
    return cat().parse(decklist, date, warband)


def test_catalogue():
    assert sorted(cat().decks[2]) == DECKS_2
    assert sorted(cat().decks[1]) == ["Power Unbound"]          # Mixed has a warband card: not a Nemesis deck
    abbr = [cat().abbr[d] for d in DECKS_2]
    assert len(set(abbr)) == len(abbr), abbr                     # unique abbreviations for the dashboard
    assert cat().abbr["Blazing Assault"] == "BA" and cat().abbr["Countdown to Cataclysm"] == "CC"


def test_decks_from_form():
    got = parse(decks=["Blazing Assault", "pillage & plunder"])
    assert got["decks"] == ["Blazing Assault", "Pillage and Plunder"] and got["how"] == "form" and got["nemesis"], got
    assert parse(decks=["Real Stone Raiders", "Reckless Fury"])["decks"] == ["Realmstone Raiders", "Reckless Fury"]
    assert not parse(decks=["Blazing Assault"])["nemesis"]       # one 2nd-edition deck is not Nemesis


def test_deck_names_in_text():
    for text, want in [("Blazing Assault + Countdown to Cataclysm", ["Blazing Assault", "Countdown to Cataclysm"]),
                       ("BA+CtC", ["Blazing Assault", "Countdown to Cataclysm"]),
                       ("BARF", ["Blazing Assault", "Reckless Fury"]),
                       ("BAxCC", ["Blazing Assault", "Countdown to Cataclysm"]),
                       ("DS/EoK", ["Deadly Synergy", "Edge of the Knife"]),
                       ("Cauntdown to Cataclism and Blazing Assault", ["Blazing Assault", "Countdown to Cataclysm"]),
                       ("asalto implacable y furia", ["Blazing Assault", "Reckless Fury"]),   # Spanish names
                       ("Nemesis: undefined + Wrack and Ruin + Hunting Grounds", ["Hunting Grounds", "Wrack and Ruin"])]:
        got = parse(text=text)
        assert got and got["decks"] == want and got["how"] == "names" and got["nemesis"], (text, got)


def test_unclear_text_keeps_only_full_names():
    got = parse(text="Blazing Assault with my favourite warband")
    assert got["decks"] == ["Blazing Assault"] and not got["nemesis"], got
    assert parse(text="I forgot my list") is None
    assert parse(text="Steelheart deck", warband="Steelheart's Champions") is None   # the warband's name is not a deck


def test_underworldsdb_link():
    codes = [f"{code('Blazing Assault')}{i}" for i in range(1, 17)] + \
            [f"{code('Countdown to Cataclysm')}{i}" for i in range(1, 17)]
    got = parse(text="https://www.underworldsdb.com/shared.php?deck=0," + "%2C".join(codes))
    assert got["how"] == "link" and got["decks"] == ["Blazing Assault", "Countdown to Cataclysm"] and got["nemesis"], got
    assert len(got["cards"]) == 32                              # ≥30 cards: a complete list


def test_card_names():
    one_deck = "\n".join(f"{i}x Blazing Assault card {i} (1)" for i in range(1, 33))
    got = parse(text=one_deck)
    assert got["how"] == "cards" and got["decks"] == ["Blazing Assault"] and not got["nemesis"], got   # a Rivals deck
    two = [f"- Reckless Fury card {i}" for i in range(1, 17)] + [f"- Wrack and Ruin card {i}" for i in range(1, 16)]
    got = parse(text="\n".join(two + ["Shared Card"]))
    assert got["decks"] == ["Reckless Fury", "Wrack and Ruin"] and got["nemesis"], got
    short = parse(text="\n".join(two[:6] + two[16:22]))         # recognised, too short for card statistics
    assert short["nemesis"] and short["cards"] is None, short


def test_shared_cards_pick_the_pair_with_most_own_cards():
    # 10 Reckless Fury cards + 5 cards in Blazing Assault and Wrack and Ruin + 3 in Blazing Assault and Reckless Fury:
    # both BA + RF and RF + WR cover the list; with RF + WR the BA/RF cards are Reckless Fury's own (18 vs 15)
    cards = [common.name_key(n) for n in [f"Reckless Fury card {i}" for i in range(1, 11)]
             + [f"AW card {i}" for i in range(1, 6)] + [f"BR card {i}" for i in range(1, 4)]]
    got = cat().classify(cards, 2)
    assert got["decks"] == ["Reckless Fury", "Wrack and Ruin"] and got["nemesis"], got


def test_first_edition():
    own_plus_deck = [f"Steelheart card {i}" for i in range(1, 16)] + [f"Power Unbound card {i}" for i in range(1, 16)]
    got = parse(date=FIRST, text="\n".join(own_plus_deck))
    assert got["edition"] == 1 and got["decks"] == ["Power Unbound"] and got["nemesis"], got
    only_own = parse(date=FIRST, text="\n".join(f"Steelheart card {i}" for i in range(1, 31)))
    assert only_own["decks"] == [] and not only_own["nemesis"], only_own


def test_first_edition_catalogue_downloaded_only_when_missing():
    # the finished 1st edition (~23 MB page, ~90 MB of RAM) is downloaded only when the table has none of its cards –
    # the daily crawl runs with --refresh every day; the 2nd edition is downloaded on every crawl
    row = '<tr><th scope="row">{c}</th>' + "".join(f'<td data-sort="{v}">x</td>' for v in
                                                   ("Card {c}", "Universal", "Ploy", "", "1", "", "Deck {e}")) + "</tr>"

    class Client:
        def __init__(self):
            self.urls = []

        def request(self, url, raw=False):
            self.urls.append(url)
            e = 1 if url == wu_nemesis.CATALOG_URL[1] else 2
            return "<table><tr>head" + "".join(row.format(c=f"C{i}", e=e) for i in range(150))

    db = sqlite3.connect(":memory:")
    db.executescript(common.SCHEMA)
    client = Client()
    wu_nemesis.update_catalog(db, client)                       # empty database: both editions
    assert client.urls == [wu_nemesis.CATALOG_URL[2], wu_nemesis.CATALOG_URL[1]], client.urls
    assert db.execute("SELECT count(*) FROM cards WHERE edition = 1").fetchone()[0] == 150
    client.urls = []
    wu_nemesis.update_catalog(db, client)                       # 1st edition stored: only the 2nd
    assert client.urls == [wu_nemesis.CATALOG_URL[2]], client.urls
