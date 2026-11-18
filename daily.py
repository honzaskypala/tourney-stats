#!/usr/bin/env python3
"""Daily update of the dashboards listed in dashboards.json (run daily by cron, see cron/run-daily.sh-example).

For every dashboard: download the events from --days days before the game's newest stored event (so a pause
of the job leaves no gap) until today again, including events already in the database (organisers add details
such as decklists after an event), regenerate the dashboard into dashboards/<slug>/ and upload the changed files to the web hosting (publish.py).

A dashboard is regenerated only when something it is made of changed since its last generation: the game's
data in the database, the Kill Team Classified list, the code (*.py, sources/, template/) or the generator's
arguments – a fingerprint of them is kept in data/generated/<slug>.json. Otherwise it stays as it is
(--force regenerates anyway).

Example:
    python3 daily.py                                  # all dashboards
    python3 daily.py --only warhammer-underworlds --no-upload
    python3 daily.py --only kill-team --force         # regenerate even when nothing changed
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

import common
import generate
import kt_classified
import links
import publish
import sources
import wu_nemesis

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, "dashboards.json")
STATE_DIR = os.path.join(HERE, "data", "generated")
KEEP_LOGS_DAYS = 60
BATCH = 200


def load_config():
    with open(CONFIG, encoding="utf-8") as fh:
        return json.load(fh)


def run(*args):
    """Run one of the project's scripts with the same Python; True when it succeeded."""
    print("  $ " + " ".join(args))
    return subprocess.call([sys.executable] + list(args), cwd=HERE) == 0


def _hash(*values):
    h = hashlib.md5()
    for v in values:
        h.update((v if isinstance(v, str) else json.dumps(v, sort_keys=True)).encode("utf-8") + b"\0")
    return h


def data_hash(db, found):
    """Hash of the stored data of one game (`found`: {source key: game} from sources.resolve): every event with
    its details and extra data (version + raw; not fetched_at – the same content downloaded again is no change).
    Read in batches: one open cursor would read-lock the database and a parallel crawler would fail."""
    h = hashlib.md5()
    for key in sorted(found):
        ids = [r[0] for r in db.execute("SELECT id FROM events WHERE source = ? AND game_id = ? ORDER BY id",
                                        (key, str(found[key]["id"])))]
        for i in range(0, len(ids), BATCH):
            batch = ids[i:i + BATCH]
            marks = ",".join("?" * len(batch))
            rows = {}
            for eid, version, raw in db.execute(
                    f"SELECT id, version, raw FROM events WHERE source = ? AND id IN ({marks})", [key] + batch).fetchall():
                rows[eid] = ["e", version, raw]
            for eid, version, raw in db.execute(
                    f"SELECT event_id, version, raw FROM event_details WHERE source = ? AND event_id IN ({marks})",
                    [key] + batch).fetchall():
                rows[eid] += ["d", version, raw]
            for eid, kind, version, raw in db.execute(
                    f"SELECT event_id, kind, version, raw FROM event_extra WHERE source = ? AND event_id IN ({marks}) "
                    "ORDER BY event_id, kind", [key] + batch).fetchall():
                rows[eid] += ["x", kind, version, raw]
            for eid in batch:
                h.update(_hash(key, eid, *[v or "" for v in rows[eid]]).digest())
    return h.hexdigest()


def code_hash():
    """Hash of the code a dashboard is made of: every *.py in the project and in sources/, every template file."""
    files = sorted(f for f in os.listdir(HERE) if f.endswith(".py"))
    files += sorted(os.path.join("sources", f) for f in os.listdir(os.path.join(HERE, "sources")) if f.endswith(".py"))
    files += sorted(os.path.join("template", f) for f in os.listdir(os.path.join(HERE, "template"))
                    if os.path.isfile(os.path.join(HERE, "template", f)))
    h = hashlib.md5()
    for f in files:
        with open(os.path.join(HERE, f), "rb") as fh:
            h.update(f.encode("utf-8") + b"\0" + hashlib.md5(fh.read()).digest())
    return h.hexdigest()


def fingerprint(d, db=None):
    """{part: hash} of everything the dashboard `d` (an entry of dashboards.json) is made of."""
    close = db is None
    db = db or common.open_db(os.path.join(HERE, common.DEFAULT_DB), create=False)
    try:
        name, found = sources.resolve(db, d["game"], sources.SOURCES)   # no API: only games the crawler knows
        parts = {}
        if kt_classified.applies(name):
            # the generator downloads it too (hashing the data below keeps the two calls 2 s apart);
            # read here first so that a new Classified list regenerates the dashboard
            info = kt_classified.load(common.Client(delay=2)) or {}
            parts["classified"] = _hash({k: v for k, v in info.items() if k != "checked"}).hexdigest()
        parts["data"] = data_hash(db, found)
        host, _ = generate.resolve_host(db, name, sources.SOURCES)
        if host:      # Spearhead events entered as Age of Sigmar (generate.HOST_GAMES)
            parts["host"] = data_hash(db, host)
        if wu_nemesis.applies(name):
            parts["cards"] = _hash(*[list(r) for r in db.execute(
                "SELECT edition, code, name, type, deck, warband FROM cards ORDER BY edition, code")]).hexdigest()
    finally:
        if close:
            db.close()
    parts["code"] = code_hash()
    parts["arguments"] = _hash(d["game"], d["start"], d.get("excel", True)).hexdigest()
    return parts


