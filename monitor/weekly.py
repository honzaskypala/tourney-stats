#!/usr/bin/env python3
"""Weekly check of the production logs (agreed with the user, 2026-12-13; docs/production.md, "Weekly log check").

monitor/logfacts.py computes the facts of the week from the logs: the daily runs (result, length, peak memory), the
ERROR / WARNING / notice lines grouped across the week and the report's state (OK / Varování / Chyby) – so the state
and the numbers do not depend on the model (agreed with the user, 2026-12-14). Claude Code (`claude -p`, read-only
tools) then explains them in Czech (summary, problems, recommendations), and may open the logs for detail. The report
(state, week, Claude's text, the table of runs) is saved to logs/reports/weekly-<date of the run>.md and sent as
`text` to the /fire endpoint of a cloud scheduled task in the user's Claude project, which shows it there as a new
thread. When Claude Code fails, the report is sent with the script's own list of problems instead, so a missing
report always means that the job itself did not run.

    python3 monitor/weekly.py [--today YYYY-MM-DD] [--days 7] [--model haiku] [--no-fire]

Secrets (never printed or logged), in secrets/ or the directory in WEEKLY_SECRETS:
    claude.token          the long-lived token from `claude setup-token` (or CLAUDE_CODE_OAUTH_TOKEN; valid 1 year)
    weekly-report.json    {"url": "<the task's fire URL>", "token": "<the task's API token>"}
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "monitor"))
import common  # noqa: E402
import logfacts  # noqa: E402

PROMPT = os.path.join(HERE, "monitor", "weekly-prompt.md")
REPORT_DIR = os.path.join(common.LOG_DIR, "reports")
CLAUDE_TOKEN = "claude.token"
FIRE_CONFIG = "weekly-report.json"
MODEL = "haiku"                # agreed with the user: the check runs on Haiku
TIMEOUT = 30 * 60              # seconds for the whole Claude Code run
MAX_TEXT = 65536               # characters the /fire endpoint accepts in `text`
TOKEN_DAYS = 365               # a `claude setup-token` token is valid one year…
TOKEN_WARN_DAYS = 30           # …the report warns this many days before it ends
API_VERSION = "2023-06-01"
FIRE_BETA = "experimental-cc-routine-2026-04-01"
LOG_NAME = re.compile(r"^[A-Za-z0-9_]+-(\d{8})-\d{6}-.*\.log$")
LAST_CRON = "cron-last.out"


def secrets_dir():
    return os.environ.get("WEEKLY_SECRETS") or os.path.join(HERE, "secrets")


def week(today, days=7):
    """The checked period: `days` days ending with `today` – agreed with the user: the Monday 7:00 check comes after
    Monday's daily run, so it covers the runs from Tuesday to Monday morning."""
    return today - dt.timedelta(days=days - 1), today


def week_logs(names, start, end):
    """The log files (names in logs/) written from `start` to `end`, by the date in their name, in time order;
    `cron-last.out` last when present."""
    found = []
    for name in names:
        m = LOG_NAME.match(name)
        if m and start <= dt.datetime.strptime(m.group(1), "%Y%m%d").date() <= end:
            found.append(name)
    found.sort(key=lambda n: (LOG_NAME.match(n).group(1), n.split("-")[2], n))
    return found + ([LAST_CRON] if LAST_CRON in names else [])


def czech_period(start, end):
    return f"{start.day}. {start.month}. – {end.day}. {end.month}. {end.year}"


def token_note(path, today):
    """A Czech line for the report when the Claude Code token ends soon (its age from the file's date), else ""."""
    if not os.path.exists(path):
        return ""
    made = dt.date.fromtimestamp(os.path.getmtime(path))
    ends = made + dt.timedelta(days=TOKEN_DAYS)
    if (ends - today).days <= TOKEN_WARN_DAYS:
        return (f"Token Claude Code (soubor z {made.day}. {made.month}. {made.year}) přestane platit kolem "
                f"{ends.day}. {ends.month}. {ends.year}: spusťte znovu `claude setup-token` a nahraďte "
                "secrets/claude.token na NASu.")
    return ""


