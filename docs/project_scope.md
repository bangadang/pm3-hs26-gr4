# Project Scope: OSM Drinking Water Finder Switzerland

## 1. Project Overview & Main Goal

The goal of this project is to develop a web-based client-server application using Python. The application utilizes OpenStreetMap (OSM) data to make **drinking water points (`amenity=drinking_water`) in Switzerland** easily discoverable for runners and walkers. The system will provide both a geographical map view and statistical analysis, with a potential extension to include other urban necessities such as public toilets (`amenity=toilets`).

## 2. Technology Stack

The architecture follows the mandatory project requirements:

* **Database:** MongoDB (for storing and persisting OSM node data)


* **Web Server / Backend:** Flask (Python-based backend for data processing and API provision)


* **Client / Frontend:** Modern web browser


* **Map Component:** LeafletJS (interactive visualization of POIs)


* **Charts:** ChartJS (statistics and distribution analyses)


* **Scripts:** jQuery / JavaScript





## 3. Core Features of the Minimum Working Solution (MWS)

* **Data Provision:** The Flask server reads the OSM drinking water data from MongoDB and delivers it via endpoints.


* **Map Visualization:** The client displays an interactive map with markers for all drinking water POIs in the defined target area of Switzerland.


* **Statistics Dashboard:** An integrated ChartJS diagram visualizes relevant statistics (e.g., the number of drinking water points per canton or city).



## 4. Future Extensions for Coding Agents

* **Amenity Set Expansion:** Integration of additional tags such as public toilets (`amenity=toilets`) or rest areas.
* **Advanced Filters:** Filtering POIs based on specific attributes (e.g., wheelchair accessible, seasonally available).
* **Statistical Aggregations:** Enhanced ChartJS evaluations (e.g., density of drinking water points relative to population size or surface area).

## 5. Current status

The requirements above are unchanged and the MWS is complete. Beyond it, the app adds fallback amenities (`bar`, `pub`, `cafe`, `restaurant`, `supermarket`), a nearest-point search, the advanced filters from section 4 (bottle, wheelchair, year-round, free) and the statistical aggregations (per inhabitants and area, per municipality, tag completeness). Still open from section 4: more amenity types such as public toilets. See [quality_summary.md](quality_summary.md) and [architecture/plan.md](architecture/plan.md).
