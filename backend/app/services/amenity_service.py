"""Business logic for querying amenities. Keeps Mongo queries out of routes."""


def find_amenities(db, bbox=None, amenity_type=None, limit=2000):
    query = {}
    if amenity_type:
        query["amenity"] = amenity_type
    if bbox:
        # bbox = [min_lon, min_lat, max_lon, max_lat]
        query["location"] = {
            "$geoWithin": {
                "$box": [[bbox[0], bbox[1]], [bbox[2], bbox[3]]]
            }
        }
    cursor = db.amenities.find(query, {"_id": 0}).limit(limit)
    return list(cursor)


def to_geojson(amenities):
    features = []
    for a in amenities:
        loc = a.get("location", {})
        coords = loc.get("coordinates")
        if not coords:
            continue
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": coords},
                "properties": {
                    k: v for k, v in a.items() if k != "location"
                },
            }
        )
    return {"type": "FeatureCollection", "features": features}


def count_by_amenity(db, canton=None):
    match = {}
    if canton:
        match["canton"] = canton
    pipeline = [
        {"$match": match} if match else {"$match": {}},
        {"$group": {"_id": "$amenity", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
    ]
    results = db.amenities.aggregate(pipeline)
    return [{"amenity": r["_id"], "count": r["count"]} for r in results]


def count_by_canton(db, amenity_type=None):
    match = {}
    if amenity_type:
        match["amenity"] = amenity_type
    pipeline = [
        {"$match": match} if match else {"$match": {}},
        {"$group": {"_id": "$canton", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
    ]
    results = db.amenities.aggregate(pipeline)
    return [{"canton": r["_id"], "count": r["count"]} for r in results]
