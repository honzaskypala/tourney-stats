[Input Router] Notes on /Users/jsk/Developer/Tourney-stats/README-CZ.md. Haiku (a helper model) read this file for this task and wrote these notes.
Text file, 808 lines. Haiku read all 808 lines. Refs like L120-L140 are line numbers in the real file.

Task: "Uděláme jen jeden adresář." ("We'll make just one directory.") The README doesn't state this request. Its directory rules are below. Choose the interpretation that fits the actual request, and say so if it's unclear.

**Directory rules most likely relevant**
- L91, L120: `generate.py` writes to `dashboards/<hra>_<od>_<do>/` by default (e.g. `dashboards/underworlds_2025-01-01_2026-10-31/`). `--out` overrides this.
- L97: the output folder is self-contained. Open `index.html` in it, or copy the whole folder.
- L84, L117: the database defaults to `data/tourney.sqlite` (`--db`).
- L99-100: logs go to `logs/`, named `crawl-<datum-čas>-<hra>.log` and `generate-<datum-čas>-<hra>.log`.
- L125, L137, L154, L167: tokens and credentials go in `secrets/` (not committed): `shadeglass.token`, `shadeglass.login`, `bcp.token`, `drive.key`. Env vars also work: `SHADEGLASS_TOKEN`, `BCP_TOKEN`, `DRIVE_API_KEY`.
- L278, L290: `landing.py` writes to `dashboards/landing/`.
- L577-578: `daily.py` writes each dashboard to `dashboards/<slug>/`.
- L588-589: fingerprints are in `data/generated/<slug>.json`. Upload hashes are in `data/published/<slug>.json` (L597) and `data/published/_shared.json` (L603).
- L613-618: each folder in `dashboards/` gets `about.json` and `dashboards.js`, written by `generate.py`.
- L602-604: shared files (`echarts.min.js`, `world.js` in `common/`; `favicon.ico` at the root) live one level above `remote`, not in the local folder. The local folder stays a full offline dashboard.
- L562-563: `dashboards.json` is not in the repo. Copy `dashboards.json-example` and edit it.
- L661: copy `cron/run-daily.sh-example` to `cron/run-daily.sh`.
- L684: copy `docker/daily.yaml-example` to `daily.yaml`.
- L690: copy `docker/monitoring.yaml-example` to `monitoring.yaml`.
- L690-694, L713: weekly reports go to `logs/reports/weekly-<datum>.md`. Last run output is `logs/weekly-last.out`.
- L665-667: Docker mounts `data/`, `logs/`, `dashboards/`, `secrets/` and `dashboards.json` from the host repo.
- L752: `template/` holds HTML, CSS, JS, `i18n.js`, the ECharts copy, and `world.js`.

**Project structure (L736-753)**
- `crawl.py`, `generate.py`, `daily.py`, `publish.py`, `landing.py`, `common.py`, `countries.py`, `formats.py`.
- `sources/` (one module per source plus `__init__.py`), `games/` (`wu_nemesis.py`, `gw_worlds.py`, `gw_series.py`, `kt_classified.py`), `monitor/`, `docker/Dockerfile.claude`, `tests/`.
- Data files outside the layout: `countries.py` (`CITY_COORDS`, `POPULATION`), `common.py` (`FACTION_ALIASES`, `_MERGE_40K`, `_UNSURE_40K`), `games/kt_classified.py` (`ROTATIONS`), `wu_nemesis.LEGAL_WARBANDS` and `LEGACY_WARBANDS`.

**Other facts**
- L84-97: quick start commands use `crawl.py` then `generate.py` with `--game`, `--start`, `--end`.
- L113-121: CLI flags: `--game`, `--start` (alias `--startDate`), `--end` (alias `--endDate`, default today), `--sources`, `--db`, `--delay` (default 2), `--refresh`, `--out`, `--no-excel`.
- L648-649: `python3 daily.py [--only SLUG] [--days 7] [--no-upload] [--force] [--serial]`; `python3 publish.py SLUG [--all]`.
- L577: `daily.py` re-crawls from the newest stored event minus 7 days.
- L1 section (L276-291): landing needs the `"home"` key in `dashboards.json`.
- L572-573: example dashboard entry (`slug`, `game`, `start`, `excel`, `remote`, `url`).
- L629-630: `dashboards.json` with a bare array still works, without a footer line.
- L421-422 and below (Formáty): not directory-related.

**Tests and hooks**
- L766-767: `python3 tests/run.py [name]`.
- L773-774: enable the pre-commit hook with `git config core.hooksPath hooks`.

These notes cover the whole file and were written for this task. You do not need to read the file again to check them.
Read exact lines of /Users/jsk/Developer/Tourney-stats/README-CZ.md (offset and limit, for example offset 120, limit 40) only when you must quote exact text, or right before you Edit or Write this file. A range under 100 lines and under about 2,000 tokens; if the lines are long, use a smaller limit, for example 10, passes through as exact text.
Reading this file again, or a range of 100 lines or more or over about 2,000 tokens, returns these same notes. For the exact text of all of it, ask the person to type /input-router full, then read it again.
- [Natural Earth](https://www.naturalearthdata.com/) za hranice zemí 1:50m (volné dílo), zjednodušené pro mapu světa
- [openpyxl](https://openpyxl.readthedocs.io/) za sešity Excelu
- [pypdf](https://pypdf.readthedocs.io/) za čtení Tournament Companion Kill Teamu
- [UnderworldsDB](https://www.underworldsdb.com) za katalog karet Warhammer Underworlds
- [Best Coast Pairings](https://www.bestcoastpairings.com), [ChampionsHub](https://championshub.app),
  [New Recruit](https://www.newrecruit.eu), [T³ TableTop Tournaments](https://www.tabletoptournaments.net) a
  [Shadeglass](https://shadeglass.eu) za data turnajů
