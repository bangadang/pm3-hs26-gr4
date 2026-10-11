"""Which OSM elements the app cares about, and how they are classified.

Single source of truth shared by the fetch script and the loader.
"""

from typing import Any

# Drinking-water sources: what the map is about.
MAIN_TYPES = frozenset({"drinking_water", "water_point"})

# Places where one can usually get water when no main point is nearby.
# "supermarket" is tagged shop=supermarket in OSM, not amenity=*.
FALLBACK_TYPES = frozenset({"bar", "pub", "cafe", "restaurant", "supermarket"})

# Only these tags are kept; the full tag dict would bloat the free Atlas tier.
TAG_WHITELIST = (
    "name",
    "opening_hours",
    "wheelchair",
    "bottle",
    "fountain",
    "drinking_water",
    "man_made",
    "seasonal",
    "fee",
    "access",
    "operator",
    "brand",
    "cuisine",
    "website",
    "addr:street",
    "addr:housenumber",
    "addr:postcode",
    "addr:city",
)


def classify(tags: dict[str, Any]) -> tuple[str, str] | None:
    """Return (amenity, category) for a tag dict, or None if it is not wanted."""
    amenity = tags.get("amenity")
    if amenity in MAIN_TYPES:
        return amenity, "main"
    if amenity in FALLBACK_TYPES:
        return amenity, "fallback"
    if tags.get("shop") == "supermarket":
        return "supermarket", "fallback"
    return None


def trim_tags(tags: dict[str, Any]) -> dict[str, Any]:
    """Keep only whitelisted tags."""
    return {key: tags[key] for key in TAG_WHITELIST if key in tags}
