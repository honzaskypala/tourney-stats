# Formats

**Formats**: Age of Sigmar, Warhammer 40,000, Horus Heresy and The Old World (`generate.is_points_game`, standard size
`generate.points_default`) formats are the points limit, agreed with the user. Horus Heresy: 3000 pts the standard, 3500, 2500,
2000, 1500, 1000, and **Zone Mortalis** as a format of its own that wins over the points when the event name says it
(`formats._f(first=True)`); an event naming no limit counts as 3000 pts like AoS/40K below. The Old World: 2000 pts the standard (most events naming a limit), 2500, 1500, 1250, 1000; no limit named = 2000 like AoS (agreed with the user). **Battle March** (small games of 500–750 pts by its own army rules, the same factions as the big game) is a format of the Old World, not a separate game, and its results count in faction statistics like the other formats (agreed with the user 2026-11-29); named in the event name it wins over the points (`first=True`; also "Battlemarch", misspelt "Battle Mach(t)", Spanish "Marcha a/por la batalla", Warhammer World's "March to Battle"); only since 2025-10-18 (`formats.TOW_BATTLE_MARCH`: the first rules in Arcane Journal: The War of Settra's Fury; the General's Companion of 2026-07-18 is their second version; agreed with the user); a plain mention in the description counts too (one known miss: "3,000 Point The Old World Tournament" whose description mentions earlier Battle March events). Middle-earth: ranges ≤500,
501–700, 701–850, 851+ pts (`formats._pts_range`) – the size varies too much for one standard, no default (agreed with the user). AoS and 40K: 2000 pts (the standard; 40K also "Strike Force"), 1000 pts (40K also "Incursion"), 1500 pts, otherwise unknown (also
"2k"/"1k", "2000 pt" in names; ChampionsHub `pointsLimit` "OTHER" = unknown; 40K "Onslaught" is also an organiser's name). An AoS event
naming no limit counts as 2000 pts when it has ≥8 players or ≥3 rounds and the source names no other format
(`generate.points_default`, `is_full_event`; agreed with the user – 56 % were unknown, mostly ordinary 2000 events). Age of Sigmar
**Spearhead** is a separate game (own ready-made armies; BCP has it apart, ChampionsHub and some BCP organisers
enter it as AoS): events with "Spearhead…" in the name (also misspelt "Spear Head", "Spaerhead", "Spearhed", "Sperhead",
"Speahead", and GW's own names: Spanish "Punta de lanza", French "Fer de Lance", German "Speerspitze", Japanese "スピアヘッド";
Italian keeps "Spearhead") are excluded from AoS as `otherGame`
(`generate.OTHER_GAME_BY_GAME`, AoS only; the Spearhead dashboard takes them in, `docs/data-rules.md`); likewise Warhammer 40,000
**Boarding Actions** (with Spanish/Italian names, also "Boarding Patrol"), Age of Sigmar events entered as 40K ("AoS", "Age of Sigmar" in the name) and **Warcry**, **Trench Crusade** and
**The Old World** events ("Old World" in the name, not the shop "Old World Games") are excluded from 40K (agreed with the user). Warhammer 40,000 **Combat Patrol** (small games: since the 10th edition
of 2023 fixed armies of one box, no points; in the 9th a 500 pts battle size) is a 40K format of its own at any date, its
results count in faction statistics (agreed with the user 2026-11-29): in the event name it wins over the points and over
the source's format field (ChampionsHub enters some with its default "2000"; `first=True` formats are checked before the
hint); also misspelt "Comat/Combt Patrol", Spanish "Patrulla de combate", Italian "Pattuglia da combattimento", French
"Patrouille de combat", German "Kampfpatrouille", Japanese "コンバットパトロール", and a plain "Patrol(s)"/"Patrolling",
Spanish "Patrulla(s)", Portuguese "Patrulha"; a bare "CP" is none ("Flipside CP 2K" is the shop in Clifton Park, "Where's
my CP?" the command points). In the description it counts only explicitly ("Formato Combat Patrol") – many ordinary
events mention a Combat Patrol side event there. Underworlds Championship and Relic exist only before the 2nd edition (2024-11-16).
"Rivals" as a word is noise in "Rivals decks" and in Spanish "rival" (opponent), "Championship" in
"World/Store/National Championship". ChampionsHub `pointsLimit` ("Nemezis", "2000") is a trusted
hint; Shadeglass `PlayFormat` 6 = Nemesis and 2 = Rivals are trusted, 1 = Championship is probably
the form default and only a fallback. Format statistics exist only when the **whole** dataset has
≥2 known formats; region/period filters never hide them.

**World Championships** (`games/gw_worlds.py`, agreed 2026-12-14): an event of the BCP organization Games Workshop
(`gameStore.id` `OlkMrRfxrN`) named "World Championships of Warhammer" whose name and description tell no format gets
it from the game's rulespack of that year – in that order: name/description → rulespack → decklists (Underworlds),
teams (Kill Team), points default. `crawl.py` (BCP) fetches the article linking the rulespacks only when such an event
of the crawled period has no stored pack, stores the "Event essentials" section of every Worlds rulespack found
(table `rulespacks`, never overwritten by a re-crawl) and takes game and year from the PDF's own text ("qualifying
for the YYYY World Championships of Warhammer", "System: …"), not from its file name. A failed download is a warning.

**Warhammer Open and UK National Tournament Series** (`games/gw_series.py`, agreed 2026-12-14). Detected: organiser
Games Workshop (a few official events have none – then the creator of other Games Workshop events counts), name with
"Warhammer Open", "US Open" (the series' earlier name), "Edmonton Open" or "Grand Tournament", not at Warhammer World
in Nottingham; doubles, team, narrative, casual, friendly, Combat Patrol, Spearhead and Youngbloods events are left
out. Only events that have taken place and whose name and description tell no format get a player pack: from the
event's "Player Packs" page listed on the cvent overview of Warhammer Global Events (matched by day ±1 and place),
otherwise the generic pack of the game. The event's own pack goes right after name and description; the **generic**
one is the last resort, after the decklists and the Kill Teams played. Underworlds events before the 2nd edition
(16 Nov 2024) get no pack – today's one says nothing about them, their format stays unknown unless something else
tells it. Stored per BCP event in `event_extra`
(kind `rulespack`: the part stating the format, its PDF, `generic`); game is taken from the PDF's "System:", Kill
Team also from its "Kill Team Construction" rule. PDFs come through the Google Drive API (`secrets/drive.key`):
the download addresses of Drive forbid robots. warhammer-community.com is not needed.
