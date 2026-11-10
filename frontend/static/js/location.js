// The first position comes from window.earlyLocation (index.html), requested while the
// libraries still load: coarse but fast. A GPS request afterwards only refines the dot.
const LOCATE_ZOOM = 16;
const COARSE_ACCURACY_M = 500;
const LOCATE_ERRORS = {
  1: "Zugriff auf den Standort wurde verweigert. Du kannst ihn in den Browser-Einstellungen erlauben oder auf der Karte wählen.",
  2: "Der Standort konnte nicht bestimmt werden.",
  3: "Die Standortbestimmung hat zu lange gedauert. Bitte erneut versuchen."
};
const LOCATE_UNSUPPORTED =
  "Dein Browser kann den Standort hier nicht bestimmen (nur über HTTPS oder localhost möglich).";
const AUTO_LOCATE_FAILED =
  "Standort nicht verfügbar, die Karte zeigt die ganze Schweiz. Versuche es mit „Mein Standort“ erneut oder wähle ihn auf der Karte.";
const PICK_LABEL = "Standort auf der Karte wählen";
const PICK_CANCEL_LABEL = "Auswahl abbrechen";
const PICK_HINT = "Wähle deinen Standort auf der Karte";

const USER_ICON = L.divIcon({
  className: "user-marker",
  html: '<span class="user-dot"></span>',
  iconSize: [22, 22],
  iconAnchor: [11, 11]
});

let userLocation = null;
let userMarker = null;
let accuracyCircle = null;

const locator = {
  // "manual" (button), "refine" (GPS after the early fix; errors stay silent),
  // "picked" (clicked on the map; late geolocation answers are ignored).
  mode: "manual",
  picking: null,
  onLocated: null
};

function setLocateBusy(busy) {
  $("#locate-button")
    .prop("disabled", busy)
    .attr("aria-busy", String(busy))
    .find(".button-label")
    .text(busy ? "Suche Standort…" : "Mein Standort");
}

// "nearbychange" refreshes the phone's bottom sheet.
function setLocationMessage(text, isError) {
  showMessage("#location-message", text, isError);
  map.fire("nearbychange");
}

function geolocationAvailable() {
  return Boolean(navigator.geolocation) && window.isSecureContext;
}

// accuracy: null for a position picked on the map (exact, no circle).
function drawUserLocation(latlng, accuracy) {
  if (!userMarker) {
    userMarker = L.marker(latlng, {
      icon: USER_ICON,
      keyboard: false,
      interactive: false,
      zIndexOffset: 1000
    }).addTo(map);
    accuracyCircle = L.circle(latlng, { radius: 0, className: "user-accuracy", interactive: false });
  }
  userMarker.setLatLng(latlng);
  accuracyCircle.setLatLng(latlng).setRadius(accuracy || 0);
  if (accuracy && !map.hasLayer(accuracyCircle)) {
    accuracyCircle.addTo(map);
  } else if (!accuracy && map.hasLayer(accuracyCircle)) {
    map.removeLayer(accuracyCircle);
  }
}

function centerOnUser(latlng, accuracy) {
  if (accuracy > COARSE_ACCURACY_M) {
    map.fitBounds(accuracyCircle.getBounds(), { maxZoom: LOCATE_ZOOM });
  } else {
    map.setView(latlng, Math.max(map.getZoom(), LOCATE_ZOOM));
  }
}

function useLocation(latlng, accuracy, moveMap) {
  userLocation = latlng;
  drawUserLocation(latlng, accuracy);
  if (moveMap) {
    centerOnUser(latlng, accuracy);
  }
  setLocationMessage(accuracy
    ? `Standort gefunden (Genauigkeit ± ${formatDistance(accuracy)}).`
    : "Standort auf der Karte gesetzt.");
  if (locator.onLocated) {
    locator.onLocated(latlng, !accuracy);
  }
}

function setPickingUi(active) {
  $(".pick-location")
    .attr("aria-pressed", String(active))
    .text(active ? PICK_CANCEL_LABEL : PICK_LABEL);
  if (active) {
    $("#map").attr("data-pick-hint", PICK_HINT);
    map.on("click", onPickClick);
  } else {
    $("#map").removeAttr("data-pick-hint");
    map.off("click", onPickClick);
  }
}

function startPicking() {
  const message = $("#location-message");
  locator.picking = { text: message.prop("hidden") ? "" : message.text(), isError: message.hasClass("error") };
  map.fire("showmap");
  setPickingUi(true);
  setLocationMessage(`${PICK_HINT}.`);
}

function stopPicking() {
  setPickingUi(false);
  locator.picking = null;
}

function cancelPicking() {
  const previous = locator.picking;
  stopPicking();
  setLocationMessage(previous.text, previous.isError);
}

function onPickClick(event) {
  stopPicking();
  locator.mode = "picked";
  setLocateBusy(false);
  useLocation(event.latlng, null, false);
}

function initPickLocation() {
  $(".pick-location").on("click", () => (locator.picking ? cancelPicking() : startPicking()));
  $(document).on("keydown", (event) => {
    if (event.key === "Escape" && locator.picking) {
      cancelPicking();
    }
  });
}

function onLocationFound(event) {
  setLocateBusy(false);
  if (locator.mode !== "picked") {
    useLocation(event.latlng, event.accuracy, locator.mode === "manual");
  }
}

function onLocationError(event) {
  setLocateBusy(false);
  if (locator.mode === "manual") {
    setLocationMessage(LOCATE_ERRORS[event.code] || LOCATE_UNSUPPORTED, true);
  }
}

function locateManually() {
  if (!geolocationAvailable()) {
    setLocationMessage(LOCATE_UNSUPPORTED, true);
    return;
  }
  if (locator.picking) {
    stopPicking();
  }
  locator.mode = "manual";
  setLocateBusy(true);
  setLocationMessage("");
  map.locate({ enableHighAccuracy: true, timeout: 15000, maximumAge: 30000 });
}

// earlyLocation resolves to a position, to { error }, or to null when nothing was asked.
function useEarlyLocation(earlyLocation, centerMap) {
  setLocateBusy(true);
  setLocationMessage("Bestimme deinen Standort…");
  earlyLocation.then((result) => {
    setLocateBusy(false);
    if (locator.mode === "picked" || locator.picking) {
      return;
    }
    if (!result) {
      setLocationMessage("");
      return;
    }
    if (result.error) {
      setLocationMessage(AUTO_LOCATE_FAILED);
      return;
    }
    const { latitude, longitude, accuracy } = result.coords;
    useLocation(L.latLng(latitude, longitude), accuracy, centerMap);
    locator.mode = "refine";
    map.locate({ enableHighAccuracy: true, timeout: 20000, maximumAge: 0 });
  });
}

// onLocated(latlng, force): force is true for a picked position, which counts even when close by.
function initLocateButton(onLocated, { earlyLocation = null, centerOnEarlyLocation = true } = {}) {
  locator.onLocated = onLocated;
  map.on("locationfound", onLocationFound);
  map.on("locationerror", onLocationError);
  $("#locate-button").prop("disabled", false).on("click", locateManually);
  initPickLocation();
  if (earlyLocation) {
    useEarlyLocation(earlyLocation, centerOnEarlyLocation);
  }
}
