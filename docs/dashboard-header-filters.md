# Dashboard: header, filters, periods (agreed with the user)

- Language follows the browser (cs – Slovak gets Czech too, agreed with the user –, otherwise English) and light/dark follows the OS – no switchers.
- Light theme (user, 2026-12-04): the LED displays (panel heads with their arrow and button, the promo strip) are not
  black but pale cyan with dark digits.
- The game's name (`#title`) and the subtitle (`#subtitle`: "start – end · BCP+CH", all sources in its tooltip) are
  the same in every language: `generate.fill_header` writes them into `index.html` (for crawlers), `app.js` does not.
- The static texts of `index.html` (`data-i18n`, `data-i18n-ph`, the factions tab with `data-i18n-faction` = the
  game's `meta.factionLabel`, translated through `factionPlural`) are written in English by
  `generate.fill_texts` (from `STR.en` of `i18n.js`, `generate.english_texts`); `I18N.apply` switches them to Czech when
  it opens. `i18n.js` is loaded in `<head>` and an inline `I18N.apply()` follows the page body, before the big scripts:
  loaded after them (ECharts, data), the tabs row flashed in English while the browser waited for them; as the first
  script at the end of `<body>` it still flashed briefly while `i18n.js` itself was loading.
- The sticky header (`.top`: game name, tabs, global filters; `--page`) has a faint tint of the game's colour so games
  are told apart at a glance (agreed with the user: only a slight tint, only the header – the statistics below stay neutral): `app.js` `GAME_TINT` (exact names only,
  not spin-offs) → `html[data-game]` in `style.css` – Underworlds crimson, AoS scarlet, Kill Team orange, 40k slate
  blue, Magic brown-orange of the card back, Spearhead dark red, Warcry purple, Blood Bowl pitch green, Horus Heresy
  gold, Middle-earth emerald, The Old World indigo (agreed with the user); 10 % (light) / 11 % (dark) over `--bg`.
- Period filter ("Časové období" / "Period", hash `p`): "All", the latest edition (the day the newest edition was
  released, agreed with the user) – Warhammer Underworlds "2. edice" / "2nd Edition" (2024-11-16 = Embergard), Kill Team
  "KT24" (2024-10-05 = Hivestorm), Age of Sigmar "4. edice" / "4th Edition" (2024-07-13), Warhammer 40,000 "11. edice" /
  "11th Edition" (2026-06-20; exact game names, not spin-offs), Warcry "2. edice" / "2nd Edition" (2022-08-06 = Heart of Ghur), Blood Bowl "Third Season" (2025-11-15 = Third Season Edition), Horus Heresy "3. edice" / "3rd Edition" (2025-07-26 = Saturnine), Middle-earth "2. edice" / "2nd Edition" (2024-12-14 = War of the Rohirrim) – (`e2`: that day →
  the newest event; only when the data has events before and since that day – `generate.EDITIONS` / `edition_start`
  → `meta.edition`, `meta.editionNumber` (translated `editionN`, English ordinal) or `meta.editionName` (a fixed
  name such as KT24); then it is the **default** and "All" is hash `p=all`; winners &
  losers is hidden under it), the newest calendar year (only when the
  data spans ≥2 years), last 1 / 3 / 6 months rolling back from the newest
  event in the data (`LATEST`; not calendar months and not from today: newest event 9 Oct → "last month" =
  10 Sep – 9 Oct; `monthsBack` + `dayAfter`, events filtered by date, charts show every month the period
  touches, "N months"/"avg per month" use exactly N; only where Games Workshop changes the meta often –
  quarterly balance updates: 40K, AoS, Spearhead, Kill Team, Underworlds; The Old World only 3 and 6 months (updates
  about twice a year), none for Warcry, Blood Bowl, Horus Heresy, Middle-earth – `generate.ROLLING_MONTHS` → `meta.rolling`,
  agreed with the user; Underworlds also by its newest news, `wu_news.py` → `meta.newsDate`: last 1 / 3 / 6 months
  only when the news is less than 3 / 6 / 12 months before `LATEST`, `NEWS_MONTHS` in `app.js`, agreed with the user), across years (each only when shorter than the whole
  data; short labels "1 měsíc / 3 měsíce" – "3m" was tried
  and wraps just as badly at 360 px), then an "Older" drop-down with the remaining years (newest
  first) showing the selected one. The 3-month moving average is computed over the whole period, so
  the first month of a filtered period still uses the previous months. Hover texts (`periodHint`, from `periodRange`):
  the edition button "Data z aktuální 2. edice, od 16. 11. 2024", the last 1 / 3 / 6 months "Klouzavé období zpět
  od nejnovějšího turnaje: 1. 8. 2026 – 31. 10. 2026" (also in the phones' "Jiné" menu).
- Counts per month (Overview "events per month", Events tab events per month, Players tab attendance per month;
  `lineChart` option `closedOnly`) leave out `OPEN_MONTH` – the newest month when the data ends (`meta.end`, the
  generation day or today, the earliest) before its last day: a third of a month looked like a sudden drop. The
  LED totals still count it; not cut when fewer than 2 months would remain ("last month" = two partial months).
  Averages per month (avg players, faction share, win rate) and the stacked bar charts keep it.
- "avg per month" on the Events tile (`periodMonthsElapsed`) counts `OPEN_MONTH` only by its elapsed fraction
  (`OPEN_FRACTION` = day of `DATA_END` / days in the month, 13 Dec → 13/31; 0 when `DATA_END` is still in the month
  before), so the average no longer drops on the 1st and climbs back up during the month (agreed with the user,
  2026-12-13). "N months" stays a whole number; a rolling period is still exactly N.
- Region drill-down and the period filter apply to everything; they must not make panels disappear.

- Header filters (region, periods, switches) stay in one row when they fit (macOS window); when they do not
  (tablets, a long region path – `app.js` `fitFilters` measures it on render and resize, above 640 px) `.top.stacked`
  puts the region with the switches on the right and the periods below: three rows with a 28 px gap made the
  sticky header take half of an iPad screen. Before that, `.top.switches-up` is tried (iPad landscape, agreed with the
  user): the switches move beside the tabs (`#tabs-row`; the element itself is moved, back on every fit) and the region
  with the periods share one row – kept only when the tabs do not scroll and both rows stay single. When the title, dates and Excel do not fit in one row (iPad portrait; `fitFilters`, above
  640 px; agreed with the user): `.top.title-stacked` puts the sources in small print below the dates, still beside the
  title with Excel on the right; only when that does not fit either, `.title-wrap` gives the title its own row. When the
  periods still take two rows, "last 6 months" moves into the "Older" drop-down (`foldPeriods`, short label "6 měsíců" –
  a select is as wide as its longest item). The region has equal padding above and below so it lines up with the switches. Phones (≤640 px) always use that arrangement, with a compact header
  (it took more than half of the screen): title on its own line (28 px), dates with the sources in small print
  below and Excel beside them; the switches without "Pouze"/"only" ("Nemesis", "Classified", "Velké" / "GT"); only three period
  buttons – the edition (2. edice / "2nd Ed." / KT24; without an edition "Vše"/"All" instead), the newest year,
  3 months – and an "Jiné"/"Other" menu with the rest (`PHONE_PERIODS`, CSS `.wide`/`.older`/`.other`; own buttons
  `.other-btn` + `.other-menu`, 16 px items ≥44 px high, closes on a tap elsewhere / Escape – not a <select>: its list was
  tiny in a narrow desktop window and iOS zooms the page into a select with text under 16 px);
  no "Časové období:" label. Checked at 360 and 412 px in both languages: periods in one row.
- Touch targets on phones (≤640 px): period pills, selects, switches and chips ≥36 px high, invisible padding around crumb / Nemesis table links and sliders.
  Tabs on phones (≤600 px) wrap onto two rows as bordered buttons (no horizontal scrolling – the last tab
  used to be off screen and unreachable).
- A global "<format> only" switch (`meta.onlyFormat`: Underworlds "Pouze Nemesis", Kill Team "Pouze
  Classified", Age of Sigmar and Warhammer 40,000 "Pouze 2000 pts"; off by default, hash `n=1`) placed after the period buttons with a gap; when on,
  `regionEvents` keeps only events of that format, so it applies to everything like the period filter.
- Grand Tournament = ≥16 players (`players`, else results) and ≥4 rounds played (`generate.rounds_known`: most
  games of one player or BCP `rounds_hint`; unknown rounds = not a GT) → `events.gt`. Czech calls it "velký turnaj", English keeps
  "Grand Tournament" (agreed with the user). A global "Pouze velké turnaje" / "Grand Tournaments only" switch (phones
  "Velké" / "GT", hash `g=1`, combinable with the format switch) filters `regionEvents`; the Events tab has a "Velké
  turnaje" / "Grand Tournaments" panel (rows "Velké turnaje" / "GT" and other: table + monthly stacked bars; phone
  title "Velké turnaje" / "GT") after the format panel, and the event list a "Velký" / "GT" column.
- Minimum entries (factions slider, overview top table, faction tile): when fewer than 5 factions
  (`AUTO_MIN_FACTIONS`) reach the slider value, the minimum used is lowered to the 5th-highest entry count
  (`minFor`; ties included). The "most successful" rankings (Overview top table, faction tile – `minFor(list, true)`) also
  need `MIN_SHARE` = 0.25 % of all faction entries in the selection (agreed with the user, for every game: rarely played
  factions with a lucky win rate led the ranking); the slider value is the lower bound, the 5-factions rule still caps
  the minimum, the Factions tab keeps only the slider. The slider keeps the user's value and a note says "(automaticky sníženo na N …)".

- Other dashboards: a round button with a chevron beside the game's name (`#switch-dash`, hidden without
  `window.TOURNEY_LINKS`) opens a menu in the style of the phones' "Other" periods menu (closes on a click elsewhere or
  Escape); on phones it stays beside the title, the dates and Excel go to the next row. Data and the local / web
  difference: `docs/production.md`.
- Header shows source abbreviations (`short`, e.g. "BCP+CH+SG+NR"); full names on hover and in the
  footer, the event list and Excel.

