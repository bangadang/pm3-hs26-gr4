// Place search in the header: Nominatim (OpenStreetMap's geocoder), limited to
// Switzerland. Usage policy: at most one request per second and no search while
// typing, so it only runs on Enter. https://operations.osmfoundation.org/policies/nominatim/
const NOMINATIM_URL = "https://nominatim.openstreetmap.org/search";
const SEARCH_MIN_INTERVAL_MS = 1100;
const SEARCH_MAX_ZOOM = 16;

const search = {
  lastRequestAt: 0,
  requestId: 0, // answers to older searches are ignored
  layer: null // marker of the chosen place
};

// Nominatim's "addresstype" in words; types not listed get no label.
const PLACE_TYPES = {
  city: "Stadt",
  town: "Ort",
  village: "Dorf",
  hamlet: "Weiler",
  municipality: "Gemeinde",
  suburb: "Quartier",
  quarter: "Quartier",
  neighbourhood: "Quartier",
  county: "Bezirk",
  state: "Kanton",
  postcode: "Postleitzahl",
  peak: "Gipfel",
  lake: "See",
  railway: "Bahnhof"
};

function setSearchMessage(text, isError) {
  $("#search-message").text(text || "").toggleClass("error", Boolean(isError)).prop("hidden", !text);
}

function closeSearchResults() {
  $("#search-results").empty().prop("hidden", true);
  $("#place-search").attr("aria-expanded", "false");
}

// Readable title and detail line from Nominatim's address parts, e.g.
// { title: "Bahnhofstrasse 1", rest: "8001 Zürich, Kanton Zürich" }.
function placeLabel(result) {
  const address = result.address || {};
  const locality = address.city || address.town || address.village || address.hamlet || address.municipality || "";
  const street = [address.road, address.house_number].filter(Boolean).join(" ");
  const title = result.name || street || address.postcode || result.display_name.split(", ")[0];

  const details = [PLACE_TYPES[result.addresstype]];
  if (street !== title) {
    details.push(street);
  }
  const place = [address.postcode, locality].filter(Boolean).join(" ");
  if (place !== title) {
    details.push(place);
  }
  if (address.state && address.state !== title) {
    details.push(`Kanton ${address.state}`);
  }
  const rest = [...new Set(details.filter(Boolean))].join(", ");
  return { title, rest };
}

function goToPlace(result) {
  closeSearchResults();
  setSearchMessage("");
  const latlng = L.latLng(Number(result.lat), Number(result.lon));
  const [south, north, west, east] = result.boundingbox.map(Number);
  map.fitBounds(L.latLngBounds([south, west], [north, east]), { maxZoom: SEARCH_MAX_ZOOM });

  const { title } = placeLabel(result);
  search.layer.clearLayers();
  L.marker(latlng, {
    icon: L.divIcon({ className: "search-marker", html: '<span class="search-pin"></span>', iconSize: [24, 24], iconAnchor: [12, 29] }), // tip of the rotated pin
    keyboard: false,
    title
  })
    .bindTooltip(title, { direction: "top", offset: [0, -30] })
    .addTo(search.layer);
  $("#place-search").val(title);
}

function renderSearchResults(results) {
  const list = document.getElementById("search-results");
  list.replaceChildren();
  results.forEach((result) => {
    const { title, rest } = placeLabel(result);
    const button = element("button", "search-result");
    button.type = "button";
    button.appendChild(element("span", "search-result-title", title));
    if (rest) {
      button.appendChild(element("span", "search-result-rest", rest));
    }
    button.addEventListener("click", () => goToPlace(result));
    const item = element("li");
    item.appendChild(button);
    list.appendChild(item);
  });
  list.hidden = false;
  $("#place-search").attr("aria-expanded", "true");
  list.querySelector("button").focus();
}

async function runSearch(query) {
  const requestId = ++search.requestId;
  setSearchMessage("Suche…");
  // Reserve the next free slot, at least SEARCH_MIN_INTERVAL_MS after the last one.
  const sendAt = Math.max(Date.now(), search.lastRequestAt + SEARCH_MIN_INTERVAL_MS);
  search.lastRequestAt = sendAt;
  if (sendAt > Date.now()) {
    await new Promise((resolve) => setTimeout(resolve, sendAt - Date.now()));
  }
  if (requestId !== search.requestId) {
    return; // a newer search was started while waiting: do not send this one
  }

  const params = new URLSearchParams({
    q: query,
    format: "jsonv2",
    addressdetails: 1,
    countrycodes: "ch",
    "accept-language": "de",
    limit: 5
  });
  try {
    const results = await getJson(`${NOMINATIM_URL}?${params}`);
    if (requestId !== search.requestId) {
      return; // answer to an older search
    }
    if (results.length === 0) {
      setSearchMessage(`Kein Ort „${query}“ in der Schweiz gefunden.`, true);
    } else if (results.length === 1) {
      goToPlace(results[0]);
    } else {
      setSearchMessage("");
      renderSearchResults(results);
    }
  } catch (error) {
    if (requestId === search.requestId) {
      console.error(error);
      setSearchMessage("Die Ortssuche ist gerade nicht erreichbar.", true);
    }
  }
}

function initSearch() {
  search.layer = L.layerGroup().addTo(map);
  const input = $("#place-search");
  input.prop("disabled", false);
  $("#search-button").prop("disabled", false);

  $("#search-form").on("submit", (event) => {
    event.preventDefault();
    const query = input.val().trim();
    closeSearchResults();
    if (query.length < 2) {
      search.requestId++; // cancels a search still running
      setSearchMessage("Bitte mindestens 2 Zeichen eingeben.", true);
      return;
    }
    runSearch(query);
  });

  // Clearing the field removes the place marker and cancels a running search.
  input.on("input", () => {
    if (!input.val().trim()) {
      search.requestId++;
      search.layer.clearLayers();
      closeSearchResults();
      setSearchMessage("");
    }
  });

  $(document).on("keydown", (event) => {
    if (event.key === "Escape" && !$("#search-results").prop("hidden")) {
      closeSearchResults();
      input.trigger("focus");
    }
  });
  $(document).on("click", (event) => {
    if (!$(event.target).closest("#search-form").length) {
      closeSearchResults();
      setSearchMessage("");
    }
  });
}
