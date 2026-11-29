"""Format detection (formats.py)."""
import common
import formats
import generate

WU = formats.for_game("warhammer underworlds")
WH40K = formats.for_game(common.norm("Warhammer 40,000"))     # the name as the sources give it ("40 000")
SECOND_ED = "2025-03-01"      # after 2024-11-16: only Rivals and Nemesis exist
FIRST_ED = "2024-05-01"


def check(game, cases):
    for name, desc, date, hint, want in cases:
        got = formats.detect(game, name, desc, date, hint)
        assert got == want, (name, desc, date, hint, got, want)


def test_underworlds_name_and_description():
    check(WU, [
        ("Nemesis night", "", SECOND_ED, None, "nemesis"),
        ("Underworlds", "Format: Nemesis", SECOND_ED, None, "nemesis"),
        ("Underworlds", "formato Némesis", SECOND_ED, None, "nemesis"),
        ("Underworlds", "Rivals format", SECOND_ED, None, "rivals"),
        ("Underworlds", "we play nemesis decks", SECOND_ED, None, "nemesis"),     # bare mention of Nemesis counts
        ("Underworlds", "bring your rivals", SECOND_ED, None, None),             # ... a bare "rivals" does not
        ("Underworlds", "Nemesis and Rivals formats", SECOND_ED, None, None),    # two formats → unknown
    ])


def test_underworlds_noise():
    check(WU, [
        ("Nemesis night", "bring your Rivals decks", SECOND_ED, None, "nemesis"),   # "Rivals decks" are cards
        ("Nemesis (two Rivals decks)", "", SECOND_ED, None, "nemesis"),
        ("Underworlds", "Nemesis format with your Rivals decks", SECOND_ED, None, "nemesis"),
        ("Underworlds", "tu rival elige primero", SECOND_ED, None, None),           # Spanish "rival" = opponent
        ("Underworlds World Championship qualifier", "", FIRST_ED, None, None),
        ("Store Championship", "", FIRST_ED, None, None),
    ])


def test_underworlds_first_edition_formats():
    check(WU, [
        ("Relic tournament", "", FIRST_ED, None, "relic"),
        ("Relic tournament", "", SECOND_ED, None, None),            # Relic exists only before 2024-11-16
        ("Underworlds", "", FIRST_ED, "Championship", "championship"),   # Shadeglass fallback
        ("Underworlds", "", SECOND_ED, "Championship", None),
    ])


def test_source_hints():
    check(WU, [("Underworlds", "", SECOND_ED, "Nemezis", "nemesis")])          # ChampionsHub pointsLimit
    check(WH40K, [("GT", "", SECOND_ED, "2000", "2000"),                       # ChampionsHub pointsLimit
                  ("GT", "", SECOND_ED, "1000", "1000"), ("GT", "", SECOND_ED, "OTHER", None)])


def test_warhammer_40k_points():
    # like Age of Sigmar: the points limit (agreed with the user); "Onslaught" is also an organiser's name
    assert WH40K is not None
    check(WH40K, [
        ("Onslaught 2K", "", SECOND_ED, None, "2000"),
        ("Abington 11th edition 40k 2k Singles July", "", SECOND_ED, None, "2000"),
        ("2000 pt 40k IRONMAN July 4th, 2026.", "", SECOND_ED, None, "2000"),
        ("BgM  11th Ed Strikeforce", "", SECOND_ED, None, "2000"),
        ("TORNEO NOVATOS 1000 PUNTOS", "", SECOND_ED, None, "1000"),
        ("TLG Novice Incursion Event", "", SECOND_ED, None, "1000"),
        ("Lords-of-the-41st-millennium-1k", "", SECOND_ED, None, "1000"),
        ("1500 Point 40K Tournament", "", SECOND_ED, None, "1500"),
        ("Warhammer 40k RTT", "", SECOND_ED, None, None),                     # "40k" is no points limit
        ("Warhammer 40,000 Grand Tournament", "", SECOND_ED, None, None),
    ])


def test_warhammer_40k_combat_patrol():
    # Combat Patrol is a 40K format at any date; in the name it wins over the points and over the source's format
    # field; a plain "Patrol" counts in the name, a bare "CP" does not; in the description only explicitly
    # (agreed with the user 2026-11-29)
    check(WH40K, [
        ("Amcorp 40K Combat Patrol Roulette", "", SECOND_ED, None, "combatpatrol"),
        ("WH40K : COMBAT PATROL w Xjoy", "", SECOND_ED, "2000", "combatpatrol"),        # ChampionsHub's default
        ("Combat Patrol 1000 pts", "", SECOND_ED, None, "combatpatrol"),
        ("Adepticon 40k Comat Patrol Primer", "", "2018-02-24", None, "combatpatrol"),
        ("Król Koloseum v1 - małe szybkie gry w formacie (prawie) Combt Patrol.", "", SECOND_ED, None, "combatpatrol"),
        ("Torneo Patrulla de Combate", "", SECOND_ED, None, "combatpatrol"),
        ("Kampfpatrouille Turnier", "", SECOND_ED, None, "combatpatrol"),
        ("ウォーハンマー40,000：コンバットパトロールイベント", "", SECOND_ED, None, "combatpatrol"),
        ("Torneo Patrullas 27/4", "", SECOND_ED, None, "combatpatrol"),
        ("DIA DE PATRULHA 2ED", "", SECOND_ED, None, "combatpatrol"),
        ("BIG GAME: Clash of Patrols", "", SECOND_ED, None, "combatpatrol"),
        ("Patrolling for Combat!", "", SECOND_ED, None, "combatpatrol"),
        ("Crit Hit Patrol Tournament!", "1000pts Single Patrol detachment", "2022-05-14", None, "combatpatrol"),
        ("Flipside CP 2K RTT 4/26", "", SECOND_ED, None, "2000"),                 # CP = the shop in Clifton Park
        ("Where's my CP? RTT @ Saltire Games", "", SECOND_ED, None, None),          # command points
        ("I Torneo 40k Noctis", "- Formato Combat Patrol - 3 Rondas", SECOND_ED, None, "combatpatrol"),
        ("Gitgud Online RTT", "2000 points. Combat Patrol side event on Sunday", SECOND_ED, None, "2000"),
        ("Monthly 40k", "bring your combat patrol box", SECOND_ED, None, None),     # a bare mention: no
        ("Store RTT", "Infernus Squad and Sternguard patrol", SECOND_ED, None, None),
    ])


