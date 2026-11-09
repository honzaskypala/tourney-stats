#!/usr/bin/env python3
"""Daily update of the dashboards listed in dashboards.json (run by cron on the server, see cron/run-daily.sh).

For every dashboard: download the events of the last --days days again, including events already in
the database (organisers add details such as decklists after an event), regenerate the dashboard into
dashboards/<slug>/ and upload the changed files to the web hosting (publish.py).

Example:
    python3 daily.py                                  # all dashboards
    python3 daily.py --only warhammer-underworlds --no-upload
"""
import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time

import common
import publish

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, "dashboards.json")
KEEP_LOGS_DAYS = 60


def load_config():
    with open(CONFIG, encoding="utf-8") as fh:
        return json.load(fh)


def run(*args):
    """Run one of the project's scripts with the same Python; True when it succeeded."""
    print("  $ " + " ".join(args))
    return subprocess.call([sys.executable] + list(args), cwd=HERE) == 0


def update(d, days, upload):
    """Crawl, generate and upload one dashboard; True when everything succeeded."""
    since = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    # a failed crawl (e.g. a source is down) still leaves usable data: generate anyway
    ok = run("crawl.py", "--game", d["game"], "--start", since, "--refresh")
    out = os.path.join(HERE, "dashboards", d["slug"])
    shutil.rmtree(out, ignore_errors=True)   # old files (e.g. Excel named after yesterday) must not stay
    if not run("generate.py", "--game", d["game"], "--start", d["start"], "--out", out,
               *([] if d.get("excel", True) else ["--no-excel"])):
        return False
    if upload:
        try:
            publish.publish(d["slug"], out, d["remote"])
        except publish.PublishError as e:
            print(f"ERROR: upload of {d['slug']} failed – {e}", file=sys.stderr)
            return False
    return ok


def remove_old_logs():
    limit = time.time() - KEEP_LOGS_DAYS * 86400
    for name in os.listdir(common.LOG_DIR):
        path = os.path.join(common.LOG_DIR, name)
        if name.endswith(".log") and os.path.getmtime(path) < limit:
            os.remove(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="+", metavar="SLUG", help="update only these dashboards")
    ap.add_argument("--days", type=int, default=7, help="re-download events of the last N days (default 7)")
    ap.add_argument("--no-upload", action="store_true", help="do not upload to the web hosting")
    args = ap.parse_args()
    common.start_log("daily", "all")
    config = load_config()
    unknown = set(args.only or []) - {d["slug"] for d in config}
    if unknown:
        sys.exit(f"Unknown dashboards: {', '.join(sorted(unknown))} (see dashboards.json)")
    failed = []
    for d in config:
        if args.only and d["slug"] not in args.only:
            continue
        print(f"=== {d['slug']} ({d['game']}, since {d['start']})")
        if not update(d, args.days, not args.no_upload):
            failed.append(d["slug"])
    remove_old_logs()
    if failed:
        sys.exit(f"Failed: {', '.join(failed)} – see the logs above")
    print("Done.")


if __name__ == "__main__":
    main()
