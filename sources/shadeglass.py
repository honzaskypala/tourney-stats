"""Shadeglass (https://shadeglass.eu) – Warhammer Underworlds only, mostly Polish events 2018–2026.

The site's JSON API (POST /en/api/{Controller}/{Action}) shows events older than 30 days only to
logged-in users, so the crawler needs the user's access token:

    1. log in at shadeglass.eu in a browser,
    2. in the browser console run
           copy(JSON.parse(localStorage.getItem('ngStorage-currentUser')).token)
    3. save it:  pbpaste > secrets/shadeglass.token     (or set the SHADEGLASS_TOKEN variable)

The token is valid for 7 days. To renew it automatically, save the user's login to
secrets/shadeglass.login as {"email": "…", "password": "…"}: when the token is missing, expired
or refused, the crawler logs in (POST /api/ApiToken/), saves the new token to secrets/shadeglass.token
and goes on. Without a working token the source is skipped with a warning; other sources still run.

    ApiTournament/List        {CityGuid: null, PlayFormat: null} → all events (summary)
    ApiTournament/GetDetails  {EntityGuid}  → event with players (W/D/L, points, glory, warband code) and rounds
    ApiFaction/List           {}            → warband codes and names
    ApiDeck/List              {Deck: true}  → 2nd-edition Rivals decks (EntityGuid, Name); players' DeckA/DeckB
                                              are the two Nemesis decks they chose, `deckUrl` a link to the
                                              deck (mostly UnderworldsDB)
"""
import base64
import json
import os
import time
import urllib.error

import common

SITE = "https://shadeglass.eu"
API = SITE + "/en/api"
SECRETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "secrets")
TOKEN_FILE = os.path.join(SECRETS, "shadeglass.token")
LOGIN_FILE = os.path.join(SECRETS, "shadeglass.login")
GAME = {"id": "wh_uw", "name": "Warhammer Underworlds"}

FINISHED = 3
# PlayFormat chosen by the organiser. 6 (Nemesis) and 2 (Rivals) are deliberate choices and are
# trusted; 1 (Championship) is most likely the default of the form, so it is only used when the
# name and description do not mention a format (and only for the 1st edition, see formats.py).
FORMAT_HINT = {6: "Nemesis", 2: "Rivals"}
FORMAT_FALLBACK = {1: "Championship"}
ONLINE_CITY = ("vassal", "online", "tabletop simulator", "tts")


def _expired(token):
    """True when the token (a JWT) expires within a minute; False when its expiry cannot be read."""
    try:
        part = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)).decode("utf-8"))
        return float(claims["exp"]) < time.time() + 60
    except (IndexError, ValueError, KeyError, TypeError):
        return False


