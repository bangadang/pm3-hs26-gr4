from collections import Counter


def list_amenities(collection, amenity="drinking_water"):
    documents = collection.find(
        {"amenity": amenity},
        {"_id": 0, "osm_id": 1, "amenity": 1, "geometry": 1, "properties": 1},
    )
    return list(documents)


def count_by_field(collection, field):
    documents = collection.find(
        {"amenity": "drinking_water", f"properties.{field}": {"$exists": True}},
        {f"properties.{field}": 1, "_id": 0},
    )
    values = [document.get("properties", {}).get(field) for document in documents]
    return [{"name": name, "count": count} for name, count in Counter(values).most_common()]
