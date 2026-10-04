from pathlib import Path

import pytest
from pymongo import MongoClient

from backend.data_loader import to_document
from backend.scripts.import_data import import_file

SAMPLE = Path(__file__).parent / "fixtures" / "sample_overpass.json"


# --- Unit tests on the data_loader (no MongoDB required) ------------------


def test_to_document_maps_drinking_water_node():
    doc = to_document(
        {
            "type": "node",
            "id": 42,
            "lat": 47.37,
            "lon": 8.54,
            "tags": {
                "amenity": "drinking_water",
                "name": "Test Fountain",
                "addr:city": "Zurich",
            },
        }
    )

    assert doc["amenity"] == "drinking_water"
    assert doc["geometry"]["coordinates"] == [8.54, 47.37]
    assert doc["properties"]["addr_city"] == "Zurich"


def test_to_document_maps_water_point():
    doc = to_document(
        {"type": "node", "id": 1, "lat": 47, "lon": 8, "tags": {"amenity": "water_point"}}
    )
    assert doc["amenity"] == "water_point"


def test_to_document_maps_restaurant():
    doc = to_document(
        {"type": "node", "id": 2, "lat": 47, "lon": 8, "tags": {"amenity": "restaurant"}}
    )
    assert doc["amenity"] == "restaurant"


def test_to_document_maps_cafe():
    doc = to_document(
        {"type": "node", "id": 3, "lat": 47, "lon": 8, "tags": {"amenity": "cafe"}}
    )
    assert doc["amenity"] == "cafe"


def test_to_document_maps_pub():
    doc = to_document(
        {"type": "node", "id": 4, "lat": 47, "lon": 8, "tags": {"amenity": "pub"}}
    )
    assert doc["amenity"] == "pub"


def test_to_document_maps_biergarten():
    doc = to_document(
        {"type": "node", "id": 5, "lat": 47, "lon": 8, "tags": {"amenity": "biergarten"}}
    )
    assert doc["amenity"] == "biergarten"


def test_to_document_maps_supermarket_from_shop_tag():
    """Supermarkets use shop=, not amenity=, in OSM — but we normalise them."""
    doc = to_document(
        {"type": "node", "id": 6, "lat": 47, "lon": 8, "tags": {"shop": "supermarket"}}
    )
    assert doc["amenity"] == "supermarket"


def test_to_document_ignores_unknown_amenity():
    assert (
        to_document(
            {"type": "node", "id": 7, "lat": 47, "lon": 8, "tags": {"amenity": "hospital"}}
        )
        is None
    )


def test_to_document_ignores_non_node_elements():
    assert (
        to_document({"type": "way", "id": 8, "tags": {"amenity": "drinking_water"}})
        is None
    )


def test_to_document_ignores_nodes_without_coordinates():
    assert to_document({"type": "node", "id": 9, "tags": {"amenity": "drinking_water"}}) is None


# --- Integration tests against a real MongoDB -----------------------------


@pytest.mark.integration
def test_import_file_inserts_matching_osm_nodes(mongo_container):
    db_name = "osm_import_test"
    inserted = import_file(SAMPLE, mongo_container, db_name)

    # Sample fixture has 7 valid nodes + 1 unknown amenity + 1 way element.
    assert inserted == 7

    with MongoClient(mongo_container) as client:
        docs = list(client[db_name]["amenities"].find({}, {"_id": 0}))
        client.drop_database(db_name)

    amenities = {doc["amenity"] for doc in docs}
    assert amenities == {
        "drinking_water",
        "water_point",
        "restaurant",
        "cafe",
        "pub",
        "biergarten",
        "supermarket",
    }


@pytest.mark.integration
def test_import_file_is_idempotent(mongo_container):
    db_name = "osm_import_idempotency"
    first = import_file(SAMPLE, mongo_container, db_name)
    second = import_file(SAMPLE, mongo_container, db_name)

    assert first == second == 7
    with MongoClient(mongo_container) as client:
        count = client[db_name]["amenities"].count_documents({})
        client.drop_database(db_name)

    assert count == 7


@pytest.mark.integration
def test_import_file_creates_indexes(mongo_container):
    db_name = "osm_import_indexes"
    import_file(SAMPLE, mongo_container, db_name)

    with MongoClient(mongo_container) as client:
        indexes = client[db_name]["amenities"].index_information()
        client.drop_database(db_name)

    index_keys = {name for name in indexes if name != "_id_"}
    assert "geometry_2dsphere" in index_keys
    assert "amenity_1" in index_keys