class Shadeglass:
    key = "shadeglass"
    label = "Shadeglass"
    short = "SG"

    _tok = None
    _renewed = False     # logged in during this run already – do not try again

    def _token(self, client):
        tok = os.environ.get("SHADEGLASS_TOKEN")
        if not tok and os.path.exists(TOKEN_FILE):
            with open(TOKEN_FILE, encoding="utf-8") as fh:
                tok = fh.read()
        self._tok = (tok or "").strip().strip('"')
        if not self._tok or _expired(self._tok):
            if not self._renew(client, "missing" if not self._tok else "expired") and not self._tok:
                raise common.SourceUnavailable(
                    f"no access token – save it to {os.path.relpath(TOKEN_FILE)} (see sources/shadeglass.py)")

    def _renew(self, client, why):
        """Log in with secrets/shadeglass.login and save the new token; False when there is no login to use."""
        if self._renewed or not os.path.exists(LOGIN_FILE):
            return False
        self._renewed = True
        print(f"[{self.label}] the access token is {why} – logging in")
        try:
            with open(LOGIN_FILE, encoding="utf-8") as fh:
                login = json.load(fh)
            body = {"Email": login["email"], "Password": login["password"], "FbId": None}
        except (ValueError, KeyError, TypeError) as e:
            raise common.SourceUnavailable(
                f"{os.path.relpath(LOGIN_FILE)} must be {{\"email\": …, \"password\": …}}") from e
        try:
            r = client.request(f"{SITE}/api/ApiToken/", body=body)
        except urllib.error.HTTPError as e:
            raise common.SourceUnavailable(f"logging in failed (HTTP {e.code})") from e
        if not (isinstance(r, dict) and r.get("User") and r.get("Token")):
            raise common.SourceUnavailable("logging in failed – check the e-mail and password in "
                                           + os.path.relpath(LOGIN_FILE))
        self._tok = r["Token"]
        os.makedirs(os.path.dirname(TOKEN_FILE), exist_ok=True)
        fd = os.open(TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.fchmod(fd, 0o600)      # an existing file keeps its mode otherwise
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(self._tok + "\n")
        print(f"[{self.label}] logged in, the new access token is saved to {os.path.relpath(TOKEN_FILE)}")
        return True

    def _api(self, client, path, body):
        try:
            return client.request(f"{API}/{path}", body=body, headers={"Authorization": f"Bearer {self._tok}"})
        except urllib.error.HTTPError as e:
            if e.code not in (401, 403):
                raise
            if self._renew(client, "refused"):
                return self._api(client, path, body)
            raise common.SourceUnavailable(
                "the access token was refused (expired or invalid) – get a new one, see sources/shadeglass.py") from e

    def list_games(self, client):
        return [GAME]   # Warhammer Underworlds only; any other game skips this source

    def crawl(self, db, client, game, start, end, refresh):
        self._token(client)
        events = self._event_list(client)
        factions = self._api(client, "ApiFaction/List", {}) or []
        decks = self._api(client, "ApiDeck/List", {"Deck": True}) or []
        db.execute("INSERT OR REPLACE INTO games VALUES (?,?,?,?,?)",
                   (self.key, game["id"], game["name"], json.dumps(dict(game, factions=factions, decks=decks)),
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
        print(f"[{self.label}]   found {len(selected)} events in the period (of {len(events)})")
        self._crawl_details(db, client, selected, refresh)

    def _event_list(self, client):
        """All Shadeglass events (it has no date filter); SourceUnavailable when the token is not accepted."""
        print(f"[{self.label}] downloading the list of events…")
        events = self._api(client, "ApiTournament/List", {"CityGuid": None, "PlayFormat": None})
        if not events and self._renew(client, "not accepted"):
            events = self._api(client, "ApiTournament/List", {"CityGuid": None, "PlayFormat": None})
        if not events:
            # logged-out users get an empty list, so an empty answer means the token is not accepted
            raise common.SourceUnavailable("the event list is empty – the access token is probably expired")
        return events

    def _crawl_details(self, db, client, selected, refresh):
        """The details of every finished event not stored yet or changed since."""
        tag = f"[{self.label}]"
        stored = dict(db.execute("SELECT event_id, version FROM event_details WHERE source = ?", (self.key,)))
        # (some old events have no ModifiedDate – they must still be downloaded once)
        todo = [e for e in selected if e.get("Status") == FINISHED
                and (refresh or e["EntityGuid"] not in stored or stored[e["EntityGuid"]] != e.get("ModifiedDate"))]
        label = lambda e: f"{e['StartDate'][:10]}  {(e.get('Name') or '')[:60]}"  # noqa: E731
        for e in common.progress(db, client, tag, "results", todo,
                                 f"already up to date or not finished: {len(selected) - len(todo)}", label):
            try:
                d = self._api(client, "ApiTournament/GetDetails", {"EntityGuid": e["EntityGuid"]})
            except common.ServerError as err:
                common.skipped(tag, e["EntityGuid"], label(e), err)
                continue
            db.execute("INSERT OR REPLACE INTO event_details VALUES (?,?,?,?,?)",
                       (self.key, e["EntityGuid"], e.get("ModifiedDate"), json.dumps(d or {}), common.now_iso()))

    def towns(self, db):
        """(country, town, lat, lon, postcode) of every event in the database, all games (generate.address_towns)."""
        for (raw,) in db.execute("SELECT raw FROM events WHERE source = ?", (self.key,)):
            prefix, _, city = (json.loads(raw).get("City") or "").partition(" - ")
            if city.strip() and not any(w in prefix.lower() for w in ONLINE_CITY):
                yield prefix.strip(), city.strip(), None, None, None

    def load(self, db, game, start, end):
        names = {f.get("Code"): (f.get("Name") or "").strip() for f in game.get("factions") or []}
        decks = {d.get("EntityGuid"): d.get("Name") for d in game.get("decks") or [] if d.get("EntityGuid")}
        rows = common.event_rows(db, self.key, game["id"], start, end)   # in batches: all raw JSON at once did not fit a small server
        for ev_raw, det_raw in rows:
            e = json.loads(ev_raw)
            if e.get("Status") != FINISHED:      # cancelled or never finished
                continue
            det = json.loads(det_raw) if det_raw else {}
            players = [p for p in det.get("Players") or [] if p.get("name")]
            yield self._event(e, det, _results(det, players, names, decks), len(players) if det_raw else None,
                              det_raw is not None)

    def _event(self, e, det, results, players, fetched):
        """The normalised event (see sources/__init__.py)."""
        prefix, _, city = (e.get("City") or "").partition(" - ")
        online = bool(e.get("IsOnline")) or any(w in prefix.lower() for w in ONLINE_CITY)
        pf = e.get("PlayFormat")
        return {
            "source": self.key, "id": e["EntityGuid"], "url": f"{SITE}/Tournament/{e['EntityGuid']}",
            "name": (e.get("Name") or "").strip(), "description": det.get("Description") or e.get("Description") or "",
            "format_hint": FORMAT_HINT.get(pf), "format_fallback": FORMAT_FALLBACK.get(pf),
            "date": e["StartDate"][:10], "end": (e.get("EndDate") or e["StartDate"])[:10],
            "city": city.strip() if city else "", "raw_country": None if online else prefix.strip(),
            "lat": None, "lon": None, "online": online,
            "players": players,
            "league": False, "test": False, "fetched": fetched,
            "faction_label": None, "results": results,
        }


def _results(det, players, names, decks):
    """The players' results (`names`: {warband code: name}, `decks`: {deck id: name})."""
    ranked = _ranked(det, players)
    fnames = {}
    for p in ranked:
        band = (p.get("band") or "").strip()
        fname = names.get(band) or band
        if fname.casefold() in ("unknown", "nieznana", "nieznany", "none", "-"):
            fname = ""   # Shadeglass's placeholder for "warband not entered"
        fnames[p.get("uid")] = fname
    rec = _tally(det, fnames)
    results = []
    for place, p in enumerate(ranked, 1):
        fname = fnames[p.get("uid")]
        w, t, l, mirrors = rec.get(p.get("uid"), [0, 0, 0, 0])
        chosen = [decks[g] for g in (p.get("DeckA"), p.get("DeckB")) if g in decks]
        results.append({"fkey": common.name_key(fname) or None, "fname": fname,
                        "placing": place, "field": len(ranked), "w": w, "t": t, "l": l,
                        "dropped": bool(p.get("dnf")), "mirrors": mirrors,
                        "decklist": {"decks": chosen, "text": p.get("deckUrl") or ""}
                        if chosen or p.get("deckUrl") else None})
    return results


def _ranked(det, players):
    """Shadeglass does not store the final placing: rank by tournament points, then by the event's tie-breaker
    (2 = opponents' results, otherwise glory difference)."""
    if det.get("TieBreaker") == 2:
        rank_key = lambda p: (p.get("points") or 0, p.get("oponentsPoints") or 0, p.get("glory") or 0)  # noqa: E731
    else:
        rank_key = lambda p: (p.get("points") or 0, p.get("glory") or 0, p.get("oponentsPoints") or 0)  # noqa: E731
    return sorted(players, key=rank_key, reverse=True)


def _tally(det, fnames):
    """{player: [wins, draws, losses, mirrors]}. W/D/L from the round pairings, not from the players' totals: the
    totals count a bye as a win, and pairings also show mirror matches (same warband on both sides), which are left
    out. A match is decided by the games it consists of (Winner1–3: A, B, R = draw)."""
    games_in_round = det.get("NumberGamesInRound") or 1
    rec = {uid: [0, 0, 0, 0] for uid in fnames}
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
    return rec


SOURCE = Shadeglass()
