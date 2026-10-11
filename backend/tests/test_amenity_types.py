import pytest

from backend.data_import.amenity_types import classify, trim_tags


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        ({"amenity": "drinking_water"}, ("drinking_water", "main")),
        ({"amenity": "water_point"}, ("water_point", "main")),
        ({"amenity": "cafe"}, ("cafe", "fallback")),
        ({"amenity": "bar"}, ("bar", "fallback")),
        ({"amenity": "pub"}, ("pub", "fallback")),
        ({"amenity": "restaurant"}, ("restaurant", "fallback")),
        ({"shop": "supermarket"}, ("supermarket", "fallback")),
        ({"amenity": "toilets"}, None),
        ({"shop": "bakery"}, None),
        ({}, None),
    ],
)
def test_classify(tags, expected):
    assert classify(tags) == expected


def test_trim_tags_keeps_only_whitelisted_tags():
    trimmed = trim_tags({"name": "X", "bottle": "yes", "phone": "123", "brand:wikidata": "Q1"})
    assert trimmed == {"name": "X", "bottle": "yes"}


def test_drill_intentionally_fails():
    assert False, "branch protection drill: this PR must not be mergeable"
