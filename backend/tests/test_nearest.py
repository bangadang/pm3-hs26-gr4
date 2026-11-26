import pytest

from app.services import nearest_service
from app.validation import parse_nearest_args

# Zurich HB; the seeded points lie at increasing distance from here.
ZURICH = {"lat": 47.3779, "lon": 8.5403}


def _doc(osm_id, amenity, category, name, lon, lat):
    return {
        "osm_id": osm_id,
        "type": "node",
        "amenity": amenity,
        "category": category,
        "name": name,
        "canton": "ZH",
        "location": {"type": "Point", "coordinates": [lon, lat]},
    }


@pytest.fixture
def seed_nearest(db):
    """Two fountains near Zurich, one in Bern, and two fallback places in Zurich."""
    db.amenities.insert_many(
        [
            _doc(1, "drinking_water", "main", "Far Fountain", 8.5600, 47.3779),
            _doc(2, "drinking_water", "main", "Near Fountain", 8.5410, 47.3779),
            _doc(3, "drinking_water", "main", "Bern Fountain", 7.4474, 46.9480),
            _doc(4, "restaurant", "fallback", "Near Restaurant", 8.5405, 47.3780),
            _doc(5, "supermarket", "fallback", "Far Supermarket", 8.5500, 47.3779),
        ]
    )


def _names(response):
    return [f["properties"]["name"] for f in response.json["features"]]


@pytest.mark.integration
def test_nearest_returns_main_points_sorted_by_distance(client, seed_nearest):
    response = client.get("/api/nearest", query_string={**ZURICH, "radius": 5000})

    assert response.status_code == 200
    assert response.json["type"] == "FeatureCollection"
    assert response.json["fallback"] is False
    assert _names(response) == ["Near Fountain", "Far Fountain"]
    distances = [f["properties"]["distance_m"] for f in response.json["features"]]
    assert 0 < distances[0] < distances[1] < 5000


@pytest.mark.integration
def test_nearest_respects_radius(client, seed_nearest):
    response = client.get("/api/nearest", query_string={**ZURICH, "radius": 100})

    assert response.status_code == 200
    assert response.json["fallback"] is False
    assert _names(response) == ["Near Fountain"]


@pytest.mark.integration
def test_nearest_falls_back_when_no_main_point_in_radius(client, seed_nearest):
    # Around the restaurant, 20 m: no fountain, but the restaurant is there.
    response = client.get(
        "/api/nearest", query_string={"lat": 47.3780, "lon": 8.5404, "radius": 20}
    )

    assert response.status_code == 200
    assert response.json["fallback"] is True
    assert _names(response) == ["Near Restaurant"]


@pytest.mark.integration
def test_nearest_returns_empty_when_nothing_in_radius(client, seed_nearest):
    response = client.get(
        "/api/nearest", query_string={"lat": 46.0, "lon": 9.0, "radius": 1000}
    )

    assert response.status_code == 200
    assert response.json["features"] == []
    assert response.json["fallback"] is True


@pytest.mark.integration
def test_nearest_category_all_mixes_categories_by_distance(client, seed_nearest):
    response = client.get(
        "/api/nearest", query_string={**ZURICH, "radius": 5000, "category": "all"}
    )

    assert response.json["fallback"] is False
    assert _names(response) == [
        "Near Restaurant", "Near Fountain", "Far Supermarket", "Far Fountain"
    ]


@pytest.mark.integration
def test_nearest_category_fallback_returns_only_fallback(client, seed_nearest):
    response = client.get(
        "/api/nearest", query_string={**ZURICH, "radius": 5000, "category": "fallback"}
    )

    assert response.json["fallback"] is False
    assert _names(response) == ["Near Restaurant", "Far Supermarket"]


@pytest.mark.integration
def test_nearest_category_main_does_not_fall_back(client, seed_nearest):
    # Around the restaurant, 20 m: no fountain; without category this falls back.
    response = client.get(
        "/api/nearest",
        query_string={"lat": 47.3780, "lon": 8.5404, "radius": 20, "category": "main"},
    )

    assert response.json["fallback"] is False
    assert response.json["features"] == []


@pytest.mark.integration
def test_nearest_rejects_unknown_category(client):
    response = client.get(
        "/api/nearest", query_string={**ZURICH, "category": "toilets"}
    )

    assert response.status_code == 400
    assert "error" in response.json


@pytest.fixture
def seed_tagged(db):
    """Fountains near Zurich HB with different tags, plus two restaurants."""
    def tagged(osm_id, name, category, lon, **tags):
        doc = _doc(osm_id, "drinking_water" if category == "main" else "restaurant",
                   category, name, lon, 47.3779)
        doc["tags"] = tags
        return doc

    db.amenities.insert_many(
        [
            tagged(10, "Plain", "main", 8.5404),
            tagged(11, "Bottle", "main", 8.5405, bottle="yes"),
            tagged(12, "Summer", "main", 8.5406, seasonal="summer"),
            tagged(13, "All Year", "main", 8.5407, seasonal="no", wheelchair="yes"),
            tagged(14, "Paid", "main", 8.5408, fee="yes"),
            tagged(20, "Restaurant", "fallback", 8.5409),
            tagged(21, "Accessible Restaurant", "fallback", 8.5410, wheelchair="yes"),
        ]
    )


