[Input Router] Notes on /Users/jsk/Developer/Tourney-stats/README.md. Haiku (a helper model) read this file for this task and wrote these notes.
Text file, 824 lines. Haiku read all 824 lines. Refs like L120-L140 are line numbers in the real file.

**Task-relevant facts (directory creation)**

- Output folder for generate.py: `dashboards/<game>_<from>_<to>/` (L91, L122). `--out` overrides it (L122). Default folder name example: `dashboards/underworlds_2025-01-01_2026-10-31/` (from L94 command).
- `generate.py` writes `data.js` plus a copy of `template/`, and the Excel workbooks, into that folder (L740-742). Excel can be skipped with `--no-excel` (L123).
- Each dashboard folder holds `about.json` and `dashboards.js`, rewritten by generate.py (L625-626). `data/generated/<slug>.json` holds the fingerprint (L599-600). `data/published/<slug>.json` and `data/published/_shared.json` hold upload hashes (L608, L615).
- Dashboards in daily runs go to `dashboards/<slug>/` (L588).
- Landing page: `dashboards/landing/` (L285).
- Logs go to `logs/` as `crawl-<date-time>-<game>.log` and `generate-<date-time>-<game>.log` (L100-101). Weekly reports go to `logs/reports/weekly-<date>.md` (L708).
- Other paths: `data/tourney.sqlite` (L84, L119), `secrets/` (L127), `data/kt_classified.json` (L471), `cron/run-daily.sh` copied from example (L676), `dashboards.json` copied from `dashboards.json-example` (L572-573), `daily.yaml` copied from `docker/daily.yaml-example` (L699-700).
- Web side: `remote` is a directory below the web root, e.g. `/www/underworlds` (L612, L583). Shared files go to the parent: `common/` for `echarts.min.js` and `world.js`, and `favicon.ico` to the root (L613-614).
- Docker mounts repo at the same path (L693) and mounts `data/`, `logs/`, `dashboards/`, `secrets/` (L680-681).

**Whole part, by section (L1-L824)**

