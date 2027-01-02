# Data rules (agreed with the user – keep them unless asked to change)

## Data rules (agreed with the user – keep them unless asked to change)

**Excluded events** (counted per reason in the generator output and the dashboard footer):
- test events: source flag, a BCP venue without a country that is not online (a test venue such as "Hahaha" at a point in the Atlantic, agreed 2026-12-04), or a test word in the name (`TEST_NAME`, case-insensitive; digits and underscores separate words): "test", "tester", "testi", "testtt", "Test01", "PS_TEST", Spanish "prueba"/"testeo", "testing" followed by digits or alone ("Testing 123"), or a name that is a single word starting with "test" ("Testklero", "TestEvent"; not real words: "Testament", "Testarossa", "Testify", "Testigos", "Testimonial", "Testosterone", "Testudo") – not "Contest", "Pruebas", "testujemy format BO2", "Renegade Testing RTT", "Świąteczne Testy w BH" (a real event trying new rules);
  an event with a test word stays when its name says what was tried or has a fixed phrase (`TRIAL_NAME`: "Terrain Test RTT",
  "11th Ed Test Event", "New Mission Test", "Blitz Test", "800 pkt test", "Test Your List", "Test & Tune"; not
  "Test Run", "BCP Test Run", or names under three words such as "Test format", "Beta Test") and it has at least 4 players
  and 2 rounds known to be played (`is_trial`; agreed 2027-01-02, no list of exceptions by ID);
- placeholder names (`GENERIC_NAME`: the whole name is "New Tournament", "Nowy turniej", "Event 2"…);
- another game in the name (`OTHER_GAME`: "Unmatched" – a Prague group ran its Unmatched tournaments on BCP as
  Warhammer Underworlds events, agreed with the user; "Yu-Gi-Oh", "Digimon", "Magic: the Gathering" – card game events on BCP as Warhammer 40,000, not "MTG Osan Tabletop" –
  a shop; `OTHER_GAMES` – a dashboard of that game itself keeps them);
- events in the future; unfinished/cancelled events are not loaded at all (ChampionsHub only
  `FINISHED`, New Recruit only closed = status 3, Shadeglass only status 3);
- **leagues** – long-running competitions, not single tournaments. Sources rarely flag them (BCP's
  `leagueEvent` is never set in practice; ChampionsHub `type: LEAGUE` is, and their details are not
  even downloaded), so `is_league` = source flag **or** lasting ≥7 days **or** ≥3 days with a league
  word in the name (league, liga, ligy, ligue, lega, ліга…). A one-day "4. kolo 🇨🇿 ligy" is a normal
  tournament – the event description is deliberately not used, Czech events mention the league there;
- fewer than 2 players (an event that did not take place);
- fewer than 2 rounds played = a test event (`rounds_played`: the most games one player played – byes are
  not games – or more by the BCP event status `rounds_hint` = `currentRound` when ended, else
  `currentRound − 1`; team and old BCP events have no per-player games). Events with placings (the
  organiser may have entered only the final standings), events whose details are not downloaded and events whose
  source says the standings are not published (`standings_hidden`, T³) are kept – but ≥2 players all placed equal
  are no placings (BCP and ChampionsHub put everyone 1st in an event that never started, e.g. the empty second copy of BCP "Thunderworlds Clash! - July", 2026-07-23), and neither are BCP placings
  computed by BCP itself with no game, no non-zero score and no `manualPlacing` (BCP "asdfa", Warcry 2026-09-04:
  2 players, round 1, 0 games). E.g. BCP "Not Real" (2018, 8 players, round 1, never ended);
