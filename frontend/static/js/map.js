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

// White line symbols (24x24) inside the brown square of a fallback place, one per type.
const FALLBACK_GLYPHS = {
  restaurant: '<path d="M7 3v18M4.5 3v5a2.5 2.5 0 0 0 5 0V3M17 21V3c-2 1.5-3 4.5-3 8h3"/>',
  cafe: '<path d="M4 9h12v4a6 6 0 0 1-6 6h0a6 6 0 0 1-6-6zM16 10.5h1.5a2.5 2.5 0 0 1 0 5H16M8 3.5v2.5M12 3.5v2.5"/>',
  bar: '<path d="M4.5 4h15L12 12.5zM12 12.5V20M8 20h8"/>',
  pub: '<path d="M6 8h9v11a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1zM15 10.5h2a2 2 0 0 1 2 2v2.5a2 2 0 0 1-2 2h-2M6 8a3 3 0 0 1 4.5-3.5A3 3 0 0 1 15 8"/>',
  supermarket: '<path d="M3 4h2.5l2.2 10.5h9.8L19.5 7.5H6.4"/><circle cx="9.5" cy="19" r="1.4"/><circle cx="16" cy="19" r="1.4"/>'
};

// Fallback types in legend order, with the labels from popup.js.
const FALLBACK_TYPES = ["restaurant", "cafe", "bar", "pub", "supermarket"];

// Symbol of a fallback type, or "" for an unknown type (plain square).
function fallbackGlyph(amenity) {
  const paths = FALLBACK_GLYPHS[amenity];
  return paths
    ? `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`
    : "";
}

function squareIcons(amenity) {
  const html = `<span class="square">${fallbackGlyph(amenity)}</span>`;
  return {
    normal: markerIcon("square-marker", html, 26),
    selected: markerIcon("square-marker is-selected", html, 36)
  };
}

// One shared icon per type and state; thousands of markers reuse them.
// Drinking water (drinking_water, water_point) is a drop; every fallback type
// is a brown square with its own symbol.
const MARKER_ICONS = {
  main: {
    normal: markerIcon("drop-marker", `<span class="drop">${DROP_SVG}</span>`, 30),
    selected: markerIcon("drop-marker is-selected", `<span class="drop">${DROP_SVG}</span>`, 44)
  },
  fallback: Object.fromEntries(FALLBACK_TYPES.map((amenity) => [amenity, squareIcons(amenity)])),
  unknown: squareIcons(null)
};

function iconsFor(properties) {
  if (properties.category === "main") {
    return MARKER_ICONS.main;
  }
  return MARKER_ICONS.fallback[properties.amenity] || MARKER_ICONS.unknown;
}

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
// A <details> element: open on wide screens, folded on the phone, where the map is small.
const LegendControl = L.Control.extend({
  options: { position: "bottomleft" },
  onAdd() {
    const box = L.DomUtil.create("details", "map-legend");
    box.open = !window.matchMedia("(max-width: 800px)").matches;
    const types = FALLBACK_TYPES.map((amenity) =>
      `<li><span class="legend-symbol legend-square" aria-hidden="true">${fallbackGlyph(amenity)}</span>${typeLabel(amenity)}</li>`
    ).join("");
    box.innerHTML =
      '<summary class="map-legend-title">Legende</summary>' +
      '<ul>' +
      '<li><span class="legend-symbol legend-main" aria-hidden="true"></span>Trinkwasserstelle</li>' +
      '<li><span class="legend-symbol legend-cluster" aria-hidden="true"></span>Gruppe (Cluster)</li>' +
      '</ul>' +
      '<p class="map-legend-group">Gastronomie &amp; Läden</p>' +
      `<ul class="map-legend-types">${types}</ul>`;
    L.DomEvent.disableClickPropagation(box);
    L.DomEvent.disableScrollPropagation(box);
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
  // Leaflet only notices window resizes; the container also changes size when
  // the phone's bottom sheet grows or the view switches between map and list.
  // (Next frame: resizing inside the callback can trigger "ResizeObserver loop" errors.)
  new ResizeObserver(() => requestAnimationFrame(() => map.invalidateSize()))
    .observe(document.getElementById("map"));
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
  const icons = iconsFor(feature.properties);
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

// Every loaded marker per category; the cluster layers hold only those that
// pass the filters (filters.js).
const allMarkers = { main: [], fallback: [] };

function addPoints(category, features) {
  const markers = features.map(markerFor);
  markers.forEach((marker) => markerIndex.set(featureKey(marker.feature), marker));
  allMarkers[category].push(...markers);
  categoryLayers[category].addLayers(markers.filter((marker) => matchesFilters(marker.feature)));
}

// Rebuilds the cluster layers after a filter change.
function applyFilters() {
  map.closePopup();
  Object.entries(categoryLayers).forEach(([category, layer]) => {
    layer.clearLayers();
    layer.addLayers(filteredMarkers(category));
  });
}

// Counted from allMarkers, not from the cluster layer: the layer adds markers in
// chunks (chunkedLoading), so right after a filter change it is not complete yet.
function filteredMarkers(category) {
  return allMarkers[category].filter((marker) => matchesFilters(marker.feature));
}

// Number of points of a category that pass the filters.
function visiblePointCount(category) {
  return filteredMarkers(category).length;
}

// Bounds of the drinking-water points that pass the filters, or null.
function filteredMainBounds() {
  const markers = filteredMarkers("main");
  return markers.length ? L.latLngBounds(markers.map((marker) => marker.getLatLng())) : null;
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
