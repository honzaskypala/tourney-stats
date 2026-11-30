"""T3 (TableTop Tournaments): tests of sources/t3.py on trimmed copies of real pages (no internet)."""
import datetime as dt
import json
import sqlite3

import common
import sources
from sources import t3

# Trimmed /overview?action=showold&gid=177: two identical game selects (header + search form), a month select
# in between, an entity in a name, an accented name and a selected option.
OVERVIEW_PAGE = """
<form action="/overview" method="get">
      <select class="big" name="gid" size="1" onchange="submit();">
        <option value="0">All Game systems</option>
        <option value="176">A Song of Ice &amp; Fire</option>
        <option value="71">Âge des Escarmouches</option>
        <option value="3">Warhammer 40K</option>
        <option value="177" selected="selected">Warhammer 40K: Kill Team</option>
        <option value="167">Warhammer Underworlds</option>
      </select>
</form>
<div class="tnt-search-field">
            <select class="large" name="month" size="1" title="Select a month to look for tournaments taking place then.">
  <option value="0">All months</option>
  <option value="12">December</option>
</select>
            <select class="large" name="gid" size="1" title="Select a specific game system to limit your search.">
  <option value="0">All Game systems</option>
  <option value="176">A Song of Ice &amp; Fire</option>
  <option value="71">Âge des Escarmouches</option>
  <option value="3">Warhammer 40K</option>
  <option value="177" selected="selected">Warhammer 40K: Kill Team</option>
  <option value="167">Warhammer Underworlds</option>
</select>
</div>
"""


class FakeClient:
    """Answers every request with `page`; records the URLs. The page is HTML, so it must be asked for raw."""

    def __init__(self, page):
        self.page = page
        self.urls = []

    def request(self, url, *, query=None, raw=False, **kw):
        assert raw, "an HTML page must be requested with raw=True"
        # without it T³ shows the lists of countries in their language ("Vergangene …-Turniere", dates "27.02.27")
        assert (kw.get("headers") or {}).get("Accept-Language") == "en", f"English not asked for: {url}"
        self.urls.append((url, query))
        return self.page


def test_t3_source_identity():
    assert t3.SOURCE.key == "t3"
    assert t3.SOURCE.label == "T³ TableTop Tournaments"
    assert t3.SOURCE.short == "T3"


def test_t3_list_games():
    client = FakeClient(OVERVIEW_PAGE)
    games = t3.SOURCE.list_games(client)
    assert len(client.urls) == 1, client.urls           # one request is enough
    assert "tabletoptournaments.net" in client.urls[0][0], client.urls
    by_id = {str(g["id"]): g["name"] for g in games}
    assert len(by_id) == len(games), games              # each game once, although the page has two selects
    assert by_id == {
        "176": "A Song of Ice & Fire",                   # entity decoded
        "71": "Âge des Escarmouches",
        "3": "Warhammer 40K",
        "177": "Warhammer 40K: Kill Team",               # the selected option too
        "167": "Warhammer Underworlds",
    }, by_id                                             # no "All Game systems", nothing from the month select


def test_t3_list_games_fallback():
    # no game select (a changed site, an error page) or no page at all (404 → None): the built-in list
    # with at least the games of our dashboards
    for page in ("<html><body>Maintenance</body></html>", None):
        games = t3.SOURCE.list_games(FakeClient(page))
        ids = {str(g["id"]) for g in games}
        assert {"3", "142", "167", "177"} <= ids, (page, games)   # 40K, Age of Sigmar, Underworlds, Kill Team
        assert all(g["name"] for g in games), games


# Trimmed /overview?action=showold&gid=177&page=N. Rows as on the site: the end date of the event (newest first),
# "today" instead of today's date, an event that ends in the future (a months-long campaign), a canceled one.
OVERVIEW_TABLE = """<h2>Please select a game system:</h2>
<h2>past &quot;<a href="/game/Warhammer-40K-Kill-Team">Warhammer 40K: Kill Team</a>&quot;-Tournaments:</h2>
<div class="table-responsive"><table class="std" style="width:90%;margin-left:5%;margin-right:5%;">
<tr><th>Date</th><th>Tournament</th><th>Location</th><th>Seats</th></tr>
{rows}
<tr><td colspan="4"><span class="inf">Pages:</span> 1 | <a href="/overview?gid=177&amp;action=showold&amp;page=2">2</a></td></tr>
<tr><td colspan="4">&gt;<a href="/overview?gid=177">Back to the overview</a></td></tr>
</table>
<h2>Other</h2><table><tr><td class="ctr">2020-01-01</td><td><a href="/t3_tournament.php?tid=1">not an event row</a></td></tr></table>
"""


def overview_row(date, tid, name, flag, country, place, seats):
    seats = seats if seats == "canceled" else f'<a href="/t3_tournament_list.php?tid={tid}">{seats}</a>'
    return (f'<tr><td class="ctr">{date}</td><td class="wrap-md"><a href="/t3_tournament.php?tid={tid}">{name}</a>'
            f'</td><td><img class="flag" src="/gfx/countries/{flag}.png" width="16" height="11" title="{country}" '
            f'alt="X" />{place}</td><td class="ctr">{seats}</td></tr>')


OVERVIEW_PAGES = {
    1: [overview_row("2999-02-02", "40882", "And the Ground still bleeds", "at", "Austria", "5110 Oberndorf", "10/16"),
        overview_row('<span class="inf">today</span>', "40210", "LEIPZIG MAJOR KILL TEAM 2026", "de", "Germany",
                     "04435 Schkeuditz", "22/32"),
        overview_row("2026-11-28", "41738", "L&euml;tz Play Killteam", "lu", "Luxembourg", "1490 Luxembourg",
                     "canceled"),
        overview_row("2026-11-21", "41929", "KT Puppet Show V", "de", "Germany", "10789 Berlin", "16/16")],
    2: [overview_row("2026-10-17", "41472", "Orks&#039;n&#039;Roll", "fr", "France", "42000 Saint Etienne", "0/16"),
        overview_row("2026-01-31", "39648", "Sidequest #1", "de", "Germany", "27580 Bremerhaven", "6/16"),
        overview_row("2026-01-25", "38796", "HAMBURG MAJOR 2025", "de", "Germany", "22457 Hamburg", "23/32")],
    3: [],                                  # past the last page: the table without event rows
}


