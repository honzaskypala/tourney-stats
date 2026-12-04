# Countries and places

**Countries** (`countries.py`): sources write countries inconsistently (ISO2, ISO3, IOC codes, English
or local names: "ES", "España", "POL", "DEN", "Россия"…). Unknown values are guessed from the nearest
event with a known country (≤300 km) and printed by the generator – add them to the alias table.
German towns with one name are told apart by the postcode in the address (2026-12-04): "Frankfurt" with a postcode 60–65 is "Frankfurt am Main", with 15xxx "Frankfurt (Oder)"; without a postcode "Frankfurt" is "Frankfurt am Main" (agreed 2026-12-04; `countries._german_town`, applied in `text_town`).
A town missing from `CITY_COORDS` as written is looked up with the source's "St" expanded to "Saint" ("St Georges Sur Eure" → Saint-Georges-sur-Eure; `countries._city_position`).
"Vassal/Tabletop Simulator", "Online" and the country "International" (`ONLINE_COUNTRIES`) mean an online event. T³ marks no online events; an event with no flag in its event list and no venue on its Overview page is online. A BCP region
that is one city (`region_town`) beats the venue's town field, which may name a district ("Praha 14" made a second Prague
on the 40K map); a Czech town's district ("Liberec-Nové Město", "Pardubice II-Polabiny", "Plzeň Předměstí" from
"Plzeň 3-Jižní Předměstí") is merged on the map into the longest leading words that are a Czech town of their own
(`countries._district_towns`, CZ only – "Spokane Valley" is a town; "Frýdek-Místek" stays). BCP events without a city get one from
`countries.py`: UK – `uk_town` (town in the formatted address, else the postcode area table; KT15 =
Addlestone although area KT = Kingston); elsewhere `region_town` first (`CITY_REGIONS`: a region that
is one city, "Hlavní město Praha" → "Praha" – the user wants just "Praha"; it beats Prague districts in
the address), then `address_town` (last address part before the country, numbers removed, region /
county / street parts skipped; Google's English name of a town with a local name becomes that name, per
country, `LOCAL_TOWNS`: "Pilsen" → "Plzeň" – the user wants the Czech name; a "Pilsen" in the USA stays).
**BCP postcode only** (agreed with the user 2026-11-27): a venue with a `zip` but no town and no formatted address
(BCP "MESBG: Old Toby's Hole": Kotlářská 51a, 602 00, Jihomoravský kraj, Česko) passes `postcode`;
`generate.address_towns` gives it the most common town of the database's BCP events (all games) of the same country
with the same postcode (`sources.known_towns`, spaces ignored, alphabetically first on a tie; "602 00" → Brno-střed,
merged on the map into Brno). No such event → no town. Not a postcode table (GeoNames) – the user chose the database
only (2026-11: ~1 170 of 1 924 such BCP events resolved). BCP's `towns(db)` gives the same town as `load` (`bcp.venue_town`: region,
town field, UK postcode, address) – with only the town field "602 00" found no town, and New Recruit now also knows
towns named only in BCP addresses (The Old World: "…Walsall, Willenhall, WV12 5QU" → Willenhall, was Walsall).

**T³ towns without a venue** (2026-11-30): older T³ events have no venue on their Overview page; `t3.load` then passes
the overview row's location ("34000 Montpellier", "Congleton SK11 9") as `address`, resolved like New Recruit's
below (Blood Bowl: 112 events without a town → 3).

**New Recruit towns** (agreed with the user 2026-11-27): NR has no town field, only the venue `address` as free HTML
text (the event's "Location", 879 of 1572 events in 2026-11). `newrecruit.load` passes it as lines of plain text
(`address`); `generate.address_towns` resolves it **before dedupe** (the town takes part in duplicate detection and
places) with `countries.text_town` and drops it. Known towns = the towns every source names for that country in the
**whole database, all games** (`sources.known_towns`: each source's `towns(db)`; BCP parses only the `location`
object – 300 MB of events, and the NAS's SQLite has no JSON functions; ~2.5 s locally, done only when the run has an
NR address) + this run's towns + `CITY_COORDS` – the user's idea: Olomouc and Wrocław are in no other source of The
Old World. Every part of the text is tried, not only comma-separated blocks (newlines, "500 03 Hradec Králové 3"). The same
pass gives the towns' positions (median of up to 9 BCP venues per town, whole database) → `countries.KNOWN_COORDS`,
used after the run's own venues and before `CITY_COORDS` – by the map and by dedupe (without it an NR event in
Leganés merged with a similarly named BCP event in Málaga). Memory: ~4.5 MB peak, events read one by one. Order: (1) the town after a postcode in `POSTCODE_FIRST` countries (continental
Europe – in the US/UK/AU a number before a name is a house number) when it is known ("Rue Toulouse Lautrec, 37000
Tours" → Tours); a Czech postcode 1xx xx is Praha (the address names the district: "120 00 Vinohrady"); Dutch
postcodes end with two letters ("5211 GK 's-Hertogenbosch"); (2) the known town written last, capitalised ("C/
Badajoz 32, Móstoles" → Móstoles; "via prato" is no Prato; "South Perth" beats "Perth"; a town in brackets is the province, never the town:
"Leganes (Madrid)" → Leganes, or nothing when Leganés is unknown – a Madrid there merged the event with a Madrid one); (3) the unknown town after
the postcode ("1815 Montreux" – printed as a town without coordinates); (4) in GB `uk_town`. Trailing lowercase
words, a province code and the country's name are cut off ("85221 Dachau Deutschland", "61121 Pesaro PU"); an all-caps town is title-cased ("ALZIRA").
Links are dropped; a street word ("High Street" – Street is a town in Somerset) and Discord / online / Warhall are no
town. `LOCAL_TOWNS` (English or transliterated names → the local one: Pilsen → Plzeň, Moscow / Moskva → Москва)
applies to every event's town of every source (`countries.local_town` in `generate.address_towns`) – BCP alone had
three Moscows on the map. Online events and events without a known country get no town. Known imperfections: a known town in the venue's
name beats an unknown town after the postcode ("Hotel Melle-Osnabrück, 49324 Melle" → Osnabrück); a province after
the town wins ("Alzira Valencia" → Valencia).


