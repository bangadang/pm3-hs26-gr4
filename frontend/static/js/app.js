// Map page: loads all drinking-water points once and the category counts.
const PAGE_SIZE = 5000; // maximum the API allows per request
const MAIN_TYPES = ["drinking_water", "water_point"];

// Loads one type page by page and puts each page on the map as soon as it arrives.
async function loadType(type, seen) {
  for (let skip = 0; ; skip += PAGE_SIZE) {
    const params = new URLSearchParams({ type, limit: PAGE_SIZE, skip });
    const data = await getJson(`/api/amenities?${params}`);
    // Pages use skip without a sort order, so drop the rare point seen twice.
    const fresh = data.features.filter((feature) => {
      const key = `${feature.properties.type}/${feature.properties.osm_id}`;
      if (seen.has(key)) {
        return false;
      }
      seen.add(key);
      return true;
    });
    addPoints(fresh);
    setStatus(`Lade Trinkwasserstellen… ${formatCount(seen.size)}`);
    if (data.features.length < PAGE_SIZE) {
      return;
    }
  }
}

async function loadAllPoints() {
  setStatus("Lade Trinkwasserstellen…");
  $("#map").attr("aria-busy", "true");
  const seen = new Set();
  try {
    for (const type of MAIN_TYPES) {
      await loadType(type, seen);
    }
    setStatus(`${formatCount(seen.size)} Trinkwasserstellen geladen.`);
  } finally {
    $("#map").attr("aria-busy", "false");
  }
}

async function loadCategoryCounts() {
  renderCategoryCounts(await getJson("/api/stats?group_by=canton"));
}

$(function () {
  initMap();
  loadAllPoints().catch(showLoadError);
  loadCategoryCounts().catch(showLoadError);
});
