// Leaflet map: shows the points of the current view as small circle markers.
const MARKER_COLORS = { main: "#1665A8", fallback: "#B45309" };

let map;
let pointLayer;

function initMap() {
  map = L.map("map").setView([46.8, 8.2], 8);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors"
  }).addTo(map);
  pointLayer = L.layerGroup().addTo(map);
  return map;
}

// "minLon,minLat,maxLon,maxLat" of the visible area, as the API expects it.
function currentBbox() {
  const b = map.getBounds();
  return [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()].join(",");
}

// Popup content is built with text nodes, never as HTML: OSM names are user data.
function popupFor(properties) {
  const box = document.createElement("div");
  const title = document.createElement("strong");
  title.textContent = properties.name || properties.amenity;
  box.appendChild(title);
  const lines = [properties.amenity, properties.canton].filter(Boolean);
  if (properties.tags && properties.tags.opening_hours) {
    lines.push(properties.tags.opening_hours);
  }
  lines.forEach((text) => {
    box.appendChild(document.createElement("br"));
    box.appendChild(document.createTextNode(text));
  });
  return box;
}

function renderPoints(featureCollection) {
  pointLayer.clearLayers();
  featureCollection.features.forEach((feature) => {
    const [lon, lat] = feature.geometry.coordinates;
    const color = MARKER_COLORS[feature.properties.category] || MARKER_COLORS.fallback;
    L.circleMarker([lat, lon], { radius: 5, color, fillColor: color, fillOpacity: 0.7, weight: 1 })
      .bindPopup(popupFor(feature.properties))
      .addTo(pointLayer);
  });
}
