[Input Router] Notes on /Users/jsk/Developer/Tourney-stats/docs/production.md. Haiku (a helper model) read this file for this task and wrote these notes.
Text file, 116 lines. Haiku read all 116 lines. Refs like L120-L140 are line numbers in the real file.

**Task first (creating one directory)**

- The file does not describe a generic directory. The only directories it names are `dashboards/<slug>/` (L4, L7, L22-L24) and `data/generated/`, `data/published/`, `logs/`, `logs/reports/`, `secrets/`, `cron/`, `docker/`, `monitor/` (L9, L95, L105, L18-L19, L113).
- A dashboard folder is produced by `daily.py` / `generate.py`, not by hand (L4, L24). `daily.py` deletes `dashboards/<slug>/` first before regenerating (L4-L5).
- A folder in `dashboards/` needs `about.json` (name, start, end) and `dashboards.js` (L22-L23). Folders without `about.json` are skipped until regenerated (L24-L25).
- A new public dashboard must be added to `dashboards.json` with its `url` (L27, L33). Every machine's `dashboards.json` must list ALL public dashboards (L33). A dashboard generated elsewhere uses `"manual": true` (L29-L33). `"name"` must also be in the NAS's `dashboards.json` (L33-L34).
- `dashboards.json` is `{"footer": {...}, "dashboards": [...]}`; the bare list is still read (L36-L37).
- Spearhead (`generate.HOST_GAMES`) must go after Age of Sigmar in `dashboards.json` (L68-L70).
- `dashboards.json` and `dashboards.json-example` (L3), `CLAUDE.local.md` (L19-L20), and `secrets/` (L18, L109-L112) are not tracked. Never put the user's setup details into tracked files (L20). Never print secrets (L18, L111-L112).
- Fingerprint: `daily.fingerprint` covers the DB rows, `*.py`, `sources/`, `games/`, `template/`, and the dashboards.json arguments (L5-L7). Footer, banner, analytics, description and links are not in the fingerprint (L40, L51, L62, L45).
- Each folder's `dashboards.js` is written by `links.write_local` and refreshes all other folders' link lists (L24).

**Rest of the part (L1-L116)**

- L3-L9: daily job. `daily.py --refresh` crawls from newest stored event minus 7 days (`crawl_start`). Regenerates only when the fingerprint changed. Stored raw data must be deterministic (`championshub._stable`, L8-L9).
- L9: `daily.pipeline` runs one crawl and one `generate.py` at a time (2 s API limit; NAS has 4 cores and 7.7 GB RAM as of 2026-12-06). `--serial` disables it. `run` logs peak memory (`os.wait4`).
- L9-L10: `publish.py` uploads changed files via FTP (explicit TLS when offered), state in `data/published/`. `publish.SHARED` files go to the parent of `remote`, `common/` and the domain root (L10-L12).
- L12-L17: `robots.txt` and `sitemap.xml` exist only in the upload. `<lastmod>` comes from `about.json` "end". Landing page from top-level `"home"`; rebuilt in the first 7 days of a month, after a code change (`code_hash`), or with `--only landing`. `web/.htaccess` is uploaded by hand with lftp (L18).
- L18-L19: cron runs `cron/run-daily.sh` (template `cron/run-daily.sh-example`).
- L36-L42: footer (`links.footer_for`, `window.TOURNEY_FOOTER`, `[sources]`, `[game]` placeholders).
- L44-L48: banner (`"banner"` with `until`, `#promo`, `window.TOURNEY_BANNER`) and `"sitemap_extra"` (no `<lastmod>`).
- L50-L54: Google Analytics `"analytics"`, must match `G-[A-Z0-9]+`, web only.
- L56-L66: meta description, `<title>`, og tags, canonical (web and local; not in fingerprint).
- L72-L83: Docker image from `docker/Dockerfile`; repository mounted at same path; `daily.yaml` on NAS; `--name tourney-stats`; pin library versions.
- L85-L116: weekly log check on Mondays 07:00 via `monitoring.yaml` and `docker/Dockerfile.claude`. `monitor/weekly.py`, `monitor/logfacts.py`, `monitor/weekly-prompt.md`. States: Stav OK | Varování | Chyby. Model Haiku, `secrets/claude.token`, `secrets/weekly-report.json`, `/fire` endpoint (beta header `experimental-cc-routine-2026-04-01`).

**Full text:** `/Users/jsk/Developer/Tourney-stats/docs/production.md`, lines L1-L116. Read the specific line range above before acting.

These notes cover the whole file and were written for this task. You do not need to read the file again to check them.
Read exact lines of /Users/jsk/Developer/Tourney-stats/docs/production.md (offset and limit, for example offset 120, limit 40) only when you must quote exact text, or right before you Edit or Write this file. A range under 100 lines and under about 2,000 tokens; if the lines are long, use a smaller limit, for example 10, passes through as exact text.
Reading this file again, or a range of 100 lines or more or over about 2,000 tokens, returns these same notes. For the exact text of all of it, ask the person to type /input-router full, then read it again.