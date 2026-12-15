# Production: daily update, publishing

**Production** (see README "Daily update and publishing"): `dashboards.json` (not in git – the user's setup; template
`dashboards.json-example`) lists the public dashboards; `daily.py` crawls from (newest stored event of the game − 7 days) to today with `--refresh` (`crawl_start`; no gap after a pause), regenerates into `dashboards/<slug>/`
(deleted first) – only when the fingerprint changed (agreed with the user: `daily.fingerprint` = the game's DB rows
without `fetched_at`, read in batches; WU cards; the KT Classified list without `checked`; all `*.py`, `sources/`,
`games/`, `template/`; the dashboards.json arguments; the day of the newest past event of the game, so an announced event that has taken place since counts without a change of the data; state in `data/generated/<slug>.json`, `--force`; `generate.py` itself
always generates). Stored raw data must therefore be deterministic: ChampionsHub returns `event.admins` in any
order, `championshub._stable` sorts them – check a new source with two crawls of the same days. **Pipeline** (agreed with the user): `daily.pipeline` crawls the next dashboards on a background thread while the previous one is fingerprinted, generated and uploaded – never two crawls (2 s API limit) or two `generate.py` (on the NAS, which has 4 cores and 7.7 GB RAM as of 2026-12-06 – the former NAS had one core and 256 MB) at once; `crawl_waits` makes a crawl wait for earlier dashboards that read its game. `--serial` turns it off (e.g. if the NAS swaps). The crawler's console output (`Relay`) is kept in a temporary file in `logs/` (not `/tmp`, RAM on the NAS) while the previous dashboard is built, shown when its dashboard's turn comes and then passed straight through (the first crawl at once); `run` logs each child's peak memory (`os.wait4`). Then `publish.py` uploads changed files (SHA-256 state with the host and `remote` in `data/published/`) over FTP
(explicit TLS when offered; `publish.SHARED` files – the libraries, `favicon.ico`, `robots.txt` and `sitemap.xml` –
go to the parent of `remote`, `common/` and the domain root, with `index.html` rewritten to `../common/…` by
`publish.web_index`). `robots.txt` and `sitemap.xml` exist only in the upload (`links.web_root_files` via
`web_overrides`, agreed with the user: every crawler incl. AI bots allowed; `<lastmod>` (the landing page: meta "generated" of its data.js) = `about.json` "end" of each
dashboard's local folder, omitted without one – a `manual` dashboard published from another machine may thus upload
a sitemap with other dates, the next daily upload puts its own back). The web root holds the landing page (`landing.py`,
top-level `"home"` in `dashboards.json`; agreed with the user): `daily.py` rebuilds it after the dashboards in the first
7 days of a month, after a code change (`code_hash`) or with `--only landing`, and uploads it with `publish(…, root=True)`.
`web/.htaccess` is uploaded by hand to the web root (with lftp, login in `secrets/hosting.json`, never print it). Cron runs `cron/run-daily.sh`
(`git pull` + `daily.py`; not in git, template `cron/run-daily.sh-example`). The user's production machine, paths and
deployment are in `CLAUDE.local.md` (not in git) – never put details of the user's setup into tracked files.

