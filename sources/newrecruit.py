"""New Recruit (https://www.newrecruit.eu) – army builder with a tournament module; open RPC API.

    POST /api/rpc?m=<method>   body {"method": <method>, "params": [...]}

    get_library                     → game systems (each edition is its own system) and their books
                                      (catalogues = factions)
    tournamentList [status, system id, my, page, sort, name, type, country, date, online]
                                    → one page of tournaments; status 3 = closed
    tourny_get [id]                 → tournament with participants, rounds and rankings (rank, W/L)
    get_list_bulk [[list keys], f]  → participants' army lists (max 50 per call); `id_book` = faction
    report_get_bulk [[report ids]]  → match reports (max 300 per call): both players' score and faction

Many tournaments leave the rankings empty, so results are computed from the match reports
(higher score wins, equal score is a draw) and players are ranked by points, then total score.
Walkovers (byes, forfeits) and mirror matches (same faction on both sides) are left out of W/D/L.

A game here groups all editions of the same name ("Age of Sigmar 3.0" + "Age of Sigmar 4.0"),
so it matches the game of the other sources.
"""
import html
import json
import re

import common
from games import wu_nemesis

SITE = "https://www.newrecruit.eu"
CLOSED = 3

# "Age of Sigmar 4.0", "Warhammer 40,000 11th Edition", "Kill Team (2021)", "Horus Heresy 3rd Edition"
# an edition at the end of a game's name: "4.0", "11th Edition", "3rd season" (Blood Bowl), "(2022)", "v2",
# "v2 - War of the Rohirrim" (Middle-earth)
_EDITION = re.compile(r"\s+(?:\d+\.\d+|\d+(?:st|nd|rd|th)\s+(?:edition|season)|\(\d{4}\)|v\d+(?:\.\d+)?(?:\s+-\s+.+)?)\s*$", re.I)


def base_name(name):
    """Game name without its edition."""
    prev = None
    name = (name or "").strip()
    while prev != name:
        prev, name = name, _EDITION.sub("", name).strip()
    return name


def faction_name(book, last=False):
    """Faction of an army list's book: "Blades of Khorne - Gorechosen Champions" → "Blades of Khorne".
    `last`: Warhammer 40,000 books are "group - army" ("Xenos - Orks", "Imperium - Adeptus Astartes - Ultramarines"),
    Horus Heresy books "LA - IV: Iron Warriors", "IV - Iron Warriors", "LI - Solar Auxilia" (the legion number is dropped),
    The Old World books "army - Army of Infamy" ("Dwarfen Mountain Holds - Royal Clan"), but "Skaven - Renegades v2.0"
    (an updated list of the army, not an army of its own) is the army."""
    name = re.sub(r"\s*\[[^\]]*\]\s*$", "", book or "")        # "[LEGENDS]"
    parts = name.split(" - ")
    name = parts[-1 if last and not re.match(r"renegades v?\d", parts[-1], re.I) else 0].strip()
    return re.sub(r"^[IVX]+:\s*", "", name) if last else name


def _text(s):
    return html.unescape(re.sub(r"<[^>]+>", " ", s or ""))


def _lines(s):
    """Plain text of an HTML field with its paragraphs and line breaks kept as lines (the venue address)."""
    s = re.sub(r"(?i)</p>|<br\s*/?>", "\n", s or "")
    return "\n".join(" ".join(line.split()) for line in _text(s).splitlines() if line.strip())


