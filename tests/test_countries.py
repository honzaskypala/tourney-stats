"""Countries and towns (countries.py)."""
import countries as c


def test_lookup_spellings():
    for raw, want in [("ES", "ES"), ("España", "ES"), ("POL", "PL"), ("DEN", "DK"), ("GER", "DE"), ("NED", "NL"),
                      ("Россия", "RU"), ("Czech Republic", "CZ"), ("Česká republika", "CZ"), ("czechia", "CZ"),
                      ("United Kingdom", "GB"), ("England", "GB"), ("USA", "US"), ("", None), ("Atlantis", None),
                      # seen in BCP / New Recruit (Warhammer 40,000)
                      ("Латвия", "LV"), ("台湾", "TW"), ("สหรัฐอเมริกา", "US"), ("Groenlandia", "GL"),
                      ("Vatican City (Holy See)", "VA"), ("Эстония", "EE"),
                      ("Falkland Islands (Islas Malvinas)", "FK"), ("Espainia", "ES"), ("Франция", "FR"), ("Duitsland", "DE"),
                      ("Соединенные Штаты Америки", "US")]:
        assert c.lookup(raw) == want, (raw, c.lookup(raw), want)


def test_uk_town():
    assert c.uk_town("Unit 3, Addlestone KT15 2GB, UK") == "Addlestone"     # the town written in the address wins
    assert c.uk_town("NG7 2WS, Nottingham, UK") == "Nottingham"
    assert c.uk_town("Some Venue, UK", "NG7 2WS") == "Nottingham"           # only a postcode: the area's post town
    assert c.uk_town("Hall, UK", "KT15 2GB") == "Kingston upon Thames"      # (area KT; the address would say Addlestone)
    assert c.uk_town("No postcode here, UK") is None


def test_address_town():
    assert c.address_town("Dvorská 258, Hradec Králové 503 11, Česko", "CZ") == "Hradec Králové"
    assert c.address_town("Hall, Street 5, Praha 13 155 00, Czechia", "CZ") == "Praha"
    assert c.address_town("Store, 1 Main St, Brooklyn, NY 11201, USA", "US", "NY") == "Brooklyn"   # region skipped
    assert c.address_town("Pub, Main Street, Portlaoise, County Laois, Ireland", "IE") == "Portlaoise"
    # Google's English name of a Czech town is the Czech one (the user wants "Plzeň"), only in Czechia
    assert c.address_town("Karlovarská 1210/99, Pilsen 1-Bolevec 323 00, Czechia", "CZ") == "Plzeň"
    assert c.address_town("Hall, Street 5, Prague 155 00, Czechia", "CZ") == "Praha"
    assert c.address_town("Store, 1 Main St, Pilsen, IL 60608, USA", "US", "IL") == "Pilsen"
    assert c.address_town("Texas, USA", "US") is None                      # too short
    assert c.address_town("A, B, Berlin, Germany", "PL") is None           # not ending with the event's country


def test_region_town():
    assert c.region_town("Hlavní město Praha") == "Praha" and c.region_town("Prague") == "Praha"
    assert c.region_town("Jihomoravský kraj") is None


def test_resolve_all():
    events = [
        {"raw_country": "Polska", "lat": 50.06, "lon": 19.94, "online": False},
        {"raw_country": "Malopolska?", "lat": 50.1, "lon": 20.0, "online": False},   # unknown, near Kraków
        {"raw_country": "Nowhere", "lat": 10.0, "lon": 10.0, "online": False},       # unknown, nothing near
        {"raw_country": "International", "lat": None, "lon": None, "online": False}, # Shadeglass: online
        {"raw_country": "Vassal", "lat": None, "lon": None, "online": True},
    ]
    unknown = c.resolve_all(events)
    assert [e["iso"] for e in events] == ["PL", "PL", "XX", "ONLINE", "ONLINE"], [e["iso"] for e in events]
    assert unknown == {"Malopolska?", "Nowhere"}, unknown


def test_event_positions():
    events = [
        {"raw_country": "CZ", "city": "Brno", "lat": 49.2, "lon": 16.6, "online": False},      # the venue
        {"raw_country": "Czechia", "city": "brno", "lat": None, "lon": None, "online": False},  # town: median of venues
        {"raw_country": "PL", "city": "Kraków", "lat": None, "lon": None, "online": False},    # town: CITY_COORDS
        {"raw_country": "PL", "city": "Polska", "lat": None, "lon": None, "online": False},    # unknown
        {"raw_country": None, "city": "Vassal", "lat": 1.0, "lon": 1.0, "online": True},       # online: no place
    ]
    assert c.event_positions(events) == [(49.2, 16.6), (49.2, 16.6), (50.062, 19.937), None, None]
    assert round(c.km((49.195, 16.608), (50.087, 14.421))) == 186          # Brno – Praha


def test_places():
    events = [
        {"iso": "PL", "city": "Bielsko-Biała", "lat": None, "lon": None, "online": False},
        {"iso": "PL", "city": "bielsko biala", "lat": None, "lon": None, "online": False},  # same town (CITY_COORDS)
        {"iso": "CZ", "city": "Brno", "lat": 49.2, "lon": 16.6, "online": False},
        {"iso": "CZ", "city": "Brno", "lat": 49.4, "lon": 16.6, "online": False},          # median of the venues
        {"iso": "CZ", "city": "", "lat": 49.25, "lon": 16.65, "online": False},           # no town: nearest ≤30 km
        {"iso": "CZ", "city": "Nowhere Town", "lat": None, "lon": None, "online": False},  # no coordinates
        {"iso": "US", "city": "Connecticut", "lat": None, "lon": None, "online": False},   # a state (Shadeglass)
        {"iso": "PL", "city": "Polska", "lat": None, "lon": None, "online": False},        # the country (ChampionsHub)
    ]
    places, missing = c.places(events)
    assert [e["place"] for e in events] == [0, 0, 1, 1, 1, -1, -1, -1], [e["place"] for e in events]
    assert places[1] == ["Brno", 49.3, 16.6], places
    assert dict(missing) == {("CZ", "Nowhere Town"): 1}, missing


def test_places_czech_districts():
    """A district of a Czech town ("Liberec-Nové Město", "Pardubice II-Polabiny", "Plzeň Předměstí") is that town;
    a town whose first word is no town of its own stays ("Frýdek-Místek"), and so do towns abroad ("Spokane Valley")."""
    ev = lambda iso, city, lat=None, lon=None: {"iso": iso, "city": city, "lat": lat, "lon": lon, "online": False}  # noqa: E731
    events = [ev("CZ", "Liberec", 50.77, 15.06), ev("CZ", "Liberec-Nové Město", 50.77, 15.05),
              ev("CZ", "Pardubice II-Polabiny", 50.05, 15.77), ev("CZ", "Pardubice", 50.04, 15.78),
              ev("CZ", "Plzeň Předměstí", 49.74, 13.37),
              ev("CZ", "Plzeň", 49.75, 13.38), ev("CZ", "Frýdek-Místek", 49.68, 18.35),
              ev("US", "Spokane", 47.66, -117.43), ev("US", "Spokane Valley", 47.67, -117.24)]
    places, _ = c.places(events)
    assert [places[e["place"]][0] for e in events] == ["Liberec", "Liberec", "Pardubice", "Pardubice", "Plzeň", "Plzeň",
                                                      "Frýdek-Místek", "Spokane", "Spokane Valley"], places
