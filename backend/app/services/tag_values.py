"""What the OSM tags say: value classes per tag, and data-quality checks.

OSM values are free text. VALUE_CLASSES groups the documented and common
values of each tag into a few classes for /statistik; anything else counts as
"other" and is listed as an unusual value under data quality. The table is
deliberately small and only covers the tags the statistics show.
"""

from typing import Any

from pymongo.database import Database

SEASONS = {"spring", "summer", "autumn", "winter", "wet_season", "dry_season"}

# tag -> [(class key, label, accepted values)]. A tone tells the frontend how to
# colour the class (positive / limited / negative / neutral).
VALUE_CLASSES: dict[str, list[dict[str, Any]]] = {
    "drinking_water": [
        {"key": "yes", "label": "Trinkbar", "tone": "positive", "values": {"yes"}},
        {"key": "conditional", "label": "Bedingt", "tone": "limited", "values": {"conditional"}},
        {"key": "no", "label": "Nicht trinkbar", "tone": "negative", "values": {"no", "untreated"}},
    ],
    "bottle": [
        {"key": "yes", "label": "Ja", "tone": "positive", "values": {"yes"}},
        {"key": "limited", "label": "Eingeschränkt", "tone": "limited", "values": {"limited"}},
        {"key": "no", "label": "Nein", "tone": "negative", "values": {"no"}},
    ],
    "fee": [
        {"key": "free", "label": "Kostenlos", "tone": "positive", "values": {"no"}},
        {"key": "fee", "label": "Kostenpflichtig", "tone": "negative", "values": {"yes"}},
    ],
    "access": [
        {"key": "public", "label": "Öffentlich", "tone": "positive", "values": {"yes", "permissive"}},
        {"key": "customers", "label": "Nur Kundschaft", "tone": "limited", "values": {"customers"}},
        {"key": "private", "label": "Privat", "tone": "negative", "values": {"private", "no"}},
    ],
    "seasonal": [
        {"key": "year_round", "label": "Ganzjährig", "tone": "positive", "values": {"no"}},
        # "yes" or seasons, also combined with ";" (seasonal=spring;summer).
        {"key": "seasonal", "label": "Saisonal", "tone": "limited", "values": {"yes"}, "seasons": True},
    ],
    "wheelchair": [
        {"key": "yes", "label": "Ja", "tone": "positive", "values": {"yes", "designated"}},
        {"key": "limited", "label": "Eingeschränkt", "tone": "limited", "values": {"limited"}},
        {"key": "no", "label": "Nein", "tone": "negative", "values": {"no"}},
    ],
}

# fountain=* has many legitimate local values (e.g. borne-fontaine_genevoise),
# so it is shown as a distribution of its most common values, without a check.
DISTRIBUTION_TAGS = ("fountain",)
DISTRIBUTION_TOP = 5

# Points the nearest search never suggests (see nearest_service.EXCLUSIONS).
NOT_DRINKABLE_VALUES = ["no", "legal:no", "legal=no", "untreated"]
NOT_PUBLIC_VALUES = ["private", "no"]


def classify(tag: str, value: Any) -> str | None:
    """Return the class key of a tag value, or None if it is unusual."""
    for value_class in VALUE_CLASSES.get(tag, []):
        if value in value_class["values"]:
            return value_class["key"]
        if value_class.get("seasons") and isinstance(value, str):
            parts = value.split(";")
            if all(part in SEASONS for part in parts):
                return value_class["key"]
    return None


def _value_counts(db: Database, match: dict[str, Any], tags: list[str]) -> dict[str, dict[Any, int]]:
    """{tag: {value: count}} for the matched points; a missing tag counts under None."""
    # $facet output names may not contain dots or start with $, so tags are numbered.
    facets = {
        f"t{index}": [{"$group": {"_id": f"$tags.{tag}", "count": {"$sum": 1}}}]
        for index, tag in enumerate(tags)
    }
    result = next(db.amenities.aggregate([{"$match": match}, {"$facet": facets}]), {})
    return {
        tag: {row["_id"]: row["count"] for row in result.get(f"t{index}", [])}
        for index, tag in enumerate(tags)
    }


