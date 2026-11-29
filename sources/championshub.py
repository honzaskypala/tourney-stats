"""ChampionsHub (https://championshub.app) – public JSON API used by its web app.

    POST {API}/event-management/list   body {statuses: ["FINISHED"], take, skip}, header game-system: <code>
                                       → finished events of a game, newest first
    GET  {API}/event-management/{id}   → event detail (description, format, …)
    GET  {API}/submission/{id}         → registered players with army and final result (place, W/D/L);
                                         Underworlds players' `metadata` holds their Nemesis decks (deck1, deck2)

The list of games is not available from the API; it is read from the web app's
JavaScript (enum of game codes + their display names), so new games show up
automatically. A built-in list is used if that ever fails.
"""
import datetime as dt
import html
import json
import re

import common
import countries

SITE = "https://championshub.app/"
API = "https://api.championshub.app/api"

# Used only if the game list cannot be read from the web app.
FALLBACK_GAMES = {
    "aos": "Warhammer: Age of Sigmar", "wh40k": "Warhammer: 40,000", "wh_ow": "Warhammer: The Old World",
    "mesbg": "Middle-earth Strategy Battle Game", "argat": "Argatoria", "conq": "Conquest",
    "wh_uw": "Warhammer: Underworlds", "infinity": "Infinity", "oim": "Ogniem i Mieczem", "kt": "Kill Team",
    "sw_legion": "Star Wars: Legion", "starcraft": "StarCraft", "malediction": "Malediction",
}

# ChampionsHub stores dates as local midnight converted to UTC (e.g. 2026-10-16T22:00Z = 17 Oct
# in Poland) without a time zone. The local date is recovered with a rough UTC offset per
# continent, chosen at the eastern end of each continent's range so local midnight never falls
# on the previous day, while daytime start times stay on the right day.
_OFFSET_HOURS = {"EU": 3, "AF": 3, "AS": 9, "OC": 13, "NA": -3, "SA": -2, "ON": 3, "XX": 3}


def _stable(detail):
    """The event detail with its admins in a fixed order: the API returns them in any order, and a re-download
    with the same content must store the same data (daily.py regenerates a dashboard only when its data changed)."""
    if isinstance(detail, dict) and isinstance(detail.get("admins"), list):
        detail = dict(detail, admins=sorted(detail["admins"], key=lambda a: str((a or {}).get("id"))))
    return detail


def _local_date(iso, country):
    if not iso:
        return None
    cont = countries.describe(countries.lookup(country) or "XX")[2]
    # "2026-01-10T23:00:00.000Z" (always UTC); datetime.fromisoformat needs Python 3.7
    t = dt.datetime.strptime(iso[:19], "%Y-%m-%dT%H:%M:%S") + dt.timedelta(hours=_OFFSET_HOURS.get(cont, 3))
    return t.date().isoformat()


def _decklist(meta):
    decks = [d for d in (meta.get("deck1"), meta.get("deck2")) if d]
    return {"decks": decks} if decks else None


def _text(s):
    """Plain text from the HTML description."""
    return html.unescape(re.sub(r"<[^>]+>", " ", s or ""))


