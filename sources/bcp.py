"""Best Coast Pairings (unofficial API, see bcp-api.yaml).

    GET /v2/events                       → events of a game in a date range
    GET /v1/events/{id}/players          → players with placing, faction and per-round game results
    GET /v1/pairings?eventId&pairingType=Pairing&expand[]=player1
                                         → all round pairings with both players' armies and results
                                           (metaData p1-/p2-gameResult: 2 win, 1 draw, 0 loss);
                                           used to leave byes and mirror matches out of W/D/L
    GET /v1/armylists/{listId}           → a player's army list (`armyListText` = free text); only for
                                           games with deck statistics (Warhammer Underworlds, see
                                           wu_nemesis.py) and only for logged-in premium users

Army lists need the user's BCP refresh token (a premium subscription is required to read them):

    1. log in at www.bestcoastpairings.com in a browser,
    2. in the browser console run
           copy(localStorage.getItem('AuthIdentityServiceProvider.web-app.refreshToken'))
    3. save it:  pbpaste > secrets/bcp.token     (or set the BCP_TOKEN variable)

The crawler exchanges it for a short-lived access token (POST /oauth/token). Without a token, or
when the account cannot read army lists, the lists are skipped with a warning; results still download.
"""
import collections
import datetime as dt
import json
import os
import sys
import urllib.error

import common
import countries
from games import gw_series
from games import gw_worlds
from games import kt_classified
from games import wu_nemesis

API = "https://newprod-api.bestcoastpairings.com"
HEADERS = {"client-id": "web-app"}
TOKEN_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "secrets", "bcp.token")
NO_LISTS = "decklists cannot be downloaded from BCP"
# Warhammer 40,000 groups of factions: a player with only the group has no known faction
GROUPS_40K = {"imperium", "chaos", "xenos", "forcesofthehivemind"}


def venue_town(loc):
    """Town of a BCP venue: a region that is one city wins – the town field may name a district ("Praha 14");
    many venues have no town: it is taken from the address (UK: also from the postcode). "" when none."""
    city = countries.region_town(loc.get("state")) or loc.get("city") or ""
    iso = countries.lookup(loc.get("country"))
    if not city and iso == "GB":
        city = countries.uk_town(loc.get("formatted_address"), loc.get("zip")) or ""
    if not city:
        city = countries.address_town(loc.get("formatted_address"), iso, loc.get("state")) or ""
    return city


class ListsUnavailable(Exception):
    """Army lists cannot be read (no token, refused token, or an account without premium)."""


