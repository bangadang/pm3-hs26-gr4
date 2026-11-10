// "In der Nähe": the nearest points of the checked categories around the
// user's position, from /api/nearest (both categories: mixed by distance).
// A click on an entry opens the point on the map. Whenever a point is open
// (from the list or clicked on the map), a dashed straight line leads from the
// user to it.
const NEARBY_RADIUS_M = 2000;
const NEARBY_SHOWN = 5; // more behind "Weitere anzeigen"
const NEARBY_MIN_MOVE_M = 25; // smaller position updates (GPS refine) keep the list

const NEARBY_DROP_SVG =
  '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linejoin="round" aria-hidden="true">' +
  '<path d="M12 3c-3 4-6 7.5-6 11a6 6 0 0 0 12 0c0-3.5-3-7-6-11z"/></svg>';

const nearby = {
  features: [],
  showAll: false,
  activeKey: null,
  lastQuery: null, // L.LatLng of the last request
  requestId: 0,
  categories: ["main"], // checked categories, see setNearbyCategories
  filters: [], // active attribute filters, see setNearbyFilters
  tempLayer: null, // points not on the map (category hidden or not loaded yet)
  lineLayer: null
};

function capitalize(text) {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

// Short summary under the name, e.g. "Flasche füllbar, ganzjährig".
function nearbyInfo(properties) {
  const tags = properties.tags || {};
  if (properties.category !== "main") {
    return typeLabel(properties.amenity);
  }
  if (tags.drinking_water === "no") {
    return "Laut OSM kein Trinkwasser";
  }
  const parts = [];
  if (tags.bottle === "yes") {
    parts.push("Flasche füllbar");
  }
  if (tags.seasonal === "no") {
    parts.push("ganzjährig");
  } else if (tags.seasonal) {
    parts.push("saisonal");
  }
  if (tags.wheelchair === "yes") {
    parts.push("rollstuhlgängig");
  } else if (tags.wheelchair === "limited") {
    parts.push("eingeschränkt rollstuhlgängig");
  }
  if (tags.fee === "no") {
    parts.push("kostenlos");
  }
  return parts.length ? capitalize(parts.join(", ")) : "Keine Zusatzangaben in OSM";
}

function nearbyItem(feature) {
  const properties = feature.properties;
  const key = featureKey(feature);
  const button = element("button", "nearby-item");
  button.type = "button";
  button.dataset.key = key;
  if (key === nearby.activeKey) {
    button.classList.add("is-active");
    button.setAttribute("aria-current", "true");
  }

  const icon = element("span", `nearby-icon nearby-icon-${properties.category}`);
  icon.setAttribute("aria-hidden", "true");
  if (properties.category === "main") {
    icon.innerHTML = NEARBY_DROP_SVG; // static markup, no user data
  }
  button.appendChild(icon);

  const text = element("span", "nearby-text");
  text.appendChild(element("span", "nearby-name", displayName(properties)));
  text.appendChild(element("span", "nearby-info", nearbyInfo(properties)));
  button.appendChild(text);
  button.appendChild(element("span", "nearby-distance", formatDistance(properties.distance_m)));

  button.addEventListener("click", () => selectNearby(feature));
  const item = element("li");
  item.appendChild(button);
  return item;
}

// "nearbychange" tells other views (the phone's bottom sheet) to refresh.
function setNearbyNotice(text, isError) {
  $("#nearby-notice").text(text || "").toggleClass("error", Boolean(isError)).prop("hidden", !text);
  map.fire("nearbychange");
}

function renderNearby() {
  const list = document.getElementById("nearby-list");
  list.replaceChildren();
  const shown = nearby.showAll ? nearby.features : nearby.features.slice(0, NEARBY_SHOWN);
  shown.forEach((feature) => list.appendChild(nearbyItem(feature)));
  if (!nearby.showAll && nearby.features.length > NEARBY_SHOWN) {
    const more = element("button", "link-button", `Weitere ${nearby.features.length - NEARBY_SHOWN} anzeigen`);
    more.type = "button";
    more.addEventListener("click", () => {
      nearby.showAll = true;
      renderNearby();
    });
    const item = element("li");
    item.appendChild(more);
    list.appendChild(item);
  }
  map.fire("nearbychange");
}

function highlightNearby(key) {
  nearby.activeKey = key;
  $("#nearby-list .nearby-item").each(function () {
    const active = this.dataset.key === key;
    $(this).toggleClass("is-active", active);
    if (active) {
      this.setAttribute("aria-current", "true");
    } else {
      this.removeAttribute("aria-current");
    }
  });
}

function drawNearbyLine(target) {
  nearby.lineLayer.clearLayers();
  if (userLocation) {
    L.polyline([userLocation, target], {
      className: "nearby-line",
      interactive: false,
      dashArray: "2 10",
      lineCap: "round",
      weight: 4
    }).addTo(nearby.lineLayer);
  }
}

// Popups open above their marker and can hide the user's dot and the line.
// Pick the lowest zoom (from the current one up) at which popup, point and user
// are all visible, and center on them. If nothing fits, the view stays.
function revealUserNextTo(marker) {
  const popupElement = marker.getPopup() && marker.getPopup().getElement();
  if (!userLocation || !popupElement) {
    return;
  }
  const width = popupElement.offsetWidth;
  const height = popupElement.offsetHeight + 30; // plus tip and marker
  const margin = 24;
  const size = map.getSize();
  for (let zoom = map.getZoom(); zoom <= map.getMaxZoom(); zoom++) {
    const target = map.project(marker.getLatLng(), zoom);
    const offset = map.project(userLocation, zoom).subtract(target);
    const covered = Math.abs(offset.x) < width / 2 + margin && offset.y < margin && offset.y > -height - margin;
    const left = Math.min(-width / 2, offset.x) - margin;
    const right = Math.max(width / 2, offset.x) + margin;
    const top = Math.min(-height, offset.y) - margin;
    const bottom = Math.max(0, offset.y) + margin;
    if (right - left > size.x || bottom - top > size.y) {
      return;
    }
    if (!covered) {
      const center = target.add(L.point((left + right) / 2, (top + bottom) / 2));
      map.setView(map.unproject(center, zoom), zoom, { animate: false });
      return;
    }
  }
}

function openNearbyMarker(marker) {
  marker.openPopup();
  revealUserNextTo(marker);
}

function selectNearby(feature) {
  map.fire("showmap"); // the phone's list view switches to the map first
  const [lon, lat] = feature.geometry.coordinates;
  const target = L.latLng(lat, lon);
  highlightNearby(featureKey(feature));
  // Show the user and the point together, then open the point.
  const bounds = userLocation ? L.latLngBounds([userLocation, target]) : L.latLngBounds([target, target]);
  map.fitBounds(bounds, { padding: [80, 80], maxZoom: 17, animate: false });

  const layer = categoryLayers[feature.properties.category];
  const marker = markerIndex.get(featureKey(feature));
  if (marker && map.hasLayer(layer) && layer.hasLayer(marker)) {
    layer.zoomToShowLayer(marker, () => openNearbyMarker(marker));
    return;
  }
  nearby.tempLayer.clearLayers();
  openNearbyMarker(markerFor(feature).addTo(nearby.tempLayer));
}

// Value of the API's category parameter for the checked categories, or null for none.
function nearbyCategoryParam() {
  const { categories } = nearby;
  if (categories.length === 0) {
    return null;
  }
  return categories.length > 1 ? "all" : categories[0];
}

function clearNearby() {
  nearby.features = [];
  nearby.showAll = false;
  nearby.activeKey = null;
  nearby.tempLayer.clearLayers();
  nearby.lineLayer.clearLayers();
}

// Shown when only drinking water is checked and none is within the radius.
function renderShowFallbackButton() {
  const button = element("button", "link-button", "Gastronomie & Läden in der Nähe zeigen");
  button.type = "button";
  button.addEventListener("click", () => enableCategory("fallback"));
  const item = element("li");
  item.appendChild(button);
  document.getElementById("nearby-list").appendChild(item);
}

function emptyNearbyMessage(category, radius) {
  const suffix = nearby.filters.length ? ", die zu den Filtern passen" : "";
  if (category === "main") {
    return `Keine Trinkwasserstelle im Umkreis von ${radius}${suffix}.`;
  }
  if (category === "fallback") {
    return `Keine Gastronomie & Läden im Umkreis von ${radius}${suffix}.`;
  }
  return `Im Umkreis von ${radius} gibt es keine Trinkwasserstellen und keine Gastronomie & Läden${suffix}.`;
}

// force: reload even if the position has barely moved (e.g. categories changed).
async function loadNearby(latlng, force = false) {
  if (!force && nearby.lastQuery && nearby.lastQuery.distanceTo(latlng) < NEARBY_MIN_MOVE_M) {
    return;
  }
  nearby.lastQuery = latlng;
  const requestId = ++nearby.requestId;
  $("#nearby-list .empty-hint").remove();

  const category = nearbyCategoryParam();
  if (!category) {
    clearNearby();
    renderNearby();
    setNearbyNotice("Wähle oben eine Kategorie, um Punkte in der Nähe zu sehen.");
    return;
  }
  setNearbyNotice("Suche Punkte in der Nähe…");
  try {
    const params = new URLSearchParams({
      lat: latlng.lat,
      lon: latlng.lng,
      radius: NEARBY_RADIUS_M,
      category
    });
    nearby.filters.forEach((name) => params.append("filter", name));
    const data = await getJson(`/api/nearest?${params}`);
    if (requestId !== nearby.requestId) {
      return; // a newer request has been started meanwhile
    }
    clearNearby();
    nearby.features = data.features;
    renderNearby();
    if (data.features.length === 0) {
      setNearbyNotice(emptyNearbyMessage(category, formatDistance(NEARBY_RADIUS_M)));
      if (category === "main") {
        renderShowFallbackButton();
      }
    } else {
      setNearbyNotice("");
    }
  } catch (error) {
    if (requestId === nearby.requestId) {
      console.error(error);
      nearby.lastQuery = null; // allow a retry with the same position
      setNearbyNotice("Punkte in der Nähe konnten nicht geladen werden.", true);
    }
  }
}

// categories: the checked categories, e.g. ["main"] or ["main", "fallback"].
function setNearbyCategories(categories) {
  nearby.categories = categories;
  if (userLocation) {
    loadNearby(userLocation, true);
  }
}

// filters: active attribute filters (filters.js), e.g. ["bottle"]. The canton
// filter does not apply here: the list is about the user's surroundings.
function setNearbyFilters(names) {
  nearby.filters = names;
  if (userLocation) {
    loadNearby(userLocation, true);
  }
}

function initNearby(categories, filterNames) {
  nearby.categories = categories;
  nearby.filters = filterNames;
  nearby.tempLayer = L.layerGroup().addTo(map);
  nearby.lineLayer = L.layerGroup().addTo(map);
  // Keep the list and the line in sync, also when a point is opened or closed
  // on the map directly. Opening another point closes the previous one first,
  // so the line always belongs to the open point.
  map.on("pointselect", (event) => {
    const [lon, lat] = event.feature.geometry.coordinates;
    highlightNearby(featureKey(event.feature));
    drawNearbyLine(L.latLng(lat, lon));
  });
  map.on("pointdeselect", (event) => {
    const key = featureKey(event.feature);
    nearby.lineLayer.clearLayers();
    if (nearby.activeKey === key) {
      highlightNearby(null);
    }
    // A point shown only for the list (its category is hidden) goes away with its popup.
    // Removed after the event: removing it while Leaflet still closes the popup
    // leaves its icon behind.
    setTimeout(() => {
      nearby.tempLayer.eachLayer((layer) => {
        if (featureKey(layer.feature) === key && !layer.isPopupOpen()) {
          nearby.tempLayer.removeLayer(layer);
        }
      });
    }, 0);
  });
}