class PagedClient:
    """Answers /overview by the `page` parameter; records the pages asked for."""

    def __init__(self, pages):
        self.pages = pages
        self.asked = []

    def request(self, url, *, query=None, raw=False, **kw):
        assert raw, "an HTML page must be requested with raw=True"
        # without it T³ shows the lists of countries in their language ("Vergangene …-Turniere", dates "27.02.27")
        assert (kw.get("headers") or {}).get("Accept-Language") == "en", f"English not asked for: {url}"
        assert url.startswith(t3.SITE) and "/overview" in url, url
        query = query or {}
        assert str(query.get("action")) == "showold" and str(query.get("gid")) == "177", query
        page = int(query.get("page") or 1)
        self.asked.append(page)
        return OVERVIEW_TABLE.format(rows="\n".join(self.pages.get(page, [])))


def crawl_overview(start, end):
    db = sqlite3.connect(":memory:")
    db.executescript(common.SCHEMA)
    client = PagedClient(OVERVIEW_PAGES)
    events = t3.SOURCE._crawl_events(db, client, "177", start, end)
    stored = {r[0]: r[1:] for r in db.execute("SELECT id, source, game_id, start, version, raw FROM events")}
    return client, events, stored


def test_t3_overview_stops_at_start():
    today = dt.date.today()
    client, events, stored = crawl_overview(dt.date(2026, 2, 1), today)
    # page 2 has an event older than the start: no further page is downloaded
    assert client.asked == [1, 2], client.asked
    # the future campaign is skipped, today's and the canceled event are kept, the events older than the start not
    assert sorted(stored) == ["40210", "41472", "41738", "41929"], sorted(stored)
    assert sorted(e["tid"] for e in events) == sorted(stored), events
    assert all(r[0] == "t3" and r[1] == "177" for r in stored.values()), stored
    assert stored["40210"][2] == today.isoformat(), stored["40210"]     # "today" → today's date, no time
    assert stored["41929"][2] == "2026-11-21", stored["41929"]
    raw = json.loads(stored["41929"][4])
    assert raw == {"tid": "41929", "name": "KT Puppet Show V", "date": "2026-11-21", "country": "Germany",
                   "location": "10789 Berlin", "seats": "16/16"}, raw
    assert json.loads(stored["41738"][4])["name"] == "Lëtz Play Killteam"            # entities decoded
    assert json.loads(stored["41738"][4])["seats"] == "canceled"
    assert json.loads(stored["41472"][4])["name"] == "Orks'n'Roll"


def test_t3_overview_until_the_last_page():
    # a start older than every event: all pages up to the empty one past the last
    client, events, stored = crawl_overview(dt.date(2000, 1, 1), dt.date(2026, 10, 31))
    assert client.asked == [1, 2, 3], client.asked
    # the range end excludes the events of November, "today" and the future campaign
    assert sorted(stored) == ["38796", "39648", "41472"], sorted(stored)
    assert len(events) == 3, events



# The country switch on every T³ page (trimmed): International = the list without a country code.
COUNTRY_SWITCH = """<div id="fancyCountries" class="ui-dialog"><span>Choose your country:</span><ul>
<li><a href="/eu/overview" title="Change to T&sup3;-International"><img src="/gfx/countries/eu.png" />&nbsp;International</a></li>
<li><a href="/de/overview" title="Change to T&sup3;-Germany"><img src="/gfx/countries/de.png" />&nbsp;Germany</a></li>
<li><a href="/at/overview" title="Change to T&sup3;-Austria"><img src="/gfx/countries/at.png" />&nbsp;Austria</a></li>
<li><a href="/ch/overview" title="Change to T&sup3;-Switzerland"><img src="/gfx/countries/ch.png" />&nbsp;Switzerland</a></li>
</ul></div>"""


def kt_row(date, tid, flag="de", country="Germany"):
    return overview_row(date, tid, f"Event {tid}", flag, country, "10789 Berlin", "8/16")


class ListsClient:
    """T³'s past-events lists: international (no code) and per country ("de/overview"). A list has `last` pages at
    most – a page past it shows the last page again (40K, AoS: 25) – or ends with an empty page. A plain /overview
    without a query is the page with the country switch. Records ("list", page) asked for."""

    def __init__(self, lists):
        self.lists = lists              # {None or code: (pages {n: [rows]}, last page or None = empty page after)}
        self.asked = []

    def request(self, url, *, query=None, raw=False, **kw):
        assert raw, "an HTML page must be requested with raw=True"
        # without it T³ shows the lists of countries in their language ("Vergangene …-Turniere", dates "27.02.27")
        assert (kw.get("headers") or {}).get("Accept-Language") == "en", f"English not asked for: {url}"
        path = url[len(t3.SITE):]
        if not query:
            assert path == "overview", url
            self.asked.append(("switch", 0))
            return COUNTRY_SWITCH
        assert str(query.get("action")) == "showold" and str(query.get("gid")) == "177", query
        code = path[:-len("/overview")] if path != "overview" else None
        assert path in ("overview", f"{code}/overview"), url
        page = int(query.get("page") or 1)
        self.asked.append((code or "intl", page))
        assert len(self.asked) < 40, f"endless paging: {self.asked}"
        pages, last = self.lists.get(code, ({}, None))
        served = min(page, last) if last else page
        return OVERVIEW_TABLE.format(rows="\n".join(pages.get(served, [])))


def crawl_lists(lists, start=dt.date(2000, 1, 1), end=dt.date(2026, 10, 31)):
    import contextlib
    import io
    db = sqlite3.connect(":memory:")
    db.executescript(common.SCHEMA)
    client, out = ListsClient(lists), io.StringIO()
    with contextlib.redirect_stdout(out):
        events = t3.SOURCE._crawl_events(db, client, "177", start, end)
    return client, events, db, out.getvalue()


