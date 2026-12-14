# Architecture

**Sources** (`sources/`): one module per site, each exposing a `SOURCE` object with
`key/label/short`, `list_games(client)`, `crawl(db, client, game, start, end, refresh)` and
`load(db, game, start, end)`. `load` converts the source's raw JSON into the **normalised event dict**
documented in `sources/__init__.py` (name, date, country, players, league/test flags, format hints,
`results: [{fkey, fname, placing, field, w, t, l}]`). Everything after that is source-independent.
To add a source: write the module and append it to `SOURCES` (the order is also the tie-breaker
when de-duplicating). Per-event downloads loop over `common.progress` (estimated time, a commit and a progress
line every 10 events).

**Game resolution** (`sources.resolve`): the user's approximate game name (`common.find_game`:
exact → acronym/nicknames → substring → words → fuzzy) is matched in the first source that knows
it; that name becomes canonical and the other sources must match it **without** the fuzzy step
(otherwise "Old World" matched "Underworlds"). Each source caches its catalogue in the `games`
table. Source specifics: ChampionsHub's game list is scraped from its web-app JS bundle; New Recruit
groups all editions of a game into one (`base_name`); Shadeglass only has Warhammer Underworlds. T³ is
scraped from HTML (`www.tabletoptournaments.net`, the English site – the German `.de` site lists only German
events): its game list from the overview's game select (built-in fallback), events from the paged list of past
events (sorted by end date; the row's date is the END date, the real start comes from the Overview page), and per
finished event the Overview page first, then Results and Information/Rules only when their tabs are active. Every
request sends `Accept-Language: en` (`t3.HEADERS`): without it the lists of countries (`/de/overview…`) come in the
country's language with local dates ("Vergangene …-Turniere", "27.02.27"). Its
game names differ from BCP's ("Warhammer 40K: Kill Team"); T³ is the last source, so it never names a game another
source knows, and it is matched by the canonical name (test `test_t3_games_join_the_dashboards_of_other_sources`).

**Other dashboards** (`links.py`): every dashboard folder gets `about.json` and `dashboards.js` (list for the drop-down beside the
title, see `docs/production.md`); `publish.py` replaces `dashboards.js` with the web version when uploading.

**Database** (`data/tourney.sqlite`, `common.SCHEMA`): `games`, `events`, `event_details` and
`event_extra` (further per-event data, e.g. BCP pairings, decklists, player packs of GW events), all keyed by `(source, id)` and storing the source's original JSON in `raw`, so the generator can change
without re-crawling. `kt_rotations` is not source data: the Kill Team teams that rotated out (Declassified) and since
when, recorded by `games/kt_classified.py` when a team drops off a new Approved Ops list (see `docs/kill-team.md`).
`rulespacks` keeps the "Event essentials" section of the Worlds rulespacks per game and year (`games/gw_worlds.py`,
see `docs/formats.md`). A legacy BCP-only `data/bcp.sqlite` is migrated automatically on first open.

**Generator pipeline** (`generate.py`): `load` (all sources → normalised events) → exclusion rules →
`dedupe` across sources → `build` (country normalisation via `countries.py`, faction keys merged
across sources, columnar arrays for size) → writes `data.js` + copies `template/` + Excel. The rules
themselves are in "Data rules" below. **Memory:** the code was designed for a 256 MB server and stays frugal – sources read their rows one by one (no `fetchall`; BCP
in batches of 200 events – one cursor open for the whole load read-locked the DB for minutes and a parallel crawler
failed on "database is locked") and `yield` their events: `generate.load` checks each at once and keeps only a
compact copy (format decided there, no description or decklist, results with at most 10 keys – a bigger dict takes
almost twice the memory; Warhammer 40,000 with 300,000 results peaked at 533 MB locally and swapped in production),
the Excel is written with openpyxl `write_only` (a full workbook took ~170 MB) through `generate.StreamingXmlfile` when
lxml is missing (et_xmlfile 1.x – the newest for Python 3.6 – only pretends to stream and built every sheet in memory: 614 MB) and BCP keeps per-game opponents only
for Kill Team; a sheet holds 1,048,576 rows, so `excel_first_event` leaves the oldest whole days out of the whole
workbook (all sheets) when the results or events do not fit – the dashboard data is not cut; AoS 2016–2026 peaks at ~157 MB locally (40K 2025–2026: ~317 MB) (was 474 MB and swapped for an hour in production). Skip reasons are codes in `SKIP_TEXT`, translated in Excel and
in `template/i18n.js` (`skip`) – a new reason needs all three.


**Formats** (`formats.py`): per-game regexes with language variants, `noise` patterns removed first,
`bare`/`until` options. Detection order: source format field (`format_hint`) → name → explicit
mention in description ("Format: X", "formato X", "X format"; two formats joined by "and" count as
both → unknown) → bare mention (only formats whose name is not an ordinary word) → `format_fallback`.

**Dashboard** (`template/`): `app.js` does all aggregation client-side from `window.TOURNEY_DATA`
(region drill-down world → continent → country, period filter, format panels), using ECharts (vendored,
offline). All UI text lives in `i18n.js` (cs/en, chosen from the browser language, Slovak → Czech, English default;
use `plural()` for counts). Colours are CSS variables with separate light/dark values following the
OS setting; chart colours were validated for colour-blind contrast – continents use a fixed stack
order (`CONT_ORDER`) so neighbouring colours stay distinguishable.

