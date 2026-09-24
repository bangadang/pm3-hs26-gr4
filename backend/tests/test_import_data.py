from backend.scripts.import_data import to_document


def test_to_document_maps_drinking_water_node():
    document = to_document(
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

    assert document["geometry"]["coordinates"] == [8.54, 47.37]
    assert document["properties"]["addr_city"] == "Zurich"


def test_to_document_ignores_other_nodes():
    assert to_document({"type": "node", "id": 1, "lat": 1, "lon": 1, "tags": {}}) is None