def test_t3_overview_page_limit():
    # The international list ends at T³'s page limit (page 3 = page 2 again): the lists of the countries in the
    # switch (not "eu" = International) give the older events. Germany ends at its page limit too, Austria with an
    # empty page, Switzerland is empty. Every event once; the newest German events are already known.
    intl = ({1: [kt_row("2026-10-20", "9"), kt_row("2026-10-10", "8", "at", "Austria")],
             2: [kt_row("2026-09-20", "7"), kt_row("2026-09-10", "6", "cz", "Czechia")]}, 2)
    de = ({1: [kt_row("2026-10-20", "9"), kt_row("2026-09-20", "7")],
           2: [kt_row("2025-05-01", "5"), kt_row("2024-07-24", "4")]}, 2)
    at = ({1: [kt_row("2026-10-10", "8", "at", "Austria"), kt_row("2023-03-03", "3", "at", "Austria")]}, None)
    client, events, db, out = crawl_lists({None: intl, "de": de, "at": at})
    assert client.asked == [("intl", 1), ("intl", 2), ("intl", 3), ("switch", 0), ("de", 1), ("de", 2), ("de", 3),
                            ("at", 1), ("at", 2), ("ch", 1)], client.asked
    tids = [e["tid"] for e in events]
    assert tids == ["9", "8", "7", "6", "5", "4", "3"], tids                      # newest first, every event once
    assert sorted(r[0] for r in db.execute("SELECT id FROM events")) == sorted(tids)
    assert "international list: page 3 repeats an earlier page – trying the lists of countries" in out, out
    assert "de list: page 3 repeats an earlier page – T3 lists no older events; events before 2024-07-24 are " \
           "missing" in out, out
    assert "at list" not in out and "ch list" not in out, out                      # ended normally

    # The period starts after the oldest international event: no country lists (no extra requests).
    client, events, db, out = crawl_lists({None: intl, "de": de}, start=dt.date(2026, 9, 15))
    assert client.asked == [("intl", 1), ("intl", 2)], client.asked
    assert [e["tid"] for e in events] == ["9", "8", "7"] and "repeats" not in out

    # A list that ends with an empty page (most games) gives no warning and no country lists.
    client, events, db, out = crawl_lists({None: (intl[0], None)})
    assert client.asked == [("intl", 1), ("intl", 2), ("intl", 3)] and "repeats" not in out, (client.asked, out)


def test_t3_countries():
    assert t3._countries(COUNTRY_SWITCH) == ["de", "at", "ch"]                     # page order, no International
    assert t3._countries(None) == t3.FALLBACK_COUNTRIES
    assert t3._countries("<html>Maintenance</html>") == t3.FALLBACK_COUNTRIES
    assert "eu" not in t3.FALLBACK_COUNTRIES and isinstance(t3.FALLBACK_COUNTRIES, list)

# Trimmed t3_tournament_results.php?tid=N: the header with the dates, the tab navigation and the state.
RESULTS_PAGE = """<h1 class="summary">{name}</h1>
<span class="tnt-hero-date"><abbr class="datetimeFixed" title="{start}T09:00:00Z">{start} 10:00</abbr> -
<abbr class="datetimeFixed" title="{end}T18:00:00Z">{end} 19:00</abbr></span>
<div class="tnt-subnav">
<a href="/t3_tournament.php?tid=1" class="tnt-subnav-link">Overview</a>
{results_tab}
</div>
{body}
"""
RESULTS_TAB = '<a href="/t3_tournament_results.php?tid=1" class="tnt-subnav-link active">Results</a>'
RESULTS_TAB_DISABLED = '<span class="tnt-subnav-link disabled active">Results</span>'
NO_RESULTS_YET = '<span class="inf">Info:</span> There are no tournament results yet.<br /><br />'
RESULTS_SOON = ('<span class="inf">Info:</span> The results can be found soon after the end of the tournament.'
                '<br /><br />')
RESULTS_TABLE = """<h2>Single Player Results:</h2>
<div class="table-responsive"><table class="std table-responsive">
<tr><th>No.</th><th class="sorta"><a href="?order=1">Place</a></th><th>Name</th><th>Origin</th><th>Team</th>
<th class="sorta"><a href="?order=4">Army</a></th><th>Total</th></tr>
<tr><td class="ctr">1.</td><td class="ctr"><span class="bold">1.</span></td><td>Somebody</td><td>Berlin</td><td></td>
<td>Hierotek Circle</td><td class="res"><span class="bold">9</span></td></tr>
</table></div>"""


def results_page(body, tab=RESULTS_TAB, start="2026-11-21", end="2026-11-21"):
    return RESULTS_PAGE.format(name="Event", start=start, end=end, results_tab=tab, body=body)


def test_t3_results_page_state():
    assert t3._parse_results(None) is None
    assert t3._parse_results(results_page(NO_RESULTS_YET))[0] == t3.STATUS_NO_RESULTS
    assert t3._parse_results(results_page(RESULTS_SOON, RESULTS_TAB_DISABLED))[0] == t3.STATUS_NO_RESULTS
    assert t3._parse_results(results_page(RESULTS_TABLE))[0] == t3.STATUS_RESULTS
    # a team event (Underworlds 25388, MESBG doubles 41214): a team row (place, team name over three columns, points),
    # then its players without a place – no results of single players; not tried again (unlike "no results yet")
    team = """<h2>Single Player Results:</h2>
<div class="table-responsive"><table class="std table-responsive">
<tr><th>No.</th><th class="sorta"><a href="?order=1">Place</a></th><th>Name</th><th>Origin</th>
<th class="sorta"><a href="?order=4">Army</a></th><th>Total</th></tr>
<tr><td class="ctr">1.</td><td class="ctr"><span class="bold">1.</span></td><td colspan="3"><span class="inf">MoTToM</span></td>
<td class="ctr"><span class="inf">8</span></td></tr>
<tr><td></td><td></td><td>Romain</td><td>Rodez</td><td>Steelheart&#039;s Champions</td><td class="res">8</td></tr>
</table></div>"""
    assert t3._parse_results(results_page(team)) == (t3.STATUS_TEAM, {"results": []})
    # anything else (another kind of table, a changed site): unknown – not stored, so it is tried again next time
    assert t3._parse_results(results_page("<h2>Team Results:</h2><table></table>")) is None
    assert t3._parse_results("<html>Maintenance</html>") is None