**Other dashboards** (`links.py`, agreed with the user): the drop-down beside the game's name. Each folder in
`dashboards/` has `about.json` (name, start, end) and `dashboards.js` (`window.TOURNEY_LINKS`: label + href of the
OTHER dashboards); `generate.py` writes them and refreshes the lists of all other folders (`links.write_local`; folders
without `about.json` are skipped until regenerated). Locally the links are relative (`../<folder>/index.html`) and a
game with several dashboards (the current one counts) gets "start – end" in its label. On the web hosting the list comes
from `dashboards.json` (`url`; label = its optional `"name"`, else `about.json` of the folder, else `game`):
`daily.py` passes `links.web_overrides` to `publish.publish`, which uploads that `dashboards.js` (and `index.html` with
its `?v=`) instead of the local files and hashes the override – so a dashboard generated on another machine and listed in `dashboards.json` with
`"manual": true` links to the web copies while the local folder links to the local ones. A dashboard updated by hand on
another machine (e.g. Spearhead on the local machine…) is listed in `dashboards.json` of the machine that
does not update it with `"manual": true` (`daily.py` skips it unless named in `--only`; it is only offered in the menus –
every machine's `dashboards.json` must list ALL public dashboards with their `url`). `"name"` must
be in the NAS's `dashboards.json` too (a dashboard the NAS does not generate has no `about.json`).

**Extra footer line** (agreed with the user): `dashboards.json` is `{"footer": {lang: text}, "dashboards": [...]}`
(`links.load_config`; the older bare list is still read, without a global footer). An entry's own `"footer"` replaces
the global one (`links.footer_for`); neither → no line. It goes into `dashboards.js` as `window.TOURNEY_FOOTER`
(web: `web_overrides`; locally `write_local` reads `dashboards.json` beside `dashboards/`, folder name = slug), so it is
not part of the fingerprint – a change is uploaded by the next run without regenerating. `app.js` shows
`TOURNEY_FOOTER[lang] || .en` as the last footer line, `[sources]` replaced by the dashboard's sources
(`Intl.ListFormat`, disjunction: "A, B, or C" / "A, B nebo C"), `[game]` by `meta.game`.

**Promo strip and extra sitemap pages** (agreed with the user, 2026-12-01): `"banner"` (`{"text": {lang: text}, "url",
"until"}`, top level or entry, `links.banner_for` like the footer) goes into `dashboards.js` as `window.TOURNEY_BANNER`
(not part of the fingerprint); `app.js` `renderBanner` shows it as `#promo` above the tiles while
`Date.now() < Date.parse(until)`. The top-level `"sitemap_extra"` (URLs) is appended by `links.web_root_files` to the
sitemap of the same site, once, without `<lastmod>`, so pages outside Tourney-stats survive every rewrite.

**Google Analytics** (agreed with the user, 2026-12-02): `"analytics"` (GA4 measurement ID, top level or entry,
`links.analytics_for` like the footer) – `links.set_analytics` puts gtag.js before `</head>` in `web_overrides` only
(never in the local folder, not in the fingerprint). An ID not matching `G-[A-Z0-9]+` is skipped with a warning
(it is written into a script, and a typo must not stop `daily.py`). No custom events; whether GA4's enhanced
measurement counts the tab changes (`location.hash`) as page views depends on its "browser history events" setting.

**Meta description** (agreed with the user): `"description"` (`{lang: text}`) at the top level or in an entry, the entry's
own one wins (`links.description_for`, like the footer). `links.set_description` puts it into `index.html` as
`<meta name="description" content="<en, else the first language>" data-<lang>="…">` after the viewport meta,
`[game]` = `about.json` "name", `[sources]` = `about.json` "sources" joined by `links.or_list` (the Python twin of the
`Intl.ListFormat` disjunction); `i18n.js` copies `data-<lang>` into `content` for the page's language. Written by
`links.write` (locally, every `write_local`), `links.write_description` (after `generate.write_index`, which writes
`index.html` anew) and `web_overrides` (upload) – not part of the fingerprint either. The same `set_description` also
writes `<title>` = `links.TITLE` (the English `pageTitle` of `i18n.js`) with `about.json` "name", `og:type`,
`og:title`, `og:description` (the English text) and – with the entry's `url` (`links.url_for`) – `og:url` and
`<link rel="canonical">` (after `<title>`; for crawlers and link previews that do not run JavaScript). No `og:image`
and no meta keywords (search engines ignore them).

**Spearhead** (`generate.HOST_GAMES`): its dashboard also uses the Age of Sigmar data in the database, so its fingerprint
has a `host` part (the AoS games' data) and its entry in `dashboards.json` goes **after** Age of Sigmar – it then sees
the AoS events crawled the same night. Its own crawl downloads only the BCP Spearhead category.

**Docker** (agreed with the user, 2026-12-06): production runs the daily job in a container of the image built from
`docker/Dockerfile` (Python 3.11, git, lftp, ssh, `openpyxl`, `pypdf`; README "Running in Docker"). The image holds the
runtime only: the repository (code, `data/`, `logs/`, `dashboards/`, `secrets/`, `dashboards.json`) is mounted at the
same path as on the host, so `git pull` inside the job still deploys code and nothing in the image needs a rebuild
except a library or Python upgrade. The container runs as the owner of the mounted files (build arguments `USER_ID`,
`GROUP_ID`, `HOME_DIR`) and with the machine's time zone (`TZ`), is started with `--rm --init --name tourney-stats`
(a second start fails while a run is in progress) and writes its console output to `logs/cron-last.out`. On the NAS cron
starts it through a compose file (`docker compose -f <env>/docker/daily.yaml run --rm -T --name tourney-stats daily`,
agreed with the user, 2026-12-15; template `docker/daily.yaml-example`): the same image, mounts and user, the image is built
from the Dockerfile next to the compose file only when it does not exist, `--name` keeps the fixed container name. The job's
wrapper inside the container is `cron/run-daily.sh` (example: `cron/run-daily.sh-example`; `git pull` over ssh needs
`GIT_SSH_COMMAND` with a read-only deploy key). Pin library versions in the Dockerfile and rebuild deliberately.

**Weekly log check** (agreed with the user, 2026-12-13; it must not depend on any machine but the NAS): cron on the
host starts `docker compose run` of a compose file (`monitoring.yaml` in the env folder, template `docker/monitoring.yaml-example`,
agreed with the user, 2026-12-15) every Monday at 7:00. It runs a short-lived container (`--name tourney-stats-weekly`) of the image from
`docker/Dockerfile.claude`, built by the compose file only when it does not exist (the build arguments carry the user and time zone, so
no private copy of the Dockerfile is needed). The repository is mounted read-only except `logs/`, `secrets/` is an empty tmpfs with only the
two files the check needs mounted into `/run/secrets`; the console goes to `logs/weekly-last.out`, arguments after the service name
(`--no-fire`, `--today`) reach `monitor/weekly.py`. The image holds Python 3.11 + Claude Code from Anthropic's signed
apt repository (stable channel, no self-update – rebuild with `--no-cache` to update). The
week is always the 7 days ending with the run's day (agreed with the user: Monday's daily run ends before 7:00, so
the week is Tuesday to Monday morning; a run still in progress is reported as such).
`weekly.py` lists the week's logs by the date in their names. `monitor/logfacts.py` then computes the facts without a
model (agreed with the user, 2026-12-14, after two Haiku runs on the same logs gave different states): each daily run's
result (`Done.` / `Failed:` / unfinished – still running when written to in the last hour / missing day), start (file
name), length (to the file's modification time) and peak memory (`peak memory` lines), and the `ERROR` / `Traceback` /
`Failed` (error), `WARNING` (warning) and `  ! …` (notice) lines of all the week's logs grouped across the week (numbers
ignored, a notice by the text before its list). State: Chyby = an error line or a failed, unfinished or missing run;
Varování = a warning line or a peak above 3,000 MB; notices never change it; a failed Claude Code run turns OK into
Varování. The script writes the state, the week and the table of runs; `monitor/weekly-prompt.md` gives the facts to
`claude -p` on **Haiku** (the user's choice; `--model` / `WEEKLY_MODEL`) with read-only tools (`--tools
Read,Grep,Glob,Bash`, `--permission-mode dontAsk`, no MCP, deny rules for the secrets) which only writes the Czech summary, problems and
recommendations (it may open the logs for detail); the report (first line `Stav: OK | Varování | Chyby`) is saved to `logs/reports/weekly-<date of the run>.md`. The report is then POSTed as `text`
to the `/fire` endpoint of the cloud scheduled task "Týdenní report z NASu (Tourney-stats)" in the user's Claude
project, which posts it there as a new thread with a push notification. When Claude Code fails (expired token, no
output, 30 min timeout) the report is sent with the script's own list of problems, so a week without a report means
the job itself did not run. Authentication: `secrets/claude.token` from `claude setup-token` (subscription, valid one year; it cannot
do Remote Control or claude.ai connectors, hence `/fire`) – the report warns 30 days before it ends (by the file's
date) – and `secrets/weekly-report.json` (`{"url", "token"}`: the task's fire URL and API token, made on the web at
claude.ai/code/routines, shown once). `weekly.py` replaces both tokens with `[skryto]` in anything it writes or
sends; never print them. In the container the repository is mounted read-only except `logs/`, `secrets/` is
covered by an empty tmpfs and only those two files are mounted, read-only, in `/run/secrets` (`WEEKLY_SECRETS`).
The `/fire` endpoint is a research preview (beta header `experimental-cc-routine-2026-04-01`); a changed API shows
as `ERROR: the report was not sent` in `logs/weekly-last.out`.
