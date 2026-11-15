# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Two Python scripts that build an offline tournament-statistics dashboard for any tabletop game:
`crawl.py` downloads events from several tournament sites into SQLite, `generate.py` turns them into
a self-contained folder (`index.html` + JS, opened via `file://`, no server) plus Excel workbooks
in Czech and English. User-facing docs: `README.md` (English) and `README-CZ.md` (Czech) – keep both
in sync when behaviour changes.

## Commands

**The code must run on Python 3.6** (production runs Python 3.6, see `CLAUDE.local.md`): no `:=`, no dict `|`
(use `dict(a, k=v)`), no `date/datetime.fromisoformat` (`common.parse_date`), no `match`, no 3.7+ library
calls. `vermin -t=3.6- --violations *.py sources/*.py` catches most, but not dict unions on values of
unknown type – the real test is a run in production.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # openpyxl (Excel), pypdf (Kill Team Classified list)
.venv/bin/python crawl.py --game underworlds --start 2024-01-01 --end 2026-10-31 [--sources bcp,championshub,shadeglass,newrecruit] [--refresh] [--delay 2]
.venv/bin/python generate.py --game underworlds --start 2024-01-01 --end 2026-10-31 [--sources …] [--out DIR] [--no-excel]
```

Both scripts copy their stdout/stderr to `logs/<script>-<YYYYmmdd-HHMMSS>-<game>.log`
(`common.start_log`), so a background run needs no output redirection – read its log in `logs/`.
Keep any other logs there too.

**Tests:** `python3 tests/run.py [name filter]` – regression tests of the data rules below (the agreed examples:
formats, Classified texts, countries/towns, dedupe incl. the Connecticut case, faction merging, Nemesis decklists,
each source's W/D/L/placings on an in-memory database). Plain `assert` functions `test_*` in `tests/test_*.py`,
no framework, no internet, no `data/` – they run on the production Python 3.6 too. Run them after every rule change;
when the user agrees a new rule or example, add it as a test. The git pre-commit hook `hooks/pre-commit` (on via
`git config core.hooksPath hooks`) runs the tests and the `node --check` of both scripts before every commit. A test fixture must be realistic (e.g. every card
copy has its own code, as in UnderworldsDB). There is no linter. Also verify changes by running `generate.py` (it prints event counts per
source, formats, excluded events and every removed duplicate) and checking syntax of the dashboard
with `node --check template/app.js && node --check template/i18n.js` (`node --check` checks only its first file). To look at a dashboard in a browser, serve
`dashboards/` with `python3 -m http.server`; the browser caches `app.js`/`style.css` aggressively – `generate.write_index` therefore adds `?v=<content hash>` to every script,
stylesheet and `favicon.ico` (one icon for every game, 16–64 px PNGs in an ICO) in `index.html` (a template-only change must be regenerated, not just copied, to reach browsers).

Rules that matter when running the crawler:
- The user requires **at most one API call every 2 s** (`--delay`, shared `common.Client`). Crawls
  of big games take tens of minutes – run them in the background. They are incremental (an event's
  details are re-downloaded only when its `version` changes) and safe to interrupt.
- Two crawlers may run in parallel; the DB connection waits up to 120 s for locks.
- Shadeglass needs the user's token in `secrets/shadeglass.token` (or `SHADEGLASS_TOKEN`); without
  a working token it raises `common.SourceUnavailable` and is skipped with a warning – never fail
  the whole crawl. Never print or log the token.
- BCP army lists (Warhammer Underworlds only) need the user's premium refresh token in
  `secrets/bcp.token` (or `BCP_TOKEN`), exchanged via `POST {API}/oauth/token` (no `/v1`) for an
  access token. Without it, or without premium, the lists are skipped with the warning "decklists
  cannot be downloaded from BCP" – results still download. Never print or log the token. Don't send
  browser-like headers (User-Agent/Origin spoofing) to BCP.

**Production** (see README "Daily update and publishing"): `dashboards.json` (not in git – the user's setup; template
`dashboards.json-example`) lists the public dashboards; `daily.py` crawls the last 7 days with `--refresh`, regenerates into `dashboards/<slug>/`
(deleted first) – only when the fingerprint changed (agreed with the user: `daily.fingerprint` = the game's DB rows
without `fetched_at`, read in batches; WU cards; the KT Classified list without `checked`; all `*.py`, `sources/`,
`template/`; the dashboards.json arguments; state in `data/generated/<slug>.json`, `--force`; `generate.py` itself
always generates). Stored raw data must therefore be deterministic: ChampionsHub returns `event.admins` in any
order, `championshub._stable` sorts them – check a new source with two crawls of the same days. Then `publish.py` uploads changed files (SHA-256 state in `data/published/`) over FTP
(explicit TLS when offered) with lftp, login in `secrets/hosting.json` (never print it). Cron runs `cron/run-daily.sh`
(`git pull` + `daily.py`; not in git, template `cron/run-daily.sh-example`). The user's production machine, paths and
deployment are in `CLAUDE.local.md` (not in git) – never put details of the user's setup into tracked files.

## Architecture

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
groups all editions of a game into one (`base_name`); Shadeglass only has Warhammer Underworlds.

**Database** (`data/tourney.sqlite`, `common.SCHEMA`): `games`, `events`, `event_details` and
`event_extra` (further per-event data, e.g. BCP pairings), all keyed by `(source, id)` and storing the source's original JSON in `raw`, so the generator can change
without re-crawling. A legacy BCP-only `data/bcp.sqlite` is migrated automatically on first open.

**Generator pipeline** (`generate.py`): `load` (all sources → normalised events) → exclusion rules →
`dedupe` across sources → `build` (country normalisation via `countries.py`, faction keys merged
across sources, columnar arrays for size) → writes `data.js` + copies `template/` + Excel. The rules
themselves are in "Data rules" below. **Memory:** production has very little RAM (`CLAUDE.local.md`) – sources read their rows one by one (no `fetchall`; BCP
in batches of 200 events – one cursor open for the whole load read-locked the DB for minutes and a parallel crawler
failed on "database is locked") and `yield` their events: `generate.load` checks each at once and keeps only a
compact copy (format decided there, no description or decklist, results with at most 10 keys – a bigger dict takes
almost twice the memory; Warhammer 40,000 with 300,000 results peaked at 533 MB locally and swapped in production),
the Excel is written with openpyxl `write_only` (a full workbook took ~170 MB) through `generate.StreamingXmlfile` when
lxml is missing (et_xmlfile 1.x – the newest for Python 3.6 – only pretends to stream and built every sheet in memory: 614 MB) and BCP keeps per-game opponents only
for Kill Team; AoS 2016–2026 peaks at ~157 MB locally (40K 2025–2026: ~317 MB) (was 474 MB and swapped for an hour in production). Skip reasons are codes in `SKIP_TEXT`, translated in Excel and
in `template/i18n.js` (`skip`) – a new reason needs all three.

**Nemesis decks** (`wu_nemesis.py`, Warhammer Underworlds only – `applies(game name)`): the card
catalogue (`cards` table) comes from UnderworldsDB's `dbdata.php` (2nd edition on every crawl, 1st
edition `/1.0/` once); sources put a `decklist` ({decks} from a form and/or free `text`) on each
result; `Catalog.parse` recognises it (UDB link codes → card names → deck names/abbreviations) and the
generator builds `data.nemesis` (decks, abbreviations, cards, lists → result index).

**Kill Team Classified** (`kt_classified.py`, Kill Team only – `applies(game name)`; called by `generate.py`,
which therefore needs the internet for Kill Team): the downloads list of Warhammer Community
(`POST /api/search/downloads/` – what the page calls; one call) → the newest "Approved Ops … Tournament
Companion" (by last update) → its PDF, read with pypdf only when the file or its update date changed; the
pages with "CLASSIFIED ROTATION" are kept as upper-case letters only (table cells are split over lines and
sometimes glued: "MANDRAKESNEMESIS CLAW"). A team is Classified when its name in letters is on that page
(covers singular names: "Hernkyn Yaegir"), or its rules (category `team-rules`) were published after the
PDF's update ("+ Future Kill Teams"), or – decided from the data – it was first played after the PDF and
has ≥20 entries (only when the data starts ≥90 days before the PDF). Everything is re-read on each run, so
teams added to the rotation become Classified and rotated-out teams Declassified. Cache with the last list:
`data/kt_classified.json` (used when the site is unreachable). Classified tournaments
(`detect_format`): Declassified when the text allows all teams ("declassified/unclassified/non-classified
… allowed", "Classified and Declassified teams", "not using the classified format", "all teams accepted"),
unless negated right next to it ("NEM lesznek választhatóak (non-classified)" → Classified); Classified when
it says so ("only Classified", "Classified event/format/teams", "Classified" in the name, "formato
clasificado", "TYLKO zespoły Classified"); Italian "classifica" (ranking) and Spanish "clasificados"
(qualified) are ignored; otherwise Declassified when ≥2 players used Declassified teams (one may be a wrongly
entered team – even World Championship qualifiers have one). Formats "Classified"/"Declassified" are only
named in `formats.py`. Sources give per-game opponents (`opp`: BCP pairings, New Recruit reports) and the
generator writes `results.wc/tc/lc` = W/D/L only against Classified teams (`vs_classified`; without
opponents: all games at Classified tournaments, none elsewhere).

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

## Data rules (agreed with the user – keep them unless asked to change)

**Excluded events** (counted per reason in the generator output and the dashboard footer):
- test events: source flag, or a test word in the name (`TEST_NAME`, case-insensitive; digits and underscores separate words): "test", "tester", "testi", "testtt", "Test01", "PS_TEST", Spanish "prueba"/"testeo", "testing" followed by digits or alone ("Testing 123") – not "Contest", "Pruebas", "testujemy format BO2", "Renegade Testing RTT";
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
  organiser may have entered only the final standings) and events whose details are not downloaded
  are kept – but ≥2 players all placed equal are no placings (BCP and ChampionsHub put everyone 1st in an event
  that never started, e.g. the empty second copy of BCP "Thunderworlds Clash! - July", 2026-07-23). E.g. BCP "Not Real" (2018, 8 players, round 1, never ended);
- duplicates – the same event in another source (see below).
Events with hidden placings stay in event counts but have no faction results. Events whose details are not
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

**Duplicates** (`dedupe`, only between different sources): same or neighbouring day, same country,
and either a similar name (word Jaccard ≥0.5 or string ratio ≥0.75, both ignoring generic words – "Warhammer
Underworlds Grand Clash Kraków" vs "… Warszawa" are two events; names made only of generic words are compared
whole), or the
same player count ≥4 with the same city or a ≥60 % identical faction field – never when both places are known
and ≥10 km apart (`SAME_PLACE_KM`; place = BCP venue coordinates, else the town: the median of the BCP venues in
that town, else `countries.CITY_COORDS` – `countries.event_positions`; the user's rule for "Store Championship
Brno" vs "… Praha", whose words alone give Jaccard 0.5; merged duplicates so far are ≤2 km apart). The copy with more
results wins, then more players, then source order. When unsure, prefer one event too many over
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
"Hunter Clade"), then `common.FACTION_ALIASES` for bigger differences (e.g. "Garrek's Blood Reavers", Kill Team "Legionaries" = "Legionary", "Ork Kommandos" = "Kommandos", "The Gellerpox" = "Gellerpox Infected"…, Age of Sigmar "Orruk Warclans - Ironjawz" = "Ironjawz";
plain "Orruk Warclans" stays apart – it could be either; Warhammer 40,000 codex chapters – Ultramarines, Imperial Fists,
Salamanders, Raven Guard, Iron Hands, White Scars, "Space Marines" – = BCP's "Space Marines (Astartes)", chapters with their
own codex stay apart, agreed with the user; BCP's 40K "Slaanesh" of January 2025 = Emperor's Children). BCP uses the parent faction (without one, the name before ": " – AoS 3rd
edition events name the sub-faction, "Kharadron Overlords: Barak-Nar", and the similarity merge joined Barak-Nar into
Barak-Zon), except Warhammer 40,000 (`common.is_40k`), where
the parent is only a group (Imperium, Chaos, "Space Marines (Astartes)" for Dark Angels, "Forces of the Hive Mind") – the
player's own faction counts and a bare group (`bcp.GROUPS_40K`) means no faction; New Recruit strips armies of renown
(" - …") and "[LEGENDS]", for 40K it takes the last part ("Imperium - Adeptus Astartes - Ultramarines"); Shadeglass "Unknown" means
no faction. Check new data for near-duplicate faction names before trusting faction statistics.
What factions are called: BCP's `factionLabel` (Warband, Faction…), overridden per game by
`generate.FACTION_LABEL` (Kill Team → "Team": Týmy / Teams); the dashboard translates it (`factionSingular`,
`factionPlural`, `factionOf` for "Ze statistik týmů vynecháno" in `i18n.js`), the Czech Excel by
`FACTION_LABEL_CS`. The faction tile's title is the plural (Týmy, Warbandy, Frakce).

**Formats**: Age of Sigmar and Warhammer 40,000 (`generate.is_points_game`) formats are the points limit, agreed with the
user: 2000 pts (the standard; 40K also "Strike Force"), 1000 pts (40K also "Incursion"), 1500 pts, otherwise unknown (also
"2k"/"1k", "2000 pt" in names; ChampionsHub `pointsLimit` "OTHER" = unknown; 40K "Onslaught" is also an organiser's name). An AoS event
naming no limit counts as 2000 pts when it has ≥8 players or ≥3 rounds and the source names no other format
(`generate.AOS_DEFAULT_FORMAT`, `is_full_event`; agreed with the user – 56 % were unknown, mostly ordinary 2000 events). Age of Sigmar
**Spearhead** is a separate game (own ready-made armies; BCP has it apart, ChampionsHub and some BCP organisers
enter it as AoS): events with "Spearhead…" in the name are excluded from AoS as `otherGame`
(`generate.OTHER_GAME_BY_GAME`, AoS only); likewise Warhammer 40,000 **Combat Patrol** and **Boarding Actions** (with
Spanish/Italian/French/German names), Age of Sigmar events entered as 40K ("AoS", "Age of Sigmar" in the name) and **Warcry**, **Trench Crusade** and
**The Old World** events ("Old World" in the name, not the shop "Old World Games") are excluded from 40K (agreed with the user). Underworlds Championship and Relic exist only before the 2nd edition (2024-11-16).
"Rivals" as a word is noise in "Rivals decks" and in Spanish "rival" (opponent), "Championship" in
"World/Store/National Championship". ChampionsHub `pointsLimit` ("Nemezis", "2000") is a trusted
hint; Shadeglass `PlayFormat` 6 = Nemesis and 2 = Rivals are trusted, 1 = Championship is probably
the form default and only a fallback. Format statistics exist only when the **whole** dataset has
≥2 known formats; region/period filters never hide them.

**Nemesis** (Warhammer Underworlds, agreed with the user): 2nd edition (since 2024-11-16) = two
Rivals decks from UnderworldsDB's Nemesis list; 1st edition = the warband's own cards + one universal
Rivals deck (a 1st-ed Rivals deck all of whose cards are universal) – so deck pairs are 2nd edition only,
1st-ed combos show "deck + own cards". Same card name = same card, once per deck; a card list is Nemesis
when two decks cover it (ties: the pair whose decks contribute most exclusive cards), fully inside one
deck = Rivals. Statistics use only Nemesis-format events and the same results as faction statistics;
cards are counted only from complete card lists and kept per edition. Unknown format + ≥75 % of players
with a recognised list + ≥90 % of them Nemesis (≥3) → the event is Nemesis. Sources: ChampionsHub
`metadata.deck1/deck2`, Shadeglass `DeckA/DeckB` (GUIDs → `ApiDeck/List`) and `deckUrl`, New Recruit
list `text`, BCP `armyListText`. underworlds-deckers.com (dead) and wunderworlds.club links (unmappable
ids) are not recognised.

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
county / street parts skipped).

**Source coverage** (useful to judge whether numbers make sense): BCP is by far the largest
(e.g. ~1,100 AoS events in Jul–Oct 2026). ChampionsHub is mostly Polish; for Underworlds it has only
events since Dec 2024. Shadeglass is Underworlds only, mostly Poland, 2018–2026 (~900 events) – it is
the only source of 1st-edition history. New Recruit has very few tournaments (AoS 4.0: 25 in total).

## Dashboard behaviour (agreed with the user)

- Language follows the browser (cs – Slovak gets Czech too, agreed with the user –, otherwise English) and light/dark follows the OS – no switchers.
- The sticky header (`.top`: game name, tabs, global filters; `--page`) has a faint tint of the game's colour so games
  are told apart at a glance (agreed with the user: only a slight tint, only the header – the statistics below stay neutral): `app.js` `GAME_TINT` (exact names only,
  not spin-offs) → `html[data-game]` in `style.css` – Underworlds crimson, AoS scarlet, Kill Team orange, 40k slate
  blue, Magic brown-orange of the card back; 10 % (light) / 11 % (dark) over `--bg`.
- Period filter ("Časové období" / "Period", hash `p`): "All", the latest edition (the day the newest edition was
  released, agreed with the user) – Warhammer Underworlds "2. edice" / "2nd Edition" (2024-11-16 = Embergard), Kill Team
  "KT24" (2024-10-05 = Hivestorm), Age of Sigmar "4. edice" / "4th Edition" (2024-07-13), Warhammer 40,000 "11. edice" /
  "11th Edition" (2026-06-20; exact game names, not spin-offs) – (`e2`: that day →
  the newest event; only when the data has events before and since that day – `generate.EDITIONS` / `edition_start`
  → `meta.edition`, `meta.editionNumber` (translated `editionN`, English ordinal) or `meta.editionName` (a fixed
  name such as KT24); then it is the **default** and "All" is hash `p=all`; winners &
  losers is hidden under it), the newest calendar year (only when the
  data spans ≥2 years), last 1 / 3 / 6 months rolling back from the newest
  event in the data (`LATEST`; not calendar months and not from today: newest event 9 Oct → "last month" =
  10 Sep – 9 Oct; `monthsBack` + `dayAfter`, events filtered by date, charts show every month the period
  touches, "N months"/"avg per month" use exactly N), across years (each only when shorter than the whole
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
- Region drill-down and the period filter apply to everything; they must not make panels disappear.
- Panel titles that link to a tab end with an arrow drawn as an SVG mask (`.panel[data-goto] .led::after`), not the
  "↗" glyph: the glyph's height depends on the fallback font, and Safari (Mac, iPad) drew it high.
- Stacked monthly bars (formats, GT, continents) separate their parts with a panel-coloured border of 2 / 1 / 0 px
  by the bar width (`stackBorder`, `fitStackBorders`, again on slider zoom and resize): with 100+ months the 2 px
  borders covered the narrow bars completely and the chart looked empty on an iPad.
- Chart legends are at the top right in every chart (agreed with the user: uniform with the line charts, and better
  beside a table). They wrap on phones: `app.js` `legendRoom` estimates the legend rows and moves the grid
  down (also on resize) – a fixed `grid.top` let the second row cover the chart (continents, formats, GT, podium).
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
  (`minFor`; ties included); the slider keeps the user's value and a note says "(automaticky sníženo na N …)".
- The faction tile toggles on click; the default is the most successful faction (highest win rate
  among factions with at least the minimum number of players), the alternative the most played one.
- The countries tile is not a switch (agreed with the user after trying one): two lines – the country with the most
  events, below it the most events per million inhabitants (`countries.POPULATION`, 2024 estimates, written as the
  4th item of `data.countries`; only countries with ≥1 million – `POP_MIN`, San Marino would win with one event –
  and enough events in the period, agreed with the user: `meta.capitaMin` = [periods shorter than 3 months, from
  3 months on] = [5, 10], Warhammer Underworlds [2, 5]; 4 small events in Costa Rica had topped Kill Team's last month).
  The world / continent map has the same choice as a switch above it ("Počet turnajů | Na milion obyvatel",
  `#ev-map-mode`, `state.mapPerCapita`, bins `PC_BINS` < 0,2 … 10+; hidden when a country is selected; smaller
  countries stay uncoloured, their tooltip says why).
