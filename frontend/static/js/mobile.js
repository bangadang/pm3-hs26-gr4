// Phone layout (mockup "Mobil", CSS below 800px): a tab bar switches between the
// map and the list (sidebar), and a sheet below the map shows the nearest point.
// On wider screens both elements are hidden by CSS and this code has no effect.
const WALKING_M_PER_MIN = 80; // about 4.8 km/h

const sheet = {
  index: 0, // which of the nearby points the sheet shows
  features: null // the nearby list the index belongs to
};

function setMobileView(view) {
  document.body.dataset.view = view;
  $(".mobile-tab[data-view]").each(function () {
    this.setAttribute("aria-pressed", String(this.dataset.view === view));
  });
  if (view === "map") {
    map.invalidateSize(); // the map had no size while hidden
  }
}

function walkingTime(meters) {
  return `ca. ${Math.max(1, Math.round(meters / WALKING_M_PER_MIN))} Min. zu Fuss`;
}

// The sheet shows the current nearby point, or the latest message (locating,
// nothing found, error) when there is none.
function renderNearestSheet() {
  const features = nearby.features;
  if (features !== sheet.features) {
    sheet.features = features;
    sheet.index = 0;
  }
  const point = $("#nearest-sheet-point");
  if (!features.length) {
    const message =
      $("#nearby-notice:not([hidden])").text() ||
      $("#location-message:not([hidden])").text() ||
      "Bestimme deinen Standort, um Trinkwasserstellen in der Nähe zu sehen.";
    $("#nearest-sheet-label").text("In der Nähe");
    $("#nearest-sheet-message").text(message).prop("hidden", false);
    $("#nearest-sheet-pick").prop("hidden", false);
    point.prop("hidden", true);
    return;
  }

  const feature = features[sheet.index];
  const properties = feature.properties;
  const [lon, lat] = feature.geometry.coordinates;
  const label = properties.category === "main" ? "Nächste Trinkwasserstelle" : "In der Nähe";
  $("#nearest-sheet-label").text(`${label} · ${sheet.index + 1} von ${features.length}`);
  $("#nearest-sheet-message").prop("hidden", true);
  $("#nearest-sheet-pick").prop("hidden", true);
  $("#nearest-sheet-name").text(displayName(properties));
  $("#nearest-sheet-meta").text(
    `${formatDistance(properties.distance_m)}, ${walkingTime(properties.distance_m)} · ${nearbyInfo(properties)}`
  );
  $("#nearest-sheet-route").attr("href", routeUrl(L.latLng(lat, lon), userLocation));
  $("#nearest-sheet-next").prop("hidden", features.length < 2);
  point.prop("hidden", false);
}

function initMobile() {
  setMobileView("map");
  $(".mobile-tab[data-view]").on("click", function () {
    setMobileView(this.dataset.view);
  });
  // Picking a point in the list shows it on the map.
  map.on("showmap", () => {
    if (document.body.dataset.view !== "map") {
      setMobileView("map");
    }
  });

  map.on("nearbychange", renderNearestSheet);
  $("#nearest-sheet-name").on("click", () => selectNearby(sheet.features[sheet.index]));
  $("#nearest-sheet-next").on("click", () => {
    sheet.index = (sheet.index + 1) % sheet.features.length;
    renderNearestSheet();
    selectNearby(sheet.features[sheet.index]);
  });
  renderNearestSheet();
}
