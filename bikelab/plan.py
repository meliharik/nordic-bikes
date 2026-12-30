"""The plan of the forecasting contest: when the models learn and when they are tested, how far they look ahead and what
they see. Nothing here needs PyTorch, so the pages can read it without the networks.
"""

SEEDS = (0, 1, 2)  # every network is trained from three random starts
HORIZONS = (1, 3, 6, 24)  # hours
SEASON = {  # first day, last day, test days at the end, validation days before them
    "oslo": ("2025-03-01", "2026-10-31", 35, 28),
    "bergen": ("2025-03-01", "2026-10-25", 35, 28),
    "trondheim": ("2025-03-20", "2026-10-31", 35, 28),
    "helsinki": ("2024-04-01", "2025-10-31", 35, 28),
    "tartu": ("2019-07-01", "2019-07-31", 7, 4),
}
SPRING = {  # the same contest in early summer, to see if the answer depends on the weeks of the test
    "oslo": ("2025-03-01", "2026-06-14", 35, 28),
    "bergen": ("2025-03-01", "2026-06-14", 35, 28),
    "trondheim": ("2025-03-20", "2026-06-14", 35, 28),
    "helsinki": ("2024-04-01", "2025-06-15", 35, 28),
}
STATIC = [  # what is around a stand
    "offices",
    "shops",
    "food",
    "night",
    "campus",
    "schools",
    "culture",
    "rail",
    "tram",
    "parks",
    "waterside",
    "sport",
    "hotels",
    "homes",
    "water_m",
    "near",
    "elev",
    "center",
]
INFRA = ["bike", "stress", "main"]  # what a street is like: cycling infrastructure, traffic stress, main roads
N_INPUT = 21  # numbers about the past of a stand