def _state_file(slug):
    return os.path.join(STATE_DIR, slug + ".json")


def changed_parts(slug, parts, out):
    """Why the dashboard must be generated again ([] = it need not)."""
    try:
        with open(_state_file(slug), encoding="utf-8") as fh:
            old = json.load(fh)["parts"]
    except (OSError, ValueError, KeyError):
        return ["first run"]
    if not os.path.isfile(os.path.join(out, "index.html")):
        return ["no dashboard"]
    return [p for p in parts if old.get(p) != parts[p]]


def crawl_start(db, found, floor, days, today=None):
    """First day to download again: `days` before the newest stored event of this game (`found`: {source key: game}
    from sources.resolve), so a pause of the daily job leaves no gap. Events after today (announced) are ignored;
    without any stored event it is `floor` (the dashboard's start), never earlier than that."""
    today = today or dt.date.today()
    newest = None
    for key in found:
        row = db.execute("SELECT MAX(substr(start, 1, 10)) FROM events "
                         "WHERE source = ? AND game_id = ? AND substr(start, 1, 10) <= ?",
                         (key, str(found[key]["id"]), today.isoformat())).fetchone()
        if row[0] and (newest is None or row[0] > newest):
            newest = row[0]
    if newest is None:
        return floor
    return max(common.parse_date(newest) - dt.timedelta(days=days), common.parse_date(floor)).isoformat()


def update(d, days, upload, force=False):
    """Crawl, generate (only when something changed) and upload one dashboard; True when everything succeeded."""
    db = common.open_db(os.path.join(HERE, common.DEFAULT_DB), create=False)
    try:
        found = sources.resolve(db, d["game"], sources.SOURCES)[1]   # no API: only games the crawler knows
        since = crawl_start(db, found, d["start"], days)
    finally:
        db.close()   # an open connection must not block the crawler's writes
    print(f"  crawling since {since}")
    # a failed crawl (e.g. a source is down) still leaves usable data: generate anyway
    ok = run("crawl.py", "--game", d["game"], "--start", since, "--refresh")
    out = os.path.join(HERE, "dashboards", d["slug"])
    started = time.time()
    parts = fingerprint(d)
    why = ["--force"] if force else changed_parts(d["slug"], parts, out)
    print(f"  fingerprint in {time.time() - started:.0f} s")
    if not why:
        print("  unchanged (data, code, arguments) – not generated again")
    else:
        print("  changed: " + ", ".join(why) + " – generating")
        shutil.rmtree(out, ignore_errors=True)   # old files (e.g. Excel named after yesterday) must not stay
        if not run("generate.py", "--game", d["game"], "--start", d["start"], "--out", out,
                   *([] if d.get("excel", True) else ["--no-excel"])):
            return False
        os.makedirs(STATE_DIR, exist_ok=True)
        with open(_state_file(d["slug"]), "w", encoding="utf-8") as fh:
            json.dump({"parts": parts}, fh, indent=1, sort_keys=True)
    if upload:
        # also when not generated: nothing to do when the last upload succeeded, otherwise it is repeated
        try:
            publish.publish(d["slug"], out, d["remote"],
                            overrides=links.web_overrides(d["slug"], out, load_config()))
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
    ap.add_argument("--only", nargs="+", metavar="SLUG", help="update only these dashboards (also \"manual\" ones)")
    ap.add_argument("--days", type=int, default=7, help="re-download events from N days before the game's newest stored event (default 7)")
    ap.add_argument("--no-upload", action="store_true", help="do not upload to the web hosting")
    ap.add_argument("--force", action="store_true", help="generate the dashboards even when nothing changed")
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
        if d.get("manual") and not args.only:     # updated by hand elsewhere: only listed in the dashboards' menus
            print(f"=== {d['slug']}: manual – skipped (listed only, run with --only {d['slug']} to update)")
            continue
        print(f"=== {d['slug']} ({d['game']}, since {d['start']})")
        if not update(d, args.days, not args.no_upload, args.force):
            failed.append(d["slug"])
    remove_old_logs()
    if failed:
        sys.exit(f"Failed: {', '.join(failed)} – see the logs above")
    print("Done.")


if __name__ == "__main__":
    main()
