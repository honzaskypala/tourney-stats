"""TableTop Tournaments (https://www.tabletoptournaments.net/) – site for organizing tournaments, popular mainly
in German speaking countries.

"""

import datetime as dt
import html
import json
import re

import common


SITE = "https://www.tabletoptournaments.net/"
HEADERS = {"Accept-Language": "en"}  # without this, the site may return content in German

# Used only if the game list cannot be read from the web site.
FALLBACK_GAMES = {
    "142": "Warhammer Age of Sigmar", "3": "Warhammer 40K", "231": "Warhammer: The Old World",
    "9": "Middle-earth Strategy Battle Game", "235": "Argatoria", "195": "Conquest - The Last Argument of Kings",
    "167": "Warhammer Underworlds", "21": "Infinity", "177": "Warhammer 40K: Kill Team",
    "164": "Star Wars: Legion", "257": "StarCraft: Tabletop Miniatures Game", "255": "Malediction",
    "241": "Warhammer Age of Sigmar: Spearhead", "187": "Warhammer Age of Sigmar: Warcry",
    "8": "Blood Bowl", "157": "Warhammer 30K: The Horus Heresy",
}
FALLBACK_COUNTRIES = ["de", "at", "ch", "nl", "be", "lu", "pl", "fr", "uk", "it", "rs", "hu", "us", "ro"]

STATUS_NO_RESULTS = "no-results"
STATUS_RESULTS = "results"
STATUS_TEAM = "team"
CANCELED = "canceled"

TOURNAMENT_NOT_ENDED = "results can be found soon"
TOURNAMENT_NO_RESULTS = "no tournament results yet"
TOURNAMENT_RESULTS = "<h2>Single Player Results:</h2>"

UNKNOWN_ARMY = "(unknown)"

# Middle-earth: T³'s army catalogue was not updated for the 2024 edition (its lists are used 2018–2026, the other
# sources' 2024 lists not at all) – from 2025 its armies are no faction (agreed with the user)
MESBG_NO_FACTION_FROM = "2025-01-01"


def _text(s):
    """Plain text from an HTML fragment: line breaks and ends of blocks become new lines; None when empty."""
    return html.unescape(re.sub(r'<[^>]+>', '', re.sub(r'<br\s*/?>|</(p|h\d|li|div)>', '\n', s))).strip() or None


def _field(pattern, page):
    """Plain text of the first group of the first match of the pattern, or None."""
    m = re.search(pattern, page, re.S)
    return _text(m.group(1)) if m else None


def _coordinates(page):
    """(lat, lon) of the venue from the map image – HERE overlay=point:lat,lon or
    Mapbox pin-s-marker…(lon,lat) – or (None, None)"""
    m = re.search(r'overlay=point:([-\d.]+),([-\d.]+)', page)
    if m:
        return (float(m.group(1)), float(m.group(2)))
    m = re.search(r'pin-s-marker[^(]*\(([-\d.]+),([-\d.]+)\)', page)
    if m:
        return (float(m.group(2)), float(m.group(1)))
    return (None, None)


def _parse_overview(page):
    """{"start", "end", "overview", "mode", "postcode", "town", "country", "lat", "lon", "tabs"}
    or None if the page cannot be parsed or there are no dates in the page. Items not found in
    the page or empty are None, tabs an empty list."""
    if page is None:
        return None
    m = re.findall(r'<abbr class="datetimeFixed"[^>]*>(\d{4}-\d{2}-\d{2})[^<]*</abbr>', page)
    if not m:
        return None
    start = m[0]
    end = m[-1]
    overview = _field(r'id="tnt_description"[^>]*>(.*?)</span>', page)
    mode = _field(r'Tournament mode:</span>\s*([^<]+)', page)
    postcode = _field(r'itemprop="postalCode">([^<]*)', page)
    town = _field(r'itemprop="addressLocality">([^<]*)', page)
    country = _field(r'itemprop="addressCountry">(?:<img[^>]*>)?([^<]*)', page)
    lat, lon = _coordinates(page)
    m = re.findall(r'class="tnt-subnav-link( [^"]*)?">([^<]+)<', page, re.S)
    tabs = [html.unescape(tab[1]).strip() for tab in m if "disabled" not in (tab[0] or "")]
    return {"start": start, "end": end, "overview": overview, "mode": mode, "postcode": postcode,
            "town": town, "country": country, "lat": lat, "lon": lon, "tabs": tabs}


