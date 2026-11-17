# Production: daily update, publishing

**Production** (see README "Daily update and publishing"): `dashboards.json` (not in git – the user's setup; template
`dashboards.json-example`) lists the public dashboards; `daily.py` crawls from (newest stored event of the game − 7 days) to today with `--refresh` (`crawl_start`; no gap after a pause), regenerates into `dashboards/<slug>/`
(deleted first) – only when the fingerprint changed (agreed with the user: `daily.fingerprint` = the game's DB rows
without `fetched_at`, read in batches; WU cards; the KT Classified list without `checked`; all `*.py`, `sources/`,
`template/`; the dashboards.json arguments; state in `data/generated/<slug>.json`, `--force`; `generate.py` itself
always generates). Stored raw data must therefore be deterministic: ChampionsHub returns `event.admins` in any
order, `championshub._stable` sorts them – check a new source with two crawls of the same days. Then `publish.py` uploads changed files (SHA-256 state in `data/published/`) over FTP
(explicit TLS when offered) with lftp, login in `secrets/hosting.json` (never print it). Cron runs `cron/run-daily.sh`
(`git pull` + `daily.py`; not in git, template `cron/run-daily.sh-example`). The user's production machine, paths and
deployment are in `CLAUDE.local.md` (not in git) – never put details of the user's setup into tracked files.

**Spearhead** (`generate.HOST_GAMES`): its dashboard also uses the Age of Sigmar data in the database, so its fingerprint
has a `host` part (the AoS games' data) and its entry in `dashboards.json` goes **after** Age of Sigmar – it then sees
the AoS events crawled the same night. Its own crawl downloads only the BCP Spearhead category.