def test_age_of_sigmar_points():
    aos = formats.for_game("age of sigmar")
    assert formats.for_game("warhammer age of sigmar") is not None          # ChampionsHub's name of the game
    check(aos, [
        ("Turniej AoS 2000 pkt", "", SECOND_ED, None, "2000"),
        ("Age of Sigmar Season Sendoff 2K", "", SECOND_ED, None, "2000"),
        ("Turniej AoS na 1000pkt w Dżingwinie", "", SECOND_ED, None, "1000"),
        ("1500pkt. GHB 2026-27 w Dżingwinie", "", SECOND_ED, None, "1500"),
        ("Rozkwit w Kielcach", "", SECOND_ED, "1500", "1500"),               # ChampionsHub pointsLimit
        ("Lutowy Turniej w Grodzie Gryfa", "", SECOND_ED, "OTHER", None),     # ChampionsHub "OTHER" = unknown
        ("Grand Tournament", "Format: 2,000 points matched play", SECOND_ED, None, "2000"),
        ("AoS RTT", "", SECOND_ED, None, None),
    ])


def test_horus_heresy():
    # points limits, 3000 the standard; Zone Mortalis in the name wins over the points (agreed with the user)
    hh = formats.for_game("horus heresy")
    d = "2025-09-01"
    check(hh, [
        ("Heresy GT 3000pts", "", d, None, "3000"),
        ("Horus Heresy 3k", "", d, None, "3000"),
        ("Heresy RTT", "Armies of 2,500 points", d, None, "2500"),
        ("Zone Mortalis 1500 pts", "", d, None, "zonemortalis"),
        ("Zone Mortalis at The Gamer's Haven", "", d, None, "zonemortalis"),
        ("Heresy RTT", "3000 points, Zone Mortalis side event", d, None, None),   # two formats in the description
    ])
    assert generate.points_default("Horus Heresy") == "3000"
    assert generate.points_default("Age of Sigmar") == generate.points_default("Warhammer 40,000") == "2000"
    assert generate.points_default("Warhammer Underworlds") is None


def test_old_world():
    # points limits, 2000 the standard (agreed with the user)
    tow = formats.for_game(common.norm("Warhammer: The Old World"))
    d = "2025-06-01"
    check(tow, [
        ("Old World Skirmish 3 - 2k points", "", d, None, "2000"),
        ("TOW 1250 pts RTT", "", d, None, "1250"),
        ("Old World RTT", "Armies of 1,500 points", d, None, "1500"),
    ])
    assert generate.points_default("Warhammer The Old World") == "2000"


def test_old_world_battle_march():
    # Battle March is a format of its own; in the name it wins over the points (agreed with the user)
    tow = formats.for_game(common.norm("Warhammer: The Old World"))
    d = "2026-06-01"
    check(tow, [
        ("Warhammer: The Old World – Battle March — 750 Point Tournament", "", d, None, "battlemarch"),
        ("Battlemarch w Gildii Chorzów vol.2  szybkie bitwy 750 p", "", d, "750", "battlemarch"),
        ("Rubikon league vol. 3 - Battlemarch 1000 pts", "", d, None, "battlemarch"),
        ("Torneo Old World Battle Macht", "", d, None, "battlemarch"),
        ("Liga Marcha por la Batalla- TOW", "", d, None, "battlemarch"),
        ("The Old World: March to Battle", "Muster a 600-point army", d, None, "battlemarch"),
        ("MMG TOW 750pt RTT - Sept 2026", "A chilled 750pt Battle March RTT", d, None, "battlemarch"),
        ("Escalada Bélica", "Battle March a 500 puntos, Batalla Total a 1500 puntos", d, None, None),   # two formats
        ("March Old World Tournament", "2000 points", d, None, "2000"),       # the month is no Battle March
        ("Old World RTT", "No war machines or battle machines", d, None, None),
        # first rules in Arcane Journal: The War of Settra's Fury, 2025-10-18 (agreed with the user)
        ("Battle March 1500 pts", "", "2025-10-17", None, "1500"),
        ("Battle March Triad Edition Online Cup", "", "2025-10-23", None, "battlemarch"),
    ])


def test_middle_earth_ranges():
    # the points limit varies a lot: ranges, no standard size (agreed with the user)
    me = formats.for_game(common.norm("Middle-earth Strategy Battle Game"))
    d = "2025-06-01"
    check(me, [
        ("MESBG 800pts", "", d, None, "701to850"),
        ("Tribut Stínu (700pts)", "", d, None, "501to700"),
        ("Middle-earth 1,000 points", "", d, None, "851plus"),
        ("Doubles", "", d, "500", "upto500"),                 # ChampionsHub's points limit
        ("Monthly", "", d, None, None),
    ])
    assert generate.points_default("Middle Earth") is None
