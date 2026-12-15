# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Two Python scripts that build an offline tournament-statistics dashboard for any tabletop game:
`crawl.py` downloads events from several tournament sites into SQLite, `generate.py` turns them into
a self-contained folder (`index.html` + JS, opened via `file://`, no server) plus Excel workbooks
in Czech and English. User-facing docs: `README.md` (English) and `README-CZ.md` (Czech) – keep both
in sync when behaviour changes.

## Commands

**Python:** production runs in a Docker image with Python 3.11 (`docker/Dockerfile`, see `docs/production.md`). The code
no longer has to run on Python 3.6 (agreed with the user, 2026-12-06; the old production machine needed it), but it must
not use anything newer than Python 3.11. Existing 3.6-style code (`common.parse_date`, `dict(a, k=v)`) stays as it is –
don't rewrite it without a reason.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # openpyxl (Excel), pypdf (Kill Team Classified list)
.venv/bin/python crawl.py --game underworlds --start 2024-01-01 --end 2026-10-31 [--sources bcp,championshub,shadeglass,newrecruit,t3] [--refresh] [--delay 2]
.venv/bin/python generate.py --game underworlds --start 2024-01-01 --end 2026-10-31 [--sources …] [--out DIR] [--no-excel]
.venv/bin/python landing.py   # "Warhammer Statistics" into dashboards/landing/, from the dashboards' data.js
```

Both scripts copy their stdout/stderr to `logs/<script>-<YYYYmmdd-HHMMSS>-<game>.log`
(`common.start_log`), so a background run needs no output redirection – read its log in `logs/`.
Keep any other logs there too.

**Tests:** `python3 tests/run.py [name filter]` – regression tests of the agreed data rules (plain `assert`
functions, no framework, no internet, no `data/`). Run them after every rule change; when the
user agrees a new rule or example, add it as a test. The pre-commit hook `hooks/pre-commit` runs them and
`node --check`. Also verify by running `generate.py` and `node --check` on `template/app.js`, `i18n.js` and `landing.js`
(it checks only its first file). Details, browser checks and the `?v=<hash>` cache busting: `docs/testing.md`.

Rules that matter when running the crawler:
- The user requires **at most one API call every 2 s** (`--delay`, shared `common.Client`). Crawls
  of big games take tens of minutes – run them in the background. They are incremental (an event's
  details are re-downloaded only when its `version` changes) and safe to interrupt.
- Two crawlers may run in parallel; the DB connection waits up to 120 s for locks.
- Shadeglass needs the user's token in `secrets/shadeglass.token` (or `SHADEGLASS_TOKEN`, valid 7 days);
  with `secrets/shadeglass.login` (`{"email", "password"}`) it logs in once per run when the token is missing,
  expired or refused and saves the new one. Without a working token it raises `common.SourceUnavailable` and
  is skipped with a warning – never fail the whole crawl. Never print or log the token or the password.
- Player packs of Warhammer Open / National Tournament Series events (`games/gw_series.py`) lie on Google Drive and
  need an API key in `secrets/drive.key` (or `DRIVE_API_KEY`); without it they are skipped with a warning. Never print
  or log the key, and don't download Drive files by their web addresses (robots.txt).
- BCP army lists (Warhammer Underworlds only) need the user's premium refresh token in
  `secrets/bcp.token` (or `BCP_TOKEN`), exchanged via `POST {API}/oauth/token` (no `/v1`) for an
  access token. Without it, or without premium, the lists are skipped with the warning "decklists
  cannot be downloaded from BCP" – results still download. Never print or log the token. Don't send
  browser-like headers (User-Agent/Origin spoofing) to BCP.

**Production:** `dashboards.json` (not in git; template `dashboards.json-example`) lists the public dashboards;
`daily.py` crawls the last 7 days, regenerates only when the fingerprint changed, `publish.py` uploads changed files
over FTP, cron runs `cron/run-daily.sh`; `monitor/weekly.py` (Monday 7:00, `docker compose run` of `monitoring.yaml`) has Claude Code
on Haiku check the logs of the 7 days up to that Monday and sends the report to the user's Claude project. Stored raw data must be deterministic (fingerprint). Details in
`docs/production.md`; the user's machine and paths in `CLAUDE.local.md` – never put details of the user's setup
into tracked files.

## Architecture (overview – details in `docs/architecture.md`)

- **Sources** (`sources/`): one module per site with a `SOURCE` object (`key/label/short`, `list_games`, `crawl`,
  `load`); `load` yields the **normalised event dict** documented in `sources/__init__.py`. Everything after is
  source-independent. A new source = a module appended to `SOURCES` (the order is the dedupe tie-breaker).
- **Database** (`data/tourney.sqlite`, `common.SCHEMA`): raw source JSON keyed by `(source, id)`, so the generator can
  change without re-crawling.
- **Generator** (`generate.py`): `load` → exclusion rules → `dedupe` → `build` → `data.js` + `template/` + Excel.
  The code was designed for a 256 MB server and is still frugal: sources read row by row and `yield`; keep the
  compact event copy small.
- **Dashboard** (`template/`): `app.js` aggregates client-side from `window.TOURNEY_DATA`, ECharts vendored, all text
  in `i18n.js` (cs/en), light/dark by the OS.
- Game-specific modules in `games/`: `wu_nemesis.py`, `wu_news.py` (Underworlds), `kt_classified.py` (Kill Team);
  shared helpers `formats.py`, `countries.py`.

## Rules that must not be broken (agreed with the user – change only when asked)

- Data rules (excluded events, duplicates, faction merging, formats, countries) are in `docs/data-rules.md`,
  `docs/formats.md`, `docs/countries-and-places.md`. Never change one silently; a changed or new agreed rule gets a
  test and an update of that doc.
- When unsure, prefer one event too many over merging two different events.
- A new exclusion reason (`SKIP_TEXT`) needs the generator, the Excel and `template/i18n.js` (`skip`).
- Dashboard: language follows the browser, light/dark follows the OS – no switchers. Region drill-down and the period
  filter apply to everything and must not make panels disappear. Counts in text use `plural()`. "Deck combination"
  (Kombinace decků), never "deck pair". Every new UI text in both languages; re-check long titles at 360 px.
- Keep `README.md` and `README-CZ.md` in sync when behaviour changes.

## Documentation index – read the one that matches your task

| File | Read when |
|---|---|
| [`docs/architecture.md`](docs/architecture.md) | adding a source, touching the generator pipeline, DB, game resolution, memory, formats detection |
| [`docs/data-rules.md`](docs/data-rules.md) | anything about excluded events, leagues, duplicates, placings, dates, faction merging, source coverage |
| [`docs/formats.md`](docs/formats.md) | event formats, points games, games excluded from AoS / 40K |
| [`docs/countries-and-places.md`](docs/countries-and-places.md) | country names, towns, BCP cities, district merging |
| [`docs/nemesis.md`](docs/nemesis.md) | Warhammer Underworlds decks, Nemesis tab and rules |
| [`docs/kill-team.md`](docs/kill-team.md) | Kill Team Classified / Declassified |
| [`docs/production.md`](docs/production.md) | daily.py, publish.py, cron, fingerprint |
| [`docs/testing.md`](docs/testing.md) | running tests, browser checks, cache busting |
| [`docs/dashboard-header-filters.md`](docs/dashboard-header-filters.md) | header layout, periods, format / GT switches, minimum entries |
| [`docs/dashboard-tiles-panels.md`](docs/dashboard-tiles-panels.md) | tiles, panel titles, charts, Factions / Podium / Trends tabs |
| [`docs/dashboard-map.md`](docs/dashboard-map.md) | the Events-tab world / town map |

## Conventions

- Code identifiers and comments in English; user-facing text in both Czech and English.
- Console output of the scripts is English; the dashboard and Excel are bilingual.
