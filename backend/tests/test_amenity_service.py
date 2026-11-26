import pytest

from app.services import amenity_service

pytestmark = pytest.mark.integration


def test_find_amenities_returns_all_when_no_filters(db, seed_amenities):
    results = amenity_service.find_amenities(db)

    assert len(results) == len(seed_amenities)
    assert all("_id" not in doc for doc in results)


def test_find_amenities_filters_by_type(db, seed_amenities):
    results = amenity_service.find_amenities(db, amenity_type="restaurant")

    assert len(results) == 1
    assert results[0]["name"] == "Zurich Restaurant"


def test_find_amenities_filters_by_category(db, seed_amenities):
    main = amenity_service.find_amenities(db, category="main")
    fallback = amenity_service.find_amenities(db, category="fallback")

    assert {doc["category"] for doc in main} == {"main"}
    assert len(main) == 3
    assert [doc["name"] for doc in fallback] == ["Zurich Restaurant"]


def test_find_amenities_filters_by_bbox(db, seed_amenities):
    # Bounding box around Zurich only
    zurich_bbox = [8.5, 47.3, 8.6, 47.4]
    results = amenity_service.find_amenities(db, bbox=zurich_bbox)

    names = {doc["name"] for doc in results}
    assert names == {"Zurich Fountain", "Zurich Restaurant"}


def test_find_amenities_bbox_and_type_compose(db, seed_amenities):
    zurich_bbox = [8.5, 47.3, 8.6, 47.4]
    results = amenity_service.find_amenities(
        db, bbox=zurich_bbox, amenity_type="drinking_water"
    )

    assert len(results) == 1
    assert results[0]["name"] == "Zurich Fountain"


def test_find_amenities_respects_limit(db, seed_amenities):
    results = amenity_service.find_amenities(db, limit=2)

    assert len(results) == 2


def test_to_geojson_wraps_as_feature_collection():
    amenities = [
        {
            "osm_id": 1,
            "name": "A",
            "location": {"type": "Point", "coordinates": [1.0, 2.0]},
        }
    ]
    result = amenity_service.to_geojson(amenities)

    assert result["type"] == "FeatureCollection"
    assert len(result["features"]) == 1
    feature = result["features"][0]
    assert feature["type"] == "Feature"
    assert feature["geometry"] == {"type": "Point", "coordinates": [1.0, 2.0]}
    assert feature["properties"]["name"] == "A"
    assert "location" not in feature["properties"]


def test_to_geojson_hides_internal_loader_fields():
    amenities = [
        {
            "osm_id": 1,
            "category": "main",
            "load_id": 123,
            "schema_version": 1,
            "location": {"type": "Point", "coordinates": [1.0, 2.0]},
        }
    ]
    properties = amenity_service.to_geojson(amenities)["features"][0]["properties"]

    assert properties == {"osm_id": 1, "category": "main"}


def test_to_geojson_skips_docs_without_coordinates():
    amenities = [
        {"osm_id": 1, "location": {"type": "Point"}},  # no coordinates
        {"osm_id": 2},  # no location at all
        {
            "osm_id": 3,
            "location": {"type": "Point", "coordinates": [0.0, 0.0]},
        },
    ]
    result = amenity_service.to_geojson(amenities)

    assert len(result["features"]) == 1
    assert result["features"][0]["properties"]["osm_id"] == 3


def test_count_by_amenity_groups_and_sorts(db, seed_amenities):
    results = amenity_service.count_by_amenity(db)

    counts = {r["amenity"]: r["count"] for r in results}
    assert counts == {"drinking_water": 3, "restaurant": 1}
    # sorted by count desc
    assert results[0]["count"] >= results[-1]["count"]


def test_count_by_amenity_filters_by_canton(db, seed_amenities):
    results = amenity_service.count_by_amenity(db, canton="ZH")

    counts = {r["amenity"]: r["count"] for r in results}
    assert counts == {"drinking_water": 1, "restaurant": 1}


def test_count_by_canton_groups_and_sorts(db, seed_amenities):
    results = amenity_service.count_by_canton(db)

    counts = {r["canton"]: r["count"] for r in results}
    assert counts == {"ZH": 2, "BE": 1, "GE": 1}
    assert results[0]["count"] >= results[-1]["count"]


def test_count_by_canton_filters_by_amenity_type(db, seed_amenities):
    results = amenity_service.count_by_canton(db, amenity_type="drinking_water")

    counts = {r["canton"]: r["count"] for r in results}
    assert counts == {"ZH": 1, "BE": 1, "GE": 1}
    assert "restaurant" not in {r.get("amenity") for r in results}


def test_every_canton_has_area_and_population():
    assert set(amenity_service.CANTON_POPULATION) == set(amenity_service.CANTON_AREAS_KM2)
    assert len(amenity_service.CANTON_POPULATION) == 26
