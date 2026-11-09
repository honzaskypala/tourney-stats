"""Shadeglass (https://shadeglass.eu) – Warhammer Underworlds only, mostly Polish events 2018–2026.

The site's JSON API (POST /en/api/{Controller}/{Action}) shows events older than 30 days only to
logged-in users, so the crawler needs the user's access token:

    1. log in at shadeglass.eu in a browser,
    2. in the browser console run
           copy(JSON.parse(localStorage.getItem('ngStorage-currentUser')).token)
    3. save it:  pbpaste > secrets/shadeglass.token     (or set the SHADEGLASS_TOKEN variable)

Without a working token the source is skipped with a warning; other sources still run.

    ApiTournament/List        {CityGuid: null, PlayFormat: null} → all events (summary)
    ApiTournament/GetDetails  {EntityGuid}  → event with players (W/D/L, points, glory, warband code) and rounds
    ApiFaction/List           {}            → warband codes and names
    ApiDeck/List              {Deck: true}  → 2nd-edition Rivals decks (EntityGuid, Name); players' DeckA/DeckB
                                              are the two Nemesis decks they chose, `deckUrl` a link to the
                                              deck (mostly UnderworldsDB)
"""
import datetime as dt
import json
import os
import urllib.error

import common

SITE = "https://shadeglass.eu"
API = SITE + "/en/api"
TOKEN_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "secrets", "shadeglass.token")
GAME = {"id": "wh_uw", "name": "Warhammer Underworlds"}

FINISHED = 3
# PlayFormat chosen by the organiser. 6 (Nemesis) and 2 (Rivals) are deliberate choices and are
# trusted; 1 (Championship) is most likely the default of the form, so it is only used when the
# name and description do not mention a format (and only for the 1st edition, see formats.py).
FORMAT_HINT = {6: "Nemesis", 2: "Rivals"}
FORMAT_FALLBACK = {1: "Championship"}
ONLINE_CITY = ("vassal", "online", "tabletop simulator", "tts")


