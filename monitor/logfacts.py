"""Facts of one week of production logs, computed without a model (agreed with the user, 2026-12-14): the daily runs
and their result, length and peak memory, and the ERROR / WARNING / notice lines grouped across the week. The state
of the weekly report (OK / Varování / Chyby) is decided here, so it does not vary between two runs of the model;
Claude Code only explains these facts in words (monitor/weekly.py)."""
import datetime as dt
import os
import re

NAME = re.compile(r"^(?P<script>[A-Za-z0-9_]+)-(?P<day>\d{8})-(?P<time>\d{6})-(?P<game>.*)\.log$")
ERROR = re.compile(r"^(ERROR\b|Traceback \(most recent call last\)|Failed\b)")
WARNING = re.compile(r"^WARNING\b")
NOTICE = re.compile(r"^\s*! ")              # "  ! towns without coordinates …", "  ! HTTP Error 502 – retrying …"
DASHBOARD = re.compile(r"^=== (\S+)")       # daily.py: "=== kill-team (kill team, since …)"
STEP = re.compile(r"^\s*\$ (\S+)")          # daily.py: "  $ generate.py --game …"
PEAK = re.compile(r"^\s*peak memory (\d+) MB")
RUNNING_MINUTES = 60      # a daily log without its last line, written to this recently, is a run still in progress
MEMORY_LIMIT_MB = 3000    # the NAS has 7.7 GB (docs/production.md)
STATE_ERRORS, STATE_WARNINGS, STATE_OK = "Chyby", "Varování", "OK"
WEEKDAYS = ["po", "út", "st", "čt", "pá", "so", "ne"]
RESULTS = {"done": "Done.", "failed": "Failed", "running": "ještě běží", "unfinished": "nedokončen (bez Done. a Failed:)",
           "missing": "chybí – denní běh neproběhl"}


def parse_name(name):
    """(script, start datetime, game) of a log file name, or None."""
    m = NAME.match(name)
    if not m:
        return None
    return m["script"], dt.datetime.strptime(m["day"] + m["time"], "%Y%m%d%H%M%S"), m["game"]


def classify(line):
    if ERROR.match(line):
        return "error"
    if WARNING.match(line):
        return "warning"
    if NOTICE.match(line):
        return "notice"
    return None


def group_key(kind, line):
    """Lines that differ only in numbers are one problem; a notice that lists items ("…: A (1), B (2)") is one
    problem by the text before its list."""
    text = line.strip()
    if kind == "notice" and ": " in text:
        text = text.split(": ", 1)[0]
    return kind, re.sub(r"\d+", "#", text)[:200]


def new_problem(kind, key):
    return {"kind": kind, "key": key, "count": 0, "days": set(), "logs": set(), "example": ""}


def scan_lines(lines, day, label, problems):
    """Add the problem lines of one log to `problems` (key → problem). A Traceback's example is its exception line."""
    traceback = None
    for raw in lines:
        line = raw.rstrip("\n")
        if traceback is not None and line and not line.startswith(" "):
            traceback["example"] = line.strip()[:300]
            traceback = None
        kind = classify(line)
        if not kind:
            continue
        key = group_key(kind, line)
        p = problems.setdefault(key, new_problem(kind, key[1]))
        p["count"] += 1
        p["days"].add(day)
        p["logs"].add(label)
        if line.startswith("Traceback"):
            traceback = p
        else:
            p["example"] = line.strip()[:300]


def daily_run(lines, started, mtime, now):
    """One daily run from its log (daily.py prints only its own lines there; the crawls and generations have
    their own logs)."""
    result, failed, dashboard, step = "unfinished", "", "", ""
    peaks = []
    for raw in lines:
        line = raw.rstrip("\n")
        m = DASHBOARD.match(line)
        if m:
            dashboard = m[1]
        m = STEP.match(line)
        if m:
            step = m[1]
        m = PEAK.match(line)
        if m:
            peaks.append((int(m[1]), step, dashboard))
        if line == "Done.":
            result = "done"
        elif line.startswith("Failed:"):
            result, failed = "failed", line[len("Failed:"):].strip()
    ended = dt.datetime.fromtimestamp(mtime)
    if result == "unfinished" and now - ended < dt.timedelta(minutes=RUNNING_MINUTES):
        result = "running"
    return {"day": started.date(), "start": started.strftime("%H:%M"),
            "minutes": max(0, round((ended - started).total_seconds() / 60)), "result": result, "failed": failed,
            "peak": max(peaks) if peaks else None}


