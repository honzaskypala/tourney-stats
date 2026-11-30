#!/usr/bin/env python3
"""Download a game's events from all tournament sources into a local SQLite database.

Sources: Best Coast Pairings (bcp), ChampionsHub (championshub), New Recruit (newrecruit),
T³ TableTop Tournaments (t3, HTML pages) and Shadeglass (shadeglass, Warhammer Underworlds only,
needs an access token – see sources/shadeglass.py). The game is
looked up in each source's own game list; a source that does not have the game is skipped,
and so is a source that is not available (e.g. no token) – with a warning.

Example:
    python3 crawl.py --game underworlds --start 2025-01-01 --end 2026-10-31
    python3 crawl.py --game 40k --start 2026-01-01 --end 2026-06-30 --sources championshub

Repeated runs are incremental: an event's results are downloaded again only if the
event has changed since the last download (T³ has no change marker: its events without results
are downloaded again until 30 days after their end).
"""
import argparse
import datetime as dt
import sys
import traceback

import common
from games import wu_nemesis
import sources


def main():
    args = parse_args()
    common.start_log("crawl", args.game)
    if args.end < args.start:
        sys.exit("--end must be the same as or later than --start")
    client = common.Client(delay=args.delay)
    db = common.open_db(args.db)
    selected = sources.by_key([k.strip() for k in args.sources.split(",") if k.strip()])
    name, found = sources.resolve(db, args.game, selected, client)
    print(f"Game: {name}")
    for src in selected:
        g = found.get(src.key)
        print(f"  {src.label}: " + (f"{g['name']} (id {g['id']})" if g else "not available – skipped"))
    if wu_nemesis.applies(name):
        wu_nemesis.update_catalog(db, client)
    failed = crawl_sources(db, client, selected, found, args)
    print(f"Done. API calls: {client.calls}. Database: {args.db}")
    if failed:
        sys.exit(f"Failed sources: {', '.join(failed)} – see the errors above")


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game", required=True, help="game name, approximate is fine (e.g. 'underworlds', 'aos', '40k')")
    ap.add_argument("--start", "--startDate", dest="start", required=True, type=common.parse_date, help="YYYY-MM-DD")
    ap.add_argument("--end", "--endDate", dest="end", type=common.parse_date, default=dt.date.today(),
                    help="YYYY-MM-DD (default: today)")
    ap.add_argument("--sources", default=",".join(s.key for s in sources.SOURCES),
                    help="comma-separated sources (default: all – %(default)s)")
    ap.add_argument("--db", default=common.DEFAULT_DB, help=f"SQLite database (default {common.DEFAULT_DB})")
    ap.add_argument("--delay", type=float, default=2.0, help="seconds between API calls (default 2)")
    ap.add_argument("--refresh", action="store_true", help="re-download the results of all events")
    return ap.parse_args()


def crawl_sources(db, client, selected, found, args):
    """Crawl every source that knows the game; the labels of the sources that failed."""
    failed = []
    for src in selected:
        if src.key in found:
            try:
                src.crawl(db, client, found[src.key], args.start, args.end, args.refresh)
            except common.SourceUnavailable as e:
                db.commit()
                print(f"WARNING: [{src.label}] skipped – {e}", file=sys.stderr)
            except Exception:  # noqa: BLE001 – one failing source must not stop the others
                db.commit()
                print(f"ERROR: [{src.label}] failed – continuing with the other sources:\n{traceback.format_exc()}",
                      file=sys.stderr)
                failed.append(src.label)
    return failed


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nInterrupted – downloaded data has been kept, the next run will continue.")
