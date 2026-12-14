"""Weekly log check (monitor/weekly.py): the checked week, the logs it reads, the report it sends."""
import datetime as dt
import importlib.util
import os
import tempfile

_spec = importlib.util.spec_from_file_location(
    "weekly", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "monitor", "weekly.py"))
weekly = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(weekly)


def test_week_monday_run():
    # agreed with the user: the Monday 7:00 check comes after Monday's daily run – it covers Tuesday to Monday
    assert weekly.week(dt.date(2026, 12, 14)) == (dt.date(2026, 12, 8), dt.date(2026, 12, 14))
    assert weekly.czech_period(dt.date(2026, 12, 8), dt.date(2026, 12, 14)) == "8. 12. – 14. 12. 2026"


def test_week_logs():
    names = ["daily-20261207-050001-all.log", "daily-20261208-050002-all.log", "crawl-20261208-050010-kill-team.log",
             "daily-20261214-050001-all.log", "daily-20261215-050003-all.log", "cron-last.out", "reports", "notes.txt"]
    got = weekly.week_logs(names, dt.date(2026, 12, 8), dt.date(2026, 12, 14))
    assert got == ["daily-20261208-050002-all.log", "crawl-20261208-050010-kill-team.log",
                   "daily-20261214-050001-all.log", "cron-last.out"]


def test_report_text():
    # Claude writes only its sections; the script's own lines and table are dropped from its output
    out = "Here it is:\n```markdown\nStav: OK\n## Shrnutí\nx\n## Běhy\n| a |\n## Doporučení\ny\n```\n"
    assert weekly.report_text(out) == "## Shrnutí\nx\n## Doporučení\ny"
    assert weekly.report_text("Not logged in · Please run /login") == ""


def test_scrub_and_cut():
    assert weekly.scrub("token sk-ant-oat01-abcdefgh here", ["sk-ant-oat01-abcdefgh", ""]) == "token [skryto] here"
    assert weekly.fire_text("x" * 10) == "x" * 10
    long = weekly.fire_text("x" * (weekly.MAX_TEXT + 100))
    assert len(long) == weekly.MAX_TEXT and long.endswith("na NASu)")


def test_claude_is_read_only():
    cmd = weekly.claude_command("haiku", ["/repo/secrets"])
    tools = cmd[cmd.index("--tools") + 1].split(",")
    assert "Write" not in tools and "Edit" not in tools and "WebFetch" not in tools
    assert cmd[cmd.index("--permission-mode") + 1] == "dontAsk" and cmd[cmd.index("--model") + 1] == "haiku"
    assert "Read(//repo/secrets/**)" in cmd and "mcp__*" in cmd


def test_prompt_and_token_note():
    facts = {"runs": [], "missing": [], "problems": []}
    text = weekly.build_prompt("[start]..[end]\n[files]\n[facts]", dt.date(2026, 12, 8), dt.date(2026, 12, 14),
                               ["daily-20261208-050002-all.log"], facts)
    assert text.startswith("2026-12-08..2026-12-14\n- logs/daily-20261208-050002-all.log\nState (decided by the script")
    with tempfile.NamedTemporaryFile() as fh:
        made = dt.date.fromtimestamp(os.path.getmtime(fh.name))
        assert weekly.token_note(fh.name, made) == ""
        assert "setup-token" in weekly.token_note(fh.name, made + dt.timedelta(days=340))
    assert weekly.token_note("/nonexistent/claude.token", dt.date(2026, 12, 14)) == ""


def _write_log(folder, name, text, ended):
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.utime(path, (ended.timestamp(), ended.timestamp()))