class BCP:
    key = "bcp"
    label = "Best Coast Pairings"
    short = "BCP"

    def _get(self, client, path, **query):
        return client.request(API + path, query=query, headers=HEADERS)

    def _paged(self, client, path, **query):
        """Iterate over all pages (pagination via nextKey)."""
        next_key = None
        while True:
            d = self._get(client, path, **query, nextKey=next_key)
            items = (d or {}).get("data") or []
            yield from items
            next_key = (d or {}).get("nextKey")
            if not next_key or not items:
                return

    def list_games(self, client):
        return list(self._paged(client, "/v1/gamesystems", limit=100))

    def crawl(self, db, client, game, start, end, refresh):
        events = self._crawl_events(db, client, game, start, end)
        gw_worlds.update(db, client, game.get("name"), events)
        gw_series.update(db, client, game.get("name"), events)
        # players and placings, then round pairings – only for past events we do not have yet or that have changed
        self._crawl_details(db, client, events, refresh, "results")
        self._crawl_details(db, client, events, refresh, "pairings")
        if wu_nemesis.applies(game.get("name")):
            try:
                self._crawl_lists(db, client, events, refresh)
            except ListsUnavailable as e:
                db.commit()
                print(f"WARNING: [{self.label}] {NO_LISTS} – {e}", file=sys.stderr)

    def _crawl_events(self, db, client, game, start, end):
        """The game's events in the period, stored in the database."""
        tag = f"[{self.label}]"
        print(f"{tag} downloading the list of events {start} – {end}…")
        t = common.now_iso()
        events = []
        # the API treats endDate as exclusive, so ask for one more day and filter below
        api_end = (end + dt.timedelta(days=1)).isoformat()
        for e in self._paged(client, "/v2/events", limit=100, startDate=start.isoformat(), endDate=api_end,
                             sortKey="eventDate", sortAscending="true", gameSystemId=game["id"]):
            date = ((e.get("dates") or {}).get("start") or "")[:10]
            if (e.get("gameSystem") or {}).get("id") != game["id"] or not (start.isoformat() <= date <= end.isoformat()):
                continue
            events.append(e)
            db.execute("INSERT OR REPLACE INTO events VALUES (?,?,?,?,?,?,?)",
                       (self.key, e["id"], game["id"], e["dates"]["start"], e.get("updated_at"), json.dumps(e), t))
            if len(events) % 100 == 0:
                print(f"{tag}   … {len(events)} events")
        db.commit()
        print(f"{tag}   found {len(events)} events")
        return events

    def _crawl_details(self, db, client, events, refresh, kind):
        """Players and placings (`kind` "results", in event_details) or round pairings ("pairings", in event_extra) of
        every past event (not a test event) that is not stored yet or has changed since."""
        tag = f"[{self.label}]"
        today = dt.date.today().isoformat()
        stored = dict(db.execute("SELECT event_id, version FROM event_details WHERE source = ?", (self.key,))
                      if kind == "results" else
                      db.execute("SELECT event_id, version FROM event_extra WHERE source = ? AND kind = 'pairings'", (self.key,)))
        todo = [e for e in events
                if e["dates"]["start"][:10] <= today
                and not (e.get("flags") or {}).get("testEvent")
                and (refresh or stored.get(e["id"]) != e.get("updated_at"))]
        for e in common.progress(db, client, tag, kind, todo,
                                 f"already up to date or in the future: {len(events) - len(todo)}", _label):
            try:
                d = (self._get(client, f"/v1/events/{e['id']}/players", placings="true") if kind == "results"
                     else self._pairings(client, e["id"]))
            except common.ServerError as err:
                common.skipped(tag, e["id"], _label(e), err)
                continue
            if kind == "results":
                db.execute("INSERT OR REPLACE INTO event_details VALUES (?,?,?,?,?)",
                           (self.key, e["id"], e.get("updated_at"), json.dumps(d or {}), common.now_iso()))
            else:
                db.execute("INSERT OR REPLACE INTO event_extra VALUES (?,?,?,?,?,?)",
                           (self.key, e["id"], "pairings", e.get("updated_at"), json.dumps(d), common.now_iso()))

    # ------------------------------------------------------------ army lists (premium)

    def _access_token(self, client):
        tok = os.environ.get("BCP_TOKEN")
        if not tok and os.path.exists(TOKEN_FILE):
            with open(TOKEN_FILE, encoding="utf-8") as fh:
                tok = fh.read()
        tok = (tok or "").strip().strip('"')
        if not tok:
            raise ListsUnavailable(f"no BCP token – reading army lists needs a BCP premium account; save its token to "
                                   f"{os.path.relpath(TOKEN_FILE)} (see sources/bcp.py)")
        try:
            d = client.request(f"{API}/oauth/token", body={"refresh_token": tok, "grant_type": "refresh_token"}, headers=HEADERS)
        except urllib.error.HTTPError as e:
            raise ListsUnavailable("the BCP token was refused (expired or invalid) – get a new one, see sources/bcp.py") from e
        except common.ServerError as e:
            raise ListsUnavailable(f"the token could not be exchanged – {e}") from e
        if not (d or {}).get("accessToken"):
            raise ListsUnavailable("the BCP token was refused (expired or invalid) – get a new one, see sources/bcp.py")
        return d["accessToken"]

    def _list(self, client, list_id, token):
        """armyListText of one list; ListsUnavailable when the account may not read lists."""
        try:
            d = client.request(f"{API}/v1/armylists/{list_id}", headers=dict(HEADERS, Authorization=f"Bearer {token}"))
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                return False
            raise
        if isinstance(d, str):          # "unauthorized access"
            return False
        return {"text": (d or {}).get("armyListText") or "", "type": (d or {}).get("listType")}

    def _crawl_lists(self, db, client, events, refresh):
        """Army lists of all players, stored per event in event_extra (kind "lists": {listId: {text}}).
        Lists are immutable once the event is over, so only lists not stored yet are downloaded."""
        tag = f"[{self.label}]"
        stored, todo = self._lists_todo(db, {e["id"] for e in events}, refresh)
        total = sum(len(v) for v in todo.values())
        print(f"{tag} downloading decklists: {total} lists in {len(todo)} events, "
              f"estimated {dt.timedelta(seconds=round(total * client.delay))}")
        if not total:
            return
        token = self._access_token(client)
        done = 0
        for eid, missing in todo.items():
            lists = {} if refresh else dict(stored.get(eid, {}))
            token = self._event_lists(client, eid, missing, lists, token)
            done += len(missing)
            db.execute("INSERT OR REPLACE INTO event_extra VALUES (?,?,?,?,?,?)",
                       (self.key, eid, "lists", str(len(lists)), json.dumps(lists), common.now_iso()))
            db.commit()
            print(f"{tag}   {done}/{total} lists")

    def _lists_todo(self, db, ids, refresh):
        """({event id: its stored lists}, {event id: ids of its lists not stored yet}) of the events `ids`."""
        stored = {k: json.loads(v) for k, v in db.execute(
            "SELECT event_id, raw FROM event_extra WHERE source = ? AND kind = 'lists'", (self.key,)) if k in ids}
        todo = {}
        for eid, raw in db.execute("SELECT event_id, raw FROM event_details WHERE source = ?", (self.key,)):
            if eid not in ids:
                continue
            have = {} if refresh else stored.get(eid, {})
            missing = [p["listId"] for p in (json.loads(raw) or {}).get("active") or [] if p.get("listId") and p["listId"] not in have]
            if missing:
                todo[eid] = missing
        return stored, todo

    def _event_lists(self, client, eid, missing, lists, token):
        """Download the `missing` lists of event `eid` into `lists`; returns the access token (renewed when it expired)."""
        for lid in missing:
            try:
                got = self._list(client, lid, token)
                if got is False:                      # the access token may have expired – try a fresh one once
                    token = self._access_token(client)
                    got = self._list(client, lid, token)
            except (common.ServerError, urllib.error.HTTPError) as err:
                common.skipped(f"[{self.label}]", f"list {lid}", f"of event {eid}", err)   # not stored: the next run tries again
                continue
            if got is False:
                raise ListsUnavailable("the BCP account cannot read army lists (a premium subscription is needed)")
            lists[lid] = got
        return token

    def _pairings(self, client, event_id):
        """All round pairings of an event, reduced to what the statistics need."""
        out, next_key = [], None
        while True:
            d = self._get(client, "/v1/pairings", limit=500, eventId=event_id, pairingType="Pairing",
                          **{"expand[]": "player1"}, nextKey=next_key) or {}
            page = d.get("data") or []
            for p in page:
                meta = p.get("metaData") or {}
                out.append({"round": p.get("round"), "p1": p.get("player1Id"), "p2": p.get("player2Id"),
                            "r1": meta.get("p1-gameResult"), "r2": meta.get("p2-gameResult")})
            next_key = d.get("nextKey")
            # the API returns a nextKey even on the last page, so stop on a short page
            if not next_key or len(page) < 500:
                return out

    def towns(self, db):
        """(country, town, lat, lon, postcode) of every event in the database, all games (generate.address_towns): only the venue object
        is parsed – the events take 300 MB and the NAS's SQLite has no JSON functions."""
        decoder = json.JSONDecoder()
        for (raw,) in db.execute("SELECT raw FROM events WHERE source = ?", (self.key,)):
            at = raw.find('"location":')
            if at < 0:
                continue
            try:
                loc = decoder.raw_decode(raw, raw.index("{", at))[0] if raw[at + 11:].lstrip()[:1] == "{" else {}
            except ValueError:
                continue
            town = venue_town(loc)
            if town:
                point = loc.get("point") or {}
                yield loc.get("country"), town, point.get("latitude"), point.get("longitude"), loc.get("zip")

    def load(self, db, game, start, end, only=None):
        """`only`: a test of the event name – other events are left out before their details are read."""
        rules = _rules(game)
        for ev_raw, det_raw, pairs_raw, lists_raw, pack_raw in self._rows(db, game, start, end, only):
            players = (json.loads(det_raw) or {}).get("active") if det_raw else None
            results = _results(players or [], json.loads(pairs_raw) if pairs_raw else [],
                               json.loads(lists_raw) if lists_raw else {}, rules)
            # placings BCP computed by itself from nothing (no game, no score, none set by hand) are no standings:
            # the event then counts as not played (BCP "asdfa", Warcry 2026-09-04: 2 players, 1 round, 0 games)
            if not _played(results, players or []):
                for r in results:
                    r["placing"], r["field"] = 0, 0
            event = self._event(json.loads(ev_raw), players, results, det_raw is not None, game, rules)
            # the player pack of a Warhammer Open / National Tournament Series event (gw_series.py)
            event["rulespack"] = json.loads(pack_raw) if pack_raw else None
            yield event

    def _rows(self, db, game, start, end, only):
        """(event, details, pairings, lists, rulespack) raw JSON of the game's events in the period whose names pass `only`."""
        rows = db.execute("SELECT id, raw FROM events WHERE source = ? AND game_id = ? AND substr(start,1,10) BETWEEN ? AND ? "
                          "ORDER BY start", (self.key, game["id"], start, end)) if only else \
            db.execute("SELECT id, NULL FROM events WHERE source = ? AND game_id = ? AND substr(start,1,10) BETWEEN ? AND ? "
                       "ORDER BY start", (self.key, game["id"], start, end))
        ids = [i for i, raw in rows if not only or only(json.loads(raw).get("name") or "")]
        # all raw JSON at once did not fit a small server's memory, and one cursor open for the whole load kept the
        # database read-locked for minutes there (a parallel crawler failed on "database is locked")
        for i in range(0, len(ids), 200):
            part = ids[i:i + 200]
            yield from db.execute(
                "SELECT e.raw, d.raw, x.raw, l.raw, p.raw FROM events e "
                "LEFT JOIN event_details d ON d.source = e.source AND d.event_id = e.id "
                "LEFT JOIN event_extra x ON x.source = e.source AND x.event_id = e.id AND x.kind = 'pairings' "
                "LEFT JOIN event_extra l ON l.source = e.source AND l.event_id = e.id AND l.kind = 'lists' "
                "LEFT JOIN event_extra p ON p.source = e.source AND p.event_id = e.id AND p.kind = 'rulespack' "
                "WHERE e.source = ? AND e.id IN (" + ",".join("?" * len(part)) + ") ORDER BY e.start",
                [self.key] + part).fetchall()

    def _event(self, e, players, results, fetched, game, rules):
        """The normalised event (see sources/__init__.py)."""
        loc = e.get("location") or {}
        point = loc.get("point") or {}
        dates = e.get("dates") or {}
        # rounds played by the event status: the current round of an unfinished event may not be over
        status = e.get("status") or {}
        current = status.get("currentRound") or 0
        # without a town the generator takes the town of other events with the same postcode (`postcode`)
        city = venue_town(loc)
        return {
            "source": self.key, "id": e["id"], "url": f"https://www.bestcoastpairings.com/event/{e['id']}",
            "name": (e.get("name") or "").strip(), "description": e.get("description") or "", "format_hint": None,
            "worlds": gw_worlds.worlds_year(e),
            "date": dates["start"][:10], "end": (dates.get("end") or dates["start"])[:10],
            "city": city, "raw_country": loc.get("country"), "postcode": loc.get("zip") if not city else None,
            "lat": point.get("latitude"), "lon": point.get("longitude"), "online": bool(e.get("isOnlineEvent")),
            "players": len(players) if players else (e.get("playerCounts") or {}).get("total"),
            "league": bool((e.get("format") or {}).get("leagueEvent")),
            "rounds_hint": current if status.get("ended") else max(current - 1, 0),
            # a test venue: no country and no online flag (test venues like "Hahaha" or a venue with no location at all)
            "test": bool((e.get("flags") or {}).get("testEvent")) or not (loc.get("country") or e.get("isOnlineEvent")),
            "fetched": fetched,
            "alignment_only": rules.alignment_only,
            "faction_label": game.get("factionLabel") or (e.get("gameSystem") or {}).get("factionLabel"),
            "results": results,
        }


