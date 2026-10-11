// Wires the page together: type dropdown, map points for the visible area, canton chart.
const POINT_LIMIT = 5000; // maximum the API allows per request
const DEFAULT_TYPE = "drinking_water";

async function getJson(url) {
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`${url} answered ${response.status}`);
  }
  return response.json();
}

function setStatus(message, isError) {
  $("#status").text(message).toggleClass("error", Boolean(isError));
}

async function loadPoints() {
  const type = $("#type-select").val();
  const params = new URLSearchParams({ type, bbox: currentBbox(), limit: POINT_LIMIT });
  const data = await getJson(`/api/amenities?${params}`);
  renderPoints(data);
  const shown = data.features.length;
  setStatus(
    shown >= POINT_LIMIT
      ? `Showing the first ${shown} points of this area. Zoom in to see all of them.`
      : `${shown} points in this area.`
  );
}

async function loadChart() {
  const type = $("#type-select").val();
  const items = await getJson(`/api/stats/by-canton?type=${encodeURIComponent(type)}`);
  renderCantonChart(items, type);
}

async function refresh() {
  try {
    await Promise.all([loadPoints(), loadChart()]);
  } catch (error) {
    console.error(error);
    setStatus("Could not load data from the server. Please try again later.", true);
  }
}

$(async function () {
  initMap();
  try {
    const types = await getJson("/api/amenities/types");
    const select = $("#type-select");
    types.forEach((type) => select.append($("<option>").val(type).text(type)));
    if (types.includes(DEFAULT_TYPE)) {
      select.val(DEFAULT_TYPE);
    }
    select.prop("disabled", false).on("change", refresh);
  } catch (error) {
    console.error(error);
    setStatus("Could not load data from the server. Please try again later.", true);
    return;
  }
  map.on("moveend", () => loadPoints().catch((error) => {
    console.error(error);
    setStatus("Could not load data from the server. Please try again later.", true);
  }));
  refresh();
});