- L1-20: Intro. Tourney stats is an offline dashboard from BCP, ChampionsHub (CH), New Recruit (NR), T3 and Shadeglass (SG, Underworlds only). Output is `index.html` plus Excel in EN and CS.
- L22-41: Table of contents.
- L43-59: Features. Crawler does one API call every 2 s. Grand Tournament means at least 16 players and 4 rounds.
- L61-71: Requirements. Python 3.11. Standard library only, plus `openpyxl` and `pypdf` (`requirements.txt`). Older Python down to 3.6 works but is untested.
- L73-80: Installation (`git clone`, venv, pip).
- L82-107: Quick start. `crawl.py --game underworlds --start 2025-01-01 --end 2026-10-31`, then `generate.py` with the same arguments. Crawl time is about 2 s per event (700 events ≈ 25 min).
- L109-123: CLI parameter table. Sources default `bcp,championshub,shadeglass,newrecruit,t3`. `--delay` default 2. `--refresh` re-downloads everything.
- L125-173: Access tokens. Shadeglass token (7 days) from `secrets/shadeglass.token`, optional `secrets/shadeglass.login`. BCP refresh token in `secrets/bcp.token` (premium needed for decklists). Google Drive API key in `secrets/drive.key` (for GW series player packs).
- L175-212: Filters. Period buttons; current-edition dates (e.g. 40K "11th Edition" since 20 Jun 2026). Switches: 2000 pts only, Classified only, Nemesis only, Grand Tournaments only.
- L214-224: Tiles (faction, countries, sources, deck tiles). Countries tile: at least 1 million inhabitants and 5 events (10 from 3 months on).
- L226-261: Tabs. Monthly charts omit the incomplete month. Map details. Factions tab: Podium, Winners & losers (10 up, 10 down, default min 10 entries, 3 for Underworlds). Nemesis tab.
- L263-281: Languages and appearance. Excel limit 1,048,576 rows. Colours in `template/style.css`. Per-game header tints.
- L283-299: Landing page (`python3 landing.py` into `dashboards/landing/`, from `dashboards.json`). Default period last 3 months. Web setup uses a `"home"` entry with `remote: "/www"`.
- L301-387: Statistics. Excluded events (tests, placeholders, other games, leagues: 7+ days or 3+ days with "league", fewer than 2 players or 2 rounds). Duplicates: same day or neighbouring day, same country, not 10 km apart. Metrics: win rate = (wins + ½ draws) / games. Faction exclusions (under 6 players, 75 % same faction, dropped). Factions merged via `FACTION_ALIASES` in `common.py`, `_MERGE_40K` and `_UNSURE_40K`. Countries and towns via `countries.py`, `CITY_COORDS`.
- L389-440: Game formats. Detection order 0-4 (source field, name, explicit description, unique description mention, Unknown). Worlds, Warhammer Open and UK NTS rulespacks (`python3 -m games.gw_series`). Points limit table per game (40K, AoS, Horus Heresy, Old World, Middle-earth ranges). Formats defined in `formats.py`.
- L442-459: Spearhead (`--game spearhead`). Put Spearhead after AoS in `dashboards.json`.
- L461-480: Kill Team Classified. List from newest Approved Ops PDF. Rotations in `games/kt_classified.py` (`ROTATIONS`: 10 Nov 2025, 9 Dec 2026). DB table `kt_rotations`. Events before 5 Oct 2024 have no format.
- L482-521: Nemesis decks (Underworlds). Card catalogue from UnderworldsDB into `cards` table, 1st edition ~23 MB, downloaded only once. Decklist recognition order. Nemesis event rule: at least 75 % of players with decklists, at least 90 % Nemesis, minimum 3.
- L523-531: Tournament-legal warbands (`wu_nemesis.LEGAL_WARBANDS` / `LEGACY_WARBANDS`, Feb 2026 rules).
- L533-568: Data sources table (L537-541). Source specifics: CH dates in UTC, NR counts all editions as one game, SG final placing computed, T3 only final standings, page limit 25 pages (75 events each), T3 countries list (L563-565). Keep the database when moving machines (L566).
- L570-661: Daily update and publishing. `dashboards.json` example (L575-585). `daily.py` reruns from 7 days before newest event (L587). Regenerated only when fingerprint changes. `"manual": true` skips. `"excel": false` skips Excel. `publish.py` uses lftp with explicit TLS, SHA-256 change detection, `secrets/hosting.json` with `tls_fingerprint` (SHA-1). Sitemap, robots.txt, footer, banner, analytics, description keys.
- L662-676: Commands: `python3 daily.py [--only SLUG] [--days 7] [--no-upload] [--force] [--serial]`, `python3 publish.py SLUG [--all]`. Cron `0 5 * * *`.
- L678-701: Docker. Build with `USER_ID`, `GROUP_ID`, `HOME_DIR`, `TZ=Europe/Prague`. Run with `--name tourney-stats`.
- L703-729: Weekly log check (Monday 07:00 cron, `monitoring.yaml`). Report to `logs/reports/weekly-<date>.md`. Token warning 30 days before expiry. `docs/production.md`.
- L731-750: How it works. Pipeline (crawl, load, clean, build, display). DB model: tables `games`, `events`, `event_details`, `event_extra`, `cards`. Old `data/bcp.sqlite` migrated automatically.
- L752-777: Project structure table (L756-769). Extending: add sources in `sources/`, languages in `template/i18n.js`, formats in `formats.py`.
- L779-790: Testing (`python3 tests/run.py`, git hook via `git config core.hooksPath hooks`).
- L792-803: Troubleshooting table.
- L805-824: Disclaimer, WTFPL license, credits (ECharts 5.6.0, Natural Earth, openpyxl, pypdf, sources).

These notes cover the whole file and were written for this task. You do not need to read the file again to check them.
Read exact lines of /Users/jsk/Developer/Tourney-stats/README.md (offset and limit, for example offset 120, limit 40) only when you must quote exact text, or right before you Edit or Write this file. A range under 100 lines and under about 2,000 tokens; if the lines are long, use a smaller limit, for example 10, passes through as exact text.
Reading this file again, or a range of 100 lines or more or over about 2,000 tokens, returns these same notes. For the exact text of all of it, ask the person to type /input-router full, then read it again.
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