class DetailsClient:
    """Answers the Overview, Results and Information/Rules pages by tid from `overviews` / `results` / `rules`
    (a missing tid: 404 → None); records the requests as ("overview" | "results" | "rules", tid)."""

    delay = 0       # common.progress estimates the time from it
    URLS = {t3.SITE + "t3_tournament.php": "overview", t3.SITE + "t3_tournament_results.php": "results",
            t3.SITE + "t3_tournament_rules.php": "rules"}

    def __init__(self, overviews, results, rules=None):
        self.pages = {"overview": overviews, "results": results, "rules": rules or {}}
        self.asked = []

    def request(self, url, *, query=None, raw=False, **kw):
        assert raw, "an HTML page must be requested with raw=True"
        # without it T³ shows the lists of countries in their language ("Vergangene …-Turniere", dates "27.02.27")
        assert (kw.get("headers") or {}).get("Accept-Language") == "en", f"English not asked for: {url}"
        assert url in self.URLS, url
        tid = str((query or {}).get("tid"))
        if self.URLS[url] == "rules":
            assert str(query.get("type")) == "0", query     # type=1 is Schedule/Scoring
        self.asked.append((self.URLS[url], tid))
        return self.pages[self.URLS[url]].get(tid)


def asked(client, kind):
    return sorted((tid for k, tid in client.asked if k == kind), key=int)


def test_t3_details_selection():
    today = dt.date.today()
    day = lambda n: (today - dt.timedelta(days=n)).isoformat()  # noqa: E731
    db = sqlite3.connect(":memory:")
    db.executescript(common.SCHEMA)
    for tid, version in (("10", t3.STATUS_RESULTS), ("11", t3.STATUS_NO_RESULTS), ("12", t3.STATUS_NO_RESULTS)):
        db.execute("INSERT INTO event_details VALUES (?,?,?,?,?)", ("t3", tid, version, "{}", "2026-01-01T00:00:00Z"))
    events = [
        {"tid": "1", "name": "new, results", "date": day(3), "seats": "16/16"},
        {"tid": "2", "name": "new, no results yet", "date": day(3), "seats": "14/16"},
        {"tid": "3", "name": "new, unknown results page", "date": day(3), "seats": "8/8"},
        {"tid": "4", "name": "canceled", "date": day(3), "seats": "canceled"},
        {"tid": "5", "name": "today – not finished", "date": today.isoformat(), "seats": "22/32"},
        {"tid": "6", "name": "new, Results tab disabled", "date": day(3), "seats": "9/16"},
        {"tid": "7", "name": "new, results 404", "date": day(3), "seats": "12/16"},
        {"tid": "10", "name": "stored with results", "date": day(3), "seats": "16/16"},
        {"tid": "11", "name": "stored without results, ended 10 days ago", "date": day(10), "seats": "10/16"},
        {"tid": "12", "name": "stored without results, ended 40 days ago", "date": day(40), "seats": "10/16"},
        {"tid": "13", "name": "new, overview 404", "date": day(3), "seats": "6/16"},
        {"tid": "14", "name": "new, unknown overview page", "date": day(3), "seats": "6/16"},
    ]
    berlin = address("10789", "Berlin", True, "Germany")
    pin = PIN % ("13.337500,52.503700", "13.337500,52.503700")
    # 6: Results disabled and no Information/Rules tab
    no_results_tab = [("Overview", False), ("Participants", False), ("Results", True), ("Rating", True)]
    overviews = {tid: overview_page(["2026-11-21 10:00"], ALL_TABS, "Text", berlin, pin)
                 for tid in ("1", "2", "3", "7", "10", "11", "12")}
    overviews["6"] = overview_page(["2026-11-21 10:00"], no_results_tab, "Text", berlin, pin)
    overviews["14"] = "<html>Maintenance</html>"
    results = {"1": results_page(RESULTS_TABLE), "2": results_page(NO_RESULTS_YET), "3": results_page("<p>?</p>"),
               "10": results_page(RESULTS_TABLE), "11": results_page(RESULTS_TABLE),
               "12": results_page(RESULTS_TABLE)}
    for e in events:
        e.update(country="Germany", location="10789 Berlin")
    rules = {"1": '<article><p>Rule one.<br />Rule two.</p></article>', "2": "<article> </article>"}
    client = DetailsClient(overviews, results, rules)
    t3.SOURCE._crawl_details(db, client, events, refresh=False)
    # the Overview of every new or retried event; Results only when its tab is active and the Overview known
    assert asked(client, "overview") == ["1", "2", "3", "6", "7", "11", "13", "14"], client.asked
    assert asked(client, "results") == ["1", "2", "3", "7", "11"], client.asked
    assert asked(client, "rules") == ["1", "2", "3", "7", "11"], client.asked      # 6 has no Rules tab
    # each Results and Rules page right after its own Overview (Rules after Results when both are asked)
    for i, (kind, tid) in enumerate(client.asked):
        if kind != "overview":
            assert i > 0 and client.asked[i - 1][1] == tid, client.asked
    stored = dict(db.execute("SELECT event_id, version FROM event_details WHERE source = 't3'"))
    # an unknown Overview is not stored (13, 14); an unknown or missing Results page is stored without results
    assert stored == {"1": t3.STATUS_RESULTS, "2": t3.STATUS_NO_RESULTS, "3": t3.STATUS_NO_RESULTS,
                      "6": t3.STATUS_NO_RESULTS, "7": t3.STATUS_NO_RESULTS, "10": t3.STATUS_RESULTS,
                      "11": t3.STATUS_RESULTS, "12": t3.STATUS_NO_RESULTS}, stored
    raw = {tid: json.loads(r) for tid, r in db.execute("SELECT event_id, raw FROM event_details WHERE source = 't3'")}
    assert raw["1"]["town"] == "Berlin" and raw["1"]["lat"] == 52.5037 and raw["1"]["start"] == "2026-11-21"
    assert raw["1"]["results"] == [{"place": 1, "army": "Hierotek Circle", "total": "9"}]
    for tid in ("2", "3", "6", "7"):   # one shape for every event without results, address kept
        assert raw[tid]["results"] == [] and raw[tid]["town"] == "Berlin", (tid, raw[tid])
    # rules: the text; None for empty rules (2), a missing page (3, 7) and no Rules tab (6) – never a missing key
    assert raw["1"]["rules"] == "Rule one.\nRule two."
    for tid in ("2", "3", "6", "7"):
        assert "rules" in raw[tid] and raw[tid]["rules"] is None, (tid, raw[tid])

    # refresh: everything finished and not canceled again
    client = DetailsClient(overviews, results, rules)
    t3.SOURCE._crawl_details(db, client, events, refresh=True)
    assert asked(client, "overview") == ["1", "2", "3", "6", "7", "10", "11", "12", "13", "14"], client.asked


