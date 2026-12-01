"""Game and faction names (common.py, sources, wu_nemesis.warband_legal)."""
import common
import generate
from games import wu_nemesis
from sources import newrecruit

# names as in the BCP / ChampionsHub catalogues
CATALOGUE = [{"id": str(i), "name": n} for i, n in enumerate([
    "Age of Sigmar", "Age of Sigmar: Champions", "Age of Sigmar: Spearhead", "Kill Team", "Warhammer 40,000",
    "Warhammer The Old World", "Warhammer Underworlds", "Magic: The Gathering", "Star Wars: Unlimited"])]


def test_find_game():
    for query, want in [("underworlds", "Warhammer Underworlds"), ("warhammer-underworlds", "Warhammer Underworlds"),
                        ("whu", "Warhammer Underworlds"), ("AoS", "Age of Sigmar"), ("sigmar", "Age of Sigmar"),
                        ("40k", "Warhammer 40,000"), ("kt", "Kill Team"), ("tow", "Warhammer The Old World"),
                        ("mtg", "Magic: The Gathering"), ("Undrworlds", "Warhammer Underworlds")]:
        game, _ = common.find_game(query, CATALOGUE)
        assert game and game["name"] == want, (query, game, want)


def test_find_game_without_fuzzy():
    # another source must match the canonical name closely: Old World is not Underworlds
    only_wu = [{"id": "1", "name": "Warhammer Underworlds"}]
    assert common.find_game("Warhammer The Old World", only_wu, fuzzy=False) == (None, [])
    assert common.find_game("Warhammer: Underworlds", only_wu, fuzzy=False)[0]["id"] == "1"