def _label(e):
    """An event in the crawler's progress lines."""
    return f"{e['dates']['start'][:10]}  {e['name'][:60]}"


# How the game's results are read (load): per-game opponents only for Kill Team (Classified statistics) – elsewhere they
# only took memory; BCP's parent faction is the faction elsewhere, but in Warhammer 40,000 only a group (Imperium,
# Chaos, "Space Marines (Astartes)" for Dark Angels…, "Forces of the Hive Mind" for Tyranids and Genestealer Cults);
# Spearhead: the faction is the Spearhead army ("Skaven: Crixxit's Kill-Pack"), with no parent faction;
# Middle-earth: BCP has only the alignment "Good" / "Evil", not the army – no faction, so the event and its
# players count, its games are not mirrors (agreed with the user)
Rules = collections.namedtuple("Rules", "want_opp own_faction spearhead alignment_only")


def _rules(game):
    name = game.get("name")
    return Rules(want_opp=kt_classified.applies(name or ""), own_faction=common.is_40k(name),
                 spearhead=common.is_spearhead(name), alignment_only=common.norm(name) == "middle earth")


def _faction(p, rules):
    """A player's faction name ("" when none is known)."""
    fac = p.get("faction") or {}
    if rules.alignment_only:
        return ""
    if rules.spearhead:
        return common.spearhead_army(fac.get("name"))
    if rules.own_faction:
        name = (fac.get("name") or "").strip()
        return "" if common.name_key(name) in GROUPS_40K else name
    parent = (fac.get("parentFaction") or {}).get("name")
    # without a parent the sub-faction is in the name (AoS 3rd edition: "Kharadron Overlords: Barak-Nar")
    return (parent or (fac.get("name") or "").split(": ")[0]).strip()