def test_t3_results_detail():
    # the columns found by the header: an extra "PR" column between Army and Total; a tie (two 2nd places);
    # an empty army; a row without a place number (skipped); the legend row (colspan, skipped); entities decoded
    table = """<h2>Single Player Results:</h2>
<div class="table-responsive"><table class="std table-responsive">
<tr><th>No.</th><th class="sorta"><a href="?order=1">Place</a></th><th>Name</th><th>Origin</th><th>Team</th>
<th class="sorta"><a href="?order=4">Army</a></th><th>PR</th><th>Total</th></tr>
<tr><td class="ctr">1.</td><td class="ctr"><span class="bold">1.</span></td><td>A</td><td></td><td></td>
<td>Hierotek Circle</td><td>5</td><td class="res"><span class="bold">9</span></td></tr>
<tr><td class="ctr">2.</td><td class="ctr"><span class="bold">2.</span></td><td>B</td><td></td><td></td>
<td>Farstalker Kinband</td><td>4</td><td class="res"><span class="bold">7.50</span></td></tr>
<tr><td class="ctr">3.</td><td class="ctr"><span class="bold">2.</span></td><td>C</td><td></td><td></td>
<td>Blades of Khaine &amp; Co</td><td>3</td><td class="res"><span class="bold">7.50</span></td></tr>
<tr><td class="ctr">4.</td><td class="ctr"><span class="bold">4.</span></td><td>(anonym)</td><td></td><td></td>
<td></td><td></td><td class="res"><span class="bold">3</span></td></tr>
<tr><td class="ctr">5.</td><td class="ctr"></td><td>D</td><td></td><td></td>
<td>Kasrkin</td><td></td><td class="res">0</td></tr>
<tr><td colspan="8"><span class="sml">Description of the used abbreviations: PR=Paint Rating</span></td></tr>
</table></div>"""
    status, detail = t3._parse_results(results_page(table))
    assert status == t3.STATUS_RESULTS
    assert detail == {"results": [
        {"place": 1, "army": "Hierotek Circle", "total": "9"},
        {"place": 2, "army": "Farstalker Kinband", "total": "7.50"},
        {"place": 2, "army": "Blades of Khaine & Co", "total": "7.50"},
        {"place": 4, "army": None, "total": "3"},
    ]}, detail
    assert "Name" not in str(detail) and "anonym" not in str(detail)       # no player names stored

    # no results yet: the same shape with an empty list (dates come from the Overview page, not from here)
    assert t3._parse_results(results_page(NO_RESULTS_YET)) == (t3.STATUS_NO_RESULTS, {"results": []})
    # not a page we know: a results heading without a table or without a player row
    assert t3._parse_results(results_page("<h2>Single Player Results:</h2><p>soon</p>")) is None
    empty = table.split("<tr><td class=\"ctr\">1.")[0] + "</table></div>"
    assert t3._parse_results(results_page(empty)) is None


def overview_page(dates, tabs, description, place, pin):
    """A trimmed tournament Overview page: header dates, the tab bar, description, mode, address and map."""
    header = " - ".join('<abbr class="datetimeFixed" title="UTC">%s</abbr>' % d for d in dates)
    nav = "\n".join('<span class="tnt-subnav-link disabled">%s</span>' % name if disabled else
                    '<a href="/t3_tournament_x.php?tid=1" class="tnt-subnav-link%s">%s</a>'
                    % (" active" if name == "Overview" else "", name)
                    for name, disabled in tabs)
    return ('<span class="tnt-hero-date">%s <a href="/t3_tournament_date.php?tid=1" class="tnt-ics-link">'
            '</a></span>\n%s\n'
            '<span id="tnt_description" class="description">%s</span><br /><br />\n'
            '<div><span class="inf">Tournament mode:</span> Single player</div>\n%s\n%s'
            % (header, nav, description, place, pin))


def address(postcode, town, flag, country):
    return ('<span itemprop="streetAddress">Street 2</span><br /><span itemprop="postalCode">%s</span> '
            '<span itemprop="addressLocality">%s</span><br /><span class="country" itemprop="addressCountry">'
            '<img class="flag" src="/gfx/countries/x.png" width="16" height="11" title="%s" alt="X" />%s</span>'
            % (postcode, town, country, country if flag else ""))


PIN = ('<img src="https://api.mapbox.com/styles/v1/mapbox/streets-v12/static/'
       'pin-s-marker+E77817(%s)/%s,5/300x300" alt="Location" />')
ALL_TABS = [("Overview", False), ("Information/Rules", False), ("Schedule/Scoring", False),
            ("Participants", False), ("Results", False), ("Rating", False)]


