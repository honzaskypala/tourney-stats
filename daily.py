#!/usr/bin/env python3
"""Daily update of the dashboards listed in dashboards.json (run daily by cron, see cron/run-daily.sh-example).

For every dashboard: download the events from --days days before the game's newest stored event (so a pause
of the job leaves no gap) until today again, including events already in the database (organisers add details
such as decklists after an event), regenerate the dashboard into dashboards/<slug>/ and upload the changed files to the web hosting (publish.py).
The next dashboards are downloaded while the previous one is generated – never two crawls (the API limit) or two
generations (a small server) at once (--serial: one after another); the crawler's console output is kept until its
dashboard's turn comes, then shown and passed straight through.

A dashboard is regenerated only when something it is made of changed since its last generation: the game's
data in the database, the Kill Team Classified list, the code (*.py, sources/, games/, template/) or the generator's
arguments – a fingerprint of them is kept in data/generated/<slug>.json. Otherwise it stays as it is
(--force regenerates anyway).

With "home" in dashboards.json the landing page (landing.py) follows the dashboards: rebuilt in the first 7 days of a
month, after a code change or with --only landing, and uploaded into the web root.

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
import tempfile
import threading
import time
import traceback

import common
import generate
from games import gw_worlds
from games import kt_classified
import landing
import links
import publish
import sources
from games import wu_nemesis
from games import wu_news

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, "dashboards.json")
STATE_DIR = os.path.join(HERE, "data", "generated")
KEEP_LOGS_DAYS = 60
BATCH = 200
LANDING_DAYS = 7   # the landing page is recomputed in the first days of a month


def load_config():
    return links.load_config(CONFIG)


def run(*args, relay=None):
    """Run one of the project's scripts with the same Python; True when it succeeded. Prints the command and the
    script's peak memory – through `relay` (a Relay) with the script's console output too, when given."""
    say = relay.say if relay else print
    say("  $ " + " ".join(args))
    if relay:
        # -u: the output passes through the pipe at once, not when Python's buffer is full
        p = subprocess.Popen([sys.executable, "-u"] + list(args), cwd=HERE,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        for data in iter(lambda: os.read(p.stdout.fileno(), 65536), b""):
            relay.write(data)
        p.stdout.close()
    else:
        p = subprocess.Popen([sys.executable] + list(args), cwd=HERE)
    _, status, usage = os.wait4(p.pid, 0)         # the rusage of this child alone (a crawl may run beside a generate)
    p.returncode = os.WEXITSTATUS(status) if os.WIFEXITED(status) else -1
    say(f"  peak memory {usage.ru_maxrss / (1024 * 1024 if sys.platform == 'darwin' else 1024):.0f} MB")
    return p.returncode == 0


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
    """Hash of the code a dashboard is made of: every *.py in the project, in sources/ and games/, every template file."""
    files = sorted(f for f in os.listdir(HERE) if f.endswith(".py"))
    for d in ("sources", "games"):
        files += sorted(os.path.join(d, f) for f in os.listdir(os.path.join(HERE, d)) if f.endswith(".py"))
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
        parts = _game_parts(db, name)
        parts["data"] = data_hash(db, found)
        host, _ = generate.resolve_host(db, name, sources.SOURCES)
        if host:      # Spearhead events entered as Age of Sigmar (generate.HOST_GAMES)
            parts["host"] = data_hash(db, host)
        # an announced event that has taken place since counts now (generate.py leaves out future events) – the
        # day of the newest past event changes then, even when the data did not
        parts["past"] = max(day or "" for day in (newest_past_event(db, found), newest_past_event(db, host)))
    finally:
        if close:
            db.close()
    parts["code"] = code_hash()
    parts["arguments"] = _hash(d["game"], d["start"], d.get("excel", True)).hexdigest()
    return parts


def _game_parts(db, name):
    """The game's own parts of the fingerprint: the Kill Team Classified list, Underworlds news and cards."""
    parts = {}
    packs = gw_worlds.load(db, name)
    if packs:
        parts["rulespacks"] = _hash(sorted(packs.items())).hexdigest()
    if kt_classified.applies(name):
        # the generator downloads it too (hashing the data below keeps the two calls 2 s apart);
        # read here first so that a new Classified list regenerates the dashboard
        info = kt_classified.load(db, common.Client(delay=2)) or {}
        parts["classified"] = _hash({k: v for k, v in info.items() if k != "checked"}).hexdigest()
    if wu_nemesis.applies(name):
        # new rules documents change the rolling periods offered (wu_news.py)
        info = wu_news.load(common.Client(delay=2)) or {}
        parts["news"] = _hash({k: v for k, v in info.items() if k != "checked"}).hexdigest()
        parts["cards"] = _hash(*[list(r) for r in db.execute(
            "SELECT edition, code, name, type, deck, warband FROM cards ORDER BY edition, code")]).hexdigest()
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
    newest = newest_past_event(db, found, today)
    if newest is None:
        return floor
    return max(common.parse_date(newest) - dt.timedelta(days=days), common.parse_date(floor)).isoformat()