def scan(log_dir, names, start, end, now=None):
    """The facts of the week from the log files `names` in `log_dir` (from weekly.week_logs)."""
    now = now or dt.datetime.now()
    runs, problems = [], {}
    for name in names:
        parsed = parse_name(name)
        if not parsed:
            continue                      # cron-last.out: the last run only, its lines are in the other logs too
        script, started, game = parsed
        path = os.path.join(log_dir, name)
        with open(path, encoding="utf-8", errors="replace") as fh:
            lines = fh.readlines()
        if script == "daily":
            runs.append(daily_run(lines, started, os.path.getmtime(path), now))
        scan_lines(lines, started.date(), f"{script} {game}".strip(), problems)
    days = {r["day"] for r in runs}
    day, missing = start, []
    while day <= end:
        if day not in days:
            missing.append(day)
        day += dt.timedelta(days=1)
    order = {"error": 0, "warning": 1, "notice": 2}
    return {"start": start, "end": end, "runs": sorted(runs, key=lambda r: (r["day"], r["start"])), "missing": missing,
            "problems": sorted(problems.values(), key=lambda p: (order[p["kind"]], -p["count"], p["key"]))}


def state(facts):
    """Chyby: a failed, unfinished or missing daily run or an ERROR / Traceback line; Varování: a WARNING line or a
    peak memory above MEMORY_LIMIT_MB; else OK. Notices ("!") do not change the state."""
    bad_run = any(r["result"] in ("failed", "unfinished") for r in facts["runs"])
    if bad_run or facts["missing"] or any(p["kind"] == "error" for p in facts["problems"]):
        return STATE_ERRORS
    if any(p["kind"] == "warning" for p in facts["problems"]) or high_memory(facts):
        return STATE_WARNINGS
    return STATE_OK


def high_memory(facts):
    return [r for r in facts["runs"] if r["peak"] and r["peak"][0] > MEMORY_LIMIT_MB]


def czech_day(day):
    return f"{WEEKDAYS[day.weekday()]} {day.day}. {day.month}."


def runs_table(facts):
    """The "Běhy" table of the report, in Czech, one row per daily run and per missing day."""
    rows = [(r["day"], r["start"], f"{r['minutes']} min",
             RESULTS[r["result"]] + (f": {r['failed']}" if r["failed"] else ""),
             f"{r['peak'][0]} MB ({r['peak'][1]} {r['peak'][2]})".replace(" )", ")") if r["peak"] else "–")
            for r in facts["runs"]]
    rows += [(day, "–", "–", RESULTS["missing"], "–") for day in facts["missing"]]
    lines = ["| Den | Start | Délka | Výsledek | Nejvíc paměti |", "|---|---|---|---|---|"]
    lines += [f"| {czech_day(d)} | {s} | {m} | {res} | {mem} |" for d, s, m, res, mem in sorted(rows, key=lambda x: (x[0], x[1]))]
    return "\n".join(lines)


def describe(facts):
    """The facts as plain text for the model's prompt (English labels; days as ISO dates)."""
    out = [f"State (decided by the script, do not change it): {state(facts)}", "", "Daily runs:"]
    for r in facts["runs"]:
        peak = f", peak memory {r['peak'][0]} MB in {r['peak'][1]} ({r['peak'][2]})" if r["peak"] else ""
        failed = f" – {r['failed']}" if r["failed"] else ""
        out.append(f"- {r['day'].isoformat()} {r['start']}: {r['result']}{failed}, {r['minutes']} min{peak}")
    out += [f"- {d.isoformat()}: missing – no daily run" for d in facts["missing"]]
    for r in high_memory(facts):
        out.append(f"- peak memory above {MEMORY_LIMIT_MB} MB on {r['day'].isoformat()}")
    out += ["", "Problems (grouped across the week; kind, count, days, logs, last example line):"]
    if not facts["problems"]:
        out.append("- none")
    for p in facts["problems"]:
        days = ", ".join(d.isoformat() for d in sorted(p["days"]))
        logs = ", ".join(sorted(p["logs"])[:8]) + (" …" if len(p["logs"]) > 8 else "")
        out.append(f"- {p['kind']} ×{p['count']} on {days} in [{logs}]: {p['example']}")
    return "\n".join(out)


def fallback_problems(facts):
    """The problems in Czech without the model (used when Claude Code fails)."""
    names = {"error": "chyba", "warning": "varování", "notice": "upozornění"}
    lines = []
    for p in facts["problems"]:
        first = czech_day(min(p["days"]))
        lines.append(f"- {names[p['kind']]} ×{p['count']} (od {first}, dní: {len(p['days'])}): `{p['example']}`")
    return "\n".join(lines)