def test_t3_overview_detail():
    # One-day event (Berlin): every tab active, <br /> lines and an entity in the description.
    page = overview_page(["2026-11-21 10:00", "2026-11-21 19:00"], ALL_TABS,
                         'Casual Turnier.<br />Offen f&uuml;r alle.<br /><br />Nur auf &quot;bezahlt&quot;.',
                         address("10789", "Berlin", True, "Germany"),
                         PIN % ("13.337500,52.503700", "13.337500,52.503700"))
    assert t3._parse_overview(page) == {
        "start": "2026-11-21", "end": "2026-11-21",
        "overview": 'Casual Turnier.\nOffen für alle.\n\nNur auf "bezahlt".', "mode": "Single player",
        "postcode": "10789", "town": "Berlin", "country": "Germany", "lat": 52.5037, "lon": 13.3375,
        "tabs": ["Overview", "Information/Rules", "Schedule/Scoring", "Participants", "Results", "Rating"]}

    # Event not finished yet (Oberndorf, 40882): Results and Rating disabled, no Schedule/Scoring tab,
    # a negative coordinate.
    tabs = [("Overview", False), ("Information/Rules", False), ("Participants", False),
            ("Results", True), ("Rating", True)]
    detail = t3._parse_overview(overview_page(["2026-06-02 17:00", "2027-02-02 20:00"], tabs, "siehe Regeln",
                                              address("5110", "Oberndorf", True, "Austria"),
                                              PIN % ("-3.703800,40.416800", "-3.703800,40.416800")))
    assert (detail["start"], detail["end"]) == ("2026-06-02", "2027-02-02")
    assert detail["tabs"] == ["Overview", "Information/Rules", "Participants"]
    assert (detail["lat"], detail["lon"]) == (40.4168, -3.7038)
    assert detail["overview"] == "siehe Regeln"

    # The map from HERE instead of Mapbox (what the crawler gets, 41865 Hohenmölsen): "point:lat,lon" – the opposite
    # order to Mapbox's "(lon,lat)"; the "center" of the view is not the venue.
    here = ('<img src="https://image.maps.hereapi.com/mia/v3/base/mc/center:51.0000,12.0000;zoom=5/300x300/png'
            '?apiKey=x&overlay=point:51.1561,12.0974" height="300" width="300" />')
    detail = t3._parse_overview(overview_page(["2026-10-03 10:00"], ALL_TABS, "Local kill team Event",
                                              address("06679", "Hohenmölsen", True, "Germany"), here))
    assert (detail["lat"], detail["lon"]) == (51.1561, 12.0974), detail

    # Tags in the description are removed (only their text stays), an escaped "<b>" is kept as text.
    detail = t3._parse_overview(overview_page(["2026-01-01 10:00"], ALL_TABS,
                                              'A &lt;b&gt;<br /><b>bold</b> <a href="https://x.y/z">link</a>',
                                              address("", "", False, ""), ""))
    assert detail["overview"] == "A <b>\nbold link"
    # Empty values and a missing map are None.
    assert (detail["postcode"], detail["town"], detail["country"]) == (None, None, None)
    assert (detail["lat"], detail["lon"]) == (None, None)
    # Nothing found on the page: every key is there, None (tabs an empty list).
    bare = t3._parse_overview('<abbr class="datetimeFixed" title="UTC">2026-01-01 10:00</abbr>')
    assert bare == {"start": "2026-01-01", "end": "2026-01-01", "overview": None, "mode": None, "postcode": None,
                    "town": None, "country": None, "lat": None, "lon": None, "tabs": []}, bare
    assert t3._parse_overview(overview_page(["2026-01-01 10:00"], ALL_TABS, "", "", ""))["overview"] is None

    # A page without the header dates is unknown; no page at all too.
    assert t3._parse_overview(overview_page([], ALL_TABS, "x", "", "")) is None
    assert t3._parse_overview(None) is None


def test_t3_rules_detail():
    # The rules of the Berlin sample: <br /> lines, an entity; the page around the <article> is ignored.
    page = ('<h1>Event</h1><div class="tnt-subnav"></div>\n<article><p>Willkommen zur 5. Puppet Show.<br /><br />'
            '- 3 Runden Swiss.<br />- Ihr seid dabei, wenn ihr auf &quot;bezahlt&quot; steht.<br /></p></article>\n'
            '<footer>Imprint</footer>')
    assert t3._parse_rules(page) == ('Willkommen zur 5. Puppet Show.\n\n- 3 Runden Swiss.\n'
                                     '- Ihr seid dabei, wenn ihr auf "bezahlt" steht.')
    # Headings, lists and paragraphs end a line; other tags are removed, an escaped "<b>" stays as text.
    page = ('<article>\n<h3>Rules</h3><ul><li>A</li><li>B</li></ul><p>C &amp; D</p>'
            '<p><b>bold</b> &lt;b&gt;</p>\n</article>')
    assert t3._parse_rules(page) == "Rules\nA\nB\nC & D\nbold <b>"
    # Empty rules, no rules article, no page: None.
    assert t3._parse_rules("<article> <p></p> </article>") is None
    assert t3._parse_rules("<html>Maintenance</html>") is None
    assert t3._parse_rules(None) is None


def test_t3_normalised_results():
    # The stored final standings become normalised results: no games known, every player in one field.
    detail = {"results": [{"place": 1, "army": "Hierotek Circle", "total": "9"},
                          {"place": 2, "army": "Blades of Khaine", "total": "7.50"},
                          {"place": 2, "army": None, "total": "7.50"}]}
    results = t3._results(detail)
    assert results[0] == {"fkey": common.name_key("Hierotek Circle"), "fname": "Hierotek Circle", "placing": 1,
                          "field": 3, "w": 0, "t": 0, "l": 0, "dropped": False, "mirrors": 0, "opp": None,
                          "decklist": None}, results[0]
    assert [(r["placing"], r["field"]) for r in results] == [(1, 3), (2, 3), (2, 3)]   # ties kept
    assert (results[2]["fname"], results[2]["fkey"]) == ("", None)                     # no army: a string, no key
    assert all("total" not in r for r in results)                                       # points are not used
    assert t3._results({"results": []}) == []
    # invisible characters on T³'s names (Warcry "Legions of Nagash\u200b") are left out
    [r] = t3._results({"results": [{"place": 1, "army": "Legions of Nagash\u200b", "total": "9"}]})
    assert (r["fname"], r["fkey"]) == ("Legions of Nagash", "legionsofnagash"), r
    # T³ shows an army the player did not enter as "(unknown)": no faction, also in Spearhead
    unknown = {"results": [{"place": 1, "army": "(unknown)", "total": "9"}]}
    for spearhead in (False, True):
        [r] = t3._results(unknown, spearhead)
        assert (r["fname"], r["fkey"]) == ("", None), (spearhead, r)


def test_t3_registered():
    # Registered players from the overview seats "registered/max"; anything else is unknown.
    assert t3._registered("14/16") == 14 and t3._registered("22/32") == 22
    assert t3._registered("0/18") == 0          # nobody registered on T3 – the generator drops it (< 2 players)
    assert t3._registered(t3.CANCELED) is None
    assert t3._registered(None) is None and t3._registered("") is None


