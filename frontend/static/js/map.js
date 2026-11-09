// Leaflet map: one cluster layer per category (drinking water; gastronomy & shops), legend.
const SWITZERLAND_CENTER = [46.8, 8.2];
const SWITZERLAND_ZOOM = 8;

const DROP_SVG =
  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linejoin="round" aria-hidden="true">' +
  '<path d="M12 3c-3 4-6 7.5-6 11a6 6 0 0 0 12 0c0-3.5-3-7-6-11z"/></svg>';

function markerIcon(className, html, size) {
  return L.divIcon({
    className,
    html,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
    popupAnchor: [0, -size / 2]
  });
}

// One shared icon per category and state; thousands of markers reuse them.
const MARKER_ICONS = {
  main: {
    normal: markerIcon("drop-marker", `<span class="drop">${DROP_SVG}</span>`, 30),
    selected: markerIcon("drop-marker is-selected", `<span class="drop">${DROP_SVG}</span>`, 44)
  },
  fallback: {
    normal: markerIcon("square-marker", '<span class="square"></span>', 20),
    selected: markerIcon("square-marker is-selected", '<span class="square"></span>', 30)
  }
};

const POPUP_OPTIONS = { className: "poi-popup", minWidth: 280, maxWidth: 320, autoPanPadding: [24, 24] };

let map;
let categoryLayers;

function clusterIconFor(category) {
  return (cluster) => {
    const count = cluster.getChildCount();
    const size = count < 100 ? 40 : count < 1000 ? 48 : 56;
    return L.divIcon({
      className: `cluster-marker cluster-${category}`,
      html: `<span>${formatCount(count)}</span>`,
      iconSize: [size, size]
    });
  };
}

function createClusterLayer(category) {
  return L.markerClusterGroup({
    iconCreateFunction: clusterIconFor(category),
    showCoverageOnHover: false,
    maxClusterRadius: 60,
    chunkedLoading: true
  });
}

// Static content only, so an HTML string is fine here.
const LegendControl = L.Control.extend({
  options: { position: "bottomleft" },
  onAdd() {
    const box = L.DomUtil.create("div", "map-legend");
    box.innerHTML =
      '<h2 class="map-legend-title">Legende</h2>' +
      '<ul>' +
      '<li><span class="legend-symbol legend-main" aria-hidden="true"></span>Trinkwasserstelle</li>' +
      '<li><span class="legend-symbol legend-cluster" aria-hidden="true"></span>Gruppe (Cluster)</li>' +
      '<li><span class="legend-symbol legend-fallback" aria-hidden="true"></span>Gastronomie &amp; Läden</li>' +
      '</ul>';
    L.DomEvent.disableClickPropagation(box);
    return box;
  }
});

function initMap() {
  map = L.map("map", { zoomControl: false }).setView(SWITZERLAND_CENTER, SWITZERLAND_ZOOM);
  map.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>');
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
  }).addTo(map);
  L.control.zoom({ position: "topright", zoomInTitle: "Hineinzoomen", zoomOutTitle: "Herauszoomen" }).addTo(map);
  L.control.scale({ position: "bottomright", imperial: false }).addTo(map);
  new LegendControl().addTo(map);

  categoryLayers = { main: createClusterLayer("main"), fallback: createClusterLayer("fallback") };

  // Leaflet labels the close button in English.
  map.on("popupopen", (event) => {
    const close = event.popup.getElement().querySelector(".leaflet-popup-close-button");
    if (close) {
      close.setAttribute("aria-label", "Schliessen");
      close.setAttribute("title", "Schliessen");
    }
  });
  return map;
}

// "minLon,minLat,maxLon,maxLat" of the visible area, as the API expects it.
function currentBbox() {
  const b = map.getBounds();
  return [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()].join(",");
}

// Unique key of an OSM element, e.g. "node/123".
function featureKey(feature) {
  return `${feature.properties.type}/${feature.properties.osm_id}`;
}

// Markers in the category layers by featureKey, to find them from the nearby list.
const markerIndex = new Map();

function markerFor(feature) {
  const [lon, lat] = feature.geometry.coordinates;
  const icons = MARKER_ICONS[feature.properties.category] || MARKER_ICONS.fallback;
  const marker = L.marker([lat, lon], { icon: icons.normal, title: displayName(feature.properties) });
  marker.feature = feature;
  // Built on each open, so thousands of markers do not create popups up front,
  // and the route starts at the user's position once it is known (location.js).
  marker.bindPopup(() => popupFor(feature.properties, marker.getLatLng(), userLocation), POPUP_OPTIONS);
  // "pointselect"/"pointdeselect" tell other parts (nearby list) which point is open.
  marker.on("popupopen", () => {
    marker.setIcon(icons.selected);
    map.fire("pointselect", { feature });
  });
  marker.on("popupclose", () => {
    marker.setIcon(icons.normal);
    map.fire("pointdeselect", { feature });
  });
  return marker;
}

function addPoints(category, features) {
  const markers = features.map(markerFor);
  markers.forEach((marker) => markerIndex.set(featureKey(marker.feature), marker));
  categoryLayers[category].addLayers(markers);
}

function setCategoryVisible(category, visible) {
  const layer = categoryLayers[category];
  if (visible && !map.hasLayer(layer)) {
    map.addLayer(layer);
  } else if (!visible && map.hasLayer(layer)) {
    map.removeLayer(layer);
  }
}

// Short hint on top of the map, e.g. while loading. null hides it.
function setMapHint(text) {
  if (text) {
    $("#map").attr("data-hint", text);
  } else {
    $("#map").removeAttr("data-hint");
  }
}