@pytest.mark.integration
@pytest.mark.parametrize(
    ("filters", "expected"),
    [
        (["bottle"], ["Bottle"]),
        (["wheelchair"], ["All Year"]),
        (["year_round"], ["Plain", "Bottle", "All Year", "Paid"]),
        (["free"], ["Plain", "Bottle", "Summer", "All Year"]),
        (["year_round", "free"], ["Plain", "Bottle", "All Year"]),
    ],
)
def test_nearest_applies_filters_to_main_points(client, seed_tagged, filters, expected):
    response = client.get(
        "/api/nearest",
        query_string={**ZURICH, "category": "main", "filter": filters},
    )

    assert response.status_code == 200
    assert _names(response) == expected


@pytest.mark.integration
def test_nearest_filters_apply_per_category_when_mixed(client, seed_tagged):
    # bottle only concerns drinking water; wheelchair concerns both categories.
    response = client.get(
        "/api/nearest",
        query_string={**ZURICH, "category": "all", "filter": ["bottle", "wheelchair"]},
    )

    assert _names(response) == ["Accessible Restaurant"]

    response = client.get(
        "/api/nearest", query_string={**ZURICH, "category": "all", "filter": "bottle"}
    )

    assert _names(response) == ["Bottle", "Restaurant", "Accessible Restaurant"]


@pytest.mark.integration
def test_nearest_rejects_unknown_filter(client):
    response = client.get("/api/nearest", query_string={**ZURICH, "filter": "sauna"})

    assert response.status_code == 400
    assert "error" in response.json


@pytest.mark.integration
def test_nearest_returns_at_most_ten(db, client):
    db.amenities.insert_many(
        [
            _doc(i, "drinking_water", "main", f"F{i}", 8.54 + i * 0.0001, 47.3779)
            for i in range(15)
        ]
    )

    response = client.get("/api/nearest", query_string=ZURICH)

    assert len(response.json["features"]) == nearest_service.MAX_RESULTS


@pytest.mark.integration
def test_nearest_hides_internal_fields(client, seed_nearest):
    response = client.get("/api/nearest", query_string=ZURICH)

    properties = response.json["features"][0]["properties"]
    assert "location" not in properties
    assert "_id" not in properties


@pytest.mark.integration
@pytest.mark.parametrize(
    "params",
    [
        {},
        {"lat": "47.3"},
        {"lon": "8.5"},
        {"lat": "abc", "lon": "8.5"},
        {"lat": "91", "lon": "8.5"},
        {"lat": "47.3", "lon": "181"},
        {"lat": "nan", "lon": "8.5"},
        {"lat": "47.3", "lon": "8.5", "radius": "0"},
        {"lat": "47.3", "lon": "8.5", "radius": "-5"},
        {"lat": "47.3", "lon": "8.5", "radius": "999999"},
        {"lat": "47.3", "lon": "8.5", "radius": "far"},
    ],
)
def test_nearest_rejects_invalid_input(client, params):
    response = client.get("/api/nearest", query_string=params)

    assert response.status_code == 400
    assert "error" in response.json


def test_parse_nearest_args_defaults_radius():
    assert parse_nearest_args({"lat": "47.3", "lon": "8.5"}) == (47.3, 8.5, 2000)


def test_parse_nearest_args_reports_missing_parameter():
    with pytest.raises(ValueError, match="lat is required"):
        parse_nearest_args({"lon": "8.5"})


@pytest.mark.integration
def test_nearest_never_suggests_undrinkable_or_private_points(db, client):
    def tagged(osm_id, name, amenity, category, lon, **tags):
        doc = _doc(osm_id, amenity, category, name, lon, 47.3779)
        doc["tags"] = tags
        return doc

    db.amenities.insert_many([
        tagged(30, "Not Drinkable", "drinking_water", "main", 8.5401, drinking_water="no"),
        tagged(31, "Legal No", "drinking_water", "main", 8.5402, drinking_water="legal:no"),
        tagged(32, "Untreated", "drinking_water", "main", 8.5403, drinking_water="untreated"),
        tagged(33, "Private", "drinking_water", "main", 8.5404, access="private"),
        tagged(34, "Drinkable", "drinking_water", "main", 8.5405, drinking_water="yes"),
        tagged(40, "Canteen", "restaurant", "fallback", 8.5406, access="private"),
        tagged(41, "Restaurant No Tap", "restaurant", "fallback", 8.5407, drinking_water="no"),
    ])

    response = client.get("/api/nearest", query_string={**ZURICH, "category": "all"})

    # drinking_water=no only excludes fountains; access=private excludes both.
    assert _names(response) == ["Drinkable", "Restaurant No Tap"]


@pytest.mark.integration
def test_nearest_falls_back_when_only_undrinkable_points_are_near(db, client):
    db.amenities.insert_many([
        {**_doc(50, "drinking_water", "main", "Not Drinkable", 8.5401, 47.3779),
         "tags": {"drinking_water": "no"}},
        _doc(51, "restaurant", "fallback", "Restaurant", 8.5402, 47.3779),
    ])

    response = client.get("/api/nearest", query_string=ZURICH)

    assert response.json["fallback"] is True
    assert _names(response) == ["Restaurant"]
