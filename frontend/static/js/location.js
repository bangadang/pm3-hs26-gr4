// "Mein Standort": shows the user's position on the map and remembers it
// (userLocation) for the route links and the nearby list.
// Instead of the browser's geolocation, the user can also pick the position
// on the map
//
// On page load the position is requested by a small script in <head>
// (window.earlyLocation, see index.html), so the request runs while the map
// libraries are still downloading. That first fix is coarse but fast (Wi-Fi or
// network); a high-accuracy (GPS) request afterwards only refines the dot.
const LOCATE_ZOOM = 16;
const COARSE_ACCURACY_M = 500; // above this, show the whole accuracy circle instead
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

let userLocation = null;
let userMarker = null;
let accuracyCircle = null;

const USER_ICON = L.divIcon({
  className: "user-marker",
  html: '<span class="user-dot"></span>',
  iconSize: [22, 22],
  iconAnchor: [11, 11]
});

function setLocateBusy(busy) {
  $("#locate-button")
    .prop("disabled", busy)
    .attr("aria-busy", String(busy))
    .find(".button-label")
    .text(busy ? "Suche Standort…" : "Mein Standort");
}

function setLocationMessage(text, isError) {
  $("#location-message").text(text).toggleClass("error", Boolean(isError)).prop("hidden", !text);
  map.fire("nearbychange");
}

function formatDistance(meters) {
  if (meters < 1000) {
    return `${Math.round(meters)} m`;
  }
  return `${(meters / 1000).toLocaleString("de-CH", { maximumFractionDigits: 1 })} km`;
}

function geolocationAvailable() {
  return Boolean(navigator.geolocation) && window.isSecureContext;
}

// accuracy: in meters, or null for a position picked on the map (no circle).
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

// onLocated(latlng, force) runs after every new position, e.g. to load nearby
// points; force is true for a picked position, which counts even when close by.
// earlyLocation: the promise started in <head>; it resolves to a position,
// to { error }, or to null when nothing was asked (blocked before, unsupported).
// centerOnEarlyLocation: false keeps the map where it is (e.g. a canton link).
function initLocateButton(onLocated, { earlyLocation = null, centerOnEarlyLocation = true } = {}) {
  // Where the current position comes from:
  // "manual" (button), "refine" (GPS after the early fix; errors stay silent),
  // "picked" (clicked on the map; late geolocation answers are ignored).
  let mode = "manual";
  let picking = null; // while picking: the message to restore on cancel

  function useLocation(latlng, accuracy, moveMap) {
    userLocation = latlng;
    drawUserLocation(latlng, accuracy);
    if (moveMap) {
      centerOnUser(latlng, accuracy);
    }
    setLocationMessage(accuracy
      ? `Standort gefunden (Genauigkeit ± ${formatDistance(accuracy)}).`
      : "Standort auf der Karte gesetzt.");
    if (onLocated) {
      onLocated(latlng, !accuracy);
    }
  }

  function setPicking(active) {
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
    picking = { text: message.prop("hidden") ? "" : message.text(), isError: message.hasClass("error") };
    map.fire("showmap"); // the phone's list view switches to the map first
    setPicking(true);
    setLocationMessage(`${PICK_HINT}.`); // Esc or the button again cancels
  }

  function cancelPicking() {
    setPicking(false);
    setLocationMessage(picking.text, picking.isError);
    picking = null;
  }

  function onPickClick(event) {
    setPicking(false);
    picking = null;
    mode = "picked";
    setLocateBusy(false);
    useLocation(event.latlng, null, false);
  }

  map.on("locationfound", (event) => {
    setLocateBusy(false);
    if (mode !== "picked") {
      useLocation(event.latlng, event.accuracy, mode === "manual");
    }
  });
  map.on("locationerror", (event) => {
    setLocateBusy(false);
    if (mode === "manual") {
      setLocationMessage(LOCATE_ERRORS[event.code] || LOCATE_UNSUPPORTED, true);
    }
  });

  $(".pick-location").on("click", () => (picking ? cancelPicking() : startPicking()));
  $(document).on("keydown", (event) => {
    if (event.key === "Escape" && picking) {
      cancelPicking();
    }
  });

  $("#locate-button").prop("disabled", false).on("click", () => {
    if (!geolocationAvailable()) {
      setLocationMessage(LOCATE_UNSUPPORTED, true);
      return;
    }
    if (picking) {
      setPicking(false);
      picking = null;
    }
    mode = "manual";
    setLocateBusy(true);
    setLocationMessage("");
    map.locate({ enableHighAccuracy: true, timeout: 15000, maximumAge: 30000 });
  });

  if (!earlyLocation) {
    return;
  }
  setLocateBusy(true);
  setLocationMessage("Bestimme deinen Standort…");
  earlyLocation.then((result) => {
    setLocateBusy(false);
    if (mode === "picked" || picking) {
      return; // the user picked (or is picking) a position meanwhile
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
    useLocation(L.latLng(latitude, longitude), accuracy, centerOnEarlyLocation);
    // Sharpen the dot with GPS in the background; the map stays where it is.
    mode = "refine";
    map.locate({ enableHighAccuracy: true, timeout: 20000, maximumAge: 0 });
  });
}