def build_prompt(template, start, end, files, facts):
    listing = "\n".join(f"- logs/{name}" for name in files) or "- (none – no log file of this week was found)"
    return (template.replace("[start]", start.isoformat()).replace("[end]", end.isoformat())
            .replace("[files]", listing).replace("[facts]", logfacts.describe(facts)))


def compose(facts, body, note=""):
    """The whole report: the script's state and week, Claude's text (or the script's own), the table of runs."""
    parts = [f"Stav: {report_state(facts, body)}",
             f"Týden: {czech_period(facts['start'], facts['end'])}", "", body.strip()]
    if note:
        parts += ["", "## Token", note]
    parts += ["", "## Běhy", logfacts.runs_table(facts)]
    return "\n".join(parts)


def report_state(facts, body):
    state = logfacts.state(facts)
    if state == logfacts.STATE_OK and body.startswith(CLAUDE_FAILED):
        return logfacts.STATE_WARNINGS        # the check itself did not work
    return state


CLAUDE_FAILED = "## Shrnutí\nClaude Code selhal"


def fallback_body(facts, reason):
    """The report's text without Claude Code: the reason and the script's list of problems."""
    problems = logfacts.fallback_problems(facts)
    return (f"{CLAUDE_FAILED}: {reason}\nStav, běhy a problémy níže spočítal skript bez modelu.\n"
            + (f"\n## Problémy\n{problems}" if problems else ""))


def claude_command(model, deny_dirs):
    """`claude -p` with read-only tools: Read/Grep/Glob and Bash, where `dontAsk` lets only the read-only commands
    run; no MCP, nothing that would wait for a person, nothing kept after the run."""
    deny = ["mcp__*"]
    for d in deny_dirs:
        deny += [f"Read(/{d}/**)", f"Grep(/{d}/**)", f"Bash(* {d}*)"]
    return ["claude", "-p", "--model", model, "--output-format", "text", "--no-session-persistence",
            "--tools", "Read,Grep,Glob,Bash", "--permission-mode", "dontAsk", "--permission-prompts", "none",
            "--disallowedTools", *deny]


def scrub(text, secrets):
    """The report must never carry a secret, even if a log showed one."""
    for s in secrets:
        if s and len(s) >= 8:
            text = text.replace(s, "[skryto]")
    return text


def fire_text(report):
    if len(report) <= MAX_TEXT:
        return report
    cut = "\n\n… (zkráceno, celý report je v logs/reports/ na NASu)"
    return report[:MAX_TEXT - len(cut)] + cut


def fire(url, token, text, timeout=60):
    """POST the report to the scheduled task's /fire endpoint; the URL of the new session."""
    req = urllib.request.Request(url, data=json.dumps({"text": text}).encode("utf-8"), method="POST", headers={
        "Authorization": f"Bearer {token}", "anthropic-version": API_VERSION, "anthropic-beta": FIRE_BETA,
        "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8")).get("claude_code_session_url", "")


