# Tourney stats

**An offline statistics dashboard for tournaments of any tabletop game, built from several tournament sites.**

[![Python 3.11](https://img.shields.io/badge/python-3.11-blue?logo=python&logoColor=white)](https://www.python.org/)
[![SQLite](https://img.shields.io/badge/database-SQLite-003B57?logo=sqlite)](https://www.sqlite.org/)
[![Apache ECharts](https://img.shields.io/badge/charts-Apache%20ECharts-AA344D?logo=apacheecharts)](https://echarts.apache.org/)
[![Languages: EN | CS](https://img.shields.io/badge/languages-EN%20%7C%20CS-lightgrey)](#languages-and-appearance)
[![License: WTFPL](https://img.shields.io/badge/license-WTFPL-brightgreen)](http://www.wtfpl.net/)

*Česká verze: [README-CZ.md](README-CZ.md)*

![Kill Team dashboard, Overview tab](docs/img/overview-en.png)

Tourney stats downloads tournament results from **Best Coast Pairings** (BCP), **ChampionsHub** (CH),
**New Recruit** (NR), **T³ TableTop Tournaments** (T3) and, for Warhammer Underworlds, **Shadeglass** (SG), merges
them into one dataset
and turns it into a dashboard: events per month, attendance and how factions (warbands, armies, teams…)
perform, all with drill-down World → continent → country. The output is a folder with `index.html`
that works without internet access or a web server, plus Excel workbooks in English and Czech.

## Contents

- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [Using the dashboard](#using-the-dashboard)
- [Landing page](#landing-page)
- [How the statistics are calculated](#how-the-statistics-are-calculated)
- [Game formats](#game-formats)
- [Game-specific features](#game-specific-features)
- [Data sources](#data-sources)
- [Daily update and publishing](#daily-update-and-publishing)
- [How it works](#how-it-works)
- [Testing](#testing)
- [Troubleshooting](#troubleshooting)
- [Disclaimer](#disclaimer)
- [License](#license)
- [Credits](#credits)

## Features

- **Any game** known to at least one source; the name does not have to be exact (`40k`, `aos`, `kill team`, `underworlds`, `whu`…).
- **Several sources merged**: the same tournament published on two sites is counted once.
- **Clean data**: test events, placeholders, leagues, events that never took place and other games entered by mistake are left out – the footer says how many and why.
- **Region drill-down** World → continent → country, with a world heat map and a town map of each country.
- **Period filter**: the current edition of the game, the newest year, the last 1 / 3 / 6 months, older years.
- **Faction statistics**: entries, win rate, percentile, wins / draws / losses, 1st places, podiums, winners & losers between periods.
- **Format detection** from source fields, event names and descriptions in many languages (Nemesis, Rivals, 2000 pts, Classified…).
- **Kill Team**: Classified / Declassified teams and tournaments, following the official rotation automatically.
- **Warhammer Underworlds**: Nemesis decklists recognised (decks, deck combinations, cards), tournament-legal / Legacy warbands.
- **Grand Tournaments only** switch (at least 16 players and 4 rounds).
- **Fully offline output**: one folder, opened via `file://`, which can be copied or sent to anyone.
- **Excel workbooks** in English and Czech.
- **English and Czech** dashboard, **light and dark mode**, usable on phones and tablets.
- **Incremental crawler**: polite (one API call every 2 s), safe to interrupt, re-downloads only changed events.
- **Daily update** with upload of the changed files over FTP; light enough for a small home server.

## Requirements

- **Python 3.11** (the version of the supplied [Docker image](#running-in-docker)). The crawler uses only the
  standard library. Older versions down to 3.6 worked so far (on 3.6 install `openpyxl` 3.1.3 and `pypdf` 3.17.4, the
  last versions that support it) but are no longer tested or guaranteed.
- [`openpyxl`](https://openpyxl.readthedocs.io/) for the Excel export (`requirements.txt`).
- [`pypdf`](https://pypdf.readthedocs.io/) for the Kill Team Classified list (`requirements.txt`).
- Internet access for crawling, and for generating Kill Team dashboards (the Classified list).
- Optional access tokens: Shadeglass (without it the source is skipped) and a BCP premium account (Warhammer
  Underworlds decklists) – see [Access tokens](#access-tokens).
- Any modern browser to open the dashboard.

## Installation

```bash
git clone https://github.com/honzaskypala/tourney-stats.git
cd tourney-stats
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Quick start

1. **Download the data** into `data/tourney.sqlite`. The game is looked up in every source; sources that
   do not have it are skipped.

   ```bash
   .venv/bin/python crawl.py --game underworlds --start 2025-01-01 --end 2026-10-31
   ```

2. **Generate the dashboard** into `dashboards/<game>_<from>_<to>/`.

   ```bash
   .venv/bin/python generate.py --game underworlds --start 2025-01-01 --end 2026-10-31
   ```

3. **Open `index.html`** in the generated folder by double-clicking it. The whole folder can be copied or sent
   to someone else.

Both scripts also write everything they print to a log in `logs/` (`crawl-<date-time>-<game>.log`,
`generate-<date-time>-<game>.log`), so a long crawl can be checked later.

> [!TIP]
> The crawler is **incremental**: the next run re-downloads only the events that have changed in the source.
> Interrupting it (Ctrl+C) breaks nothing; the next run picks up where it stopped. Run time ≈ number of
> events × 2 s (e.g. 700 events ≈ 25 min). For big games (40k, AoS) this can take hours, so it is worth
> downloading in shorter periods.

## Configuration

### Command-line parameters

| Parameter | Script | Meaning | Default |
|---|---|---|---|
| `--game` | both | Game name. It does not have to be exact: `40k`, `aos`, `kill team`, `"Warhammer Underworlds"`, `warhammer-underworlds`, `WarhammerUnderworlds`, `underworlds`, `whu`… If the name is ambiguous, the script lists the candidates. | required |
| `--start` | both | First day as `YYYY-MM-DD` (alias `--startDate`). | required |
| `--end` | both | Last day as `YYYY-MM-DD` (alias `--endDate`). | today |
| `--sources` | both | Comma-separated sources to use. | `bcp,championshub,shadeglass,newrecruit,t3` |
| `--db` | both | Path to the database. | `data/tourney.sqlite` |
| `--delay` | crawl | Seconds between API calls. | `2` |
| `--refresh` | crawl | Re-download the results of all events, including unchanged ones. | off |
| `--out` | generate | Output folder. | `dashboards/<game>_<from>_<to>/` |
| `--no-excel` | generate | Do not create the Excel workbooks. | off |

### Access tokens

Tokens are stored in `secrets/`, which is not committed. Without the Shadeglass token the whole source is skipped;
without the BCP token only the decklists are missing.

**Shadeglass** returns no events to its API without logging in (the website shows the last 30 days), so the
crawler uses your token:

1. log in at https://shadeglass.eu in your browser,
2. open the developer console on that page (Chrome: `Cmd+Option+J`) and run
   `copy(JSON.parse(localStorage.getItem('ngStorage-currentUser')).token)` – the token is copied to the clipboard,
3. save it: `pbpaste > secrets/shadeglass.token` (the `SHADEGLASS_TOKEN` environment variable works too).

The token is valid for 7 days. To have it renewed automatically, save your Shadeglass login to
`secrets/shadeglass.login`:

```json
{"email": "you@example.com", "password": "your password"}
```

When the token is missing, expired or refused, the crawler then logs in, saves the new token to
`secrets/shadeglass.token` and goes on. The password stays in that file only; use a password you use nowhere
else. Without the login file, or when logging in fails, the crawler prints a warning, skips Shadeglass and
runs the other sources normally.

**BCP**: only users with a premium subscription can view army lists of tournaments they did not take part in.
Results download without it; for Warhammer Underworlds decklists the crawler uses your token:

1. log in at https://www.bestcoastpairings.com in your browser,
2. open the developer console on that page and run
   `copy(localStorage.getItem('AuthIdentityServiceProvider.web-app.refreshToken'))`,
3. save it: `pbpaste > secrets/bcp.token` (or set the `BCP_TOKEN` environment variable).

It is a long-lived refresh token; the crawler exchanges it for a short-lived access token itself. Without
a token, or when the account has no premium subscription, the crawler prints a warning that decklists
cannot be downloaded from BCP and continues. One army list = one API call, so the first download of a
big game takes hours (every list is downloaded only once).

**Google Drive** holds the player packs of the Warhammer Open and National Tournament Series events (see
[Game formats](#game-formats)). Drive's download addresses forbid robots, so the crawler reads the files through the
Drive API, which needs a free API key:

1. in the [Google Cloud console](https://console.cloud.google.com/) create a project,
2. under *APIs & Services → Library* enable the **Google Drive API**,
3. under *APIs & Services → Credentials* choose *Create credentials → API key* and restrict the key to the Google
   Drive API,
4. save it: `pbpaste > secrets/drive.key` (or set the `DRIVE_API_KEY` environment variable).

Without a key the crawler prints a warning and leaves those events without their rulespack until a later crawl.

## Using the dashboard

<!-- TODO PICTURE: Screenshot of the header with the region breadcrumb, period buttons and switches.
     Suggested file: docs/img/filters.png -->

### Filters

The region, period and switches apply to everything on every tab.

- **Region**: click a continent or country (in a table or a chart) to drill down; the breadcrumb at the top goes back.
- **Period**: buttons next to the region:
  - **the current edition** – "11th Edition" for Warhammer 40,000 (since 20 Jun 2026), "4th Edition" for Age of
    Sigmar (since 13 Jul 2024), "KT24" for Kill Team (since 5 Oct 2024 – Hivestorm), "2nd Edition" for Warhammer
    Underworlds (since 16 Nov 2024 – Embergard), "2nd Edition" for Warcry (since 6 Aug 2022 – Heart of Ghur), "Third Season" for Blood Bowl (since 15 Nov 2025), "3rd Edition" for Horus Heresy (since 26 Jul 2025 –
    Saturnine), "2nd Edition" for Middle-earth (since 14 Dec 2024 – War of the Rohirrim); from that day to the newest event. It is the default view and
    exists only when the data has events both before and since that day;
  - **All**;
  - **the newest calendar year** (only when the data spans more than one year);
  - **Last month**, **Last 3 months** and **Last 6 months**, rolling back from the newest event in the data
    (e.g. 1 – 31 Oct or 10 Sep – 9 Oct, across years; only when shorter than the whole data). They are offered
    only where Games Workshop changes the meta often with quarterly balance updates (40K, AoS, Spearhead, Kill Team,
    Underworlds); The Old World has only the last 3 and 6 months, Warcry, Blood Bowl, Horus Heresy and Middle-earth
    only calendar years. Underworlds changes less often, so there each one appears only when something new came out
    recently: last month when the newest news is less than 3 months older than the newest event, last 3 months
    under 6, last 6 months under 12. News is a new version of the Core Rules, Rules Update or Organised Play:
    Format Rules on the Warhammer Community downloads page, warband rules published there, or a warband or deck
    first played in the data and played at least 10 times at once;
  - **Older**: a drop-down with the older calendar years, which then shows the selected year.

  Hovering the edition button shows since when it counts, hovering the last 1 / 3 / 6 months shows the exact
  dates of the rolling period. Phones show only three buttons – the edition (without one "All"), the newest
  year and "3 months" – and the other periods in an "Other" drop-down; the switches drop the word "only" there.
- **2000 pts only / Classified only / Nemesis only** (Age of Sigmar and Warhammer 40,000 / Kill Team / Warhammer Underworlds, after the
  period buttons; off by default): all statistics are computed only from events whose format was detected as
  2000 points / Classified / Nemesis (see [Game formats](#game-formats)).
- **Grand Tournaments only** (every game; off by default): all statistics are computed only from Grand Tournaments
  = events with at least 16 players and at least 4 rounds played. Events whose number of rounds is unknown (e.g.
  only the final standings were entered) are not Grand Tournaments. It can be combined with the format switch.

### Tiles

- **Faction tile**: click it to switch between the most successful faction (default, highest win rate among
  factions with at least the minimum number of players and at least 0.25 % of all faction entries) and the most played
  one. The Overview's top factions table uses the same two limits.
- **Countries tile**: the country with the most events and, below it, the one with the most events per million
  inhabitants (only countries with at least 1 million inhabitants and at least 5 events in periods shorter than
  3 months, 10 from 3 months on – Warhammer Underworlds 2 and 5; `countries.POPULATION`).
- **Sources tile**: a small donut chart with the share of events from each source in the current view
  (hover for the full name and count); shown when the data comes from at least two sources.
- **Deck and deck combination tiles** (Warhammer Underworlds only): see [Nemesis decks](#nemesis-decks-warhammer-underworlds).

### Tabs

- **Events and players per month** (Overview, Events, Players): a month that is not over yet (the data ends before
  its last day, e.g. a dashboard updated daily) is left out of these charts, so a third of a month does not look
  like a sudden drop; the totals in the titles still count it. "Last month" keeps both its partial months.
  The "avg / month" on the Events tile counts such a month only by the part that has passed (13 of 31 days = 0.42
  month), so the average does not drop on the 1st and climb back up during the month.
- **Events tab**: events by format, a **Grand Tournaments** panel (GT vs other events: count, share, attendance,
  average size and a monthly chart) and the event list with a GT column.
- **Map** (Events tab): events per country as a heat map in the current region and period, with the switch
  "Events | Per million inhabitants" above it; click a country to drill down to it. A continent or a country zooms
  the map in; the map can be dragged and zoomed with the + / − buttons (on phones and tablets also by pinching, on a computer with the mouse wheel while holding Ctrl / Cmd). Online events are not on it (the note under
  the map says how many there are). With a country selected, the map shows a circle per town instead (the bigger
  the circle, the more events); distant parts of the country with events, and always the Canaries, Alaska and
  Hawaii, are shown in framed insets. Town positions come from BCP venue coordinates; towns of the other sources are
  matched by name, or taken from a small table in `countries.py` (`CITY_COORDS`) – the generator prints towns that
  are still missing. A whole state or country given as the town (Shadeglass "USA - Connecticut", ChampionsHub
  "Polska") gets no circle, only the note under the map.
- **Factions tab**: the performance chart above a table with entries, win rate, percentile, share, events, wins,
  draws, losses, 1st places and podiums (1st–3rd place). Below it:
  - **Podium**: a bar chart of the 15 factions with the most podiums (split into 1st, 2nd and 3rd place) next to a
    table with the podium rate (podiums / entries with a known placing);
  - **Winners & losers**: the 10 factions whose win rate improved most and the 10 that declined most in the selected
    period against the period of the same length just before it (a year against the previous year, the last N
    months against the N months before), only factions with at least the minimum entries in each period (own slider;
    default 10, 3 for Warhammer Underworlds). "All", the current edition and the oldest year have nothing to
    compare with, so the panel is hidden there.
  - **Classified / Declassified** (Kill Team, Teams tab) and **Tournament legal / Legacy** (Warhammer Underworlds)
    switches – see [Game-specific features](#game-specific-features).
- **Nemesis tab** (Warhammer Underworlds only): click a warband or a deck in any table to show what is played with
  it (with a deck selected, the card tables show only that deck's cards; the chips above the tables remove the
  filter); "Sort by" switches the tables between the most played and the most successful (win rate, with the
  minimum number of players).

<!-- TODO PICTURE: Screenshot of the Events tab world map and a country town map with insets.
     Suggested file: docs/img/map.png -->

### Languages and appearance

The dashboard is available in **English and Czech**. The language is picked automatically from the browser and
operating-system settings (the order of preferred languages); Slovak gets the Czech version. If none of them is
supported, **English** is used. The Excel workbook is generated in both languages (`…_en.xlsx`, `…_cs.xlsx`),
and the dashboard links to the one matching the selected language. Event, city and faction names are kept as they
are in the source. An Excel sheet holds at most 1,048,576 rows: when the results (or the events) do not fit, both
workbooks cover only the newest events – whole days are left out from the oldest, in all sheets, and the Info sheet
says since which date. The dashboard itself always has the whole period.

The dashboard follows the light/dark appearance setting of the operating system (or browser) and switches
automatically, even while it is open. The colours of both modes are defined as CSS variables at the top of
`template/style.css`. The header (game name, tabs, filters) has a faint tint of the game's colour, so games are
told apart at a glance: Warhammer 40,000 slate blue, Age of Sigmar scarlet, Kill Team orange, Warhammer Underworlds
crimson, Magic: The Gathering brown-orange, Spearhead dark red, Warcry purple, Blood Bowl green, Horus Heresy gold,
Middle-earth SBG emerald, The Old World indigo (only these exact game names; other games keep the neutral background).

<!-- TODO PICTURE: The same view in light and dark mode side by side, and on a phone.
     Suggested file: docs/img/light-dark-phone.png -->

## Landing page

`python3 landing.py` builds "Warhammer Statistics" into `dashboards/landing/` from the `data.js` of the dashboards
listed in `dashboards.json` (without the file: of all of them). It compares the games: events per month, players per
event, each game's share of events and players, and a world map and table of countries. Only whole calendar months
are counted. The default period is the last 3 months; calendar years are offered too, the current one from May, and All (without
comparisons; a game's monthly average starts with its first event).
Tiles at the top sum the period up: events, players, players per event, countries (the top two; on click per million inhabitants), the game growing (on click:
falling) most year on year – among games with at least 20 events in both periods – and the data sources.
A switch leaves out Warhammer 40,000 and Age of Sigmar from the whole page.
The games' names link to their dashboards, and the dashboards' drop-down gets the landing page as its first item.

On the web it is the root of the domain. Turn it on with the top-level `"home"` in `dashboards.json`:
`{"remote": "/www", "url": "https://example.com/", "description": {"en": "…", "cs": "…"}}` (`remote` is the web root
on the hosting). `daily.py` then rebuilds it after the dashboards in the first 7 days of a month (and after a code
change or with `--only landing`), `publish.py landing` uploads it, the dashboards' drop-down on the web links to it
and it is added to the sitemap, with `<lastmod>` = the day it was last computed.

## How the statistics are calculated

### Which events count

An event counts if it has already taken place and none of these applies (the dashboard footer shows how many
were excluded and why):

- **Test events**: flagged as such in the source, or with a test word in the name, case-insensitive: "test",
  "Test01", "PS_TEST", "Testi", "tester", "Testing 123", Spanish "prueba"/"testeo",
  or a one-word name starting with "test" ("Testklero").
  An event with at least 4 players and 2 rounds stays when its name says what was tried ("Terrain Test RTT", "11th Ed
  Test Event") or "test" means something else ("Test Your List", "Test & Tune").
- **Placeholder names**: the whole name is "New Tournament", "Nowy turniej"…; "Warhammer Underworlds Tournament" is a
  real name and stays.
- **Another game** in the name: "Unmatched" – a Prague group entered its Unmatched tournaments on BCP as Warhammer
  Underworlds; "Yu-Gi-Oh", "Digimon", "Magic: the Gathering" – card game events entered on BCP as Warhammer 40,000 (a dashboard of
  that game keeps them; a shop called "MTG …" does not count); for Warhammer 40,000 also "AoS" / "Age of Sigmar".
- **Leagues** – long-running competitions, not single tournaments. Sources rarely mark them (ChampionsHub does, BCP
  in practice does not), so an event also counts as a league when it lasts 7 days or more, or 3 days or more with
  "league" (liga, ligue, lega…) in its name. A one-day "4th round of the Czech league" is a normal tournament.
- **Fewer than 2 players**, or **fewer than 2 rounds played** (a test event; rounds are taken from the results, for
  BCP also from the event status). Events with placings are always kept, except when all players have the same
  placing – BCP puts everyone 1st in an event that never started. T³ events without published results are kept too
  (see below).
- **Unfinished or cancelled** events are not loaded at all.
- **Duplicates** (below).

### Duplicates

The same tournament may be published in more than one source. Events from different sources on the same or a
neighbouring day, in the same country are counted once when they have a similar name, or the same number of
players (at least 4) and the same city or a largely identical field of factions (e.g. "Faraos Casual turnering
april 2026" on Shadeglass = "CPH Monthly April 2026" on BCP) – but never when their places are known and at least
10 km apart ("Store Championship Brno" and "Store Championship Praha" stay two events). The copy with played games is
kept (a source that runs the event – pairings, results of rounds – wins over T³, which has only the final standings),
then the one with more results. The generator prints every duplicate it removes.

### Metrics

- **Attendance** = the sum of players registered at events (a player who attends several events is counted several times).
- **Win rate** = (wins + ½ draws) / games played.
- **Avg percentile** = average placing converted to 0–100 (100 = winner, 0 = last), so small and large events can be compared.

### Faction statistics

Faction statistics leave out (the events still count in event and attendance numbers):

- events with hidden results (BCP `hidePlacings`, T³ events whose results were not published – they count with the
  number of registered players);
- events with fewer than 6 players (one result would move the percentile too much);
- events where at least 75 % of the players (and at least 5) have the same faction – the factions were not filled
  in (BCP then shows the game's first faction, e.g. Age of Sigmar "Beasts of Chaos") or it was a themed event (the
  generator lists them);
- players who did not finish the event (BCP `dropped`, Shadeglass `dnf`, New Recruit drop-outs).

**Byes** and **mirror matches** (the same faction on both sides) are not counted in win rate where the source tells
them apart: byes on BCP, ChampionsHub, Shadeglass and New Recruit, mirror matches on BCP, Shadeglass and New Recruit
(ChampionsHub would need the pairings of every round to be downloaded). For BCP the crawler downloads the round
pairings of every event (one extra API call per event). The dashboard footer shows how many results were left out.

**Factions** are matched across sources by name, ignoring case, accents, apostrophes and a leading "The"
("Borgit’s Beastgrabbaz" = "Borgit's Beastgrabbaz", "The Jaws of Itzl" = "Jaws of Itzl"); names that differ only
by a typo (over 90 % similar, e.g. "Condemners" / "Condemnors") are merged too. Names that differ more are listed
in `FACTION_ALIASES` in `common.py`. Warhammer 40,000: BCP's 9th-edition lists name sub-factions as factions (Hive Fleet
Hydra, Goffs, Cadian Shock Troops, Kabal of the Black Heart…); they count as their parent army (`_MERGE_40K` in
`common.py`), and names that may be several armies or are not factions (Astral Claws, Raptors, Fallen, Lamenters, bare
Khorne / Nurgle / Tzeentch, Adeptus Titanicus…) count as no faction (`_UNSURE_40K`).

### Countries and towns

- **Countries**: BCP returns them inconsistently (`CZ`, `Česko`, `Czechia`, `España`, `Россия`…). They are
  normalised using the table in `countries.py`. An unknown name is estimated from the nearest event with a known
  country (within 300 km). The generator prints unrecognised values and the dashboard lists them in the footer, so
  they can be added to `countries.py`.
- **Towns**: a BCP region that is a single city ("Hlavní město Praha" → Praha, Oslo, Bangkok…) gives the town even
  when the venue names a district ("Praha 14"); on the map a Czech district ("Liberec-Nové Město", "Pardubice
  II-Polabiny") counts under its town when that town appears on its own. Many BCP venues have no town; it is then taken (`countries.py`) from
  the region as above, otherwise from the address (the part before the country without
  postcode and numbers: "Dvorská 258, Hradec Králové 503 11, Česko" → Hradec Králové; a part that is the region, a
  county or a street is skipped). In the UK a postcode alone is enough: its area gives the town (NG7 2WS →
  Nottingham), but a town in the address wins ("…, Addlestone KT15 2GB, UK" → Addlestone, not Kingston upon Thames).
  A BCP venue with only a postcode (no town, no address) gets the town most other events of that country with the same
  postcode name, from any game in the database ("602 00", Česko → Brno); with no such event it stays without a town.
  New Recruit has no town field, only the venue as free text ("Location"): the town is the one after the postcode
  where the postcode comes first ("…, 37000 Tours"; a Czech postcode 1xx xx = Praha) if it is known (from any source
  and game in the database), otherwise the known town written last ("Olomouc, Stupkova 952/18" → Olomouc),
  otherwise the town after the postcode anyway ("1815 Montreux"). Older T³ events without a venue get their town
  the same way from the "postcode town" of T³'s event list. Addresses that are only a Discord or map link
  give no town. Their positions on the map also come from the venues of the whole database. English or transliterated names of towns with a local name become that name for every source
  (Pilsen → Plzeň, Moscow / Moskva → Москва).

## Game formats

For games played in several formats, each event is assigned a format based on its name and description:

0. the source's own format field names exactly one format (ChampionsHub "Nemezis", "Rivals", "2000"…) → that format;
1. the name mentions exactly one format → that format;
2. otherwise the description states exactly one format explicitly ("Format: Nemesis", "formato Némesis",
   "Rivals format", "formát Nemesis"…) → that format;
3. otherwise the description mentions exactly one format at all (only for format names that are not
   ordinary words, e.g. Nemesis but not Standard) → that format;
4. otherwise **Unknown**.

The **World Championships of Warhammer** run by Games Workshop name no format on BCP. When the name and description
of such an event tell none, the crawler downloads the event rulespack of that game and year, linked from the
[Warhammer Community article](https://www.warhammer-community.com/en-gb/articles/jwrtgdna/world-championships-of-warhammer-everything-you-need-to-know/),
takes the format from its "Event essentials" section and keeps it in the database for good (the next year's
rulespacks replace these on the site). The rulespack then comes right after the name and description, before the
decklists, the Kill Teams played and the default points limit. A crawl looks only at the events of its period, so
a Worlds already in the database needs one crawl of its days.

The same is done for the Grand Tournaments of the **Warhammer Open** (before: US Open) and the **UK National
Tournament Series**: events of Games Workshop outside Warhammer World in Nottingham with "Warhammer Open", "US Open",
"Edmonton Open" or "Grand Tournament" in the name (doubles, team, narrative, casual and other side events apart).
Their player packs are linked from the event pages of
[Warhammer Global Events](https://web.cvent.com/event/d0504e1f-b8f2-4d08-a314-2a0e60e5e3ce/summary) on cvent and lie
on Google Drive ([API key](#access-tokens) needed). An event no longer listed there gets the generic player pack of
its game, which counts only when nothing else tells the format – not the name, description, decklists or Kill Teams
played. Underworlds events before the 2nd edition (16 Nov 2024) get no player pack. `python3 -m games.gw_series` adds the rulespacks to the events already in the database.

Language variants and misspellings are recognised (e.g. Némesis, Némésis, Nemezis, Nemesi, Rivales, Rivali,
Rywale). Phrases that are not about the format are ignored – e.g. Underworlds "Rivals decks" (card decks used
in every format), Spanish "rival" (opponent) or "World Championship". Formats that existed only in an older
edition are recognised only for events before the new edition (Underworlds Championship and Relic only
before 16 Nov 2024).

Format statistics (a panel in Overview and on the Events tab, a Format column in the event list and Excel) are
shown only when the complete data contains at least two different known formats. Filtering by region or period
does not hide them, so you can see that a country plays only one format. The table and the chart legend list the
formats by their number of events in the selected region and period, most first; the unknown format is always last.

| Game | Notes |
|---|---|
| Warhammer 40,000 | the points limit: 2000 pts (the standard, also "Strike Force"), 1000 pts (also "Incursion"), 1500 pts, otherwise unknown; an event naming no limit counts as 2000 when it has at least 8 players or 3 rounds. **Combat Patrol** (small games; since the 10th edition fixed armies of one box, in the 9th a 500 pts battle size) is a format of its own and wins when the event name says it (also "Patrol", "Patrulla", "Patrulha" and its translations; not a bare "CP"), or when the description names it explicitly as the format; its results count in faction statistics like the other formats. **Boarding Actions** events (also "Boarding Patrol") are a separate game and left out, as are Age of Sigmar, Warcry, Trench Crusade and The Old World events entered as 40K. |
| Age of Sigmar | the points limit: 2000 pts (the standard), 1000 pts, 1500 pts, otherwise unknown; an event naming no limit counts as 2000 when it has at least 8 players or 3 rounds. **Spearhead** events are a separate game and left out of AoS. |
| Horus Heresy | the points limit: 3000 pts (the standard), 3500, 2500, 2000, 1500, 1000 pts, otherwise unknown; an event naming no limit counts as 3000 when it has at least 8 players or 3 rounds. **Zone Mortalis** (battles in confined corridors) is a format of its own and wins when the event name says it. |
| The Old World | the points limit: 2000 pts (the standard), 2500, 1500, 1250, 1000 pts, otherwise unknown; an event naming no limit counts as 2000 when it has at least 8 players or 3 rounds. **Battle March** (small games of 500–750 pts with their own army rules, the same factions) is a format of its own (since 18 October 2025, when its first rules came out in Arcane Journal: The War of Settra's Fury) and wins when the event name says it; its results count in faction statistics like the other formats. |
| Middle-earth SBG | points ranges – ≤500, 501–700, 701–850, 851+ pts, otherwise unknown; the size varies a lot (800, 500, 600, 700, 650…), so there is no standard and no default. |
| Kill Team | Classified / Declassified (see [Kill Team Classified](#kill-team-classified)) |
| Warhammer Underworlds | Nemesis, Rivals…; decklists decide events with an unknown format (see [Nemesis decks](#nemesis-decks-warhammer-underworlds)) |
| Magic: The Gathering, Star Wars Unlimited, Lorcana, X-Wing, Blood Bowl, Star Wars Legion, Pokémon, Yu-Gi-Oh! | formats defined in `formats.py` |

Other games can be added in `formats.py`.

## Game-specific features

### Age of Sigmar: Spearhead

Spearhead has its own dashboard (`--game spearhead`). Its data:

- **BCP category "Age of Sigmar: Spearhead"** – downloaded by the crawler, the factions are the Spearhead armies
  shown as "AoS faction – army" ("Skaven – Crixxit’s Kill-Pack", "Skaven – Gnawfeast Clawpack"…, whatever way BCP writes them).
- **T³ game "Warhammer Age of Sigmar: Spearhead"** – downloaded by the crawler. T³ mostly gives only the Age of Sigmar
  faction ("Skaven"), which is no Spearhead army: such results count in event statistics, not in faction statistics
  (except "Helsmiths of Hashut", which has a single army, Helforge Host).
- **Spearhead events entered as Age of Sigmar** on BCP, ChampionsHub and New Recruit (recognised by the name, the
  same rule that leaves them out of AoS) – not downloaded for Spearhead, only taken from Age of Sigmar data already in
  the database (e.g. for the AoS dashboard). They count in event statistics (events, attendance, countries), but not in
  faction statistics: these sources give only the Age of Sigmar faction ("Skaven"), not the Spearhead army.

Test events, leagues and duplicates are left out as in every other game. In `dashboards.json` put Spearhead after
Age of Sigmar, so that it uses the AoS events downloaded the same day.

### Kill Team Classified

The **All / Classified / Declassified** switch on the Teams tab shows all teams, only Classified or only
Declassified ones. Under Classified, wins, draws, losses and win rate count only games against teams that were
Classified on the event's day; Declassified teams always count every game.

The list of Classified teams is taken by `generate.py` from the newest Approved Ops Tournament Companion PDF on
Warhammer Community ([downloads](https://www.warhammer-community.com/en-gb/downloads/kill-team/)) on every run,
plus teams released after it (their rules published later on the same page, or a team first played after the PDF
that is popular at once) – so it follows the rotation without changes to the code. Without internet access the
last downloaded list (`data/kt_classified.json`) is used.

Teams rotate out (become Declassified) only with a new Approved Ops release. When a team drops off a new PDF,
`generate.py` (and the daily run) records in the database (table `kt_rotations`) that it is Declassified since the
PDF's release day – nothing in the code has to change with the next release. The starting state (the rotations of
10 November 2025 and 9 December 2026) is in `games/kt_classified.py` (`ROTATIONS`).

Classified tournaments (only Classified teams allowed) are recognised from the event's name and description, or as
Declassified when at least two players used teams that were Declassified on the event's day; the Events tab shows
them in "Events by format". Events before Kill Team 2024 (5 October 2024) have no format – Classified did not exist.

### Nemesis decks (Warhammer Underworlds)

<!-- TODO PICTURE: Screenshot of the Nemesis tab with a warband selected (chips, warband + decks table).
     Suggested file: docs/img/nemesis.png -->

The **Nemesis** tab and two tiles (most played deck and most played deck combination, with deck abbreviations
such as "BA+CC") appear only for Warhammer Underworlds. They use only events in the Nemesis format and the same
players as the warband statistics (events with fewer than 6 players and players who did not finish are left out).
Tables (top 12): warband + decks and deck combinations (number of players, share, win rate, wins, draws, losses,
podiums), single decks (players, share, win rate), and the most frequent objectives, ploys and upgrades.

In the **2nd edition** (Embergard, since 16 Nov 2024) a Nemesis deck is built from the cards of two Rivals decks;
in the **1st edition** from the warband's own cards plus one universal Rivals deck (so deck combinations exist only
for the 2nd edition). Cards with the same name are the same card and a deck holds each name once, so a card found
in several Rivals decks can come from any of them.

**Card catalogue**: the crawler downloads the cards of all Rivals decks of the Nemesis format from
[UnderworldsDB](https://www.underworldsdb.com) into the `cards` table – the 2nd edition on every run (a new deck
appears as soon as UnderworldsDB lists it), the finished 1st edition only when the database has none of its cards (not with `--refresh` – the page has
~23 MB).

**Where decklists come from**: ChampionsHub and Shadeglass registrations store the two chosen decks; Shadeglass and
New Recruit lists and BCP army lists are free text (BCP needs a premium account, see
[Access tokens](#access-tokens)). The text is recognised in this order:

1. an UnderworldsDB link (`shared.php?deck=0,ES2,EK3,…`) or card codes at the start of lines
   (`ES1 - Sally Forth`, also in other languages) – the complete card list;
2. card names, one per line (counts, bullets and glory values are ignored) – at least 10 cards;
3. deck names or abbreviations ("Blazing Assault + Countdown to Cataclysm", "BA+CtC", "P&P / W&R", "BARF",
   "DS/EoK"), also misspelt ("Cauntdown to Cataclism", "Void cursed") or in Spanish ("Asalto-Furia",
   "Pillaje y saqueo"). When the text also contains words that are not decks, only full deck names count.

A complete card list is a Nemesis deck when two Rivals decks cover all its cards (1st edition: the warband's cards
plus one universal deck); a list fully inside one deck is a Rivals deck. When several pairs are possible, the pair
whose decks contribute the most cards of their own wins. Links to underworlds-deckers.com (no longer working) and
wunderworlds.club (its card numbers cannot be resolved) are not recognised. The generator prints how many decklists
were recognised and how.

An event whose name and description do not tell the format is a Nemesis event when at least 75 % of its players
entered a recognised decklist and at least 90 % of those lists are Nemesis decks (at least 3).

### Tournament-legal warbands (Warhammer Underworlds)

The **All / Tournament legal / Legacy** switch on the Factions tab shows all warbands, only those allowed at
tournaments or only Legacy ones. The lists (`wu_nemesis.LEGAL_WARBANDS` / `LEGACY_WARBANDS`) follow the Organised
Play format rules of February 2026: the Rivals and Nemesis formats allow every warband with the Embergard or
Spitewood season icon plus 13 free downloads; all others are Legacy. They are written out by name as on
[UnderworldsDB](https://www.underworldsdb.com/warbands.php), which marks the same warbands as OP-legal; update them
when a new format document comes out. The filter applies today's legality to the whole period. A warband name not
found in either list is printed by the generator and is shown only under "All".

## Data sources

| Source | Abbr. | What is read |
|---|---|---|
| [Best Coast Pairings](https://www.bestcoastpairings.com) | BCP | unofficial API (`newprod-api.bestcoastpairings.com`): event search, event players with placings, round pairings; for Warhammer Underworlds also army lists (premium account, see [Access tokens](#access-tokens)) |
| [ChampionsHub](https://championshub.app) | CH | the web app's public API (`api.championshub.app`): finished events, event detail, registered players with final results. The list of games is read from the web app itself, so games added to ChampionsHub later are found automatically. |
| [New Recruit](https://www.newrecruit.eu) | NR | the army builder's open RPC API (`newrecruit.eu/api/rpc`): closed tournaments, tournament detail, match reports (score and faction of both players) and army lists |
| [T³ TableTop Tournaments](https://www.tabletoptournaments.net) | T3 | the web site's HTML pages (no API): the list of past events of a game, and for every finished event its Overview (dates, description, venue with postcode and map position), Results (final standings: place and army) and Information/Rules pages. Mostly Germany, Austria and Switzerland. |
| [Shadeglass](https://shadeglass.eu) | SG | the web app's API (`shadeglass.eu`): events with players (W/D/L, points, glory, warband). Warhammer Underworlds only (mostly Poland, 2018–2026); for any other game the source is skipped. Needs your access token, see [Access tokens](#access-tokens). |

Source specifics:

- **ChampionsHub** stores dates as local midnight converted to UTC without a time zone; the local date is recovered
  with an approximate offset per continent.
- **New Recruit** counts all editions of a game as one game ("Age of Sigmar 3.0" + "4.0"). It has few tournaments
  (e.g. 25 for AoS 4.0 in total), but it can add events that are not elsewhere. Results are computed from the match
  reports (higher score wins, equal score is a draw); players are ranked by points, then total score, unless the
  tournament has its own rankings.
- **Shadeglass** does not store the final placing; it is computed from tournament points and the event's tie-breaker
  (opponents' results or glory difference). The organiser's format choice is used as well: Nemesis and Rivals
  directly, Championship only when the name and description do not mention a format (it is probably the form's
  default).
- **T³** names Middle-earth armies after its own catalogue, not updated for the 2024 edition: they count in faction
  statistics until 2024; T³'s Middle-earth results from 2025 have no faction (events and attendance still count).
- **T³** publishes only the final standings (place and army) – no rounds, pairings or wins/draws/losses. Its events
  add entries, placings and podiums but nothing to win rate, and they are never Grand Tournaments (rounds unknown).
  Events whose results are not published ("no tournament results yet") still count in event and attendance numbers
  with the number of registered players; they are downloaded again until 30 days after their end, in case the
  results come later. Cancelled events are left out. The list of past events has at most 25 pages (75 events
  each; a later page shows page 25 again) – on 2026-11-30 Warhammer 40,000 back to June 2024 and Age of Sigmar
  back to November 2021. When the period reaches further back, the crawler also reads the lists of the countries in
  T³'s country switch (Germany, Austria, Switzerland, the Benelux, Poland, France, the UK, Italy, Serbia, Hungary,
  the USA, Romania; 25 pages each – Germany's 40K back to July 2022); a list that still ends at the limit is reported
  with a warning, and older events of other countries are not reachable. Events once downloaded stay in the database, so keep the database (copy it, do not download again) when
  moving to another machine. T³ names games differently ("Warhammer 40K: Kill Team"); with
  all sources the game takes the name from BCP and T³ joins the same dashboard.

## Daily update and publishing

Public dashboards can be updated once a day. They are listed in `dashboards.json` (not in the repository –
copy `dashboards.json-example` and edit it):

```json
{"footer": {"en": "This is an unofficial fan project, not affiliated with or endorsed by [owner], [sources]. [marks] and all associated names, logos and artwork are either ® or TM, and/or © [owner], variably registered around the world.",
            "cs": "Toto je neoficiální fanouškovský projekt, který není nijak spojen se společnostmi [owner], [sources] ani jimi není podporován. [marks] a všechny související názvy, loga a ilustrace jsou ® nebo TM, případně © [owner], variabilně registrované po celém světě."},
 "owner": "Games Workshop Limited",
 "description": {"en": "[game] tournament statistics – events, players, factions, win rates and trends. Data from tournaments run on [sources].",
                 "cs": "Statistiky turnajů ve hře [game] – akce, hráči, frakce, úspěšnost a vývoj v čase. Data z turnajů pořádaných přes [sources]."},
 "dashboards": [
   {"slug": "warhammer-underworlds", "game": "underworlds", "start": "2018-01-01", "excel": true,
    "remote": "/www/underworlds", "url": "https://example.com/underworlds/"}
 ]}
```

`daily.py` goes through them: it downloads the events again from 7 days before the game's newest stored event (so a pause of the job leaves no gap) until today (`--refresh`, so details added later,
such as decklists, are picked up), regenerates the dashboard (from `start` until today) into `dashboards/<slug>/` and
uploads it with `publish.py`.

- **The next dashboards are downloaded while the previous one is generated** (the crawler mostly waits between
  API calls), but never two crawls (the API limit) or two generations (a small server) at once; a crawl of a game an
  earlier dashboard still has to generate waits for it; `--serial` turns this off. The crawler's console output is
  kept while the previous dashboard is generated, then shown and passed straight through; the log gives the peak
  memory of every crawl and generation.
- A dashboard is **regenerated only when something it is made of changed** since its last generation: the game's
  data in the database (events, details, pairings – a re-download with the same content is no change), the Kill
  Team Classified list, the code (`*.py`, `sources/`, `games/`, `template/`), its entry in `dashboards.json` or the newest
  event that has already taken place (an announced event counts from its day on); a fingerprint
  of these is kept in `data/generated/<slug>.json`. Otherwise the dashboard stays exactly as it is (the date in its
  footer too) and nothing is uploaded; `--force` regenerates anyway.
- `"manual": true` marks a dashboard that is updated by hand somewhere else (e.g. a big game on another machine):
  `daily.py` skips it (unless named in `--only`), it is only offered in the other dashboards' menus. Every machine's
  `dashboards.json` should list all public dashboards, otherwise the menu lacks the missing ones.
- `"excel": false` leaves out the Excel workbooks – useful for games where generating them would take very long,
  e.g. Warhammer 40,000.
- The web hosting runs no scripts: `publish.py` uploads over FTP (lftp, explicit TLS) only the files whose content
  changed since the last upload (SHA-256 kept in `data/published/<slug>.json`), `index.html` last, and deletes files
  that no longer exist. The hosting login is in `secrets/hosting.json` (`{"host", "port", "user", "password"}`, FTP;
  `tls_fingerprint` = SHA-1 of the hosting's self-signed certificate, the only one accepted). A change of the host or
  of `remote` uploads everything again.
- `remote` is a directory below the web root (e.g. `/www/underworlds`, the page `https://example.com/underworlds/`).
  Files shared by all dashboards go beside it, into its parent: `echarts.min.js` and `world.js` to `common/`,
  `favicon.ico` to the parent itself (the root of the domain); they are uploaded only when they changed
  (`data/published/_shared.json`) and the uploaded `index.html` points to them by relative paths
  (`../common/echarts.min.js`). The local folder stays a complete dashboard that opens offline.
- `robots.txt` (every crawler allowed, a link to the sitemap) and `sitemap.xml` (the `url` of every dashboard in
  `dashboards.json` with the same parent directory, `<lastmod>` = the day it was last generated, from its local
  `about.json`) are made from `dashboards.json` at every upload and go to the web root like `favicon.ico` – only when
  they changed. A dashboard without `url` has neither. The parent of `remote` must be the web root of the domain.
  The optional top-level `"sitemap_extra"` (a list of URLs) adds pages that are not dashboards (e.g. a page of a
  single event) to the sitemap of their domain, after the dashboards and without `<lastmod>` – every upload writes
  them again, so they stay there.

- **Other dashboards**: beside the game's name every dashboard has a drop-down with the other dashboards. A folder in
  `dashboards/` lists the others there (`about.json` + `dashboards.js` in every folder, rewritten by `generate.py`;
  relative links, they work from `file://`); the copy uploaded to the web hosting lists the entries of
  `dashboards.json` instead (their `url`, also dashboards that are only uploaded by hand, such as Warhammer 40,000) –
  `publish.py` swaps `dashboards.js` while uploading, the local folder stays as it is. The optional `"name"` of an
  entry is the game's name in that list (otherwise the one from the generated dashboard, else `game`). A game with
  several dashboards shows the period after its name.
- **Extra footer line**: the optional `"footer"` (`{"en": …, "cs": …}`) adds a line to the dashboards' footer – at the
  top level for all dashboards, in an entry for that dashboard only (it then replaces the top-level one; `null` there
  means no line). The Czech dashboard uses `cs`, else `en`. `[sources]` in the text becomes the dashboard's sources
  ("Best Coast Pairings, ChampionsHub, or New Recruit"), `[game]` the game's name ("Kill Team"). `[owner]` is the
  owner of the game's trademarks (`"owner"`, at the top level or in an entry, e.g. "Games Workshop Limited") and `[marks]`
  the entry's `"marks"` – the trademarked names of that game ("GW, Games Workshop, Warhammer, Warhammer Underworlds");
  without `"marks"` the game's name is used and a warning printed. So one template serves all dashboards, also games of
  other publishers (their own `"owner"` and `"marks"`, or an own `"footer"` where the wording differs, e.g. Middle-earth,
  whose trademarks are licensed). Games Workshop's guidelines for fan sites ask to make it clear that the site is
  unofficial (hence the word in the template), not to use its logos and not to copy official texts or rules. The line travels in `dashboards.js` (also locally, by the
  folder's name = `slug`), so changing it needs no regeneration – the next upload sends it. The older form of
  `dashboards.json` (a bare list of the entries) still works, without the line.
- **Promo strip**: the optional `"banner"` (`{"text": {"en": …, "cs": …}, "url": …, "until": "2026-12-07T00:00:00+01:00"}`,
  top level or in an entry, chosen like `"footer"`) shows a link above the tiles until `until` (the reader's clock; no
  `until` = always). It travels in `dashboards.js` like the footer line, so adding or removing it needs no
  regeneration.
- **Google Analytics**: the optional `"analytics"` (a GA4 measurement ID, `"G-…"`, top level or in an entry, chosen
  like `"footer"`; `null` in an entry = none) adds the gtag.js tag to the uploaded `index.html` only – the local
  dashboard sends nothing. An invalid ID only prints a warning.
- **Description for search engines**: the optional `"description"` (`{"en": …, "cs": …}`, top level or in an entry,
  chosen like `"footer"`) becomes `<meta name="description">` in `index.html`, with `[game]` and `[sources]` replaced
  the same way. The page carries the English text (else the first language given); the Czech dashboard switches it to
  `cs` when it opens. It is written into `index.html` locally whenever a dashboard is generated and on the web whenever
  it is uploaded. Together with it go the game's name in `<title>` ("Kill Team – tournament stats"; the dashboard
  then sets the title in its language), Open Graph tags for link previews (`og:title`, `og:description` in English)
  and, for an entry with a `url`, `<link rel="canonical">` and `og:url` with that URL. The game's name and the
  subtitle (period and sources) are the same in both languages, so `generate.py` writes them straight into the page;
  the other static texts (tabs, panel titles, notes) are written there in English and the Czech dashboard switches
  them when it opens.

```bash
python3 daily.py [--only SLUG] [--days 7] [--no-upload] [--force] [--serial]
python3 publish.py SLUG [--all]       # upload by hand; --all = every file
```

**Adding a dashboard**: add an entry to `dashboards.json`, download its history once by hand
(`crawl.py --game … --start …`; big games take hours) – the next daily run picks it up.

**Scheduling**: run `daily.py` once a day, e.g. from cron:

```
0 5 * * * cd /path/to/tourney-stats && python3 daily.py
```

`cron/run-daily.sh-example` is an example wrapper (copy it to `cron/run-daily.sh`) that first updates the code with `git pull` and then runs `daily.py`.

### Running in Docker

`docker/Dockerfile` builds the runtime only: Python 3.11, `git`, `lftp`, `ssh`, `openpyxl` and `pypdf`. The code,
`data/`, `logs/`, `dashboards/`, `secrets/` and `dashboards.json` stay in the repository on the host and are mounted
into the container, so a `git pull` still deploys new code without rebuilding the image.

```bash
docker build -t tourney-stats --build-arg USER_ID=$(id -u) --build-arg GROUP_ID=$(id -g) \
    --build-arg HOME_DIR=$HOME --build-arg TZ=Europe/Prague docker/

# daily job (a cron line works the same); the container is removed when the job ends
docker run --rm --init --name tourney-stats --user $(id -u):$(id -g) -e HOME=$HOME -w $HOME/tourney-stats \
    -v $HOME/tourney-stats:$HOME/tourney-stats tourney-stats cron/run-daily.sh
```

Mount the repository at the same path inside the container (so the paths in the logs and in `data/` stay the
same), and the directory with a git deploy key and `known_hosts` read-only if `git pull` runs over ssh (see
`cron/run-daily.sh-example`). The user and time zone are build arguments because the container writes into
the mounted directories as that user and `daily.py` takes "today" from the clock. `--name tourney-stats`
also makes a second start fail while a run is in progress.

The same job as a compose file: `docker/daily.yaml-example` (copy it as `daily.yaml` next to your copy of the
Dockerfile). `docker compose -f daily.yaml run --rm -T --name tourney-stats daily` builds the image only when it does
not exist yet, then runs the job; a deliberate rebuild is `docker compose -f daily.yaml build`.

### Weekly log check

Every Monday at 7:00, cron on the host runs `docker compose run` of `monitoring.yaml` (copy of `docker/monitoring.yaml-example`), which starts a
short-lived container: a script counts the past week's runs, errors and warnings and decides the state (OK /
Varování / Chyby), then Claude Code explains them and reads the logs (the daily runs from Tuesday to that Monday morning) with read-only tools
on Haiku, writes a report in Czech to `logs/reports/weekly-<date>.md` and sends it to a cloud scheduled task in your
Claude project, where it appears as a new thread (also on the phone). No other machine needs to be on.

```bash
docker build -t tourney-stats-claude --build-arg USER_ID=$(id -u) --build-arg GROUP_ID=$(id -g) \
    --build-arg TZ=Europe/Prague -f docker/Dockerfile.claude docker/

# once, on any machine with Claude Code: a token valid for one year, saved on the NAS as secrets/claude.token
claude setup-token
# secrets/weekly-report.json: the scheduled task's fire URL and API token (claude.ai/code/routines → the task → API)
#   {"url": "https://api.anthropic.com/v1/claude_code/routines/trig_…/fire", "token": "sk-ant-oat01-…"}

# cron line (host); the image is built from docker/Dockerfile.claude only when it does not exist yet
0 7 * * 1 docker compose -f /path/to/monitoring.yaml run --rm -T --name tourney-stats-weekly monitoring

# by hand: --no-fire writes the report only, --today 2026-12-14 checks the 7 days ending with that day
docker compose -f /path/to/monitoring.yaml run --rm -T --name tourney-stats-weekly monitoring --no-fire
```

When Claude Code fails (e.g. the token expired), the report is sent with the script's own list of problems; the report warns
30 days before the token ends. The console of the last run is in `logs/weekly-last.out`. Details:
`docs/production.md`.

## How it works

1. **Crawl** (`crawl.py`): the game name is resolved in every source, each source's events in the period are
   listed and their details downloaded – only new or changed ones – through a shared HTTP client with rate limiting
   and retries. An event the server keeps failing on (any source) is skipped with a warning (the next run tries it again). The
   source's original JSON is stored in SQLite, so the generator can change without re-crawling.
2. **Load**: each source converts its raw data into a common event format (name, date, country, players, format
   hints, results with faction, placing and W/D/L).
3. **Clean**: exclusion rules, then duplicates across sources are removed.
4. **Build** (`generate.py`): countries and towns are normalised, factions merged across sources, formats detected;
   the result is written as compact columnar arrays into `data.js` next to a copy of `template/`, plus the Excel
   workbooks.
5. **Display**: `app.js` computes all statistics in the browser from `data.js`, so filters respond instantly and no
   server is needed.

**Database model** (`data/tourney.sqlite`, the same for all sources): `games` (each source's game catalogue),
`events` (event list entries), `event_details` (players and results) and `event_extra` (BCP round pairings and army
lists), each keyed by `source` + the source's own id and keeping the source's original JSON; `cards` holds the
Underworlds card catalogue. An older BCP-only `data/bcp.sqlite` is migrated automatically on the first run (the old
file is kept).

### Project structure

| Path | Contents |
|---|---|
| `crawl.py` | Downloads the data of all sources into SQLite |
| `generate.py` | Combines the sources (leagues, duplicates), calculations, builds the dashboard and the Excel workbooks |
| `sources/` | One module per source (`bcp.py`, `championshub.py`, `shadeglass.py`, `newrecruit.py`, `t3.py`) and the common interface (`__init__.py`) |
| `common.py` | HTTP client (rate limiting, retries on errors), database, name matching |
| `countries.py` | Country, continent and town normalisation |
| `formats.py` | Game format definitions and detection |
| `games/wu_nemesis.py` | Warhammer Underworlds card catalogue (UnderworldsDB) and decklist recognition |
| `games/gw_worlds.py` | Formats of the GW World Championships from their rulespacks |
| `games/gw_series.py` | Formats of Warhammer Open and National Tournament Series events from their player packs |
| `games/kt_classified.py` | Kill Team Classified list from Warhammer Community |
| `daily.py`, `publish.py`, `dashboards.json-example`, `cron/run-daily.sh-example` | Daily update and upload to the web hosting |
| `monitor/`, `docker/Dockerfile.claude`, `docker/monitoring.yaml-example` | Weekly log check with Claude Code, report to the Claude project |
| `template/` | Dashboard HTML, CSS, JS, translations (`i18n.js`), a local copy of Apache ECharts 5.6.0 (one change: pinch zoom, see `docs/dashboard-map.md`) and `world.js` (country outlines for the world map) |
| `tests/` | Regression tests of the data rules |

### Extending

- **Adding a source**: write a module in `sources/` with `list_games`, `crawl` and `load` (converting the source's
  data to the common event format described in `sources/__init__.py`) and add it to `SOURCES`.
- **Adding a language**: add a block with the same keys to `template/i18n.js` and another translation column in
  `generate.py` (Excel) and `countries.py` (countries).
- **Adding a game's formats**: define them in `formats.py`.

## Testing

```bash
python3 tests/run.py            # all tests
python3 tests/run.py formats    # only the tests whose name contains "formats"
```

The tests cover the data rules (formats, duplicates, countries and towns, faction merging, decklists, each source's
results). They need no extra libraries, no internet and no database.

A git pre-commit hook runs them (and a syntax check of the dashboard) before every commit and stops the commit
on a failure. Turn it on once per clone: `git config core.hooksPath hooks`.

## Troubleshooting

| Problem | What to do |
|---|---|
| The script lists several candidate games | The game name is ambiguous. Use a more exact name from the list. |
| `Shadeglass` is skipped with a warning | The Shadeglass token is missing, expired or refused and there is no working `secrets/shadeglass.login`. Get a new token or add the login, see [Access tokens](#access-tokens). |
| "decklists cannot be downloaded from BCP" | The BCP token is missing or the account has no premium subscription. Results still download. |
| The crawl takes hours | Expected for big games (one API call every 2 s). Interrupt it any time and run it again, or download shorter periods. |
| The generator prints an unknown country | Add the value to the alias table in `countries.py`. |
| The generator prints a town without a position | Add it to `CITY_COORDS` in `countries.py`. |
| Kill Team dashboard without internet | The last downloaded Classified list (`data/kt_classified.json`) is used. |
| Faction statistics look split | Two spellings of one faction were not merged. Add them to `FACTION_ALIASES` in `common.py`. |

## Disclaimer

This project is not affiliated with, endorsed by, or supported by Best Coast Pairings, ChampionsHub, New Recruit,
T³ TableTop Tournaments, Shadeglass, UnderworldsDB or Games Workshop. All sources are unofficial APIs or web pages;
they may change or stop working at any time. Game and faction names are trademarks of their respective owners.

## License

Released under the [WTFPL](http://www.wtfpl.net/) – Do What The F*ck You Want To Public License, see [LICENSE](LICENSE).

## Credits

- [Apache ECharts](https://echarts.apache.org/) 5.6.0 for the charts and maps
- [Natural Earth](https://www.naturalearthdata.com/) 1:50m country outlines (public domain), simplified for the world map
- [openpyxl](https://openpyxl.readthedocs.io/) for the Excel workbooks
- [pypdf](https://pypdf.readthedocs.io/) for reading the Kill Team Tournament Companion
- [UnderworldsDB](https://www.underworldsdb.com) for the Warhammer Underworlds card catalogue
- [Best Coast Pairings](https://www.bestcoastpairings.com), [ChampionsHub](https://championshub.app),
  [New Recruit](https://www.newrecruit.eu), [T³ TableTop Tournaments](https://www.tabletoptournaments.net) and
  [Shadeglass](https://shadeglass.eu) for the tournament data
