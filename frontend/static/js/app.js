// Map page: loads the drinking-water points of the visible area and the category counts.
const POINT_LIMIT = 5000; // maximum the API allows per request
const DEFAULT_TYPE = "drinking_water";

async function loadPoints() {
  const params = new URLSearchParams({ type: DEFAULT_TYPE, bbox: currentBbox(), limit: POINT_LIMIT });
  const data = await getJson(`/api/amenities?${params}`);
  renderPoints(data);
  const shown = data.features.length;
  setStatus(
    shown >= POINT_LIMIT
      ? `Die ersten ${formatCount(shown)} Punkte dieses Ausschnitts. Hineinzoomen, um alle zu sehen.`
      : `${formatCount(shown)} Punkte in diesem Ausschnitt.`
  );
}

async function loadCategoryCounts() {
  renderCategoryCounts(await getJson("/api/stats?group_by=canton"));
}

$(function () {
  initMap();
  map.on("moveend", () => loadPoints().catch(showLoadError));
  loadPoints().catch(showLoadError);
  loadCategoryCounts().catch(showLoadError);
});