class NewRecruit:
    key = "newrecruit"
    label = "New Recruit"
    short = "NR"

    def _rpc(self, client, method, *params):
        return client.request(f"{SITE}/api/rpc?m={method}", body={"method": method, "params": list(params)})

    def list_games(self, client):
        groups = {}
        for s in self._rpc(client, "get_library") or []:
            name = base_name(s.get("name"))
            if not name:
                continue
            g = groups.setdefault(common.slugify(name), {"id": common.slugify(name), "name": name, "systems": [], "books": {}})
            g["systems"].append({"id": s["id"], "name": s.get("name")})
            for b in s.get("books") or []:
                g["books"][str(b.get("id"))] = b.get("name")
        return list(groups.values())

    def crawl(self, db, client, game, start, end, refresh):
        t = common.now_iso()
        events = []
        for system in game["systems"]:
            events += self._system_events(db, client, game, system, start, end, t)
        db.commit()
        print(f"[{self.label}]   found {len(events)} events")
        self._crawl_details(db, client, game, events, refresh)

    def _system_events(self, db, client, game, system, start, end, t):
        """The closed tournaments of one game system (an edition) in the period, stored in the database."""
        print(f"[{self.label}] downloading closed tournaments of {system['name']} {start} – {end}…")
        events = []
        page = 1
        while True:
            items = self._rpc(client, "tournamentList", CLOSED, system["id"], False, page, False, "",
                              None, None, None, None) or []
            for e in items:
                date = (e.get("start") or "")[:10]
                if start.isoformat() <= date <= end.isoformat():
                    events.append(e)
                    db.execute("INSERT OR REPLACE INTO events VALUES (?,?,?,?,?,?,?)",
                               (self.key, e["_id"], game["id"], e.get("start"),
                                f"{e.get('status')}:{e.get('confirmed_participants')}", json.dumps(e), t))
            # newest first – stop once a whole page is older than the range
            oldest = min(((e.get("start") or "9999")[:10] for e in items), default="")   # no date: not a stop
            if not items or oldest < start.isoformat():
                return events
            page += 1

    def _crawl_details(self, db, client, game, events, refresh):
        """The details of every event not stored yet or changed since."""
        tag = f"[{self.label}]"
        # Underworlds lists are kept with their text (the decklist, see wu_nemesis.py); the version
        # suffix makes events downloaded before that get their lists again
        with_text = wu_nemesis.applies(game["name"])
        version = lambda e: f"{e.get('status')}:{e.get('confirmed_participants')}" + (":text" if with_text else "")  # noqa: E731
        stored = dict(db.execute("SELECT event_id, version FROM event_details WHERE source = ?", (self.key,)))
        todo = [e for e in events if refresh or stored.get(e["_id"]) != version(e)]
        label = lambda e: f"{(e.get('start') or '')[:10]}  {(e.get('name') or '')[:60]}"  # noqa: E731
        for e in common.progress(db, client, tag, "results", todo, f"already up to date: {len(events) - len(todo)}",
                                 label, calls=3):
            try:
                details = self._details(client, e["_id"], with_text)
            except common.ServerError as err:
                common.skipped(tag, e["_id"], label(e), err)
                continue
            db.execute("INSERT OR REPLACE INTO event_details VALUES (?,?,?,?,?)",
                       (self.key, e["_id"], version(e), json.dumps(details), common.now_iso()))

    def _details(self, client, event_id, with_text):
        """An event's details with its lists and match reports, reduced to what the statistics need."""
        d = self._rpc(client, "tourny_get", event_id) or {}
        keys = [l["list_key"] for p in d.get("participant_list") or [] for l in p.get("lists") or [] if l.get("list_key")]
        lists = []
        for k in range(0, len(keys), 50):
            lists += [x for x in self._rpc(client, "get_list_bulk", keys[k:k + 50], False) or [] if x]
        # the lists' full text is not needed – keep only what identifies the army (and the decklist text)
        lists = [{"list_key": x.get("list_key"), "id_book": x.get("id_book"), "id_system": x.get("id_system"),
                  **({"text": x.get("text") or ""} if with_text else {})} for x in lists]
        ids = [m["id_report"] for m in d.get("matches") or [] if m.get("id_report")]
        reports = []
        for k in range(0, len(ids), 300):
            reports += [x for x in self._rpc(client, "report_get_bulk", ids[k:k + 300]) or [] if x]
        reports = [{"round": r.get("round"), "ignore": r.get("ignore_stats"), "id_match": r.get("id_match"),
                    "players": [{"id_participant": p.get("id_participant"), "id_book": p.get("id_book")} for p in r.get("players") or []],
                    "score": [(sc or {}).get("pts") for sc in r.get("score") or []]} for r in reports]
        d.pop("rules", None)
        return {"tourny": d, "lists": lists, "reports": reports}

    def load(self, db, game, start, end, only=None):
        """`only`: a test of the event name – other events are left out before their details are read."""
        books = game.get("books") or {}
        last = common.is_40k(game.get("name")) or common.norm(game.get("name")) in ("horus heresy", "warhammer the old world")

        def faction_of(book):
            return faction_name(books.get(book), last)
        rows = common.event_rows(db, self.key, game["id"], start, end)   # in batches: all raw JSON at once did not fit a small server
        for ev_raw, det_raw in rows:
            e = json.loads(ev_raw)
            if only and not only(e.get("name") or ""):
                continue
            det = json.loads(det_raw) if det_raw else {}
            yield self._event(e, det, _results(det, faction_of), det_raw is not None)

    def _event(self, e, det, results, fetched):
        """The normalised event (see sources/__init__.py)."""
        d = det.get("tourny") or {}
        points = next((str(c["value"]) for c in d.get("cost_limits") or [] if c.get("typeId") == "points" and (c.get("value") or 0) > 0), None)
        country = e.get("country") or d.get("country") or {}
        if country.get("name") == "Afghanistan":
            country = {}   # the first item of the form = not filled in (seen on German events)
        participants = d.get("participant_list") or []
        return {
            "source": self.key, "id": e["_id"], "url": f"{SITE}/app/tournydetails/rankings?id={e['_id']}",
            "name": (e.get("name") or "").strip(), "description": _text(d.get("description")),
            "format_hint": points, "format_fallback": None,
            "date": e["start"][:10], "end": (d.get("end") or e["start"])[:10],
            "city": "", "address": _lines(e.get("address") or d.get("address")) or None, "raw_country": country.get("code") or country.get("name"),
            "lat": None, "lon": None, "online": bool(e.get("online")),
            "players": (len({p["_id"] for p in participants}) or e.get("confirmed_participants")) if fetched else e.get("confirmed_participants"),
            "league": False, "test": False, "fetched": fetched,
            "faction_label": None, "results": results,
        }