- duplicates – the same event in another source (see below).
Events with hidden placings stay in event counts but have no faction results. The same holds for T³ events without
results ("no tournament results yet", "results can be found soon", a disabled or unreadable Results tab, team events –
their table lists teams with their players, not single players; stored as "team" and not downloaded again): they count
with `players` = the registrations from the overview's seats ("14/16" → 14), with the address and map position from
their Overview page, and no faction results – the source marks them `standings_hidden`, so the missing placings
do not make them test events (fewer than 2 rounds); canceled T³ events are left out entirely. Events whose details
are not
downloaded yet also stay (events, attendance); they are not an exclusion reason but reported separately
(`meta.notFetched`, the footer line `notFetched` in `i18n.js`, the generator's "results not downloaded yet").

**Left out of faction statistics only** (events and attendance still count; totals per reason are in
`meta.factionExcluded` and the dashboard footer): events with fewer than `MIN_FACTION_FIELD` = 6
players, events where ≥75 % of the players (and ≥5) have one faction (`same_faction`, `SAME_FACTION_SHARE` /
`SAME_FACTION_MIN`, reason `sameFaction`, the generator lists them; agreed with the user: factions not filled in – BCP
then shows the game's first faction, AoS "Beasts of Chaos" (in Legends since June 2025) and after it "Blades of Khorne" –
or a themed event such as Kill Team "Deathwatch Deathmatch"), and players who did not finish (`dropped` in the normalised result: BCP `dropped`,
Shadeglass `dnf`, New Recruit round `dropouts`; ChampionsHub has no such data). Byes and mirror
matches are excluded from W/D/L inside the sources where possible: ChampionsHub already omits byes
(`_` in `finalResult.path`); BCP W/D/L are computed from the round pairings stored in `event_extra`
(kind `pairings`, one `/v1/pairings?eventId&pairingType=Pairing` call per event; byes = pairing
without a second player), falling back to the players' per-round results when pairings are missing;
Shadeglass W/D/L are computed from its round pairings (the players' totals count a bye as a win);
New Recruit skips `walkover` matches. Mirror matches are removed for BCP, Shadeglass and New
Recruit – ChampionsHub would need a pairings download per round.

**Spearhead from Age of Sigmar data** (`generate.HOST_GAMES`, `resolve_host`; agreed with the user): the Spearhead
dashboard crawls the BCP category "Age of Sigmar: Spearhead" and T³'s game "Warhammer Age of Sigmar: Spearhead"
(T³ mostly gives only the AoS faction – then no army, by the rule below; `t3.load` applies `common.spearhead_army`
when the game's name has "Spearhead") (factions = Spearhead armies, kept whole by
`sources/bcp.py` – they have no parent faction, the AoS 3rd-edition `split(": ")` would make them "Skaven"), always shown as
"<AoS faction> – <army>" (`common.spearhead_army`: BCP's ":", ";", " – ", " - " separators; armies listed without their
faction via `SPEARHEAD_ARMY_FACTION` – a new such army must be added there; a bare AoS faction ("Skaven") is no
faction, except a faction with a single Spearhead army, `SPEARHEAD_ONLY_ARMY`: "Helsmiths of Hashut" = Helforge Host;
agreed with the user). It also
reads the Age of Sigmar games already in the database (BCP, ChampionsHub, New Recruit; never crawled for Spearhead) and
keeps their events whose names match `generate.SPEARHEAD` (sources' `load(only=…)` skips the rest before reading
details); the usual exclusion rules and dedupe apply. Their results are left out of faction statistics (reason
`hostGame`): BCP AoS and ChampionsHub give only AoS factions ("Skaven"), New Recruit no lists at all (checked 2026-11).

**Duplicates** (`dedupe`, only between different sources): same or neighbouring day, same country,
and either a similar name (word Jaccard ≥0.5 or string ratio ≥0.75, both ignoring generic words – "Warhammer
Underworlds Grand Clash Kraków" vs "… Warszawa" are two events; names made only of generic words are compared
whole), or the
same player count ≥4 with the same city or a ≥60 % identical faction field – never when both places are known
and ≥10 km apart (`SAME_PLACE_KM`; place = BCP venue coordinates, else the town: the median of the BCP venues in
that town, else `countries.CITY_COORDS` – `countries.event_positions`; the user's rule for "Store Championship
Brno" vs "… Praha", whose words alone give Jaccard 0.5; merged duplicates so far are ≤2 km apart). The copy with played
games wins (agreed 2026-11-30: BCP and the others run the event – pairings, results of rounds – while T³ has only the
final standings; e.g. Underworlds "Fight For The Glass Vol. I–IV" 2019 is kept from BCP although T³ lists more
players), then the one with more results, then more players, then source order. When unsure, prefer one event too many over
merging two different events (e.g. SG "Tabletop Gaming Center Underworlds" Connecticut vs BCP
Newington, 2024-07-14, is intentionally left unmerged – BCP has no results for it).

**Players, placings, results**
- Attendance = players registered (BCP `active` list length, else `playerCounts.total`; ChampionsHub
  only `APPROVED`; a player at several events counts several times).
- Win rate = (wins + ½ draws) / games; percentile = 100·(n − placing)/(n − 1), 100 = winner.
- Shadeglass stores no placing: rank by points, then the event's tie-breaker (`TieBreaker` 2 =
  opponents' points, otherwise glory difference).
- New Recruit rankings are usually empty: W/D/L come from match reports (higher score wins, equal =
  draw), ranking by points then total score; the faction comes from the report's `id_book`.

**Dates**
- BCP treats `endDate` as exclusive – the crawler asks for one more day and filters locally.
- ChampionsHub stores local midnight as UTC without a time zone (16 Oct 22:00Z = 17 Oct); the local
  date is recovered with a per-continent offset taken from the eastern end of each continent.
- Shadeglass dates are local; New Recruit uses the UTC date.

**Factions**: merged across sources by `common.name_key` (case, accents, apostrophes and a leading
"The" ignored), then keys >90 % similar (longer than 8 characters) or differing only by a plural "s"
(also short ones: "Kasrkin"/"Kasrkins") are merged into the more common one – the generator prints every
such merge – `common.FACTION_DISTINCT` lists look-alikes that are never merged (Kill Team "Hunter Cadre" ≠
"Hunter Clade"), then `common.FACTION_ALIASES` for bigger differences (e.g. "Garrek's Blood Reavers", T³'s "Wraithcreepers" = Underworlds "Drepur's Wraithcreepers" (confirmed by the user), Kill Team T³'s "Troupes" (2018–2022, also when it meant
the KT 2018 Harlequins – for the recent statistics), "Cadre Mercenaries", "Space Marine Scouts" = Void-Dancer Troupe,
Cadre Mercenary, Scout Squad (T³'s KT 2018 army factions – Orks, T'au Empire… – stay as they are; agreed 2026-11-30), Kill Team "Legionaries" = "Legionary", "Ork Kommandos" = "Kommandos", "The Gellerpox" = "Gellerpox Infected"…, BCP's "Veteran Guardsmen" (the KT 2021 name it kept for the KT 2024 team) = "Death Korps", shown as Death Korps also for the KT 2021 years, and BCP's "Legionary", "Hernkyn Yaegir", "Warp Coven" shown under the official KT 2024 spelling "Legionaries", "Hernkyn Yaegirs", "Warpcoven" (`common.FACTION_SPELLING`); Intercession Squad and Strike Force Justian stay apart from their KT 2024 successor Angels of Death (two teams merged into one, not a rename) – agreed with the user, Age of Sigmar "Orruk Warclans - Ironjawz" = "Ironjawz";
plain "Orruk Warclans" stays apart – it could be either; Warhammer 40,000 codex chapters – Ultramarines, Imperial Fists,
Salamanders, Raven Guard, Iron Hands, White Scars, "Space Marines" – = BCP's "Space Marines (Astartes)", chapters with their
own codex stay apart, agreed with the user; BCP's 40K "Slaanesh" of January 2025 = Emperor's Children; BCP's 40K typo "Executoiners" = "Executioners", shown as
`common.FACTION_SPELLING` says – confirmed by the user); BCP's Warcry typo "Kharadron Overloards" = "Kharadron Overlords",
shown so (agreed with the user); Blood Bowl teams are shown under their official names instead of BCP's short ones
("Elf" = Elven Union, "Khemri" = Tomb Kings, "Undead" = Shambling Undead, "Chaos" = Chaos Chosen…) and "Chaos Pact"
= "Chaos Renegade" (its newer name), also T³'s LRB-era names ("Dark Elves", "Dwarves", "Wood Elves", "High Elves",
"Elves" = Elven Union, "Necromancers" = Necromantic Horror, "Nurgle's Rotters" = Nurgle, the typo "Halfings";
agreed 2026-11-30) – `common.faction_map_blood_bowl`, only for Blood Bowl (agreed with the user); Horus Heresy
shows BCP's "Deathguard", "Imperial Fist", "Ravenguard", "Solar Auxillia", "Thagmata" as Death Guard, Imperial Fists, Raven
Guard, Solar Auxilia and merges the same army under its 2nd / 3rd edition or other source's names: Mechanicum Taghmata
(Thagmata, Mechanicum, Ordo Reductor, Legio Cybernetica, T³'s Taghmata Omnissiah), Questoris Knights (Knight Crusade,
Familia, Household), Talons of the Emperor (Custodes, Legio Custodes, Sisters of Silence), Imperialis Militia (& Cults, T³'s
Imperial Militia and Cults), Sons of Horus (T³'s Lunar Wolves, the legion's earlier name); T³'s generic "Legiones Astartes
(unnamed)" is no faction – `common.faction_map_horus_heresy`, agreed with the user. Warcry: T³'s split factions are
the other sources' warband or faction ("Stormcast Eternals: Vanguard Chamber" and the other chambers = Stormcast
Eternals, "…: Questor Soulsworn" = Questor Soulsworn, "Blades of Khorne: Bloodbound / Daemons" = Khorne Bloodbound /
Daemons of Khorne, Tzeentch likewise, "Hedonites of Slaanesh - Daemons / Sybarites" = Hedonites of Slaanesh / Slaanesh
Sybarites, "Maggotkin of Nurgle: Rotbringers" = Nurgle Rotbringers) – `common.faction_map_warcry`, agreed 2026-11-30. Age of Sigmar (`common.faction_map_aos`, agreed 2026-11-30 – T³'s army
catalogue is outdated): "Grand Alliance Order / Chaos / Death / Destruction" is no faction; 1st/2nd-edition armies
merged later are today's factions (Clans Skyre/Pestilens/Verminus/Moulder = Skaven, Khorne Bloodbound and Daemons of
Khorne = Blades of Khorne, Nurgle Rotbringers and Daemons of Nurgle = Maggotkin of Nurgle, Daemons of Tzeentch =
Disciples of Tzeentch, Gutbusters = Ogor Mawtribes, Moonclan/Spiderfang/Gitmob Grots = Gloomspite Gitz, Dispossessed,
Darkling Covens, Order Serpentis, Shadowblades, Scourge Privateers, Phoenix Temple, Order Draconis, Eldritch Council,
Swifthawk Agents = Cities of Sigmar, Extremis Chambers = Stormcast Eternals, Brayherds and Warherds = Beasts of Chaos,
Legions of Nagash, Deathrattle, Deadwalkers = Soulblight Gravelords), and T³'s Legion of Azgorh and Tamurkhan's Horde
= Helsmiths of Hashut; old Warhammer armies without a clear successor (Vampire Counts, The Empire…) stay. Warhammer 40,000 (`common._MERGE_40K`, agreed 2026-12-01 – T³'s
outdated catalogue): "Eldar" and "Eldar Corsairs" = Aeldari, "The Inquisition" = Imperial Agents, "Tau Farsight
Enclave" = T'au Empire, "Death Korps of Krieg", "Elysian Regiment", "Armored Battlegroup" = Astra Militarum, "Ork Dread
Mob" = Orks, "Khorne Daemonkin", "Renegades and Heretics", "Renegades of Vraks" = Chaos Space Marines; "The Tyrant's
Legion" (a mixed Forge World list) is no faction (`_UNSURE_40K`). Warhammer 40,000's chapter aliases
(Ultramarines… = Space Marines (Astartes), `common.FACTION_ALIASES_40K`) apply only to 40K – in Horus Heresy they are
separate legions. The Old World: the Armies of Infamy (Royal Clan, Bretonnian Exiles, Wolves of the Sea…) are factions
of their own, as BCP lists them; New Recruit's book "Dwarfen Mountain Holds - Royal Clan" gives the last part, but its
"Skaven - Renegades v2.0" lists are the army (`newrecruit.faction_name`); ChampionsHub knows only the armies; BCP's
"Cathay", "City-State ofNuln", "Minotaur Brayherds", "SeaGuard Garrison" are shown under the official names –
`common.faction_map_old_world`, agreed with the user. Middle-earth: T³'s army catalogue was not updated for the 2024 edition (its lists are used 2018–2026, the other
sources' 2024 lists not at all), so T³'s armies count until 2024 and its results from 2025 have no faction
(`t3.MESBG_NO_FACTION_FROM`, agreed 2026-11-30). BCP gives only the alignment "Good" / "Evil", not the army – no faction (`bcp.load`
`alignment_only`; its events and players count, its games are not mirrors; the footer lists its results as left out
of the faction statistics, `alignmentOnly`), armies from ChampionsHub and New Recruit;
the dashboard's title (and its name in the other dashboards' drop-down, `about.json`) is "Middle-earth SBG" (`generate.GAME_TITLE`) – agreed with the user. BCP uses the parent faction (without one, the name before ": " – AoS 3rd
edition events name the sub-faction, "Kharadron Overlords: Barak-Nar", and the similarity merge joined Barak-Nar into
Barak-Zon), except Warhammer 40,000 (`common.is_40k`), where
the parent is only a group (Imperium, Chaos, "Space Marines (Astartes)" for Dark Angels, "Forces of the Hive Mind") – the
player's own faction counts (BCP's 9th-edition sub-factions – Hive Fleet X, Goffs, Cadian Shock Troops, Kabals/Cults/Covens,
Votann hearths, Ynnari/Asuryani… – count as their parent army, `common._MERGE_40K`; Adeptus Astartes = Space Marines (Astartes);
names that may be several armies or are not factions – `common._UNSURE_40K`: Astral Claws, Raptors, Fallen, Lamenters,
bare Khorne/Nurgle/Tzeentch/Daemons, Adeptus Titanicus & co. – count as no faction; agreed with the user, applied in
`generate.load` through `faction_map`, Warhammer 40,000 only), and a bare group (`bcp.GROUPS_40K`) means no faction; New Recruit strips armies of renown
(" - …") and "[LEGENDS]", for 40K it takes the last part ("Imperium - Adeptus Astartes - Ultramarines"); Shadeglass "Unknown" means
no faction. Check new data for near-duplicate faction names before trusting faction statistics.
What factions are called: BCP's `factionLabel` (Warband, Faction…), overridden per game by
`generate.FACTION_LABEL` (Kill Team → "Team": Týmy / Teams); the dashboard translates it (`factionSingular`,
`factionPlural`, `factionOf` for "Ze statistik týmů vynecháno" in `i18n.js`), the Czech Excel by
`FACTION_LABEL_CS`. The faction tile's title is the plural (Týmy, Warbandy, Frakce).


**Source coverage** (useful to judge whether numbers make sense): BCP is by far the largest
(e.g. ~1,100 AoS events in Jul–Oct 2026). ChampionsHub is mostly Polish; for Underworlds it has only
events since Dec 2024. Shadeglass is Underworlds only, mostly Poland, 2018–2026 (~900 events) – it is
the only source of 1st-edition history. New Recruit has very few tournaments (AoS: 45 in total, 22 of
them 3.0 in 2022–2024 and 23 of them 4.0 since 2024); each edition is its own system there, and all editions of a
game are taken together. T³ (TableTop Tournaments) is mostly German, Austrian and Swiss; it has only the final
standings (place and army, no rounds or wins/draws/losses), so its events add entries, placings and podiums but
no win rate, and they are never Grand Tournaments (rounds unknown).


