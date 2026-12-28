"""Read one month from every official source. This needs the internet, so it only runs when asked for:

pytest -m network
"""

import pytest

from bikelab import sources

pytestmark = pytest.mark.network


@pytest.mark.parametrize("site", [site for site, _ in sources.SITES.values()])
def test_norway(site):
    x, stations = sources.parse_urban(sources.fetch(sources.URBAN.format(site=site, y=2026, m=6)))
    assert len(x) > 5_000
    assert len(stations) > 40
    assert x["dur"].between(60, 7200).mean() > 0.9


def test_helsinki():
    x, stations = sources.parse_hsl(sources.fetch(sources.HSL.format(y=2025, m=6)))
    assert len(x) > 200_000
    known = sources.hsl_positions(stations.drop_duplicates("id"))
    assert len(known) > 400
    assert known["lat"].between(60, 60.4).all()


def test_a_month_that_does_not_exist_is_skipped():
    assert not sources.fetch(sources.URBAN.format(site="oslobysykkel.no", y=2017, m=1))