- Header shows source abbreviations (`short`, e.g. "BCP+CH+SG+NR"); full names on hover and in the
  footer, the event list and Excel.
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
- Events tab: a world map (between "events per month" and the continent split; phones: legend below, the whole
  world centred between the top and the legend – `mapMid`, recomputed on resize/expand) – a heat map of event
  counts per country (`template/world.js`, Natural Earth 1:50m simplified, keyed by ISO2; regenerate it
  only if a country is missing), sequential blue in bins, click = drill to that country, a continent /
  country zooms in; online events are only counted in the note. With a country selected it becomes a town
  map: a `geo` component + scatter, circle area ∝ events, colour in the same bins, showing the box of the
  country's main polygon group + 8 % via `boundingCoords` (`fitBox`), so it fills a
  tall phone map as well as a wide one. Groups (`countryClusters`): polygons < 3° apart belong together (Jutland +
  Zealand with Copenhagen, New Zealand, the Philippines, Japan with Okinawa); the main group has the most events
  (Malaysia: the peninsula, not Borneo), other groups with events get framed insets (`geo` of their own map, max 3),
  and the Canaries, Alaska and Hawaii always do (`ALWAYS_INSET`, agreed with the user) – wide maps: frames shaped
  like the inset stacked from the bottom left, legend on the right; tall maps: a row at the top. Proportions: `aspectScale` = cos(latitude) and `layoutSize` in px
  computed from the chart size (four edges would stretch the map) – the map is re-rendered on resize/expand. Towns are `data.places` ([name, lat, lon]) + `events.place`
  (index or -1), built by `countries.places`: key = country + normalised town name, position = median of
  the BCP venue coordinates of that town, else `countries.CITY_COORDS` (add towns the generator prints as
  missing – except ambiguous names: ChampionsHub "PL Brzozówka" (address "Owocowa 95") is one of several Polish
  villages, it stays without coordinates – agreed with the user, do not offer it again); a "town" that is a region (`countries.NOT_TOWNS`: Shadeglass "Connecticut") or the event's own country
  (ChampionsHub "Polska") is no town – no made-up position; events with coordinates but no town take the nearest town ≤30 km, others are counted in the note.
  Zoom buttons + / − in the map's top right corner (`.map-zoom`, like Google Maps; ×1.5 around the current centre,
  not below zoom 1 = the map as first drawn; a tall map's inset row leaves room for them; the main map's circles
  have z 2, under the inset frames); on touch screens also pinch with two fingers (`roam: true`, same `scaleLimit`) – a plain
  mouse wheel is stopped in the capture phase on `#ev-map` before ECharts gets it, so it still scrolls the page; with Ctrl / Cmd
  (and a Mac trackpad pinch = wheel + Ctrl) it zooms the map and `preventDefault` stops the browser's page zoom; the map note
  says so (`mapWheelZoom`) only without a touch screen (`maxTouchPoints`, `any-pointer: coarse`), naming only this platform's key
  ("Cmd ⌘" on a Mac, else "Ctrl"). A ↕ button in the map's LED title (`.led-btn`, LED colour) stretches the map to the window height minus
  the sticky header and ~140 px (`sizeMap`, kept on window resize), scrolls the panel to the top; again = back.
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
- Kill Team: the same switch as Všechny / Classified / Declassified (`meta.legalKind` = "classified",
  `data.factionLegal` from kt_classified). Under Classified, wins/draws/losses/win rate of Classified teams
  count only games against Classified teams (`R.wc/tc/lc`, also the win-rate-over-time chart); entries,
  percentile, 1st places and podiums use all events. Declassified and All count every game. Events tab:
  "Turnaje podle formátu" shows Classified / Declassified / Unknown.
- "Deck combination" (Kombinace decků), never "deck pair" (Dvojice decků), in all user-facing text.
- Nemesis tab (after the warband tab) and two extra tiles (most played deck / deck combination, deck
  abbreviations, full names on hover) exist only when `data.nemesis` exists; with 8 tiles the row is
  4 + 4 (2 per row on phones). Clicking a warband or deck in a Nemesis table filters all Nemesis tables
  (chips remove it); tables show the top 12, sorted by players or by win rate (min players slider);
  warband + decks and deck combinations also show wins, draws, losses and podiums, one table per row.
  Phones: warband + decks shows the decks as abbreviations ("BA+RF", `decksAbbrCell`, full names on hover);
  links in tables stay `inline` with vertical padding as the tap area – an inline-block second deck vanished whole
  into "…" instead of being cut ("Countdown to Catacl…").
- Counts in text use `plural()` ("348 turnajů", "3 turnaje", "4 měsíce").

## Conventions

- Code identifiers and comments in English; user-facing text in both Czech and English.
- Console output of the scripts is English; the dashboard and Excel are bilingual.
