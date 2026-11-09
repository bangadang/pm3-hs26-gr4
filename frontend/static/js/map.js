// Leaflet map: drinking-water points as drop markers, grouped into clusters.
const SWITZERLAND_CENTER = [46.8, 8.2];
const SWITZERLAND_ZOOM = 8;

const DROP_SVG =
  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linejoin="round" aria-hidden="true">' +
  '<path d="M12 3c-3 4-6 7.5-6 11a6 6 0 0 0 12 0c0-3.5-3-7-6-11z"/></svg>';

// One shared icon per state; 15,000 markers reuse them.
const DROP_ICON = L.divIcon({
  className: "drop-marker",
  html: `<span class="drop">${DROP_SVG}</span>`,
  iconSize: [30, 30],
  iconAnchor: [15, 15],
  popupAnchor: [0, -15]
});
const DROP_ICON_SELECTED = L.divIcon({
  className: "drop-marker is-selected",
  html: `<span class="drop">${DROP_SVG}</span>`,
  iconSize: [44, 44],
  iconAnchor: [22, 22],
  popupAnchor: [0, -22]
});

let map;
let pointCluster;

function clusterIcon(cluster) {
  const count = cluster.getChildCount();
  const size = count < 100 ? 40 : count < 1000 ? 48 : 56;
  return L.divIcon({
    className: "cluster-marker",
    html: `<span>${formatCount(count)}</span>`,
    iconSize: [size, size]
  });
}

function initMap() {
  map = L.map("map", { zoomControl: false }).setView(SWITZERLAND_CENTER, SWITZERLAND_ZOOM);
  map.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>');
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
  }).addTo(map);
  L.control.zoom({ position: "topright", zoomInTitle: "Hineinzoomen", zoomOutTitle: "Herauszoomen" }).addTo(map);
  L.control.scale({ position: "bottomright", imperial: false }).addTo(map);

  pointCluster = L.markerClusterGroup({
    iconCreateFunction: clusterIcon,
    showCoverageOnHover: false,
    maxClusterRadius: 60,
    chunkedLoading: true
  }).addTo(map);
  return map;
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

function markerFor(feature) {
  const [lon, lat] = feature.geometry.coordinates;
  const marker = L.marker([lat, lon], {
    icon: DROP_ICON,
    title: feature.properties.name || "Trinkwasserstelle"
  });
  // Built on first open, so 15,000 markers do not create 15,000 popups up front.
  marker.bindPopup(() => popupFor(feature.properties));
  marker.on("popupopen", () => marker.setIcon(DROP_ICON_SELECTED));
  marker.on("popupclose", () => marker.setIcon(DROP_ICON));
  return marker;
}

// Adds points to the cluster layer; called once per loaded page.
function addPoints(features) {
  pointCluster.addLayers(features.map(markerFor));
}
