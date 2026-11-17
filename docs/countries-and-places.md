# Countries and places

**Countries** (`countries.py`): sources write countries inconsistently (ISO2, ISO3, IOC codes, English
or local names: "ES", "España", "POL", "DEN", "Россия"…). Unknown values are guessed from the nearest
event with a known country (≤300 km) and printed by the generator – add them to the alias table.
"Vassal/Tabletop Simulator", "Online" and the country "International" (`ONLINE_COUNTRIES`) mean an online event. A BCP region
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