def _week_of_logs(folder):
    """Tue 8. 12. – Mon 14. 12. 2026: five good runs, one failed, one killed, one day missing, child logs."""
    t = dt.datetime
    ok = "=== kill-team (kill team, since 2018-01-01)\n  $ crawl.py --game kill team\n  peak memory 62 MB\n" \
         "  $ generate.py --game kill team\n  peak memory 639 MB\nDone.\n"
    for d in (8, 9, 11, 12):
        _write_log(folder, f"daily-202612{d:02d}-043000-all.log", ok, t(2026, 12, d, 5, 15))
    _write_log(folder, "daily-20261213-043000-all.log", ok.replace("Done.", "Failed: kill-team – see the logs above"),
               t(2026, 12, 13, 5, 0))
    _write_log(folder, "daily-20261214-043000-all.log", "=== kill-team (kill team, since 2018-01-01)\n",
               t(2026, 12, 14, 4, 40))
    _write_log(folder, "crawl-20261208-043001-kill-team.log",
               "WARNING: [Shadeglass] skipped – the access token was refused (expired or invalid)\n", t(2026, 12, 8, 5))
    _write_log(folder, "crawl-20261209-043001-kill-team.log",
               "WARNING: [Shadeglass] skipped – the access token was refused (expired or invalid)\n"
               "  ! HTTP Error 502: Bad Gateway – retrying in 10 s\n", t(2026, 12, 9, 5))
    _write_log(folder, "generate-20261213-044000-kill-team.log",
               "  ! towns without coordinates (not on the city map – add them to countries.CITY_COORDS): AT Brun (1)\n"
               "ERROR: [T³ TableTop Tournaments] failed – continuing with the other sources:\n"
               "Traceback (most recent call last):\n  File \"crawl.py\", line 69\n"
               "ValueError: table of past events not found on page 3\n", t(2026, 12, 13, 5))
    _write_log(folder, "daily-20261207-043000-all.log", ok, t(2026, 12, 7, 5))      # the week before: not read


def test_logfacts_week():
    # agreed with the user (2026-12-14): the script counts the runs and problems and decides the state, not the model
    with tempfile.TemporaryDirectory() as folder:
        _week_of_logs(folder)
        start, end = weekly.week(dt.date(2026, 12, 14))
        files = weekly.week_logs(os.listdir(folder), start, end)
        facts = weekly.logfacts.scan(folder, files, start, end, now=dt.datetime(2026, 12, 14, 7, 0))
    runs = {r["day"].day: r for r in facts["runs"]}
    assert sorted(runs) == [8, 9, 11, 12, 13, 14] and facts["missing"] == [dt.date(2026, 12, 10)]
    assert runs[8]["result"] == "done" and runs[8]["start"] == "04:30" and runs[8]["minutes"] == 45
    assert runs[8]["peak"] == (639, "generate.py", "kill-team")
    assert runs[13]["result"] == "failed" and runs[13]["failed"].startswith("kill-team")
    assert runs[14]["result"] == "unfinished"          # last written 2 h 20 min before the check: not running
    kinds = [(p["kind"], p["count"], len(p["days"])) for p in facts["problems"]]
    assert kinds == [("error", 1, 1), ("error", 1, 1), ("error", 1, 1), ("warning", 2, 2), ("notice", 1, 1), ("notice", 1, 1)]
    traceback = [p for p in facts["problems"] if p["key"].startswith("Traceback")][0]
    assert traceback["example"] == "ValueError: table of past events not found on page 3"
    assert weekly.logfacts.state(facts) == "Chyby"
    report = weekly.compose(facts, "## Shrnutí\nx")
    assert report.startswith("Stav: Chyby\nTýden: 8. 12. – 14. 12. 2026\n\n## Shrnutí\nx\n\n## Běhy\n")
    assert "| st 9. 12. | 04:30 | 45 min | Done. | 639 MB (generate.py kill-team) |" in report
    assert "| čt 10. 12. | – | – | chybí – denní běh neproběhl | – |" in report


def test_logfacts_state():
    day = dt.date(2026, 12, 8)
    run = {"day": day, "start": "04:30", "minutes": 45, "result": "done", "failed": "", "peak": (639, "x", "y")}
    warning = {"kind": "warning", "key": "W", "count": 1, "days": {day}, "logs": {"crawl"}, "example": "WARNING: w"}
    notice = dict(warning, kind="notice", example="! n")
    facts = {"start": day, "end": day, "runs": [run], "missing": [], "problems": [notice]}
    assert weekly.logfacts.state(facts) == "OK"                    # notices do not change the state
    assert weekly.logfacts.state(dict(facts, problems=[warning])) == "Varování"
    assert weekly.logfacts.state(dict(facts, runs=[dict(run, peak=(3500, "x", "y"))])) == "Varování"
    assert weekly.logfacts.state(dict(facts, runs=[dict(run, result="running")])) == "OK"
    # a failed Claude Code run makes an OK week at least Varování, and the script lists the problems itself
    body = weekly.fallback_body(dict(facts, problems=[warning]), "token expired")
    assert body.startswith(weekly.CLAUDE_FAILED) and "varování ×1 (od út 8. 12., dní: 1)" in body
    assert weekly.compose(facts, weekly.fallback_body(facts, "x")).startswith("Stav: Varování")
