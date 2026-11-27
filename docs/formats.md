# Formats

**Formats**: Age of Sigmar, Warhammer 40,000, Horus Heresy and The Old World (`generate.is_points_game`, standard size
`generate.points_default`) formats are the points limit, agreed with the user. Horus Heresy: 3000 pts the standard, 3500, 2500,
2000, 1500, 1000, and **Zone Mortalis** as a format of its own that wins over the points when the event name says it
(`formats._f(first=True)`); an event naming no limit counts as 3000 pts like AoS/40K below. The Old World: 2000 pts the standard (most events naming a limit), 2500, 1500, 1250, 1000; no limit named = 2000 like AoS (agreed with the user). Middle-earth: ranges ≤500,
501–700, 701–850, 851+ pts (`formats._pts_range`) – the size varies too much for one standard, no default (agreed with the user). AoS and 40K: 2000 pts (the standard; 40K also "Strike Force"), 1000 pts (40K also "Incursion"), 1500 pts, otherwise unknown (also
"2k"/"1k", "2000 pt" in names; ChampionsHub `pointsLimit` "OTHER" = unknown; 40K "Onslaught" is also an organiser's name). An AoS event
naming no limit counts as 2000 pts when it has ≥8 players or ≥3 rounds and the source names no other format
(`generate.points_default`, `is_full_event`; agreed with the user – 56 % were unknown, mostly ordinary 2000 events). Age of Sigmar
**Spearhead** is a separate game (own ready-made armies; BCP has it apart, ChampionsHub and some BCP organisers
enter it as AoS): events with "Spearhead…" in the name (also misspelt "Spear Head", "Spaerhead", "Spearhed", "Sperhead",
"Speahead", and GW's own names: Spanish "Punta de lanza", French "Fer de Lance", German "Speerspitze", Japanese "スピアヘッド";
Italian keeps "Spearhead") are excluded from AoS as `otherGame`
(`generate.OTHER_GAME_BY_GAME`, AoS only; the Spearhead dashboard takes them in, `docs/data-rules.md`); likewise Warhammer 40,000 **Combat Patrol** and **Boarding Actions** (with
Spanish/Italian/French/German names), Age of Sigmar events entered as 40K ("AoS", "Age of Sigmar" in the name) and **Warcry**, **Trench Crusade** and
**The Old World** events ("Old World" in the name, not the shop "Old World Games") are excluded from 40K (agreed with the user). Underworlds Championship and Relic exist only before the 2nd edition (2024-11-16).
"Rivals" as a word is noise in "Rivals decks" and in Spanish "rival" (opponent), "Championship" in
"World/Store/National Championship". ChampionsHub `pointsLimit` ("Nemezis", "2000") is a trusted
hint; Shadeglass `PlayFormat` 6 = Nemesis and 2 = Rivals are trusted, 1 = Championship is probably
the form default and only a fallback. Format statistics exist only when the **whole** dataset has
≥2 known formats; region/period filters never hide them.


