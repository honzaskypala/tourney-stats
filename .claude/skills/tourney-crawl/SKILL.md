---
name: tourney-crawl
description: Start a crawl of one game for a period on the local machine or the NAS, report progress every 10 minutes, then regenerate that game's dashboards on the same machine and report problems. Use for /tourney-crawl <game> <period> <lokál|nas>, e.g. "/tourney-crawl 40k 2023 lokál", "/tourney-crawl killteam 2021-03 – 2021-08 nas".
argument-hint: <game> <period> <lokál|nas>
model: haiku
---

# /tourney-crawl – long crawl with progress reports and regeneration

Arguments: `$ARGUMENTS`

Talk to the user in Czech, plainly. Never print or log tokens (`secrets/`). Keep `--delay` at its default of 2 s. Do not
add browser-like headers. Never commit, push or publish to the hosting.

## 1. Parse the arguments

- **Game**: pass the user's name to `crawl.py --game` as written ("40k", "killteam", "underworlds" all work; crawl.py
  resolves it and prints the canonical name in its log).
- **Period**:
  - A year `2021` means 2021-01-01 – 2021-12-31.
  - A month `2021-03` means the whole month.
  - A range `A – B` (also `A..B`, `od A do B`) is used as given.
  - Cap the end at today.
- **Target**: `lokál` / `lokal` / `local` → local. `nas` → the NAS.
- If anything is missing or ambiguous, ask with AskUserQuestion before starting.

## 2. Pre-checks

- **NAS reachable** (NAS target only): `ssh -o BatchMode=yes -o ConnectTimeout=15 -o LogLevel=ERROR nas.local true`.
- **No crawl already running**: `sh .claude/skills/tourney-crawl/status.sh <target>` must not say `crawl: RUNNING`. If it does,
  show what is running and ask whether to start anyway. Two crawlers may run in parallel; the DB waits for locks.
  - On the NAS, `status.sh` also prints `daily: RUNNING` while the daily job's container is up (cron at 4:30, about
    50 minutes). Mention it; a crawl started meanwhile just waits for DB locks.
- **Dashboards to regenerate**:
  - Read `dashboards.json` on the target. On the NAS use `ssh nas.local cat ~/tourney-stats/dashboards.json`.
  - Pick the entries whose `game` is the same game. Compare loosely: "40k" = "warhammer 40,000", "killteam" = "kill team".
  - If there are none, say that nothing will be regenerated and continue.

## 3. Start the crawl in the background

Local:

    nohup .venv/bin/python crawl.py --game "<game>" --start A --end B > /dev/null 2>&1 &

NAS (production runs in Docker, see `docs/production.md`; the exact paths and the cron line are in
`CLAUDE.local.md`). Docker there needs `sudo` and Claude cannot type the password, so **the user starts the container**:
show this command in a `bash` code block (one line, no `$`), have the user run it in their terminal and wait for their
word that it ran. It is the daily job's container (compose file `daily.yaml`) as a plain `docker run` with a different `--name` (the daily job uses `tourney-stats`, a second
container of the same name would not start), `-d` (returns at once, the crawl keeps running), `-w` (the image has no
working directory) and `crawl.py` instead of `run-daily.sh` (no `git pull`):

    ssh -t nas.local 'sudo docker run -d --rm --init --name tourney-stats-crawl --user 1000:10 -e HOME=/home/jsk -v /home/jsk/tourney-stats:/home/jsk/tourney-stats -v /home/jsk/tourney-stats-env:/home/jsk/tourney-stats-env:ro -w /home/jsk/tourney-stats tourney-stats python3 crawl.py --game "<game>" --start A --end B'

If `CLAUDE.local.md` changed the paths, the user or UID, take them from there. If it says the container already exists,
a crawl started this way is still running – check it with `status.sh`. Everything after this (`status.sh`, reading logs)
works over plain `ssh nas.local` without sudo: the container runs as the same user, so `logs/` is readable and the
crawl process is visible in the host's `ps`.