def tag_value_classes(db: Database, amenity_type: str | None = None) -> dict[str, Any]:
    """Return per tag the count of each value class, of unusual values and of missing tags."""
    match = {"amenity": amenity_type} if amenity_type else {}
    tags = [*VALUE_CLASSES, *DISTRIBUTION_TAGS]
    counts = _value_counts(db, match, tags)
    total = db.amenities.count_documents(match)

    result: dict[str, Any] = {}
    for tag in VALUE_CLASSES:
        values = counts.get(tag, {})
        classes = {value_class["key"]: 0 for value_class in VALUE_CLASSES[tag]}
        other = 0
        for value, count in values.items():
            if value is None:
                continue
            key = classify(tag, value)
            if key is None:
                other += count
            else:
                classes[key] += count
        result[tag] = {
            "classes": [
                {"key": c["key"], "label": c["label"], "tone": c["tone"], "count": classes[c["key"]]}
                for c in VALUE_CLASSES[tag]
            ],
            "other": other,
            "missing": values.get(None, 0),
        }

    for tag in DISTRIBUTION_TAGS:
        values = counts.get(tag, {})
        present = sorted(
            ((value, count) for value, count in values.items() if value is not None),
            key=lambda item: (-item[1], str(item[0])),
        )
        top = present[:DISTRIBUTION_TOP]
        result[tag] = {
            "classes": [
                {"key": str(value), "label": str(value), "tone": "neutral", "count": count}
                for value, count in top
            ],
            "other": sum(count for _, count in present[DISTRIBUTION_TOP:]),
            "missing": values.get(None, 0),
        }
    return {"total": total, "tags": result}


def data_quality(db: Database, limit: int = 100) -> dict[str, Any]:
    """Data-quality figures for drinking-water points (category main)."""
    match = {"category": "main"}
    total = db.amenities.count_documents(match)
    named = db.amenities.count_documents({**match, "tags.name": {"$exists": True}})
    # "Described": at least one tag besides the name.
    described = next(db.amenities.aggregate([
        {"$match": match},
        {"$project": {"keys": {"$map": {"input": {"$objectToArray": {"$ifNull": ["$tags", {}]}},
                                         "in": "$$this.k"}}}},
        {"$match": {"keys": {"$elemMatch": {"$ne": "name"}}}},
        {"$count": "count"},
    ]), {}).get("count", 0)

    not_drinkable_query = {**match, "tags.drinking_water": {"$in": NOT_DRINKABLE_VALUES}}
    not_public = db.amenities.count_documents({**match, "tags.access": {"$in": NOT_PUBLIC_VALUES}})
    not_drinkable = [
        {
            "name": doc.get("name"),
            "municipality": doc.get("municipality"),
            "canton": doc.get("canton"),
            "osm_type": doc.get("type"),
            "osm_id": doc.get("osm_id"),
            "value": doc.get("tags", {}).get("drinking_water"),
        }
        for doc in db.amenities.find(not_drinkable_query).sort([("canton", 1), ("municipality", 1)]).limit(limit)
    ]

    unusual = []
    for tag, values in _value_counts(db, match, list(VALUE_CLASSES)).items():
        for value, count in values.items():
            if value is not None and classify(tag, value) is None:
                unusual.append({"tag": tag, "value": str(value), "count": count})
    unusual.sort(key=lambda item: (-item["count"], item["tag"], item["value"]))

    return {
        "total": total,
        "named": named,
        "described": described,
        "not_drinkable": db.amenities.count_documents(not_drinkable_query),
        "not_public": not_public,
        "not_drinkable_items": not_drinkable,
        "unusual_values": unusual,
    }