def read_secret(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return ""


def report_text(output):
    """Claude Code's part of the report: from its first `## ` heading on, without a code fence around it and
    without lines or sections the script writes itself (Stav, Týden, Běhy); empty when there is no heading."""
    m = re.search(r"^## ", output, re.M)
    if not m:
        return ""
    text = re.sub(r"\n```\s*$", "", output[m.start():].strip())
    text = re.sub(r"^(Stav|Týden):.*\n?", "", text, flags=re.M)
    text = re.sub(r"^## Běhy\b.*?(?=^## |\Z)", "", text, flags=re.M | re.S)
    return text.strip()


def run_claude(prompt, model, token, deny_dirs):
    """(report, failure reason): exactly one of them is set."""
    env = dict(os.environ, DISABLE_AUTOUPDATER="1")
    if token:
        env["CLAUDE_CODE_OAUTH_TOKEN"] = token
    try:
        p = subprocess.run(claude_command(model, deny_dirs), input=prompt, capture_output=True, text=True,
                           cwd=HERE, env=env, timeout=TIMEOUT)
    except FileNotFoundError:
        return None, "Claude Code (příkaz claude) není nainstalovaný."
    except subprocess.TimeoutExpired:
        return None, f"Claude Code neskončil do {TIMEOUT // 60} minut."
    out = report_text(p.stdout)
    if p.stderr.strip():
        print("claude stderr:\n" + p.stderr.strip()[-2000:], file=sys.stderr)
    if p.returncode != 0 or not out:
        # a failure inside the run (e.g. an expired token) is printed as the result on stdout
        why = (p.stdout.strip() or p.stderr.strip())[-500:] or "bez výstupu"
        return None, f"Claude Code skončil s kódem {p.returncode}: {why}"
    return out, None


def main():
    args = parse_args()
    today = common.parse_date(args.today) if args.today else dt.date.today()
    start, end = week(today, args.days)
    files = week_logs(os.listdir(common.LOG_DIR), start, end)   # before this run's own log exists
    common.start_log("weekly", "report")
    secrets = secrets_dir()
    token = os.environ.get("CLAUDE_CODE_OAUTH_TOKEN") or read_secret(os.path.join(secrets, CLAUDE_TOKEN))
    try:
        fire_cfg = json.loads(read_secret(os.path.join(secrets, FIRE_CONFIG)) or "{}")
    except ValueError:
        fire_cfg = {}
    hidden = [token, fire_cfg.get("token", "")]

    facts = logfacts.scan(common.LOG_DIR, files, start, end)
    print(f"Week {start} – {end}: {len(files)} log files, {len(facts['runs'])} daily runs, "
          f"{len(facts['problems'])} problems, state {logfacts.state(facts)}, model {args.model}")
    with open(PROMPT, encoding="utf-8") as fh:
        prompt = build_prompt(fh.read(), start, end, files, facts)
    deny_dirs = sorted({os.path.abspath(secrets), os.path.join(HERE, "secrets")})
    body, failure = run_claude(prompt, args.model, token, deny_dirs)
    if failure:
        failure = scrub(failure, hidden)
        print(f"ERROR: {failure}", file=sys.stderr)
        body = fallback_body(facts, failure)
    report = scrub(compose(facts, body, token_note(os.path.join(secrets, CLAUDE_TOKEN), today)), hidden)

    os.makedirs(REPORT_DIR, exist_ok=True)
    path = os.path.join(REPORT_DIR, f"weekly-{end.isoformat()}.md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(report + "\n")
    print(f"Report: {os.path.relpath(path, HERE)} ({len(report)} characters)")

    if args.no_fire:
        return
    if not fire_cfg.get("url") or not fire_cfg.get("token"):
        sys.exit(f"ERROR: {FIRE_CONFIG} with \"url\" and \"token\" is missing – the report was not sent")
    try:
        print(f"Sent: {fire(fire_cfg['url'], fire_cfg['token'], fire_text(report))}")
    except (urllib.error.URLError, OSError, ValueError) as e:
        detail = e.read().decode("utf-8", "replace")[:500] if isinstance(e, urllib.error.HTTPError) else ""
        sys.exit(f"ERROR: the report was not sent – {scrub(str(e) + ' ' + detail, hidden)}")
    if failure:
        sys.exit(1)


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--today", help="the run's date (default: today); the week is the 7 days ending with it")
    ap.add_argument("--days", type=int, default=7, help="days before --today to check (default 7)")
    ap.add_argument("--model", default=os.environ.get("WEEKLY_MODEL", MODEL), help=f"Claude model (default {MODEL})")
    ap.add_argument("--no-fire", action="store_true", help="only write the report, do not send it")
    return ap.parse_args()


if __name__ == "__main__":
    main()