class ChampionsHub:
    key = "championshub"
    label = "ChampionsHub"
    short = "CH"

    def _api(self, client, path, game, body=None):
        return client.request(f"{API}/{path}", body=body, headers={"game-system": game, "locale": "en"})

    def list_games(self, client):
        try:
            page = client.request(SITE, raw=True)
            main = re.search(r'src="(main\.[0-9a-f]+\.js)"', page).group(1)
            js = client.request(SITE + main, raw=True)
            # enum of game codes, e.g. e.WH_UW="wh_uw",e.WH40K="wh40k",…
            codes = {}
            for block in re.findall(r'((?:e\.\w+="[a-z0-9_]+",)+)e\}', js):
                pairs = dict(re.findall(r'e\.(\w+)="([a-z0-9_]+)"', block))
                if "wh40k" in pairs.values() or "aos" in pairs.values():
                    codes = pairs
                    break
            names = {}
            m = re.search(r"systemName:\{(.*?)\}", js)
            if m:
                names = dict(re.findall(r'\[\w+\.\w+\.(\w+)\]:"([^"]+)"', m.group(1)))
            games = [{"id": code, "name": names[const]} for const, code in codes.items() if const in names]
            if games:
                return games
        except Exception as e:  # noqa: BLE001 – any change of the web app falls back to the known list
            print(f"  ! could not read the game list from the ChampionsHub web app ({e}); using the built-in list")
        return [{"id": k, "name": v} for k, v in FALLBACK_GAMES.items()]

    def crawl(self, db, client, game, start, end, refresh):
        events = self._crawl_events(db, client, game["id"], start, end)
        self._crawl_details(db, client, game["id"], events, refresh)

    def _crawl_events(self, db, client, gid, start, end):
        """The finished events of the game in the period, stored in the database."""
        tag = f"[{self.label}]"
        print(f"{tag} downloading the list of finished events {start} – {end}…")
        t = common.now_iso()
        events, skip, take = [], 0, 100
        while True:
            d = self._api(client, "event-management/list", gid,
                          {"ranking": None, "statuses": ["FINISHED"], "take": take, "skip": skip}) or {}
            page = d.get("data") or []
            for e in page:
                date = _local_date(e.get("startsAt"), e.get("country"))
                if date and start.isoformat() <= date <= end.isoformat():
                    events.append(e)
                    version = f"{e.get('status')}:{e.get('submissionsCount')}"
                    db.execute("INSERT OR REPLACE INTO events VALUES (?,?,?,?,?,?,?)",
                               (self.key, e["id"], gid, e.get("startsAt"), version, json.dumps(e), t))
            # the list is sorted newest first – stop once a whole page is older than the range
            oldest = min((_local_date(e.get("startsAt"), e.get("country")) or "9999" for e in page), default="")
            if not d.get("hasMore") or not page or oldest < start.isoformat():
                break
            skip += take
        db.commit()
        print(f"{tag}   found {len(events)} events")
        return events

    def _crawl_details(self, db, client, gid, events, refresh):
        """The details and players of every event (not a league) not stored yet or changed since."""
        tag = f"[{self.label}]"
        stored = dict(db.execute("SELECT event_id, version FROM event_details WHERE source = ?", (self.key,)))
        todo = [e for e in events if e.get("type") != "LEAGUE"
                and (refresh or stored.get(e["id"]) != f"{e.get('status')}:{e.get('submissionsCount')}")]
        label = lambda e: f"{_local_date(e.get('startsAt'), e.get('country'))}  {e['name'][:60]}"  # noqa: E731
        for e in common.progress(db, client, tag, "results", todo,
                                 f"already up to date or leagues: {len(events) - len(todo)}", label, calls=2):
            try:
                detail = self._api(client, f"event-management/{e['id']}", gid)
                subs = self._api(client, f"submission/{e['id']}", gid)
            except common.ServerError as err:
                common.skipped(tag, e["id"], label(e), err)
                continue
            db.execute("INSERT OR REPLACE INTO event_details VALUES (?,?,?,?,?)",
                       (self.key, e["id"], f"{e.get('status')}:{e.get('submissionsCount')}",
                        json.dumps({"event": _stable(detail), "submission": subs}), common.now_iso()))

    def towns(self, db):
        """(country, town, lat, lon, postcode) of every event in the database, all games (generate.address_towns)."""
        for (raw,) in db.execute("SELECT raw FROM events WHERE source = ?", (self.key,)):
            e = json.loads(raw)
            city = e.get("city") or {}
            if city.get("name"):
                yield e.get("country") or city.get("country"), city["name"], None, None, None

    def load(self, db, game, start, end, only=None):
        """`only`: a test of the event name – other events are left out before their details are read."""
        rows = common.event_rows(db, self.key, game["id"])   # in batches: all raw JSON at once did not fit a small server
        for ev_raw, det_raw in rows:
            e = json.loads(ev_raw)
            date = _local_date(e.get("startsAt"), e.get("country"))
            if not date or not (start <= date <= end) or only and not only(e.get("name") or ""):
                continue
            det = json.loads(det_raw) if det_raw else {}
            people = [p for p in ((det.get("submission") or {}).get("people") or []) if p.get("status") == "APPROVED"]
            detail = det.get("event") or {}
            city = e.get("city") or {}
            yield {
                "source": self.key, "id": e["id"], "url": f"{SITE}{game['id']}/events/{e['id']}",
                "name": (e.get("name") or "").strip(),
                "description": _text(detail.get("description") or detail.get("descriptionEN")),
                "format_hint": e.get("pointsLimit"),
                "date": date, "end": _local_date(e.get("endsAt"), e.get("country")) or date,
                "city": city.get("name") or "", "raw_country": e.get("country") or city.get("country"),
                "lat": None, "lon": None, "online": False,
                "players": len(people) if det_raw else e.get("submissionsCount"),
                "league": e.get("type") == "LEAGUE", "test": False, "fetched": det_raw is not None,
                "faction_label": None, "results": _results(people),
            }


def _results(people):
    """The results of the approved players."""
    placed = [p for p in people if (p.get("finalResult") or {}).get("place")]
    results = []
    for p in people:
        fr = p.get("finalResult") or {}
        fname = ((p.get("army") or {}).get("name") or "").strip()
        if fname.startswith("Grand Alliance "):     # Underworlds "Grand Alliance Order": no warband
            fname = ""
        meta = p.get("metadata") or {}
        results.append({"fkey": common.name_key(fname) or None, "fname": fname,
                        "placing": fr.get("place") or 0, "field": len(placed),
                        # byes are already left out of wins/draws/losses (they show as "_" in "path")
                        "w": fr.get("wins") or 0, "t": fr.get("draws") or 0, "l": fr.get("loss") or 0,
                        "dropped": False, "mirrors": 0,
                        # Underworlds: the two Nemesis decks chosen in the registration form
                        "decklist": _decklist(meta)})
    return results


SOURCE = ChampionsHub()