def _results_table(table):
    """Parse a results table and return a list of dictionaries with keys "place", "army", "total";
    returns None if table headers do not include "Place" or "Army"."""
    headers = [re.sub(r'<[^>]+>', '', h).strip()
               for h in re.findall(r'<th[^>]*>(.*?)</th>', table, re.S)]
    if "Place" not in headers or "Army" not in headers:
        return None
    i_place, i_army = headers.index("Place"), headers.index("Army")
    i_total = headers.index("Total") if "Total" in headers else None
    rows = re.findall(r'<tr>(.*?)</tr>', table, re.S)
    results = []
    for row in rows:
        cells = [html.unescape(re.sub(r'<[^>]+>', '', c)).strip()
                 for c in re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)]
        if len(cells) != len(headers) or not cells[i_place].rstrip(".").isdigit():
            continue
        place = int(cells[i_place].rstrip("."))
        army = cells[i_army] or None
        total = cells[i_total] if i_total is not None else None
        results.append({"place": place, "army": army, "total": total})
    return results


def _parse_results(page):
    """(STATUS_RESULTS or STATUS_NO_RESULTS or STATUS_TEAM, {"results": [{"place", "army", "total"}]}) from
    a results page, or None for a page we do not recognise (not stored, tried again next time)."""
    if page is None:
        return None
    if TOURNAMENT_NOT_ENDED in page or TOURNAMENT_NO_RESULTS in page:
        return STATUS_NO_RESULTS, {"results": []}
    results_table = re.search(re.escape(TOURNAMENT_RESULTS) + r'.*?<table[^>]*>(.*?)</table>', page, re.S)
    if results_table is None:
        return None
    if 'colspan="3"' in results_table.group(1):
        return STATUS_TEAM, {"results": []}
    results = _results_table(results_table.group(1))
    if not results:
        return None
    return STATUS_RESULTS, {"results": results}


def _parse_rules(page):
    """Extract the rules text from a rules page, or None when the page has no rules article or it is empty."""
    if page is None:
        return None
    m = re.search(r'<article>(.*?)</article>', page, re.S)  # event rules
    if not m:
        return None
    return _text(m.group(1))


def _event_rows(page, page_num):
    """The rows of the table of past events on an overview page; an empty list past the last page.
    Raises ValueError for a missing page or table."""
    if not page:
        raise ValueError(f"no page {page_num} returned")
    # "past" is language dependent, fetching English website
    m = re.search(r'<h2>past .*?</h2>(.*?)</table>', page, re.S)
    if not m:
        raise ValueError(f"table of past events not found on page {page_num}")
    return re.findall(r'<tr><td class="ctr">(.*?)</tr>', m.group(1), re.S)


def _parse_event_row(row):
    """The event from one row of the overview table: {"tid", "name", "date", "country", "location", "seats"},
    or None (with a warning) for a row we cannot read."""
    m = re.search(r't3_tournament\.php\?tid=(\d+)">([^<]*)</a>', row)
    if not m:
        print(f"  ! could not parse tournament ID and title from row: {row[:120]}")
        return None
    tid, title = m.groups()
    title = html.unescape(title)
    m = re.search(r'^(\d{4}-\d{2}-\d{2})', row)  # assuming date format is YYYY-MM-DD
    if m:
        event_date = m.group(1)
    elif row.startswith('<span class="inf">today</span>'):
        event_date = dt.date.today().isoformat()
    else:
        print(f"  ! could not parse event date for event {tid}")
        return None
    country = None
    location = None
    m = re.search(r'<img class="flag"[^>]*title="([^"]*)"[^>]*>([^<]*)</td>', row)
    if m:
        country = html.unescape(m.group(1))
        location = html.unescape(m.group(2).strip()) or None
    cells = re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)
    seats = re.sub(r'<[^>]+>', '', cells[-1]).strip() if cells else None
    return {"tid": tid, "name": title, "date": event_date, "country": country, "location": location,
            "seats": seats}