def test_t3_load():
    db = sqlite3.connect(":memory:")
    db.executescript(common.SCHEMA)

    def store(tid, name, date, seats, detail=None, status=t3.STATUS_RESULTS):
        """An overview row (`date` = the END date, as on T3) and optionally its stored detail."""
        e = {"tid": tid, "name": name, "date": date, "country": "Germany", "location": "10789 Berlin", "seats": seats}
        db.execute("INSERT INTO events VALUES (?,?,?,?,?,?,?)", ("t3", tid, "177", date, seats, json.dumps(e), "t"))
        if detail is not None:
            db.execute("INSERT INTO event_details VALUES (?,?,?,?,?)", ("t3", tid, status, json.dumps(detail), "t"))

    def detail(start, end, results=(), rules=None, overview="Swiss, 3 rounds"):
        return {"start": start, "end": end, "overview": overview, "mode": "Single player", "postcode": "5110",
                "town": "Oberndorf", "country": "Austria", "lat": 47.9506, "lon": 12.9367, "tabs": ["Overview"],
                "results": list(results), "rules": rules}

    results = [{"place": 1, "army": "Hierotek Circle", "total": "9"}, {"place": 2, "army": "Kasrkin", "total": "6"}]
    store("1", "With results", "2026-06-07", "2/16", detail("2026-06-06", "2026-06-07", results, rules="Bring a mat"))
    store("2", "No results", "2026-06-13", "14/16", detail("2026-06-13", "2026-06-13"), t3.STATUS_NO_RESULTS)
    store("3", "Not downloaded", "2026-06-20", "9/16")
    store("4", "Canceled", "2026-06-21", t3.CANCELED)
    store("5", "Starts before the period", "2026-05-02", "8/8", detail("2026-04-30", "2026-05-02", results))
    store("6", "League", "2026-06-30", "10/10", detail("2026-05-01", "2026-06-30", results, overview=None))
    store("7", "Kill Team Tuesday", "2026-06-02", "6/8", detail("2026-06-02", "2026-06-02", results))
    db.commit()

    events = {e["id"]: e for e in t3.SOURCE.load(db, {"id": "177", "name": "Warhammer 40K: Kill Team"}, "2026-05-01", "2026-06-30")}
    # canceled: never; the period is tested on the real start, not on the overview (end) date
    assert sorted(events, key=int) == ["1", "2", "3", "6", "7"], sorted(events)

    e = events["1"]
    assert e == {
        "source": "t3", "id": "1", "url": t3.SITE + "t3_tournament.php?tid=1", "name": "With results",
        "description": "Swiss, 3 rounds\n\nBring a mat", "format_hint": None, "format_fallback": None,
        "date": "2026-06-06", "end": "2026-06-07", "city": "Oberndorf", "postcode": "5110", "address": None,
        "raw_country": "Austria",
        "lat": 47.9506, "lon": 12.9367, "online": False, "league": False, "test": False,
        "players": 2, "fetched": True, "faction_label": None, "results": t3._results({"results": results}),
        "standings_hidden": False}, e

    # agreed rule: an event without results counts with its registrations, but has no faction results
    # (standings_hidden: the generator must not take it for a test event without games)
    e = events["2"]
    assert (e["players"], e["results"], e["fetched"], e["standings_hidden"]) == (14, [], True, True), e
    # not downloaded yet: the overview row only (date = its end date, country from the flag, no town)
    e = events["3"]
    assert (e["date"], e["end"], e["raw_country"], e["city"], e["lat"], e["players"], e["fetched"]) == (
        "2026-06-20", "2026-06-20", "Germany", "", None, 9, False), e
    assert e["description"] == "" and e["results"] == [] and e["standings_hidden"] is False
    # no town: the overview row's "postcode town" as the address – the generator finds the town in it (text_town)
    assert e["address"] == "10789 Berlin", e
    # an online event: no flag in the event list and no venue (e.g. "1. Online Underworld Turnier", 2020)
    assert all(ev["online"] is False for ev in events.values()), events
    online = t3._event({"tid": "9", "name": "1. Online Underworld Turnier", "date": "2020-12-22", "country": None,
                        "location": None, "seats": "8/18"}, {"start": "2020-12-22", "results": []}, "2020-12-22")
    assert online["online"] is True and online["raw_country"] is None and online["city"] == "", online
    # a long event keeps its real end (the generator tells leagues by it); no overview text, no rules: empty
    assert (events["6"]["date"], events["6"]["end"], events["6"]["description"]) == ("2026-05-01", "2026-06-30", "")

    # only: a test of the name
    only = t3.SOURCE.load(db, {"id": "177", "name": "Warhammer 40K: Kill Team"}, "2026-05-01", "2026-06-30", only=lambda name: "Kill Team" in name)
    assert [e["id"] for e in only] == ["7"]
    # another game: nothing
    assert list(t3.SOURCE.load(db, {"id": "3", "name": "Warhammer 40K"}, "2026-01-01", "2026-12-31")) == []