def newest_past_event(db, found, today=None):
    """The day of the newest stored event of the game (`found`: {source key: game}) that is not after today; None
    without one."""
    today = today or dt.date.today()
    newest = None
    for key in found:
        row = db.execute("SELECT MAX(substr(start, 1, 10)) FROM events "
                         "WHERE source = ? AND game_id = ? AND substr(start, 1, 10) <= ?",
                         (key, str(found[key]["id"]), today.isoformat())).fetchone()
        if row[0] and (newest is None or row[0] > newest):
            newest = row[0]
    return newest


class Relay:
    """Console output of a crawl (its lines and the crawler's output): kept while the previous dashboard is still
    being generated – the output in a temporary file on disk (not in /tmp, RAM on a small server), removed when
    closed – then shown at once when its dashboard's turn comes (go_live) and from then on passed straight through."""

    def __init__(self, out=None):
        self._out = out           # binary stream for the crawler's output (default: the console, sys.__stdout__)
        self._lock = threading.Lock()
        self._live = False
        self._held = []           # in order: lines to print, byte counts of the output kept in the file
        self._file = None

    def _raw(self, data):
        sys.stdout.flush()
        if self._out is None:
            sys.__stdout__.flush()
            sys.__stdout__.buffer.write(data)
            sys.__stdout__.buffer.flush()
        else:
            self._out.write(data)

    def say(self, line):
        with self._lock:
            if self._live:
                print(line)
                sys.stdout.flush()
            else:
                self._held.append(line)

    def write(self, data):
        with self._lock:
            if self._live:
                self._raw(data)
                return
            if self._file is None:
                self._file = tempfile.TemporaryFile(dir=common.LOG_DIR)
            self._file.write(data)
            self._held.append(len(data))

    def go_live(self):
        with self._lock:
            if self._file:
                self._file.seek(0)
            for item in self._held:
                if isinstance(item, str):
                    print(item)
                else:
                    self._raw(self._file.read(item))
            sys.stdout.flush()
            self._held = []
            if self._file:
                self._file.close()
                self._file = None
            self._live = True


def crawl(d, days, relay):
    """Download the dashboard's game again (may run on a thread beside the previous dashboard's generate, so it
    prints through `relay`); True when it succeeded."""
    db = common.open_db(os.path.join(HERE, common.DEFAULT_DB), create=False)
    try:
        found = sources.resolve(db, d["game"], sources.SOURCES)[1]   # no API: only games the crawler knows
        since = crawl_start(db, found, d["start"], days)
    finally:
        db.close()   # an open connection must not block the crawler's writes
    relay.say(f"  crawling since {since}")
    started = time.time()
    ok = run("crawl.py", "--game", d["game"], "--start", since, "--refresh", relay=relay)
    relay.say(f"  crawl in {(time.time() - started) / 60:.0f} min")
    return ok


def build(d, crawled, upload, force=False):
    """Generate (only when something changed) and upload one dashboard after its crawl (`crawled`: True when the
    crawl succeeded); True when everything succeeded."""
    ok = bool(crawled)
    # a failed crawl (e.g. a source is down) still leaves usable data: generate anyway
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


def crawl_waits(games):
    """games: (names of the games a dashboard reads, the game its crawl downloads) per dashboard → per dashboard, the
    earlier dashboards whose generation must end before its crawl starts (they read the game it writes)."""
    return [[i for i in range(j) if games[j][1] in games[i][0]] for j in range(len(games))]


def build_landing(upload, force=False, today=None):
    """Rebuild the landing page in the first LANDING_DAYS days of a month (its data end with the previous month), when
    the code changed or when it does not exist; upload it. True when everything succeeded."""
    out = os.path.join(HERE, "dashboards", links.LANDING)
    parts = {"code": code_hash()}
    today = today or dt.date.today()
    if force or today.day <= LANDING_DAYS or changed_parts(links.LANDING, parts, out):
        if not run("landing.py"):
            return False
        os.makedirs(STATE_DIR, exist_ok=True)
        with open(_state_file(links.LANDING), "w", encoding="utf-8") as fh:
            json.dump({"parts": parts}, fh, indent=1, sort_keys=True)
    else:
        print("  not generated again (only in the first %d days of a month or after a code change)" % LANDING_DAYS)
    if upload:
        config = load_config()
        try:
            publish.publish(links.LANDING, out, config["home"]["remote"],
                            overrides=landing.web_overrides(out, config), root=True)
        except publish.PublishError as e:
            print(f"ERROR: upload of the landing page failed – {e}", file=sys.stderr)
            return False
    return True


