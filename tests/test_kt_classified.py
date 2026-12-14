"""Kill Team: Classified teams and Classified tournaments (kt_classified.py)."""
import os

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
        got = kt.detect_format(name, desc, [], "2026-01-01", None)
        assert got == want, (name, desc, got, want)


def test_tournament_format_from_teams():
    cl = kt.Classified(INFO)
    # ≥2 players with Declassified teams → Declassified; one may be a wrongly entered team
    assert kt.detect_format("KT", "", ["Pathfinders", "Old Team", "Kasrkin"], "2026-07-01", cl) == "declassified"
    assert kt.detect_format("KT", "", ["Pathfinders", "Kasrkin", "Kasrkin"], "2026-07-01", cl) is None
    # the text wins over the teams
    assert kt.detect_format("KT", "only Classified", ["Pathfinders", "Old Team"], "2026-07-01", cl) == "classified"


def test_no_format_before_the_2024_edition():
    # Classified / Declassified exists only since Kill Team 2024 (5 October 2024): neither text nor teams count
    cl = kt.Classified(INFO)
    assert kt.detect_format("KT", "", ["Space Marine", "Necrons", "Old Team"], "2024-10-04", cl) is None
    assert kt.detect_format("Kill Team Classified Tournament", "", [], "2024-06-01", cl) is None
    assert kt.detect_format("KT", "", ["Space Marine", "Necrons"], "2024-10-05", cl) == "declassified"


def test_declassified_on_the_event_day():
    # a team counts as Declassified only from the day it rotated out (Pathfinders and Legionaries: Approved Ops
    # 2025, after the World Championships in November 2025)
    cl = kt.Classified(INFO)
    assert cl.at("Pathfinders", "2025-11-09") and not cl.at("Pathfinders", "2025-11-10")
    assert cl.at("Pathfinder", "2025-06-01")                   # singular name
    assert cl.at("Legionary", "2025-11-06") and not cl.at("Legionary", "2025-11-10")    # BCP: "Legionary"
    assert kt.detect_format("KT", "", ["Legionary", "Legionary"], "2025-11-06", cl) is None
    assert not cl.at("Space Marine", "2025-06-01")             # never on the list: always Declassified
    assert cl.at("Kasrkin", "2026-07-01") and not cl.at("Kasrkin", "2024-01-01")    # nothing before the edition
    teams = ["Pathfinders", "Legionaries", "Kasrkin"]
    assert kt.detect_format("KT", "", teams, "2025-06-01", cl) is None
    assert kt.detect_format("KT", "", teams, "2026-01-10", cl) == "declassified"
    # a team the newest list still has is Classified on every day since the edition (no comeback rotations)
    assert cl("Kasrkin") and cl.at("Kasrkin", "2027-01-01")


# the Gallowdark season teams, Classified in Approved Ops 2025 and no longer listed in Approved Ops 2026
GALLOWDARK = ["Imperial Navy Breachers", "Kasrkin", "Hierotek Circle", "Fellgor Ravagers", "Hand of the Archon",
              "Exaction Squad", "Hearthkyn Salvagers", "Farstalker Kinband"]
STILL_CLASSIFIED = ["Angels of Death", "Plague Marines", "Vespid Stingwings", "Ratlings"]


class FakeSite:
    """The Warhammer Community downloads page with one Approved Ops companion (`file`, update day dd/mm/yyyy);
    the PDF's Classified page comes from PAGES (kt._classified_page is replaced in the test)."""
    PAGES = {"ao2025.pdf": kt._letters("CLASSIFIED ROTATION " + " ".join(GALLOWDARK + STILL_CLASSIFIED)),
             "ao2026.pdf": kt._letters("CLASSIFIED ROTATION " + " ".join(STILL_CLASSIFIED))}

    def __init__(self, file, updated, title):
        self.companion = {"title": title, "id": {"file": file, "last_updated": updated, "created_at": updated}}
        self.down = False

    def request(self, url, body=None, binary=False):
        if self.down:
            raise OSError("site unreachable")
        if binary:
            return url[len(kt.ASSETS):].encode()
        rules = [{"title": t, "download_categories": ["team-rules"], "id": {"file": t + ".pdf",
                  "last_updated": "01/10/2024", "created_at": "01/10/2024"}} for t in GALLOWDARK + STILL_CLASSIFIED]
        return {"hits": [self.companion] + rules}