def test_t3_games_join_the_dashboards_of_other_sources():
    # T³ names its games differently ("Warhammer 40K: Kill Team"); with every source the first one (BCP) gives the
    # game's name – the dashboard folder, its tint, Kill Team Classified – and T³ must find the same game by it.
    # T³ is the last source, so it never names a game another source knows.
    from sources import bcp
    assert sources.SOURCES[-1] is t3.SOURCE
    db = sqlite3.connect(":memory:")
    db.executescript(common.SCHEMA)
    bcp_games = {"OY8FCPBf6O": "Age of Sigmar", "7T4AAHWA8b": "Age of Sigmar: Spearhead",
                 "5hX6tOfDHv": "Age of Sigmar: Champions", "8pva9b91NJ": "Warcry", "WGMSzfKFYA": "Warhammer 40,000",
                 "kQGCslQaL7": "Kill Team", "pLmYM0zV1m": "Horus Heresy", "Z8rcM0GCLw": "Warhammer Underworlds",
                 "pd0PejEmWE": "Warhammer The Old World", "NogdsFot9Q": "Middle Earth", "VxekqWJWRW": "Blood Bowl"}
    for key, catalogue in (("bcp", bcp_games), ("t3", t3.FALLBACK_GAMES)):
        for gid, name in catalogue.items():
            db.execute("INSERT INTO games VALUES (?,?,?,?,?)",
                       (key, gid, name, json.dumps({"id": gid, "name": name}), "t"))
    both = [bcp.SOURCE, t3.SOURCE]
    expected = {   # dashboard query → (the name from BCP, the T³ game id)
        "kill team": ("Kill Team", "177"), "warhammer 40,000": ("Warhammer 40,000", "3"),
        "age of sigmar": ("Age of Sigmar", "142"), "spearhead": ("Age of Sigmar: Spearhead", "241"),
        "warcry": ("Warcry", "187"), "underworlds": ("Warhammer Underworlds", "167"),
        "the old world": ("Warhammer The Old World", "231"), "horus heresy": ("Horus Heresy", "157"),
        "middle earth": ("Middle Earth", "9"), "blood bowl": ("Blood Bowl", "8"),
    }
    for query, (name, t3_id) in expected.items():
        canonical, found = sources.resolve(db, query, both)
        assert (canonical, found["t3"]["id"]) == (name, t3_id), (query, canonical, found.get("t3"))


def test_t3_spearhead_armies():
    # Spearhead (agreed rule, common.spearhead_army): "<AoS faction> – <army>"; T³ mostly gives only the AoS faction –
    # no army then (a faction has several), except a faction with a single army (Helsmiths of Hashut = Helforge Host)
    detail = {"results": [{"place": 1, "army": "Stormcast Eternals", "total": "9"},
                          {"place": 2, "army": "Helsmiths of Hashut", "total": "8"},
                          {"place": 3, "army": "Skaven: Crixxit's Kill-Pack", "total": "7"},
                          {"place": 4, "army": None, "total": "6"}]}
    names = [r["fname"] for r in t3._results(detail, spearhead=True)]
    assert names == ["", "Helsmiths of Hashut – Helforge Host", "Skaven – Crixxit’s Kill-Pack", ""], names
    keys = [r["fkey"] for r in t3._results(detail, spearhead=True)]
    assert keys[0] is None and keys[3] is None and keys[1] and keys[2], keys     # no army: no faction key either
    # other games: the army as T³ gives it
    assert [r["fname"] for r in t3._results(detail)][:3] == ["Stormcast Eternals", "Helsmiths of Hashut",
                                                             "Skaven: Crixxit's Kill-Pack"]
    # load tells Spearhead by the game's name
    db = sqlite3.connect(":memory:")
    db.executescript(common.SCHEMA)
    e = {"tid": "1", "name": "Spearhead Cup", "date": "2026-06-06", "country": "Germany", "location": "", "seats": "4/8"}
    db.execute("INSERT INTO events VALUES (?,?,?,?,?,?,?)", ("t3", "1", "241", e["date"], e["seats"], json.dumps(e), "t"))
    db.execute("INSERT INTO event_details VALUES (?,?,?,?,?)", ("t3", "1", t3.STATUS_RESULTS,
                                                                 json.dumps(dict(detail, start="2026-06-06")), "t"))
    game = {"id": "241", "name": "Warhammer Age of Sigmar: Spearhead"}
    [event] = t3.SOURCE.load(db, game, "2026-01-01", "2026-12-31")
    assert [r["fname"] for r in event["results"]][:2] == ["", "Helsmiths of Hashut – Helforge Host"], event["results"]


def test_t3_team_events_not_retried():
    # "no results yet" is tried again until 30 days after the end, a team event never (its results stay a team table)
    db = sqlite3.connect(":memory:")
    db.executescript(common.SCHEMA)
    day = (dt.date.today() - dt.timedelta(days=3)).isoformat()
    for tid, version in (("1", t3.STATUS_NO_RESULTS), ("2", t3.STATUS_TEAM)):
        db.execute("INSERT INTO event_details VALUES (?,?,?,?,?)", ("t3", tid, version, "{}", "t"))
    events = [{"tid": tid, "name": "E", "date": day, "seats": "8/8"} for tid in ("1", "2")]
    assert [e["tid"] for e in t3.SOURCE._details_todo(db, events, refresh=False)] == ["1"]


def test_t3_middle_earth_armies_until_2024():
    # Middle-earth: T³'s army catalogue was not updated for the 2024 edition – its armies count until 2024, from 2025
    # the results have no faction (placings and attendance stay; agreed with the user); other games are not touched
    db = sqlite3.connect(":memory:")
    db.executescript(common.SCHEMA)
    detail = {"results": [{"place": 1, "army": "The Wizards", "total": "9"}, {"place": 2, "army": "Moria", "total": "6"}]}
    for tid, day, game_id in (("1", "2024-12-31", "9"), ("2", "2025-01-01", "9"), ("3", "2025-06-01", "177")):
        e = {"tid": tid, "name": "Event", "date": day, "country": "Germany", "location": "", "seats": "2/8"}
        db.execute("INSERT INTO events VALUES (?,?,?,?,?,?,?)", ("t3", tid, game_id, day, e["seats"], json.dumps(e), "t"))
        db.execute("INSERT INTO event_details VALUES (?,?,?,?,?)",
                   ("t3", tid, t3.STATUS_RESULTS, json.dumps(dict(detail, start=day)), "t"))
    load = lambda gid, name: list(t3.SOURCE.load(db, {"id": gid, "name": name}, "2024-01-01", "2026-12-31"))  # noqa: E731
    [y2024, y2025] = load("9", "Middle-earth Strategy Battle Game")
    assert [r["fname"] for r in y2024["results"]] == ["The Wizards", "Moria"], y2024["results"]
    assert [(r["fname"], r["fkey"], r["placing"]) for r in y2025["results"]] == [("", None, 1), ("", None, 2)]
    assert y2025["players"] == 2 and y2025["standings_hidden"] is False         # placings are known
    [kill_team] = load("177", "Warhammer 40K: Kill Team")
    assert [r["fname"] for r in kill_team["results"]] == ["The Wizards", "Moria"]
