"""Kill Team: Classified teams and Classified tournaments (kt_classified.py)."""
from games import kt_classified as kt

# a Classified list as read from the Tournament Companion PDF: upper-case letters only, names glued
INFO = {"companion": {"title": "Approved Ops Tournament Companion", "file": "x.pdf", "updated": "2026-06-01"},
        "page": kt._letters("CLASSIFIED ROTATION Angels of Death HERNKYN YAEGIRS MANDRAKESNEMESIS CLAW Kasrkin"),
        "releases": [{"title": "Raveners", "created": "2026-08-01"},       # after the PDF: a new release
                     {"title": "Old Team", "created": "2025-01-01"}],      # before it: not on the list = Declassified
        "checked": "2026-11-01"}


def test_classified_teams():
    cl = kt.Classified(INFO)
    for name, want in [("Hernkyn Yaegir", "pdf"),       # singular name inside "HERNKYNYAEGIRS"
                       ("Mandrakes", "pdf"), ("Nemesis Claw", "pdf"),   # glued in the PDF text
                       ("Angels of Death", "pdf"), ("Raveners", "release"),
                       ("Old Team", None), ("Pathfinders", None), ("", None)]:
        assert cl.why(name) == want, (name, cl.why(name), want)


def test_new_teams_from_data():
    cl = kt.Classified(INFO)
    new = cl.new_in_data({"Wolf Scouts": "2026-07-01", "Small New": "2026-07-01", "Pathfinders": "2024-01-01"},
                         {"Wolf Scouts": 25, "Small New": 5, "Pathfinders": 50}, "2025-01-01")
    assert new == ["Wolf Scouts"], new          # first played after the PDF and ≥20 entries
    assert cl("Wolf Scouts") and not cl("Small New")
    # the data must start ≥90 days before the PDF, otherwise every team looks new
    assert kt.Classified(INFO).new_in_data({"Wolf Scouts": "2026-07-01"}, {"Wolf Scouts": 25}, "2026-04-01") == []


def test_tournament_format_from_text():
    cases = [
        ("KT", "NEM lesznek választhatóak (non-classified)", "classified"),   # negated right next to it
        ("KT", "declassified teams are not allowed", "classified"),
        ("KT", "Declassified teams allowed", "declassified"),
        ("KT", "Classified and Declassified teams are welcome", "declassified"),
        ("KT", "We are not using the classified format", "declassified"),
        ("KT", "All teams accepted", "declassified"),
        ("KT", "only Classified teams", "classified"),
        ("KT", "This is a Classified event", "classified"),
        ("CLASSIFIED: Red Seal Gaming January 2026", "", "classified"),
        ("Kill Team Classified Tournament", "", "classified"),
        ("KT", "formato clasificado", "classified"),
        ("KT", "TYLKO zespoły Classified", "classified"),
        ("KT", "classifica finale", None),                 # Italian "classifica" = ranking
        ("KT", "los clasificados irán a la final", None),  # Spanish "clasificados" = qualified
        ("Kill Team Torneo", "", None),
    ]
    for name, desc, want in cases:
        got = kt.detect_format(name, desc, [], None)
        assert got == want, (name, desc, got, want)


def test_tournament_format_from_teams():
    cl = kt.Classified(INFO)
    # ≥2 players with Declassified teams → Declassified; one may be a wrongly entered team
    assert kt.detect_format("KT", "", ["Pathfinders", "Old Team", "Kasrkin"], cl) == "declassified"
    assert kt.detect_format("KT", "", ["Pathfinders", "Kasrkin", "Kasrkin"], cl) is None
    # the text wins over the teams
    assert kt.detect_format("KT", "only Classified", ["Pathfinders", "Old Team"], cl) == "classified"