def _fetch_details(client, tid):
    """(status, detail) of an event: Overview, then Results and Information/Rules when their tabs are active;
    None for an unknown Overview page (not stored, tried again next time)."""
    page = client.request(SITE + "t3_tournament.php", query={"tid": tid}, headers=HEADERS, raw=True)
    detail = _parse_overview(page)
    if detail is None:
        return None
    status = STATUS_NO_RESULTS
    detail["results"] = []
    detail["rules"] = None
    if "Results" in detail["tabs"]:
        page = client.request(SITE + "t3_tournament_results.php", query={"tid": tid}, headers=HEADERS, raw=True)
        parsed = _parse_results(page)
        if parsed is None:
            print(f"  ! [T³ TableTop Tournaments] could not parse results for event {tid} – stored without results")
        else:
            status, results = parsed
            detail.update(results)
    if "Information/Rules" in detail["tabs"]:
        page = client.request(SITE + "t3_tournament_rules.php",
                              query={"type": 0, "tid": tid}, headers=HEADERS, raw=True)
        detail["rules"] = _parse_rules(page)
    return status, detail


def _results(detail, spearhead=False, no_faction=False):
    """The results in the normalised shape (sources/__init__.py); T3 has only the final standings, so no wins,
    draws or losses."""
    results = []
    for result in detail["results"]:
        army = re.sub("[\u200b-\u200d\ufeff]", "", result["army"]) if result["army"] else result["army"]
        army = None if army == UNKNOWN_ARMY else army
        fname = "" if no_faction else common.spearhead_army(army) if spearhead else (army or "")
        results.append({"fname": fname,
                        "fkey": common.name_key(fname) or None,
                        "placing": result["place"],
                        "field": len(detail["results"]),
                        "w": 0,
                        "t": 0,
                        "l": 0,
                        "dropped": False,
                        "mirrors": 0,
                        "opp": None,
                        "decklist": None})
    return results


def _registered(seats):
    """The number of registered players for an event based on the seats."""
    m = re.match(r'(\d+)/', seats or "")
    return int(m.group(1)) if m else None


def _event(e, det, date, spearhead=False, no_faction=False):
    """Normalises an event into the standard shape."""
    fetched = det is not None
    det = det or {}
    results = _results(det, spearhead, no_faction) if det else []
    return {
        "source": "t3",
        "id": e["tid"],
        "url": SITE + "t3_tournament.php?tid=" + e["tid"],
        "name": e["name"],
        "description": "\n\n".join(t for t in (det.get("overview"), det.get("rules", "")) if t),
        "format_hint": None,
        "format_fallback": None,
        "date": date,
        "end": det.get("end") or date,
        "city": det.get("town") or "",
        "postcode": det.get("postcode"),
        "address": e["location"] if not det.get("town") else None,
        "raw_country": det.get("country") or e["country"],
        "lat": det.get("lat"),
        "lon": det.get("lon"),
        "online": not e["country"] and not det.get("town"),
        "league": False,
        "test": False,
        "players": len(results) if results else _registered(e["seats"]),
        "fetched": fetched,
        "faction_label": None,
        "results": results,
        "standings_hidden": fetched and not results
    }


def _page_events(client, game_id, page_num, country=None):
    """The readable events of one page of the past-events list; an empty list past the last page."""
    page = client.request(SITE + (country + "/" if country else "") + "overview",
                          headers=HEADERS,
                          query={"action": "showold", "gid": game_id, "page": page_num}, raw=True)
    rows = _event_rows(page, page_num)
    return [ev for ev in (_parse_event_row(row) for row in rows) if ev is not None]


def _countries(page):
    """Extracts the country codes of the country switch (without International "eu"),
    in the page's order; the built-in list when they cannot be read."""
    if page is None:
        return FALLBACK_COUNTRIES
    m = re.findall(r'href="/([a-z]{2})/[^"]*" title="Change to T&sup3;-', page)
    return [c for c in m if c != "eu"] if m else FALLBACK_COUNTRIES