def test_name_key():
    assert common.name_key("Borgit’s Beastgrabbaz") == common.name_key("Borgit's Beastgrabbaz")
    assert common.name_key("The Jaws of Itzl") == common.name_key("Jaws of Itzl") == "jawsofitzl"
    assert common.name_key("Ylthári’s Guardians") == common.name_key("ylthari's guardians")
    assert common.name_key("Garrek's Blood Reavers") == common.name_key("Garrek's Reavers")   # FACTION_ALIASES
    assert common.name_key("Wraithcreepers") == common.name_key("Drepur’s Wraithcreepers")    # T³'s short name
    # Kill Team: T³'s names (agreed with the user)
    for t3, other in [("Troupes", "Void-Dancer Troupe"), ("Cadre Mercenaries", "Cadre Mercenary"),
                      ("Space Marine Scouts", "Scout Squad")]:
        assert common.name_key(t3) == common.name_key(other), t3
    assert common.name_key("Legionaries") == common.name_key("Legionary")   # Kill Team: New Recruit vs BCP
    for old, new in [("Ork Kommandos", "Kommandos"), ("Intercession", "Intercession Squad"), ("The Gellerpox", "Gellerpox Infected"),
                     ("Chaos Cultists", "Chaos Cult"), ("Kill Team Justinian", "Strike Force Justian"),
                     ("Starstriders", "Elucidian Starstriders"), ("Blooded Traitors", "Blooded"), ("Troupe", "Void-Dancer Troupe"),
                     ("Veteran Guardsmen", "Death Korps"),
                     ("Orruk Warclans - Ironjawz", "Ironjawz"), ("Orruk Warclans - Kruleboyz", "Kruleboyz"),
                     ("Slaanesh", "Emperor's Children"), ("Executoiners", "Executioners")]:
        assert common.name_key(old) == common.name_key(new), old
    assert common.name_key("Hernkyn Yaegir") == common.name_key("Hernkyn Yaegirs")
    assert common.name_key("Warp Coven") == common.name_key("Warpcoven")
    # Kill Team: shown under the official KT 2024 names
    for bcp, official in [("Veteran Guardsmen", "Death Korps"), ("Legionary", "Legionaries"),
                          ("Hernkyn Yaegir", "Hernkyn Yaegirs"), ("Warp Coven", "Warpcoven")]:
        assert common.FACTION_SPELLING[common.name_key(bcp)] == official, bcp
    # Warcry: BCP's typo "Kharadron Overloards" is shown as "Kharadron Overlords"
    assert common.name_key("Kharadron Overloards") == common.name_key("Kharadron Overlords")
    assert common.FACTION_SPELLING[common.name_key("Kharadron Overloards")] == "Kharadron Overlords"
    # Blood Bowl: BCP's short names → official team names, "Chaos Pact" = "Chaos Renegade"; only in Blood Bowl
    bb = common.faction_map_blood_bowl()
    for bcp, official in [("Chaos Pact", "Chaos Renegade"), ("Chaos Renegades", "Chaos Renegade"), ("Elf", "Elven Union"),
                          ("Khemri", "Tomb Kings"), ("Undead", "Shambling Undead"), ("Chaos", "Chaos Chosen")]:
        assert bb[common.name_key(bcp)] == (common.name_key(official), official), bcp
    # T³'s LRB-era names (agreed with the user)
    for t3, official in [("Dark Elves", "Dark Elf"), ("Dwarves", "Dwarf"), ("Wood Elves", "Wood Elf"),
                         ("High Elves", "High Elf"), ("Elves", "Elven Union"), ("Necromancers", "Necromantic Horror"),
                         ("Nurgle's Rotters", "Nurgle"), ("Halfings", "Halfling")]:
        assert bb[common.name_key(t3)] == (common.name_key(official), official), t3
    assert common.name_key("Chaos") == "chaos" and common.name_key("Undead") == "undead"     # other games keep them
    # Horus Heresy: official names and one army under its 2nd / 3rd edition and other sources' names
    hh = common.faction_map_horus_heresy()
    for bcp, official in [("Deathguard", "Death Guard"), ("Solar Auxillia", "Solar Auxilia"), ("Thagmata", "Mechanicum Taghmata"),
                          ("Ordo Reductor", "Mechanicum Taghmata"), ("Questoris Familia", "Questoris Knights"),
                          ("Legio Custodes", "Talons of the Emperor"), ("Imperialis Militia & Cults", "Imperialis Militia"),
                          # T³'s names (agreed with the user)
                          ("Taghmata Omnissiah", "Mechanicum Taghmata"), ("Imperial Militia and Cults", "Imperialis Militia"),
                          ("Lunar Wolves", "Sons of Horus")]:
        assert hh[common.name_key(bcp)] == (common.name_key(official), official), bcp
    assert hh[common.name_key("Legiones Astartes (unnamed)")] is None              # T³'s generic legion: no faction
    # Warcry: T³'s split factions → the other sources' warband or faction (agreed with the user)
    wc = common.faction_map_warcry()
    for t3, official in [("Stormcast Eternals: Vanguard Chamber", "Stormcast Eternals"),
                         ("Stormcast Eternals: Questor Soulsworn", "Questor Soulsworn"),
                         ("Blades of Khorne: Bloodbound", "Khorne Bloodbound"), ("Blades of Khorne: Daemons", "Daemons of Khorne"),
                         ("Hedonites of Slaanesh - Sybarites", "Slaanesh Sybarites")]:
        assert wc[common.name_key(t3)] == (common.name_key(official), official), t3
    assert generate.faction_map_of("Warcry") == wc
    # Age of Sigmar: T³'s outdated catalogue (agreed with the user)
    aos = common.faction_map_aos()
    for t3, official in [("Clans Skyre", "Skaven"), ("Daemons of Khorne", "Blades of Khorne"), ("Gutbusters", "Ogor Mawtribes"),
                         ("Moonclan Grots", "Gloomspite Gitz"), ("Dispossessed", "Cities of Sigmar"),
                         ("Legions of Nagash", "Soulblight Gravelords"), ("Tamurkhan’s Horde", "Helsmiths of Hashut"),
                         ("The Legion of Azgorh", "Helsmiths of Hashut")]:
        assert aos[common.name_key(t3)] == (common.name_key(official), official), t3
    assert aos[common.name_key("Grand Alliance Order")] is None                      # an alliance is no army
    assert common.name_key("Vampire Counts") not in aos                              # no clear successor: kept
    assert generate.faction_map_of("Age of Sigmar") == aos
    # Warhammer 40,000: T³'s outdated catalogue (agreed with the user)
    w40k = common.faction_map_40k()
    for t3, parent in [("Eldar", "Aeldari"), ("The Inquisition", "Imperial Agents"), ("Tau Farsight Enclave", "T'au Empire"),
                       ("Death Korps of Krieg", "Astra Militarum"), ("Ork Dread Mob", "Orks"),
                       ("Khorne Daemonkin", "Chaos Space Marines"), ("Renegades of Vraks", "Chaos Space Marines")]:
        assert w40k[common.name_key(t3)] == (common.name_key(parent), parent), t3
    assert w40k[common.name_key("The Tyrant's Legion")] is None                       # a mixed Forge World list
    assert common.norm("40k") == "40000"
    # The Old World: Armies of Infamy stay factions of their own, BCP's spellings → official names
    tow = common.faction_map_old_world()
    for bcp, official in [("Cathay", "Grand Cathay"), ("City-State ofNuln", "City-State of Nuln"),
                          ("Minotaur Brayherds", "Minotaur Blood Herd"), ("SeaGuard Garrison", "Sea Guard Garrison")]:
        assert tow[common.name_key(bcp)] == (common.name_key(official), official), bcp
    assert common.name_key("Royal Clan") not in tow


