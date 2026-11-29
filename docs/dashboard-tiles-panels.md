# Dashboard: tiles, panels, tabs (agreed with the user)

- Panel titles that link to a tab end with an arrow drawn as an SVG mask (`.panel[data-goto] .led::after`), not the
  "↗" glyph: the glyph's height depends on the fallback font, and Safari (Mac, iPad) drew it high.
- The monthly average players per event ("Ø hráčů na turnaj", Overview and Players tab) is drawn only for months
  with at least 5 events that have a player count (`AVG_MIN_EVENTS_PER_MONTH` in `app.js`; for the games with very
  few events every month with an event, `meta.avgMinEvents`, `generate.FEW_EVENTS` – Warcry, Blood Bowl, agreed with the user); other months are gaps.
  Without it, a month with 1–2 big events (e.g. March 2016 in 40K: 2 events, average 46) made a spike at the start.
- Format panels list the formats by their number of events in the current region/period, most first, unknown last
  (table, legend and stack from the bottom; agreed with the user 2026-11-29); a format keeps its colour (by its index
  in `data.formats`), so colours do not move with the order.
- Stacked monthly bars (formats, GT, continents) separate their parts with a panel-coloured border of 2 / 1 / 0 px
  by the bar width (`stackBorder`, `fitStackBorders`, again on slider zoom and resize): with 100+ months the 2 px
  borders covered the narrow bars completely and the chart looked empty on an iPad.
- Chart legends are at the top right in every chart (agreed with the user: uniform with the line charts, and better
  beside a table). They wrap on phones: `app.js` `legendRoom` estimates the legend rows and moves the grid
  down (also on resize) – a fixed `grid.top` let the second row cover the chart (continents, formats, GT, podium).

- The faction tile toggles on click; the default is the most successful faction (highest win rate
  among factions with at least the minimum number of players and 0.25 % of all entries – `minFor(…, true)`), the alternative the most played one.
- The countries tile is not a switch (agreed with the user after trying one): two lines – the country with the most
  events, below it the most events per million inhabitants (`countries.POPULATION`, 2024 estimates, written as the
  4th item of `data.countries`; only countries with ≥1 million – `POP_MIN`, San Marino would win with one event –
  and enough events in the period, agreed with the user: `meta.capitaMin` = [periods shorter than 3 months, from
  3 months on] = [5, 10], Warhammer Underworlds [2, 5]; 4 small events in Costa Rica had topped Kill Team's last month).
  The world / continent map has the same choice as a switch above it ("Počet turnajů | Na milion obyvatel",
  `#ev-map-mode`, `state.mapPerCapita`, bins `PC_BINS` < 0,2 … 10+; hidden when a country is selected; smaller
  countries stay uncoloured, their tooltip says why).

- Tile colours are all different (Events blue, Players green, Avg orange, Countries purple, factions red, Sources
  grey = `--other` – its donut is colourful, Top deck cyan = `--accent`, Combination gold): the user did not want
  visible patterns (the same colour twice in one column of the 4 + 4 grid looked odd).
- The Sources tile (mini donut, share of events per source in the current view) exists when the
  complete data has ≥2 sources; sources without events in the view are left out of its legend and count, a share that rounds to 0 % shows as "< 1 %". Tiles: 6 per row on wide screens,
  3 + 3 below 1440 px, 2 per row on phones. On phones (≤640 px) the Events tile drops its "Total:" label,
  tiles with a `shortName` show it instead of the full name (`tile…Short` in `i18n.js`: Hráči, Ø hráčů,
  Top deck, Kombo / Players, Avg size, Top deck, Combo), the faction tile says "nejlepší:/nejvíc:"
  ("best:/top:", `mostSuccessfulShort`/`mostPlayedShort`; CSS `.long`/`.short`) and values are slightly smaller with narrow thousands separators (`.ts`), so every tile
  title stays on one line (checked at 360 px in both languages). Wider screens (iPad portrait, 4 tiles per row) fit each tile by
  measuring (`fitTiles`, on render and resize): a value that does not fit beside the name first drops "Celkem:"
  (`.tile.tight`), then the tile looks as on phones – short name, 19 px value, smaller padding (`.tile.tighter`).
  `fitTiles` also lets the text of the faction tile and the deck combination tile (Kombo) wrap onto as many lines as
  fit into the empty space a taller tile in its row leaves (phones, 4 + 4 – `tile(…, { wrap })`, `.sub.wrap`,
  `--lines`; the share on the right stays on the first line); the tile never gets taller, a row without empty
  space (wide screens) keeps one line with an ellipsis.
- Panel titles (LED) on phones: a `<key>Short` text in `i18n.js` replaces the title (`I18N.setText`, CSS
  `.led .long/.short`): Turnaje, Ø hráčů, Top {factions}, Podle formátu, Turnaje, Účasti,
  Úspěšnost, Pódium, Warb. + decky, Kombinace, Decky (en: Events, Avg players, Top {factions}, By format,
  Events, Players, Performance, Podium, Warb. + decks, Combinations, Decks). The right-hand part is
  shortened too ("min 10", only the count without the region / "výskytů"), the overview region label is
  hidden (it is in the breadcrumb) and a selected faction's name wraps. Totals next to "per month" titles
  read "Celkem: 3 070" / "Total: 3,070" (phones "Σ 3 070", `totalLed`) – a bare number looked like a
  monthly value. Up to 1200 px (phones and two panels side by side) titles are 16 px / spacing 2 px; that
  rule must stay after the base `.led` rule. Every title fits at 360, 1001, 1101, 1201 and 1440 px in
  both languages – re-check when adding a panel or a long title.

- Factions tab: the scatter chart (narrower than 600 px: axis labels inside equal 6 px margins on both sides
  (`containLabel`), "50 %" inside above the line, point labels on the left from the middle on) above the table (table columns include wins, draws, losses, 1st places,
  podium = 1st–3rd); below the faction detail a Podium panel (stacked bars 1st/2nd/3rd for the 15 factions
  with most podiums + table with the podium rate = podiums / entries with a placing).
- Factions tab, after the Podium panel: "Vzestupy a pády" / "Winners & losers" (phone title Trendy / Trends) –
  two tables (top 10 improvement, top 10 decline) of the win-rate change in percentage points against the
  same-length period just before (`prevRange`: year → previous year, last N months → the N months before;
  "All" and the oldest year → the panel is hidden – the user's explicit exception to "filters must not
  make panels disappear"). Agreed with the user: a faction needs at least the slider's minimum entries
  in each of the two periods (own slider in the panel, `state.trendMin`; default `meta.trendMin` = 3 for Underworlds,
  10 otherwise – set in `generate.py`); region, format/GT switches and the legality switch apply as in the faction
  table. The change column comes right after the name and names wrap on phones (`.g-trend`).
- Warhammer Underworlds only: an All / Tournament legal / Legacy switch on the Factions tab (hash `l`),
  from `data.factionLegal` (`wu_nemesis.LEGAL_WARBANDS` / `LEGACY_WARBANDS`, OP format rules of Feb 2026
  = UnderworldsDB `data-warbandOPLegal`); today's legality applies to the whole period, unknown names
  only under "All".

- Counts in text use `plural()` ("348 turnajů", "3 turnaje", "4 měsíce").

