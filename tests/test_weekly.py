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
    assert weekly.report_text("Stav: OK\nTýden: …\n") == "Stav: OK\nTýden: …"
    assert weekly.report_text("Here is the report:\n```markdown\nStav: Chyby\n## Shrnutí\nx\n```\n") == \
        "Stav: Chyby\n## Shrnutí\nx"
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


def test_prompt_and_token_notes():
    text = weekly.build_prompt("[start]..[end]\n[files]\n[notes]", dt.date(2026, 12, 7), dt.date(2026, 12, 13),
                               ["daily-20261207-050002-all.log"], [])
    assert text == "2026-12-07..2026-12-13\n- logs/daily-20261207-050002-all.log\n- (none)"
    with tempfile.NamedTemporaryFile() as fh:
        made = dt.date.fromtimestamp(os.path.getmtime(fh.name))
        assert weekly.token_notes(fh.name, made) == []
        assert "setup-token" in weekly.token_notes(fh.name, made + dt.timedelta(days=340))[0]
    assert weekly.token_notes("/nonexistent/claude.token", dt.date(2026, 12, 14)) == []
