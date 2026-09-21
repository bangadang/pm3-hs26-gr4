# Architecture

The Flask application serves the browser shell and JSON API. The browser uses Leaflet for the map and Chart.js for statistics. MongoDB stores normalized OSM node documents.

```text
OSM Overpass JSON -> scripts/import_data.py -> MongoDB
                                            -> Flask API -> browser
```

Each amenity document stores GeoJSON coordinates in `geometry` and selected OSM tags in `properties`. The importer creates a `2dsphere` index for future geographic filtering and an index on `amenity`.

Canton statistics require a reliable canton value. The current importer uses `addr:state` when it exists; this is not a complete geographic assignment. A future import step should spatially join points with Swiss canton boundaries before treating canton counts as authoritative.