class Shadeglass:
    key = "shadeglass"
    label = "Shadeglass"
    short = "SG"

    def _token(self):
        tok = os.environ.get("SHADEGLASS_TOKEN")
        if not tok and os.path.exists(TOKEN_FILE):
            tok = open(TOKEN_FILE, encoding="utf-8").read()
        tok = (tok or "").strip().strip('"')
        if not tok:
            raise common.SourceUnavailable(
                f"no access token – save it to {os.path.relpath(TOKEN_FILE)} (see sources/shadeglass.py)")
        return tok

    def _api(self, client, path, body, token):
        try:
            return client.request(f"{API}/{path}", body=body, headers={"Authorization": f"Bearer {token}"})
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise common.SourceUnavailable(
                    "the access token was refused (expired or invalid) – get a new one, see sources/shadeglass.py") from e
            raise

    def list_games(self, client):
        return [GAME]   # Warhammer Underworlds only; any other game skips this source

    def crawl(self, db, client, game, start, end, refresh):
        tag = f"[{self.label}]"
        token = self._token()
        print(f"{tag} downloading the list of events…")
        events = self._api(client, "ApiTournament/List", {"CityGuid": None, "PlayFormat": None}, token)
        if not events:
            # logged-out users get an empty list, so an empty answer means the token is not accepted
            raise common.SourceUnavailable("the event list is empty – the access token is probably expired")
        factions = self._api(client, "ApiFaction/List", {}, token) or []
        decks = self._api(client, "ApiDeck/List", {"Deck": True}, token) or []
        db.execute("INSERT OR REPLACE INTO games VALUES (?,?,?,?,?)",
                   (self.key, game["id"], game["name"], json.dumps(game | {"factions": factions, "decks": decks}),
                    common.now_iso()))
        t = common.now_iso()
        selected = []
        for e in events:
            date = (e.get("StartDate") or "")[:10]
            if start.isoformat() <= date <= end.isoformat():
                selected.append(e)
                db.execute("INSERT OR REPLACE INTO events VALUES (?,?,?,?,?,?,?)",
                           (self.key, e["EntityGuid"], game["id"], e.get("StartDate"), e.get("ModifiedDate"), json.dumps(e), t))
        db.commit()
        print(f"{tag}   found {len(selected)} events in the period (of {len(events)})")

        stored = dict(db.execute("SELECT event_id, version FROM event_details WHERE source = ?", (self.key,)))
        # (some old events have no ModifiedDate – they must still be downloaded once)
        todo = [e for e in selected if e.get("Status") == FINISHED
                and (refresh or e["EntityGuid"] not in stored or stored[e["EntityGuid"]] != e.get("ModifiedDate"))]
        eta = dt.timedelta(seconds=round(len(todo) * client.delay))
        print(f"{tag} downloading results: {len(todo)} events "
              f"(already up to date or not finished: {len(selected) - len(todo)}), estimated {eta}")
        for i, e in enumerate(todo, 1):
            d = self._api(client, "ApiTournament/GetDetails", {"EntityGuid": e["EntityGuid"]}, token)
            db.execute("INSERT OR REPLACE INTO event_details VALUES (?,?,?,?,?)",
                       (self.key, e["EntityGuid"], e.get("ModifiedDate"), json.dumps(d or {}), common.now_iso()))
            if i % 10 == 0 or i == len(todo):
                db.commit()
                print(f"{tag}   {i}/{len(todo)}  {e['StartDate'][:10]}  {(e.get('Name') or '')[:60]}")
        db.commit()

    def load(self, db, game, start, end):
        names = {f.get("Code"): (f.get("Name") or "").strip() for f in game.get("factions") or []}
        decks = {d.get("EntityGuid"): d.get("Name") for d in game.get("decks") or [] if d.get("EntityGuid")}
        rows = db.execute(
            "SELECT e.raw, d.raw FROM events e LEFT JOIN event_details d ON d.source = e.source AND d.event_id = e.id "
            "WHERE e.source = ? AND e.game_id = ? AND substr(e.start,1,10) BETWEEN ? AND ? ORDER BY e.start",
            (self.key, game["id"], start, end)).fetchall()
        out = []
        for ev_raw, det_raw in rows:
            e = json.loads(ev_raw)
            if e.get("Status") != FINISHED:      # cancelled or never finished
                continue
            det = json.loads(det_raw) if det_raw else {}
            players = [p for p in det.get("Players") or [] if p.get("name")]
            # Shadeglass does not store the final placing: rank by tournament points, then by the
            # event's tie-breaker (2 = opponents' results, otherwise glory difference)
            if det.get("TieBreaker") == 2:
                rank_key = lambda p: (p.get("points") or 0, p.get("oponentsPoints") or 0, p.get("glory") or 0)  # noqa: E731
            else:
                rank_key = lambda p: (p.get("points") or 0, p.get("glory") or 0, p.get("oponentsPoints") or 0)  # noqa: E731
            ranked = sorted(players, key=rank_key, reverse=True)
            results = []
            fnames = {}
            for p in ranked:
                band = (p.get("band") or "").strip()
                fname = names.get(band) or band
                if fname.casefold() in ("unknown", "nieznana", "nieznany", "none", "-"):
                    fname = ""   # Shadeglass's placeholder for "warband not entered"
                fnames[p.get("uid")] = fname
            # W/D/L from the round pairings, not from the players' totals: the totals count a bye
            # as a win, and pairings also show mirror matches (same warband on both sides), which
            # are left out. A match is decided by the games it consists of (Winner1–3: A, B, R = draw).
            games_in_round = det.get("NumberGamesInRound") or 1
            rec = {uid: [0, 0, 0, 0] for uid in fnames}       # wins, draws, losses, mirrors
            for rnd in det.get("Rounds") or []:
                for pair in rnd.get("pairs") or []:
                    marks = [pair.get(f"Winner{i}") for i in (1, 2, 3)][:games_in_round]
                    if pair.get("A") not in rec or pair.get("B") not in rec or not any(m in ("A", "B", "R") for m in marks):
                        continue
                    fa, fb = fnames[pair["A"]], fnames[pair["B"]]
                    if fa and common.name_key(fa) == common.name_key(fb):
                        rec[pair["A"]][3] += 1
                        rec[pair["B"]][3] += 1
                        continue
                    a, b = marks.count("A"), marks.count("B")
                    rec[pair["A"]][0 if a > b else 2 if a < b else 1] += 1
                    rec[pair["B"]][0 if b > a else 2 if b < a else 1] += 1
            for place, p in enumerate(ranked, 1):
                fname = fnames[p.get("uid")]
                w, t, l, mirrors = rec.get(p.get("uid"), [0, 0, 0, 0])
                chosen = [decks[g] for g in (p.get("DeckA"), p.get("DeckB")) if g in decks]
                results.append({"fkey": common.name_key(fname) or None, "fname": fname,
                                "placing": place, "field": len(ranked), "w": w, "t": t, "l": l,
                                "dropped": bool(p.get("dnf")), "mirrors": mirrors,
                                "decklist": {"decks": chosen, "text": p.get("deckUrl") or ""}
                                if chosen or p.get("deckUrl") else None})
            prefix, _, city = (e.get("City") or "").partition(" - ")
            online = bool(e.get("IsOnline")) or any(w in prefix.lower() for w in ONLINE_CITY)
            pf = e.get("PlayFormat")
            out.append({
                "source": self.key, "id": e["EntityGuid"], "url": f"{SITE}/Tournament/{e['EntityGuid']}",
                "name": (e.get("Name") or "").strip(), "description": det.get("Description") or e.get("Description") or "",
                "format_hint": FORMAT_HINT.get(pf), "format_fallback": FORMAT_FALLBACK.get(pf),
                "date": e["StartDate"][:10], "end": (e.get("EndDate") or e["StartDate"])[:10],
                "city": city.strip() if city else "", "raw_country": None if online else prefix.strip(),
                "lat": None, "lon": None, "online": online,
                "players": len(players) if det_raw else None,
                "league": False, "test": False, "fetched": det_raw is not None,
                "faction_label": None, "results": results,
            })
        return out


SOURCE = Shadeglass()
