import pytest

pytestmark = pytest.mark.integration


def test_health_endpoint_returns_ok_when_db_reachable(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json == {"status": "ok"}


def test_health_endpoint_returns_503_when_db_unreachable(client, app, monkeypatch):
    from pymongo.errors import ConnectionFailure

    def fail(*_args, **_kwargs):
        raise ConnectionFailure("simulated outage")

    monkeypatch.setattr(app.db, "command", fail)

    response = client.get("/health")

    assert response.status_code == 503
    assert response.json["status"] == "degraded"


def test_index_uses_frontend_template_and_static_assets(client):
    response = client.get("/")

    assert response.status_code == 200
    assert "Trinkwasser Finder" in response.get_data(as_text=True)
    assert client.get("/static/css/style.css").status_code == 200


def test_index_has_the_elements_the_scripts_need(client):
    html = client.get("/").get_data(as_text=True)

    element_ids = (
        "map", "status", "category-list", "nearby-list", "nearby-notice",
        "locate-button", "location-message", "pick-location",
        "filter-chips", "canton-select", "reset-filters",
        "search-form", "place-search", "search-results",
        "main", "nearest-sheet", "nearest-sheet-route", "nearest-sheet-pick",
    )
    for element_id in element_ids:
        assert f'id="{element_id}"' in html
    for script in (
        "js/common.js", "js/popup.js", "js/filters.js", "js/map.js",
        "js/location.js", "js/nearby.js", "js/search.js", "js/sidebar.js",
        "js/mobile.js", "js/app.js",
    ):
        assert script in html
        assert client.get(f"/static/{script}").status_code == 200
    assert "leaflet.markercluster" in html


def test_statistik_has_the_elements_the_scripts_need(client):
    response = client.get("/statistik")
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    for element_id in ("canton-chart", "status", "kpi-total"):
        assert f'id="{element_id}"' in html
    for script in ("js/common.js", "js/charts.js", "js/stats.js"):
        assert script in html
        assert client.get(f"/static/{script}").status_code == 200


def test_pages_start_with_a_skip_link_to_the_main_content(client):
    for path in ("/", "/statistik"):
        html = client.get(path).get_data(as_text=True)

        assert 'class="skip-link" href="#main"' in html
        assert '<main id="main"' in html


def test_navigation_marks_the_current_page(client):
    index_html = client.get("/").get_data(as_text=True)
    stats_html = client.get("/statistik").get_data(as_text=True)

    assert 'href="/" aria-current="page"' in index_html
    assert 'href="/statistik" aria-current="page"' in stats_html


def test_amenities_rejects_non_numeric_bbox(client):
    response = client.get("/api/amenities?bbox=bad,input,here,oops")

    assert response.status_code == 400
    assert "error" in response.json


def test_amenities_rejects_bbox_wrong_number_of_values(client):
    response = client.get("/api/amenities?bbox=1.0,2.0,3.0")

    assert response.status_code == 400
    assert "error" in response.json


def test_amenities_returns_feature_collection(client, seed_amenities):
    response = client.get("/api/amenities")

    assert response.status_code == 200
    data = response.json
    assert data["type"] == "FeatureCollection"
    assert len(data["features"]) == len(seed_amenities)


def test_amenities_filters_by_type(client, seed_amenities):
    response = client.get("/api/amenities?type=restaurant")

    data = response.json
    assert len(data["features"]) == 1
    assert data["features"][0]["properties"]["name"] == "Zurich Restaurant"


def test_amenities_filters_by_category(client, seed_amenities):
    response = client.get("/api/amenities?category=fallback&bbox=8.5,47.3,8.6,47.4")

    names = [f["properties"]["name"] for f in response.json["features"]]
    assert names == ["Zurich Restaurant"]


def test_amenities_rejects_unknown_category(client):
    response = client.get("/api/amenities?category=toilets")

    assert response.status_code == 400
    assert "error" in response.json


def test_amenities_filters_by_bbox(client, seed_amenities):
    response = client.get("/api/amenities?bbox=8.5,47.3,8.6,47.4")

    names = {f["properties"]["name"] for f in response.json["features"]}
    assert names == {"Zurich Fountain", "Zurich Restaurant"}


def test_amenities_bbox_and_type_compose(client, seed_amenities):
    response = client.get(
        "/api/amenities?bbox=8.5,47.3,8.6,47.4&type=drinking_water"
    )

    features = response.json["features"]
    assert len(features) == 1
    assert features[0]["properties"]["name"] == "Zurich Fountain"


def test_amenities_types_lists_distinct_sorted(client, seed_amenities):
    response = client.get("/api/amenities/types")

    assert response.status_code == 200
    assert response.json == ["drinking_water", "restaurant"]


def test_stats_group_by_canton_returns_breakdowns_and_density(client, seed_amenities):
    response = client.get("/api/stats?group_by=canton")

    assert response.status_code == 200
    stats = {row["canton"]: row for row in response.json}
    assert stats["ZH"] == {
        "canton": "ZH",
        "total": 2,
        "by_amenity": {"drinking_water": 1, "restaurant": 1},
        "by_category": {"main": 1, "fallback": 1},
        "main_per_km2": round(1 / 1729, 4),
    }
    assert stats["BE"]["by_category"] == {"main": 1, "fallback": 0}


def test_stats_group_by_rejects_invalid_group(client):
    response = client.get("/api/stats?group_by=amenity")

    assert response.status_code == 400
    assert response.json == {"error": "group_by must be canton"}


def test_stats_group_by_requires_group_parameter(client):
    response = client.get("/api/stats")

    assert response.status_code == 400
    assert "error" in response.json


def test_stats_by_amenity_returns_counts(client, seed_amenities):
    response = client.get("/api/stats/by-amenity")

    assert response.status_code == 200
    counts = {r["amenity"]: r["count"] for r in response.json}
    assert counts == {"drinking_water": 3, "restaurant": 1}


def test_stats_by_amenity_filters_by_canton(client, seed_amenities):
    response = client.get("/api/stats/by-amenity?canton=ZH")

    counts = {r["amenity"]: r["count"] for r in response.json}
    assert counts == {"drinking_water": 1, "restaurant": 1}


def test_stats_by_canton_returns_counts(client, seed_amenities):
    response = client.get("/api/stats/by-canton")

    counts = {r["canton"]: r["count"] for r in response.json}
    assert counts == {"ZH": 2, "BE": 1, "GE": 1}


def test_stats_by_canton_filters_by_amenity_type(client, seed_amenities):
    response = client.get("/api/stats/by-canton?type=drinking_water")

    counts = {r["canton"]: r["count"] for r in response.json}
    assert counts == {"ZH": 1, "BE": 1, "GE": 1}


def test_amenities_rejects_unsafe_type(client):
    response = client.get("/api/amenities?type=has spaces")

    assert response.status_code == 400
    assert "error" in response.json


def test_stats_by_amenity_rejects_unsafe_canton(client):
    response = client.get("/api/stats/by-amenity?canton=" + "x" * 100)

    assert response.status_code == 400
    assert "error" in response.json


def test_stats_by_canton_rejects_unsafe_type(client):
    response = client.get("/api/stats/by-canton?type=has;chars")

    assert response.status_code == 400
    assert "error" in response.json


def test_amenities_pagination_limit(client, seed_amenities):
    response = client.get("/api/amenities?limit=1")

    assert response.status_code == 200
    assert len(response.json["features"]) == 1


def test_amenities_pagination_skip(client, seed_amenities):
    first = client.get("/api/amenities?limit=4").json["features"]
    skipped = client.get("/api/amenities?limit=4&skip=2").json["features"]

    assert len(skipped) == 2
    assert skipped == first[2:]


def test_amenities_rejects_non_integer_limit(client):
    response = client.get("/api/amenities?limit=abc")

    assert response.status_code == 400


def test_amenities_rejects_limit_out_of_range(client):
    response = client.get("/api/amenities?limit=99999")

    assert response.status_code == 400


def test_amenities_rejects_negative_skip(client):
    response = client.get("/api/amenities?skip=-1")

    assert response.status_code == 400


def test_404_returns_json(client):
    response = client.get("/does-not-exist")

    assert response.status_code == 404
    assert response.content_type.startswith("application/json")
    assert "error" in response.json


def test_internal_error_returns_json(client, app, monkeypatch):
    from app.services import amenity_service

    def boom(*_args, **_kwargs):
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(amenity_service, "find_amenities", boom)
    monkeypatch.setitem(app.config, "TESTING", False)
    monkeypatch.setitem(app.config, "PROPAGATE_EXCEPTIONS", False)

    response = client.get("/api/amenities")

    assert response.status_code == 500
    assert response.json == {"error": "internal server error"}
