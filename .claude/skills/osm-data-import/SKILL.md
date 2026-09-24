---
name: osm-data-import
description: Import, validate, and transform OpenStreetMap drinking-water data for this project.
---

# OSM Data Import

Use this skill when changing the OSM import format, normalization, indexes, or geographic enrichment.

1. Confirm the input is Overpass JSON with an `elements` array.
2. Preserve OSM IDs and GeoJSON `[longitude, latitude]` coordinate order.
3. Keep only supported amenities unless the feature explicitly expands the amenity set.
4. Update importer tests for new tag mappings.
5. Run `uv run pytest` after changes.
