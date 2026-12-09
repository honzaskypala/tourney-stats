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


def test_text_town():
    """New Recruit's free-text venue address (the event's Location)."""
    cz = {"hradec kralove", "olomouc", "praha", "plzen"}
    assert c.text_town("Hradec Králové - Hnízdo snů\nAdresa: Úzká 208/5, 500 03 Hradec Králové 3", "CZ", cz) == "Hradec Králové"
    assert c.text_town("Olomouc, Stupkova 952/18, místnost 448", "CZ", cz) == "Olomouc"
    assert c.text_town("Bolter, Wrocław, ul. Podwale 6", "PL", {"wroclaw"}) == "Wrocław"   # ł = l
    assert c.text_town("Olomouc, Stupkova 952/18", "CZ", set()) is None          # an unknown town is not guessed
    # English names of towns with a local name (also every other source's towns: one Moscow on the map)
    assert c.text_town("Клуб Dicepod - проспект Андропова, 8, Moscow", "RU", set()) == "Москва"
    assert c.local_town("Moskva", "RU") == "Москва" and c.local_town("Moscow", "US") == "Moscow"
    assert c.text_town("Moravská 867/5, 120 00 Vinohrady", "CZ", cz) == "Praha"        # a Prague postcode
    assert c.text_town("Sportovní hala, Izraelská 3160, 100 00 Strašnice, Prague", "CZ", cz) == "Praha"
    # the town after the postcode beats a town that names the street
    assert c.text_town("Maison des Jeux, 7 Rue Toulouse Lautrec, 37000 Tours", "FR", {"toulouse", "tours"}) == "Tours"
    assert c.text_town("Avenida de las Águilas 2B - 28044 Madrid", "ES", {"aguilas", "madrid"}) == "Madrid"
    # without a postcode the known town written last; a lowercase word is no town
    assert c.text_town("Libertalia Juegos\nC/ Badajoz 32, Móstoles", "ES", {"badajoz", "mostoles"}) == "Móstoles"
    assert c.text_town("Briga Novarese (NO) via prato delle Gere 2", "IT", {"briga novarese", "prato"}) == "Briga Novarese"
    assert c.text_town("Outpost 6030\nSouth Perth Community Centre", "AU", {"perth", "south perth"}) == "South Perth"
    assert c.text_town("C/ Ángel del Alcázar 18, ALZIRA", "ES", {"alzira"}) == "Alzira"
    assert c.text_town("Rey Pastor 48\nLeganes (Madrid)", "ES", {"leganes", "madrid"}) == "Leganes"   # the province
    assert c.text_town("Rey Pastor 48\nLeganes (Madrid)", "ES", {"madrid"}) is None   # Leganes unknown: no Madrid
    # an unknown town after the postcode; the country's name is no part of it
    assert c.text_town("Salle Omnisport, Rue du Lac 117. 1815 Montreux", "CH", set()) == "Montreux"
    assert c.text_town("Schützensaal\nMünchner Str. 5\n85221 Dachau\nDeutschland", "DE", set()) == "Dachau"
    # two German towns named Frankfurt: the postcode tells them apart (2026-12-04)
    assert c.text_town("Gutleutstraße 294, 60327 Frankfurt am Main", "DE", {"frankfurt"}) == "Frankfurt am Main"
    assert c.text_town("Tennisclub\nGerhart-Hauptmann-Ring 98\n60439 Frankfurt", "DE", set()) == "Frankfurt am Main"
    assert c.text_town("Oderhalle, Hauptstr. 1, 15230 Frankfurt", "DE", set()) == "Frankfurt (Oder)"
    assert c.text_town("Hall, Frankfurt", "DE", {"frankfurt"}) == "Frankfurt am Main"   # no postcode: Frankfurt am Main
    assert c.CITY_COORDS[("DE", c._town_key("Frankfurt (Oder)"))] == (52.347, 14.550)
    # a source's "St" is "Saint" when the town is not found as written (2026-12-04)
    assert c._city_position(("FR", c._town_key("St Georges Sur Eure"))) == (48.418, 1.359)
    assert c._city_position(("FR", "st georges sur eure")) == (48.418, 1.359)
    assert c._city_position(("FR", "st nowhere")) is None
    # towns named by the NAS and 40K logs (2026-12-05): found, and the "St" fallback works for them too
    assert c._city_position(("FR", c._town_key("St Denis Les Ponts"))) == (48.068, 1.294)
    assert c._city_position(("FR", c._town_key("Mons-En-Baroeul"))) == c._city_position(("FR", c._town_key("Mons en Baroeul")))
    assert c._city_position(("FR", c._town_key("Mons en Baroeul"))) == (50.637, 3.110)
    assert c._city_position(("NL", c._town_key("Alblaserdam"))) == (51.870, 4.667)
    assert c._city_position(("FR", c._town_key("Bailleau-Le-Pin"))) == c._city_position(("FR", c._town_key("Bailleau Le Pin")))
    # towns named by the NAS log of 2026-12-07: a hyphen written with spaces ("Skarżysko - Kamienna") is one town
    assert c._city_position(("PL", c._town_key("Skarżysko - Kamienna"))) == (51.116, 20.867)
    assert c._city_position(("FR", c._town_key("Petit-Caux"))) == (49.957, 1.223)
    # towns named by the NAS log of 2026-12-09
    assert c._city_position(("PL", c._town_key("Będzin"))) == (50.330, 19.130)
    assert c._city_position(("PL", c._town_key("Jastrzębie-Zdrój"))) == (49.960, 18.570)
    assert c._city_position(("FR", c._town_key("Loos"))) == (50.613, 3.014)
    # ISO 3166-2 region codes give their country: "SE-Z" is Jämtland, Sweden (2026-12-04)
    assert c.lookup("SE-Z") == "SE" and c.lookup("GB-WLS") == "GB" and c.lookup("Sweden") == "SE"
    assert c.lookup("Foo-Bar") is None
    assert c.text_town("Putsesteenweg 17, 2800 Mechelen\nbelgium", "BE", set()) == "Mechelen"
    assert c.text_town("Via Roma 1, 61121 Pesaro PU", "IT", set()) == "Pesaro"            # the province's code
    assert c.text_town("Rua de Tomar 67, 2495-185 Santa Catarina da Serra, Leiria", "PT", set()) == "Santa Catarina da Serra"
    # Dutch postcodes end with two letters
    assert c.text_town("Dam 24\n2952 AB Alblasserdam\nNederland", "NL", set()) == "Alblasserdam"
    assert c.text_town("Vughterstraat 56, 5211 GK 's-Hertogenbosch", "NL", set()) == "'s-Hertogenbosch"
    assert c.text_town("Meesterweg 5, 6071 BN, Swalmen", "NL", set()) is None
    # a number before a name is a house number outside the postcode-first countries
    assert c.text_town("Nguyen Golden Hotel\n6815 W. Kellogg\nWichita, KS", "US", set()) is None
    assert c.text_town("https://discord.gg/abc", "FR", {"paris"}) is None
    assert c.text_town("Serveur Discord", "US", {"discord"}) is None
    assert c.text_town("The Depot, 83a High Street, Billingshurst", "GB", {"street", "billingshurst"}) == "Billingshurst"
    assert c.text_town("31 Fairview Blvd, St. Albert, AB T8N 3M5", "CA", {"fairview", "st albert"}) == "St. Albert"
    assert c.text_town("Hall https://maps.google.com/place/Atlantic%20City/", "US", {"atlantic city"}) is None   # links
    assert c.text_town("Firestorm Games, Sloper Road, Cardiff. CF11 8AB", "GB", set()) == "Cardiff"   # a UK postcode
    assert c.text_town("Factorum\nDeveril Road Trading Estate\nBA12 7BZ", "GB", set()) == "Bath"     # its area only
    assert c.text_town("Hall, Street 5", None, {"praha"}) is None