def test_faction_map_40k():
    m = common.faction_map_40k()
    key = common.name_key
    # sub-factions count as their parent army (agreed with the user)
    assert m[key("Hive Fleet Hyrda")] == (key("Tyranids"), "Tyranids")
    assert m[key("Trans-Hyperian Alliance")][1] == "Leagues of Votann"
    assert m[key("Asuryani")][1] == m[key("Ynnari")][1] == "Aeldari"
    assert m[key("Executoiners")][1] == "Space Marines (Astartes)"     # BCP's typo, through FACTION_ALIASES
    assert m[key("Adeptus Astartes")][1] == "Space Marines (Astartes)"
    assert m[key("Flesh Tearers")][1] == "Blood Angels"
    # names that may be several armies, or not factions: no faction
    for name in ["Astral Claws", "Raptors", "Fallen", "Lamenters", "Tzeentch", "Daemons", "Adeptus Titanticus"]:
        assert m[key(name)] is None, name
    # real factions, and chapters with their own codex, are untouched
    for name in ["Tyranids", "Dark Angels", "Imperial Agents", "Deathwatch", "Tzeentch Daemons"]:
        assert key(name) not in m or name == "Tzeentch Daemons", name
    # every parent is itself a real faction (never mapped away)
    assert all(v is None or v[0] not in m for v in m.values())


def test_new_recruit_names():
    assert newrecruit.base_name("Age of Sigmar 4.0") == "Age of Sigmar"
    assert newrecruit.base_name("Warhammer 40,000 11th Edition") == "Warhammer 40,000"
    assert newrecruit.base_name("Kill Team (2021)") == "Kill Team"
    assert newrecruit.base_name("Middle-Earth Strategy Battle Game v2 - War of the Rohirrim") == "Middle-Earth Strategy Battle Game"
    assert newrecruit.base_name("Blood Bowl 3rd season") == newrecruit.base_name("Blood Bowl 2nd season") == "Blood Bowl"
    assert newrecruit.faction_name("Blades of Khorne - Gorechosen Champions") == "Blades of Khorne"   # army of renown
    assert newrecruit.faction_name("Space Wolves [LEGENDS]") == "Space Wolves"
    # Warhammer 40,000 books are "group - army": the army is the last part
    assert newrecruit.faction_name("Xenos - Orks", last=True) == "Orks"
    assert newrecruit.faction_name("Imperium - Adeptus Astartes - Ultramarines", last=True) == "Ultramarines"
    assert newrecruit.faction_name("Chaos - Renegades & Heretics [LEGENDS]", last=True) == "Renegades & Heretics"
    # Warhammer 40,000: codex chapters are BCP's "Space Marines (Astartes)"; chapters with their own codex stay apart
    sm = common.name_key("Space Marines (Astartes)")
    assert common.name_key("Ultramarines") == common.name_key("Space Marines") == common.name_key("White Scars") == sm
    assert common.name_key("Dark Angels") != sm and common.name_key("Space Wolves") != sm and common.name_key("Black Templars") != sm
    assert common.name_key("Agents of the Imperium") == common.name_key("Imperial Agents")
    # only in Warhammer 40,000: Horus Heresy's Ultramarines, Iron Hands, Salamanders… are separate legions
    common.set_40k_aliases(False)
    try:
        keys = {common.name_key(n) for n in ("Ultramarines", "Iron Hands", "Salamanders", "Raven Guard", "White Scars", "Imperial Fists")}
        assert len(keys) == 6 and sm not in keys
    finally:
        common.set_40k_aliases(True)


def test_warband_legality():
    for name, want in [("Ironsoul's Condemnors", True), ("Skittershanks's Clawpack", True), ("The Farstriders", True),
                       ("Hedrakka's Madmob", False), ("Garrek's Reavers", False), ("Some Unknown Band", None)]:
        assert wu_nemesis.warband_legal(name) is want, (name, wu_nemesis.warband_legal(name), want)
