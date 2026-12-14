"""Formats of the Games Workshop World Championships from their rulespacks (games/gw_worlds.py)."""
import os
import tempfile

import common
import formats
import generate
from games import gw_worlds

# the "Event essentials" of the 2026 rulespacks, shortened
ESSENTIALS = {
    "warhammer 40 000": "System: Warhammer 40,000 Battle Size: Strike Force (2000 Points) Board Size: 60” x 44”",
    "age of sigmar": "System: Warhammer Age of Sigmar Battle Size: 2000 Points Board Size: 60” x 44”",
    "kill team": "System: Warhammer 40,000: Kill Team Missions: Selected from the 2025 Approved Ops Card Pack "
                 "Kill Team Selection: Selected from the Classiﬁed list",
    "warhammer underworlds": "System: Warhammer Underworlds (Nemesis Format) Board: Embergard or Spitewood",
}


def _text(essentials, year="2026"):
    return (f"Congratulations on qualifying for the {year} World Championships of Warhammer! "
            f"1.0 EVENT ESSENTIALS {essentials} Tools of War : dice. The champions from the 2025 World "
            "Championships of Warhammer… qualify for the 2027 World Championships of Warhammer.")


def _event(name="Kill Team - 2026 World Championships of Warhammer", org=gw_worlds.ORGANIZATION, description=""):
    return {"name": name, "description": description, "gameStore": {"id": org},
            "dates": {"start": "2026-12-03T08:00:00Z"}}


def test_parse_takes_game_and_year_from_the_rulespack():
    for game, essentials in ESSENTIALS.items():
        found = gw_worlds.parse(_text(essentials).replace(" ", " \n"))
        assert found[:2] == (game, "2026"), found
    assert gw_worlds.parse(_text(ESSENTIALS["age of sigmar"], "2027"))[1] == "2027"
    assert gw_worlds.parse("Grand Tournament EVENT ESSENTIALS System: Warhammer Underworlds Board: x Tools of War") is None


def test_only_games_workshop_worlds():
    assert gw_worlds.worlds_year(_event()) == "2026"
    assert gw_worlds.worlds_year(_event(name="Kill Team World Championships of Warhammer")) == "2026"
    assert gw_worlds.worlds_year(_event(org="someoneElse")) is None
    assert gw_worlds.worlds_year(_event(name="Kill Team - Grand Tournament")) is None


def test_rulespack_formats():
    for game, want in (("warhammer 40 000", "2000"), ("age of sigmar", "2000"), ("warhammer underworlds", "nemesis")):
        section = gw_worlds.parse(_text(ESSENTIALS[game]))[2]
        assert formats.detect(formats.for_game(game), "", section, "2026-12-03") == want, game


def test_rulespack_after_the_events_own_text_and_before_teams():
    pack = gw_worlds.parse(_text(ESSENTIALS["kill team"]))[2]
    rules = generate.Rules(None, None, True, None, None, None, {"2026": pack})
    event = {"name": "Kill Team - 2026 World Championships of Warhammer", "description": "", "date": "2026-12-03",
             "results": [], "worlds": "2026"}
    assert generate.event_format(event, rules) == ("classified", False)
    assert generate.event_format(dict(event, description="Declassified teams allowed"), rules)[0] == "declassified"
    assert generate.event_format(dict(event, worlds="2025"), rules)[0] is None
    assert generate.event_format(dict(event, worlds=None), rules)[0] is None


class _Client:
    """Answers with the given article; records the addresses asked."""

    def __init__(self, page=b""):
        self.page, self.asked = page, []

    def request(self, url, binary=False):
        self.asked.append(url)
        return self.page if url == gw_worlds.PAGE else None


def test_downloads_only_when_needed():
    with tempfile.TemporaryDirectory() as tmp:
        db = common.open_db(os.path.join(tmp, "t.sqlite"))
        client = _Client(b'<a href="https:\\/\\/files.example\\/kt-pack.pdf">')
        gw_worlds.update(db, client, "Kill Team", [_event(org="someoneElse"),
                                                   _event(description="Classified teams only")])
        assert client.asked == []
        gw_worlds.update(db, client, "Kill Team", [_event()])
        assert client.asked == [gw_worlds.PAGE, "https://files.example/kt-pack.pdf"]
        db.execute("INSERT INTO rulespacks VALUES ('kill team', '2026', 'x', 'u', 'now')")
        client.asked = []
        gw_worlds.update(db, client, "Kill Team", [_event()])
        assert client.asked == []
        db.close()
