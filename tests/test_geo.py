import pytest

from jobmarket.geo import GERMANY, OTHER, UNSPECIFIED, guess_country


@pytest.mark.parametrize(
    "location, expected",
    [
        ("Berlin", GERMANY),
        ("Munich, Bayern, Germany", GERMANY),
        ("Köln, Nordrhein-Westfalen, Deutschland", GERMANY),
        ("Remote (Germany)", GERMANY),
        ("Hamburg or Berlin", GERMANY),
        ("Frechen", GERMANY),
        ("Halle (Saale)", GERMANY),
        ("London, England, United Kingdom", OTHER),
        ("Paris", OTHER),
        ("Zürich", OTHER),
        ("Rotterdam, Zuid-Holland, Netherlands", OTHER),
        ("Nantes, Loire-Atlantique; Paris, Paris; Villeneuve-d'Ascq, Nord", OTHER),
        ("European Union", OTHER),
        ("", UNSPECIFIED),
        ("Remote", UNSPECIFIED),
        ("Homeoffice", UNSPECIFIED),
        ("Remote/Home Based", UNSPECIFIED),
    ],
)
def test_guess_country(location, expected):
    assert guess_country(location) == expected


def test_rennes_is_france():
    assert guess_country("Rennes") == OTHER