def _results(det, faction_of):
    """The players' results of an event's details (`faction_of(book id)`: the faction of an army book)."""
    d = det.get("tourny") or {}
    army = {x["list_key"]: faction_of(str(x.get("id_book"))) for x in det.get("lists") or []}
    list_text = {x["list_key"]: x["text"] for x in det.get("lists") or [] if x.get("text")}
    participants = {p["_id"]: p for p in d.get("participant_list") or []}
    rec = _records(participants, d, det.get("reports") or [], faction_of)
    rankings = {r["id_participant"]: r for r in (d.get("rankings") or {}).values() if r.get("id_participant") in participants}
    order = _standings(rec, rankings)
    dropped = {pid for rnd in d.get("rounds") or [] for pid in rnd.get("dropouts") or []}
    results = []
    for place, pid in enumerate(order, 1):
        p, r = participants[pid], rec[pid]
        book = max(set(r["books"]), key=r["books"].count) if r["books"] else None
        key = next((l.get("list_key") for l in p.get("lists") or [] if l.get("list_key")), None)
        fname = (faction_of(book) if book else "") or army.get(key) or ""
        if not (r["w"] + r["t"] + r["l"] + r["mirrors"]) and pid in rankings:   # no reports – use the rankings' W/L
            r = {"w": rankings[pid].get("wins") or 0, "t": 0, "l": rankings[pid].get("losses") or 0, "mirrors": 0, "opp": None}
        results.append({"fkey": common.name_key(fname) or None, "fname": fname,
                        "placing": (rankings.get(pid) or {}).get("rank") or place, "field": len(order),
                        "w": r["w"], "t": r["t"], "l": r["l"],
                        "dropped": pid in dropped, "mirrors": r["mirrors"], "opp": r["opp"],
                        "decklist": {"text": list_text[key]} if key in list_text else None})
    return results


def _records(participants, d, reports, faction_of):
    """Per participant, the record from the match reports: w, t, l, pts (total score), mirrors, books, opp."""
    rec = {pid: {"w": 0, "t": 0, "l": 0, "pts": 0, "mirrors": 0, "books": [], "opp": []} for pid in participants}
    walkovers = {m["_id"] for m in d.get("matches") or [] if m.get("walkover")}
    for rep in reports:
        ps, sc = rep["players"], rep["score"]
        if rep.get("ignore") or rep.get("id_match") in walkovers or len(ps) != 2 or len(sc) != 2 or None in sc:
            continue
        factions = [faction_of(str(p.get("id_book"))) for p in ps]
        mirror = bool(factions[0]) and factions[0] == factions[1]
        for i, p in enumerate(ps):
            r = rec.get(p.get("id_participant"))
            if r is not None:
                _count_game(r, p, sc[i], sc[1 - i], mirror, factions[1 - i])
    return rec


def _count_game(r, p, mine, theirs, mirror, their_faction):
    """One game of player `p` (score `mine` against `theirs`) in their record `r`."""
    r["pts"] += mine
    if p.get("id_book"):
        r["books"].append(str(p["id_book"]))
    if mirror:
        r["mirrors"] += 1
    else:
        outcome = "w" if mine > theirs else "l" if mine < theirs else "t"
        r[outcome] += 1
        r["opp"].append((common.name_key(their_faction) or None, outcome))


def _standings(rec, rankings):
    """The players who played, in their final order: by the rankings, or without them by wins + draws / 2, then score."""
    played = [pid for pid, r in rec.items() if r["w"] + r["t"] + r["l"] + r["mirrors"]] or list(rankings)
    if rankings:
        return sorted(played, key=lambda pid: (rankings.get(pid) or {}).get("rank") or 10**6)
    return sorted(played, key=lambda pid: (rec[pid]["w"] + rec[pid]["t"] / 2, rec[pid]["pts"]), reverse=True)


SOURCE = NewRecruit()
