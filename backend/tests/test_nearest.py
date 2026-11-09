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
