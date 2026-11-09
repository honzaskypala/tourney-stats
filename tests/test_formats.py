"""Format detection (formats.py)."""
import formats

WU = formats.for_game("warhammer underworlds")
WH40K = formats.for_game("warhammer 40000")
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
    check(WH40K, [("GT", "", SECOND_ED, "2000", "strikeforce"),                # a bare points limit
                  ("GT", "", SECOND_ED, "1000", "incursion")])