def test_rotation_recorded_automatically():
    # the starting state only up to 2025-11-10; the 2026-12-09 rotation must be noticed and recorded by itself
    # when the daily run finds the new companion without the Gallowdark teams
    import sqlite3
    import tempfile
    import common
    saved = kt.ROTATIONS, kt.CACHE, kt._classified_page
    with tempfile.TemporaryDirectory() as tmp:
        try:
            kt.ROTATIONS = saved[0][:1]
            assert kt.ROTATIONS[0][0] == "2025-11-10"
            kt.CACHE = tmp + "/kt_classified.json"
            kt._classified_page = lambda pdf: FakeSite.PAGES[pdf.decode()]
            db = sqlite3.connect(":memory:")
            db.executescript(common.SCHEMA)

            info = kt.load(db, FakeSite("ao2025.pdf", "26/08/2026", "Approved Ops 2025 Tournament Companion"))
            assert info["rotated"] == {}, info["rotated"]       # the first list: nothing to compare with
            cl = kt.Classified(info)
            assert all(cl(t) for t in GALLOWDARK) and not cl.at("Pathfinders", "2026-01-01")

            site = FakeSite("ao2026.pdf", "09/12/2026", "Approved Ops 2026 Tournament Companion")
            info = kt.load(db, site)
            want = {kt._letters(t): "2026-12-09" for t in GALLOWDARK}
            assert info["rotated"] == want, info["rotated"]
            assert kt.recorded_rotations(db) == want
            cl = kt.Classified(info)
            for t in GALLOWDARK:     # Classified up to the day before, Declassified from the new companion's day
                assert cl.at(t, "2026-12-08") and not cl.at(t, "2026-12-09"), t
            assert all(cl.at(t, "2026-12-09") for t in STILL_CLASSIFIED)
            assert not cl.at("Pathfinders", "2026-01-01")      # the starting state still counts
            teams = ["Kasrkin", "Hierotek Circle", "Angels of Death"]
            assert kt.detect_format("KT", "", teams, "2026-11-01", cl) is None
            assert kt.detect_format("KT", "", teams, "2026-12-12", cl) == "declassified"

            # the next days: the same companion records nothing new, the rotations stay – also when the site is
            # down (the cached list) or the cache is gone
            assert kt.load(db, site)["rotated"] == want
            site.down = True
            assert kt.load(db, site)["rotated"] == want
            os.remove(kt.CACHE)
            site.down = False
            assert kt.load(db, site)["rotated"] == want
            # a recorded team keeps its first day
            kt.record_rotations(db, {"KASRKIN": "2027-09-01"}, "Approved Ops 2027")
            assert kt.recorded_rotations(db)["KASRKIN"] == "2026-12-09"
        finally:
            kt.ROTATIONS, kt.CACHE, kt._classified_page = saved


def test_rotation_noticed_when_the_list_changes():
    new = dict(INFO, companion=dict(INFO["companion"], file="y.pdf", updated="2027-09-01"),
               page=kt._letters("CLASSIFIED ROTATION Angels of Death HERNKYN YAEGIRS Kasrkin"))
    rotated = kt.rotated_out(dict(INFO, releases=INFO["releases"] + [{"title": "Mandrakes", "created": "2024-11-20"}]),
                             new)
    assert rotated == {"MANDRAKES": "2027-09-01"}, rotated
    assert not kt.Classified(dict(new, rotated=rotated)).at("Mandrakes", "2027-09-01")
    assert kt.Classified(dict(new, rotated=rotated)).at("Mandrakes", "2027-08-31")
    assert kt.rotated_out(INFO, INFO) == {}                    # the same companion: nothing new
