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
    for element_id in (
        "stats-category", "stats-reference", "canton-chart-heading", "kpi-total-label",
        "kpi-density", "kpi-wheelchair", "kpi-date", "kpi-date-label",
        "coverage-list", "coverage-note", "cities-heading", "cities-list", "cities-empty",
        "canton-insights", "fallback-chart", "region-summary", "kpi-without-water",
        "kpi-without-water-share", "without-water-list", "without-water-empty",
        "values-list", "values-note", "dq-named", "dq-described", "dq-not-drinkable",
        "dq-not-public", "dq-unusual", "dq-not-drinkable-list",
    ):
        assert f'id="{element_id}"' in html
    for reference in ("absolute", "population", "area"):
        assert f'data-reference="{reference}"' in html
    assert '<option value="all">' in html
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
        "area_km2": 1729,
        "population": 1_606_000,
        "wheelchair_by_amenity": {"drinking_water": 1, "restaurant": 1},
    }
    assert stats["BE"]["by_category"] == {"main": 1, "fallback": 0}
    assert stats["BE"]["wheelchair_by_amenity"] == {"drinking_water": 0}


def test_stats_meta_is_empty_before_the_first_import(client):
    response = client.get("/api/stats/meta")

    assert response.status_code == 200
    assert response.json == {"osm_base": None, "fetched_at": None, "loaded_at": None}


def test_stats_meta_returns_the_import_dates(client, db):
    db.meta.insert_one(
        {"_id": "amenities", "osm_base": None, "fetched_at": "2026-11-26T08:00:00+00:00",
         "loaded_at": "2026-11-26T09:00:00+00:00"}
    )

    response = client.get("/api/stats/meta")

    assert response.json == {
        "osm_base": None,
        "fetched_at": "2026-11-26T08:00:00+00:00",
        "loaded_at": "2026-11-26T09:00:00+00:00",
    }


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


def test_stats_completeness_counts_tags_per_type(client, seed_amenities):
    response = client.get("/api/stats/completeness")

    assert response.status_code == 200
    assert response.json["total"] == 4
    assert response.json["tags"]["wheelchair"] == 2
    assert response.json["tags"]["name"] == 0
    assert "addr:street" in response.json["tags"]

    only_restaurants = client.get("/api/stats/completeness?type=restaurant").json
    assert only_restaurants["total"] == 1
    assert only_restaurants["tags"]["wheelchair"] == 1


def test_stats_completeness_of_unknown_type_is_empty(client, seed_amenities):
    response = client.get("/api/stats/completeness?type=bench")

    assert response.json["total"] == 0
    assert set(response.json["tags"].values()) == {0}


def test_stats_by_municipality_ranks_and_filters(client, seed_amenities, db):
    db.amenities.insert_one(
        {"osm_id": 9, "type": "node", "amenity": "cafe", "canton": "GE", "municipality": None}
    )

    ranked = client.get("/api/stats/by-municipality").json
    assert ranked == [
        {"municipality": "Zürich", "canton": "ZH", "count": 2},
        {"municipality": "Bern", "canton": "BE", "count": 1},
    ]
    water = client.get("/api/stats/by-municipality?type=drinking_water&limit=1").json
    assert water == [{"municipality": "Bern", "canton": "BE", "count": 1}]


def test_stats_by_municipality_rejects_bad_limit(client):
    for limit in ("0", "51", "ten", "-1"):
        response = client.get(f"/api/stats/by-municipality?limit={limit}")
        assert response.status_code == 400
    assert client.get("/api/stats/by-municipality?type=has spaces").status_code == 400


def test_municipalities_without_water_is_empty_before_an_import_with_municipalities(client, seed_amenities):
    response = client.get("/api/stats/municipalities-without-water")

    assert response.status_code == 200
    assert response.json == {"total": 0, "without_main": 0, "by_canton": {}, "items": []}


def test_municipalities_without_water_counts_and_ranks(client, seed_amenities, db):
    db.municipalities.insert_many([
        {"_id": 261, "name": "Zürich", "canton": "ZH"},   # drinking water + restaurant
        {"_id": 351, "name": "Bern", "canton": "BE"},     # drinking water
        {"_id": 230, "name": "Winterthur", "canton": "ZH"},
        {"_id": 6621, "name": "Genève", "canton": "GE"},
        {"_id": 999, "name": "Leer", "canton": "GE"},
    ])
    db.amenities.insert_many([
        {"osm_id": 50 + i, "type": "node", "amenity": "cafe", "category": "fallback",
         "canton": "ZH" if i < 2 else "GE", "municipality_bfs": 230 if i < 2 else 6621}
        for i in range(3)
    ])

    data = client.get("/api/stats/municipalities-without-water?limit=2").json

    assert (data["total"], data["without_main"]) == (5, 3)
    assert data["by_canton"] == {
        "ZH": {"total": 2, "without_main": 1},
        "BE": {"total": 1, "without_main": 0},
        "GE": {"total": 2, "without_main": 2},
    }
    assert data["items"] == [
        {"municipality": "Winterthur", "canton": "ZH", "fallback": 2},
        {"municipality": "Genève", "canton": "GE", "fallback": 1},
    ]


def test_municipalities_without_water_rejects_bad_limit(client):
    for limit in ("0", "51", "x"):
        assert client.get(f"/api/stats/municipalities-without-water?limit={limit}").status_code == 400