class TableTopTournaments:
    key = "t3"
    label = "T³ TableTop Tournaments"
    short = "T3"

    def list_games(self, client):
        try:
            page = client.request(SITE + "overview", headers=HEADERS, raw=True)
            m = re.search(r'<select[^>]*name="gid"[^>]*>(.*?)</select>', page, re.S)
            if not m:
                raise ValueError("no game select on the page")
            games = re.findall(r'<option value="(\d+)"[^>]*>([^<]+)</option>', m.group(1))
            if games:
                return [{"id": k, "name": html.unescape(v)} for k, v in games if k != "0"]
        except Exception as e:  # noqa: BLE001 – any change of the web site falls back to the known list
            print(f"  ! could not read the game list from T3 web site ({e}); using the built-in list")
        return [{"id": k, "name": html.unescape(v)} for k, v in FALLBACK_GAMES.items()]

    def crawl(self, db, client, game, start, end, refresh):
        events = self._crawl_events(db, client, game["id"], start, end)   # part 1: the overview
        self._crawl_details(db, client, events, refresh)                  # part 2: Overview, Results, Rules

    def _crawl_list(self, db, client, game_id, start, end, seen, events, country=None):
        """Add the not yet seen events of one past-events list (international, or of country) in the period to
        events and store them; True when the list ended at T3's page limit (older events not reachable)."""
        page_num = 1
        prev_tids = set()
        t = common.now_iso()
        tag = f"[{self.label}]"
        done = False
        while not done:
            page_events = _page_events(client, game_id, page_num, country)
            if not page_events:
                break
            tids = {ev["tid"] for ev in page_events}
            if tids == prev_tids:          # the same events as the previous page: past the last page
                rest = (f"T3 lists no older events; events before {page_events[-1]['date']} are missing" if country
                        else "trying the lists of countries")
                print(f"  ! {tag} {country or 'international'} list: "
                      f"page {page_num} repeats an earlier page – {rest}")
                return True
            prev_tids = tids
            for event in page_events:
                if event["date"] > end.isoformat():
                    continue
                elif event["date"] < start.isoformat():
                    done = True
                    break
                if event["tid"] in seen:
                    continue
                seen.add(event["tid"])
                events.append(event)
                db.execute("INSERT OR REPLACE INTO events VALUES (?,?,?,?,?,?,?)",
                           (self.key, event["tid"], str(game_id),
                            event["date"], event["seats"], json.dumps(event), t))
            page_num += 1
        return False

    def _crawl_events(self, db, client, game_id, start, end):
        """The finished events of the game in the period from start to end."""
        tag = f"[{self.label}]"
        print(f"{tag} downloading the list of finished events {start} – {end}…")
        events = []
        seen = set()
        if self._crawl_list(db, client, game_id, start, end, seen, events):
            page = client.request(SITE + "overview", headers=HEADERS, raw=True)
            for country in _countries(page):
                self._crawl_list(db, client, game_id, start, end, seen, events, country)
        db.commit()
        print(f"{tag}   found {len(events)} events")
        return events

    def _details_todo(self, db, events, refresh):
        """Return the list of events that need their details fetched, not canceled events not stored yet;
        events without results are tried again until 30 days after their end (all with refresh)."""
        today = dt.date.today().isoformat()
        recent = (dt.date.today() - dt.timedelta(days=30)).isoformat()
        stored = dict(db.execute("SELECT event_id, version FROM event_details WHERE source = ?", (self.key,)))
        return [e for e in events if
                e["seats"] != CANCELED and e["date"] < today
                and (refresh or e["tid"] not in stored or
                     (stored.get(e["tid"]) == STATUS_NO_RESULTS and e["date"] >= recent))]

    def _crawl_details(self, db, client, events, refresh):
        """Download and store the details of the events chosen by _details_todo."""
        t = common.now_iso()
        tag = f"[{self.label}]"
        todo = self._details_todo(db, events, refresh)
        label = lambda e: f"{e['date']}  {e['name'][:60]}"  # noqa: E731
        for e in common.progress(db, client, tag, "details", todo,
                                 f"already stored, canceled or today: {len(events) - len(todo)}",
                                 label, calls=3):
            try:
                fetched = _fetch_details(client, e["tid"])
                if fetched is None:
                    common.skipped(tag, e["tid"], label(e), "No details found for the event")
                    continue
                status, detail = fetched
                db.execute("INSERT OR REPLACE INTO event_details VALUES (?,?,?,?,?)",
                           (self.key, e["tid"], status, json.dumps(detail), t))
            except common.ServerError as err:
                common.skipped(tag, e["tid"], label(e), err)

    def load(self, db, game, start, end, only=None):
        """`only`: a test of the event name – other events are left out before their details are read."""
        rows = common.event_rows(db, self.key, game["id"])
        spearhead = "spearhead" in game["name"].lower()
        middle_earth = "middle-earth" in game["name"].lower()
        for ev_raw, det_raw in rows:
            e = json.loads(ev_raw)
            if e["seats"] == CANCELED or (only and not only(e["name"])):
                continue
            det = json.loads(det_raw) if det_raw else None
            date = (det or {}).get("start") or e["date"]
            if not (start <= date <= end):
                continue
            no_faction = middle_earth and date >= MESBG_NO_FACTION_FROM
            yield _event(e, det, date, spearhead, no_faction)


SOURCE = TableTopTournaments()
