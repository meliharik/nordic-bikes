"""Facts about each city that the rest of the code relies on."""

from dataclasses import dataclass


@dataclass(frozen=True)
class City:
    key: str
    name: str
    country: str
    tz: str
    center: tuple  # lat, lon
    bbox: tuple  # south, west, north, east
    source: str
    has_distance: bool = False
    has_gps: bool = False


CITIES = {
    "oslo": City(
        "oslo", "Oslo", "NO", "Europe/Oslo", (59.915, 10.745), (59.885, 10.63, 59.965, 10.84), "Oslo Bysykkel, NLOD 2.0"
    ),
    "bergen": City(
        "bergen",
        "Bergen",
        "NO",
        "Europe/Oslo",
        (60.388, 5.33),
        (60.335, 5.27, 60.425, 5.375),
        "Bergen Bysykkel, NLOD 2.0",
    ),
    "trondheim": City(
        "trondheim",
        "Trondheim",
        "NO",
        "Europe/Oslo",
        (63.427, 10.395),
        (63.395, 10.35, 63.452, 10.46),
        "Trondheim Bysykkel, NLOD 2.0",
    ),
    "helsinki": City(
        "helsinki",
        "Helsinki",
        "FI",
        "Europe/Helsinki",
        (60.185, 24.94),
        (60.14, 24.62, 60.275, 25.17),
        "HSL and City Bike Finland, CC BY 4.0",
        has_distance=True,
    ),
    "tartu": City(
        "tartu",
        "Tartu",
        "EE",
        "Europe/Tallinn",
        (58.378, 26.729),
        (58.335, 26.655, 58.415, 26.805),
        "Tartu City Government, CC BY-SA 3.0",
        has_distance=True,
        has_gps=True,
    ),
}

# The three kinds of stands that their hours show: a name from me and a role. The key is the busiest stand of the kind,
# so a study with other groups fails loudly.
KINDS = {
    "Kirkeristen": ("Offices", "work"),
    "Torggata": ("Town, all day", "centre"),
    "Olaf Ryes plass": ("Homes", "home"),
    "St. Jakobs Plass": ("Offices", "work"),
    "Torgallmenningen": ("Town, all day", "centre"),
    "Nykirken": ("Homes", "home"),
    "Pirbadet": ("Campus and offices", "work"),
    "Studentersamfundet": ("Town and students", "centre"),
    "Lademoparken": ("Homes", "home"),
    "Itämerentori": ("Offices and stations", "work"),
    "Arielinkatu": ("Free time, late nights", "centre"),
    "Ympyrätalo": ("Homes", "home"),
    "Sepa turg": ("Campus and work", "work"),
    "Uueturu": ("Town centre", "centre"),
    "Vabadussild": ("Homes", "home"),
}
