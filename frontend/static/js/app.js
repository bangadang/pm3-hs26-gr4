// Map page: drinking water is loaded once in full; gastronomy and shops are loaded for the
// visible area when switched on and zoomed in far enough.
const PAGE_SIZE = 5000; // maximum the API allows per request
const FALLBACK_MIN_ZOOM = 12;

const state = {
  mainVisible: true,
  mainLoaded: 0,
  mainLoading: true,
  fallbackVisible: false,
  fallbackLoading: false,
  fallbackSeen: new Set(),
  popupOpen: false,
  reloadAfterPopup: false
};

// Drops points already on the map (pages without sort order, overlapping areas).
function onlyNew(features, seen) {
  return features.filter((feature) => {
    const key = featureKey(feature);
    if (seen.has(key)) {
      return false;
    }
    seen.add(key);
    return true;
  });
}

function fallbackZoomedOut() {
  return map.getZoom() < FALLBACK_MIN_ZOOM;
}

function updateStatus() {
  const parts = [];
  if (state.mainLoading) {
    parts.push(`Lade Trinkwasserstellen… ${formatCount(state.mainLoaded)}`);
  } else if (state.mainVisible && filtersActive()) {
    const shown = visiblePointCount("main");
    parts.push(shown === 0
      ? "Keine Trinkwasserstelle passt zu den Filtern."
      : `${formatCount(shown)} von ${formatCount(state.mainLoaded)} Trinkwasserstellen passen zu den Filtern.`);
  } else if (state.mainVisible) {
    parts.push(`${formatCount(state.mainLoaded)} Trinkwasserstellen auf der Karte.`);
  }
  if (state.fallbackVisible) {
    parts.push(fallbackZoomedOut()
      ? "Für Gastronomie & Läden weiter hineinzoomen."
      : "Gastronomie & Läden im sichtbaren Ausschnitt eingeblendet.");
  }
  if (!state.mainVisible && !state.fallbackVisible) {
    parts.push("Keine Kategorie ausgewählt.");
  }
  setStatus(parts.join(" "));

  let hint = null;
  if (state.mainLoading) {
    hint = "Lade Trinkwasserstellen…";
  } else if (state.fallbackLoading) {
    hint = "Lade Gastronomie & Läden…";
  } else if (state.fallbackVisible && fallbackZoomedOut()) {
    hint = "Für Gastronomie & Läden hineinzoomen";
  } else if (state.mainVisible && filtersActive() && visiblePointCount("main") === 0) {
    hint = "Keine Trinkwasserstelle passt zu den Filtern";
  }
  setMapHint(hint);
  $("#map").attr("aria-busy", String(state.mainLoading || state.fallbackLoading));
}

async function loadMainPoints() {
  const seen = new Set();
  try {
    for (let skip = 0; ; skip += PAGE_SIZE) {
      const params = new URLSearchParams({ category: "main", limit: PAGE_SIZE, skip });
      const data = await getJson(`/api/amenities?${params}`);
      addPoints("main", onlyNew(data.features, seen));
      state.mainLoaded = seen.size;
      updateStatus();
      if (data.features.length < PAGE_SIZE) {
        break;
      }
    }
  } finally {
    state.mainLoading = false;
    updateStatus();
  }
}

async function loadFallbackInView() {
  if (!state.fallbackVisible || fallbackZoomedOut()) {
    setCategoryVisible("fallback", false);
    updateStatus();
    return;
  }
  setCategoryVisible("fallback", true);
  // Adding markers re-renders the clusters, which closes an open popup.
  // Wait until it is closed; the autopan of a popup would otherwise close it at once.
  if (state.popupOpen) {
    state.reloadAfterPopup = true;
    return;
  }
  state.fallbackLoading = true;
  updateStatus();
  try {
    const params = new URLSearchParams({ category: "fallback", bbox: currentBbox(), limit: PAGE_SIZE });
    const data = await getJson(`/api/amenities?${params}`);
    const fresh = onlyNew(data.features, state.fallbackSeen);
    if (fresh.length > 0) {
      addPoints("fallback", fresh);
    }
  } finally {
    state.fallbackLoading = false;
    updateStatus();
  }
}

function onCategoryToggle(category, visible) {
  if (category === "main") {
    state.mainVisible = visible;
    setCategoryVisible("main", visible);
    updateStatus();
  } else {
    state.fallbackVisible = visible;
    loadFallbackInView().catch(showLoadError);
  }
  setNearbyCategories(selectedCategories());
}

function zoomToCanton() {
  const bounds = filteredMainBounds();
  if (bounds) {
    map.fitBounds(bounds, { padding: [24, 24] });
  }
}

function onFiltersChanged({ cantonChanged }) {
  applyFilters();
  updateStatus();
  setNearbyFilters(activeFilterNames());
  if (cantonChanged && filters.canton) {
    zoomToCanton();
  }
}

async function loadCategoryCounts() {
  renderCategoryCounts(await getJson("/api/stats?group_by=canton"));
}

$(function () {
  initMap();
  initMobile();
  setCategoryVisible("main", true);
  initCategoryToggles(onCategoryToggle);
  initFilters(onFiltersChanged);
  initSearch();
  // Opened with ?canton=XX (e.g. from the statistics page): show that canton,
  // the user's position must not pull the map away from it.
  const cantonFromLink = filters.canton !== "";
  initNearby(selectedCategories(), activeFilterNames());
  initLocateButton((latlng, force) => loadNearby(latlng, force), {
    earlyLocation: window.earlyLocation,
    centerOnEarlyLocation: !cantonFromLink
  });
  map.on("moveend", () => loadFallbackInView().catch(showLoadError));
  map.on("popupopen", () => { state.popupOpen = true; });
  map.on("popupclose", () => {
    state.popupOpen = false;
    if (state.reloadAfterPopup) {
      state.reloadAfterPopup = false;
      loadFallbackInView().catch(showLoadError);
    }
  });
  loadMainPoints()
    .then(() => {
      if (cantonFromLink) {
        zoomToCanton();
      }
    })
    .catch(showLoadError);
  loadCategoryCounts().catch(showLoadError);
});