crawl.py writes its own log to `logs/crawl-<YYYYmmdd-HHMMSS>-<game-slug>.log`.

1. After ~20 s, run `sh .claude/skills/tourney-crawl/status.sh <target>`.
2. Note the log path it shows, the start time and the canonical game name from the log's first lines. If the log is
   not new, or it shows an error, report that and stop.

## 4. Monitoring (CronCreate, recurring, session-only)

Create Job A and tell the user that it lives only in this Claude session.

**Job A – progress, `3-59/10 * * * *`.** The prompt must be self-contained and include:
- the target;
- the log path;
- the game and period;
- the start time;
- the dashboards' slugs;
- the instructions below.

1. Run `sh .claude/skills/tourney-crawl/status.sh <target> <log>`.
2. Report briefly in Czech:
   - the phase: BCP list / results / pairings, ChampionsHub, Shadeglass, New Recruit;
   - progress N/total;
   - the rate, computed from the previous report;
   - a **pessimistic** estimated end.
   - For the estimate, use about 28 events/min per BCP phase. Results and pairings are separate phases with the same
     event count. Add the later sources (ChampionsHub, New Recruit), which take minutes to tens of minutes. Round up.
3. When the status says `crawl: finished`:
   - Read the end of the log and summarise:
     - totals per source;
     - errors, warnings, `!` lines and tracebacks;
     - the number of API calls.
   - Run step 5.
   - CronDelete Job A.

**No context job.** A cron-fired `/compact` does not compact: it arrives as an ordinary message (checked
2026-11-15). Automatic compaction does the work, so create only Job A.

## 5. Regenerate the game's dashboards on the target (only after a crawl without fatal errors)

For each slug from step 2:

    daily.py --only <slug> --days 1 --force --no-upload

- This crawls only today again, regenerates into `dashboards/<slug>/` and keeps daily.py's fingerprint state
  consistent. `--no-upload` means nothing goes to the hosting; on the NAS the 4:30 cron uploads the changed files.
- Local: `.venv/bin/python daily.py …`.
- NAS: the user starts it the same way as in step 3, with `--name tourney-stats-daily-<slug>` and
  `python3 daily.py --only <slug> --days 1 --force --no-upload` instead of `crawl.py …`. (The container
  `tourney-stats` is the 4:30 cron's – do not reuse that name.) One command per slug, one after another.
  - A big game takes tens of minutes. Watch the newest `logs/daily-*.log` with Job A's 10-minute rhythm
    (`status.sh nas <log>`; `daily: RUNNING` tells whether it is still running). Keep Job A until it finishes, and
    adjust Job A's prompt accordingly.
  - Report the running time and the end.

**Evaluate the generator output with a Sonnet subagent** (this skill runs on Haiku, which is enough for the status
checks but not for judging the data): call the Agent tool with `model: "sonnet"`, `subagent_type: "general-purpose"`, a
self-contained prompt – the path of the newest `logs/generate-*-<game>.log`, the previous generate log of the same game
for comparison, the checklist below, and the rules in this file and in the project's CLAUDE.md "Data rules" (read-only:
the subagent must not change code, commit or run crawls). Pass its findings to the user in Czech, plainly, and
suggest the fixes yourself.

Read the generator output in the log and report:
- event counts per source and the total;
- excluded events per reason;
- "results not downloaded yet";
- unrecognised countries and towns without coordinates – new ones compared with what you know (Brzozówka stays
  without coordinates, agreed with the user);
- excluded event names, and remaining event names that look like another game (Combat Patrol, Spearhead, Kill Team,
  AoS in 40K, card games…); a non-AoS "Spearhead" before 2024-07-13 is just a name – do not report it (agreed with
  the user);
- faction merges that look wrong;
- every ERROR or traceback.

Suggest fixes; do not make code changes without asking.

## Self-improvement

If you hit a blocker not covered here, solve it and update this file for next time.
