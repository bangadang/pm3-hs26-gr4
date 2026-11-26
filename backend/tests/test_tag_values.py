import pytest

from app.services.tag_values import classify


@pytest.mark.parametrize(
    ("tag", "value", "expected"),
    [
        ("wheelchair", "designated", "yes"),
        ("wheelchair", "bad", None),
        ("bottle", "yeed", None),
        ("fee", "no", "free"),
        ("access", "permissive", "public"),
        ("access", "no", "private"),
        ("seasonal", "no", "year_round"),
        ("seasonal", "summer", "seasonal"),
        ("seasonal", "spring;summer;autumn", "seasonal"),
        ("seasonal", "spring/summer/autumn", None),
        ("drinking_water", "untreated", "no"),
        ("drinking_water", "legal:no", None),
        ("unknown_tag", "yes", None),
    ],
)
def test_classify(tag, value, expected):
    assert classify(tag, value) == expected


def _point(osm_id, category="main", amenity="drinking_water", **tags):
    return {"osm_id": osm_id, "type": "node", "amenity": amenity, "category": category,
            "canton": "ZH", "municipality": "Zürich", "tags": tags}


@pytest.fixture
def tagged_points(db):
    db.amenities.insert_many([
        _point(1, name="A", bottle="yes", wheelchair="yes", fountain="drinking"),
        _point(2, bottle="yeed", wheelchair="limited", fountain="bubbler"),
        _point(3, drinking_water="no", access="private"),
        _point(4, drinking_water="legal:no"),
        _point(5),
        _point(6, category="fallback", amenity="cafe", name="Café", wheelchair="no"),
    ])


def test_tag_values_count_classes_other_and_missing(client, tagged_points):
    data = client.get("/api/stats/tag-values?type=drinking_water").json

    assert data["total"] == 5
    bottle = data["tags"]["bottle"]
    assert [(c["key"], c["count"]) for c in bottle["classes"]] == [("yes", 1), ("limited", 0), ("no", 0)]
    assert (bottle["other"], bottle["missing"]) == (1, 3)
    assert data["tags"]["drinking_water"]["other"] == 1  # legal:no
    assert [c["key"] for c in data["tags"]["fountain"]["classes"]] == ["bubbler", "drinking"]

    everything = client.get("/api/stats/tag-values").json
    assert everything["total"] == 6
    assert everything["tags"]["wheelchair"]["classes"][2]["count"] == 1  # the café


def test_tag_values_reject_unsafe_type(client):
    assert client.get("/api/stats/tag-values?type=has spaces").status_code == 400


def test_data_quality_reports_main_points_only(client, tagged_points):
    data = client.get("/api/stats/data-quality").json

    assert (data["total"], data["named"], data["described"]) == (5, 1, 4)
    assert (data["not_drinkable"], data["not_public"]) == (2, 1)
    assert sorted(item["value"] for item in data["not_drinkable_items"]) == ["legal:no", "no"]
    assert data["not_drinkable_items"][0]["osm_type"] == "node"
    unusual = {(item["tag"], item["value"]): item["count"] for item in data["unusual_values"]}
    assert unusual == {("bottle", "yeed"): 1, ("drinking_water", "legal:no"): 1}


def test_data_quality_of_empty_database(client):
    data = client.get("/api/stats/data-quality").json

    assert data["total"] == 0
    assert data["not_drinkable_items"] == [] and data["unusual_values"] == []