def pipeline(items, crawl, build, waits, announce=None):
    """crawl(item, relay) one after another on a background thread, build(item, crawled) on this one as soon as the
    item's crawl ended: the next dashboard is downloaded while the previous one is generated, but never two crawls
    (the API limit) or two builds (one CPU core, little RAM) at once. waits: crawl_waits(). The crawl's output (its
    Relay) is shown when this thread starts waiting for it, after announce(item). A crawl that raised gives None to
    build; a build that raised gives False and the next dashboards still run. Returns the builds' results."""
    p = _Pipeline(items, crawl, build, waits)
    threading.Thread(target=p.crawl_all, daemon=True).start()
    return p.build_all(announce)


class _Pipeline:
    """The state of pipeline(): per item its Relay, crawl result and whether its crawl / build has ended."""

    def __init__(self, items, crawl, build, waits):
        self.items, self.crawl, self.build, self.waits = items, crawl, build, waits
        self.relays = [Relay() for _ in items]
        self.crawled = [None] * len(items)
        self.crawl_done = [threading.Event() for _ in items]
        self.build_done = [threading.Event() for _ in items]

    def crawl_all(self):
        for j, item in enumerate(self.items):
            for i in self.waits[j]:
                self.build_done[i].wait()
            try:
                self.crawled[j] = self.crawl(item, self.relays[j])
            except Exception:  # noqa: BLE001 – the build still runs on the data already stored
                traceback.print_exc()
            finally:
                self.crawl_done[j].set()

    def build_all(self, announce):
        results = []
        for j, item in enumerate(self.items):
            if announce:
                announce(item)
            self.relays[j].go_live()
            self.crawl_done[j].wait()
            try:
                results.append(self.build(item, self.crawled[j]))
            except Exception:  # noqa: BLE001 – one failing dashboard must not stop the others
                traceback.print_exc()
                results.append(False)
            finally:
                self.build_done[j].set()
        return results


def games_of(d):
    """(names of the games the dashboard reads, the game its crawl downloads) for crawl_waits()."""
    db = common.open_db(os.path.join(HERE, common.DEFAULT_DB), create=False)
    try:
        name = sources.resolve(db, d["game"], sources.SOURCES)[0]   # no API: only games the crawler knows
    finally:
        db.close()
    host = generate.host_game(name)[0]
    return {common.norm(g) for g in (name, host) if g}, common.norm(name)


def remove_old_logs():
    limit = time.time() - KEEP_LOGS_DAYS * 86400
    for name in os.listdir(common.LOG_DIR):
        path = os.path.join(common.LOG_DIR, name)
        if name.endswith(".log") and os.path.getmtime(path) < limit:
            os.remove(path)


def main():
    args = parse_args()
    common.start_log("daily", "all")
    config = load_config()
    todo = selected(config, args.only)
    if args.serial:     # each crawl waits for the previous dashboard's generation
        waits = [[j - 1] if j else [] for j in range(len(todo))]
    else:
        waits = crawl_waits([games_of(d) for d in todo])
    results = pipeline(todo, lambda d, relay: crawl(d, args.days, relay),
                       lambda d, crawled: build(d, crawled, not args.no_upload, args.force), waits,
                       announce=lambda d: print(f"=== {d['slug']} ({d['game']}, since {d['start']})"))
    failed = [d["slug"] for d, ok in zip(todo, results) if not ok]
    # after the dashboards: it is made of their data
    if config.get("home") and (not args.only or links.LANDING in args.only):
        print("=== " + links.LANDING)
        if not build_landing(not args.no_upload, args.force or bool(args.only)):
            failed.append(links.LANDING)
    remove_old_logs()
    if failed:
        sys.exit(f"Failed: {', '.join(failed)} – see the logs above")
    print("Done.")


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="+", metavar="SLUG", help="update only these dashboards (also \"manual\" ones)")
    ap.add_argument("--days", type=int, default=7, help="re-download events from N days before the game's newest stored event (default 7)")
    ap.add_argument("--no-upload", action="store_true", help="do not upload to the web hosting")
    ap.add_argument("--force", action="store_true", help="generate the dashboards even when nothing changed")
    ap.add_argument("--serial", action="store_true",
                    help="do not download the next dashboard while the previous one is generated (e.g. when it swaps)")
    return ap.parse_args()


def selected(config, only):
    """The dashboards to update: `only` (slugs) or all but the "manual" ones."""
    known = {d["slug"] for d in config["dashboards"]} | ({links.LANDING} if config.get("home") else set())
    unknown = set(only or []) - known
    if unknown:
        sys.exit(f"Unknown dashboards: {', '.join(sorted(unknown))} (see dashboards.json)")
    todo = []
    for d in config["dashboards"]:
        if only and d["slug"] not in only:
            continue
        if d.get("manual") and not only:     # updated by hand elsewhere: only listed in the dashboards' menus
            print(f"=== {d['slug']}: manual – skipped (listed only, run with --only {d['slug']} to update)")
            continue
        todo.append(d)
    return todo


if __name__ == "__main__":
    main()