def _results(players, pairs, lists, rules):
    """The players' results. W/D/L from the pairings when downloaded: byes (no opponent) and mirror matches are left
    out; otherwise from the players' per-round results, which cannot tell them apart."""
    fkeys = {p.get("id"): common.name_key(_faction(p, rules)) for p in players}
    rec, opp = _tally(pairs, fkeys) if pairs else (None, {})
    placed = [p for p in players if p.get("placing")]
    results = []
    for p in players:
        fname = _faction(p, rules)
        if rec is not None:
            w, t, l, mirrors = rec[p.get("id")]
        else:
            res = [g.get("gameResult") for g in (p.get("total_games") or p.get("games") or [])]
            w, t, l, mirrors = res.count(2), res.count(1), res.count(0), 0
        results.append({"fkey": common.name_key(fname) or None, "fname": fname,
                        "placing": p.get("placing") or 0, "field": len(placed),
                        "w": w, "t": t, "l": l, "dropped": bool(p.get("dropped")), "mirrors": mirrors,
                        "opp": opp.get(p.get("id")) if rec is not None and rules.want_opp else None,
                        "decklist": {"text": lists[p["listId"]]["text"]} if (lists.get(p.get("listId")) or {}).get("text") else None})
    return results


def _tally(pairs, fkeys):
    """({player: [wins, draws, losses, mirrors]}, {player: [(opponent's faction key, "w"/"t"/"l")]}) from the pairings."""
    rec = {pid: [0, 0, 0, 0] for pid in fkeys}
    opp = {pid: [] for pid in fkeys}
    for pr in pairs:
        if not (pr.get("p1") in rec and pr.get("p2") in rec):
            continue                                  # bye, or a player not in the list
        try:
            r1, r2 = int(pr.get("r1")), int(pr.get("r2"))
        except (TypeError, ValueError):
            continue                                  # not played / no result
        if fkeys[pr["p1"]] and fkeys[pr["p1"]] == fkeys[pr["p2"]]:
            rec[pr["p1"]][3] += 1
            rec[pr["p2"]][3] += 1
            continue
        for pid, r, other in ((pr["p1"], r1, pr["p2"]), (pr["p2"], r2, pr["p1"])):
            rec[pid][0 if r == 2 else 1 if r == 1 else 2] += 1
            opp[pid].append((fkeys[other], "w" if r == 2 else "t" if r == 1 else "l"))
    return rec, opp


def _played(results, players):
    """False when BCP computed the placings by itself from nothing: no game, no score, no placing set by hand."""
    return any(r["w"] + r["t"] + r["l"] + r["mirrors"] for r in results) or any(
        p.get("manualPlacing") or p.get("total_games") or p.get("games")
        or any(m.get("value") for m in (p.get("total_metrics") or []) + (p.get("metrics") or []))
        for p in players)


SOURCE = BCP()
