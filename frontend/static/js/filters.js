// Filters of the map page: attribute chips and canton.
// The rules mirror FILTERS in backend/app/services/nearest_service.py, which the
// nearby list uses; the map filters in the browser because all drinking-water
// points are loaded anyway.

const FILTER_RULES = {
  // Explicit yes required.
  bottle: { label: "Flasche füllbar", categories: ["main"], test: (tags) => tags.bottle === "yes" },
  wheelchair: { label: "Rollstuhlgängig", categories: ["main", "fallback"], test: (tags) => tags.wheelchair === "yes" },
  // Only points known to be seasonal or to charge are dropped: most fountains have
  // no such tag and are year-round and free.
  year_round: { label: "Ganzjährig", categories: ["main"], test: (tags) => !tags.seasonal || tags.seasonal === "no" },
  free: { label: "Kostenlos", categories: ["main"], test: (tags) => tags.fee !== "yes" }
};

const CANTON_NAMES = {
  AG: "Aargau", AI: "Appenzell Innerrhoden", AR: "Appenzell Ausserrhoden", BE: "Bern",
  BL: "Basel-Landschaft", BS: "Basel-Stadt", FR: "Freiburg", GE: "Genf", GL: "Glarus",
  GR: "Graubünden", JU: "Jura", LU: "Luzern", NE: "Neuenburg", NW: "Nidwalden",
  OW: "Obwalden", SG: "St. Gallen", SH: "Schaffhausen", SO: "Solothurn", SZ: "Schwyz",
  TG: "Thurgau", TI: "Tessin", UR: "Uri", VD: "Waadt", VS: "Wallis", ZG: "Zug", ZH: "Zürich"
};

const filters = {
  active: new Set(), // keys of FILTER_RULES
  canton: "" // "" = all cantons
};

// True if a point passes the active filters (chips and canton).
function matchesFilters(feature) {
  const properties = feature.properties;
  if (filters.canton && properties.canton !== filters.canton) {
    return false;
  }
  const tags = properties.tags || {};
  for (const name of filters.active) {
    const rule = FILTER_RULES[name];
    if (rule.categories.includes(properties.category) && !rule.test(tags)) {
      return false;
    }
  }
  return true;
}

function filtersActive() {
  return filters.active.size > 0 || filters.canton !== "";
}

function activeFilterNames() {
  return [...filters.active];
}

// Keeps ?canton=XX in the address, so a link (e.g. from the statistics page)
// opens the map filtered to one canton.
function writeCantonToUrl() {
  const url = new URL(window.location.href);
  if (filters.canton) {
    url.searchParams.set("canton", filters.canton);
  } else {
    url.searchParams.delete("canton");
  }
  window.history.replaceState(null, "", url);
}

function cantonFromUrl() {
  const code = (new URLSearchParams(window.location.search).get("canton") || "").toUpperCase();
  return CANTON_NAMES[code] ? code : "";
}

function updateResetButton() {
  $("#reset-filters").prop("hidden", !filtersActive());
}

// onChange({ cantonChanged }) runs after every change of a chip or the canton.
function initFilters(onChange) {
  const select = $("#canton-select");
  Object.entries(CANTON_NAMES)
    .sort((a, b) => a[1].localeCompare(b[1], "de"))
    .forEach(([code, name]) => select.append($("<option>").val(code).text(`${name} (${code})`)));

  filters.canton = cantonFromUrl();
  select.val(filters.canton).prop("disabled", false).on("change", () => {
    filters.canton = select.val();
    writeCantonToUrl();
    updateResetButton();
    onChange({ cantonChanged: true });
  });

  $("#filter-chips .chip").prop("disabled", false).on("click", function () {
    const name = this.dataset.filter;
    const pressed = !filters.active.has(name);
    if (pressed) {
      filters.active.add(name);
    } else {
      filters.active.delete(name);
    }
    this.setAttribute("aria-pressed", String(pressed));
    updateResetButton();
    onChange({ cantonChanged: false });
  });

  $("#reset-filters").on("click", () => {
    filters.active.clear();
    filters.canton = "";
    $("#filter-chips .chip").attr("aria-pressed", "false");
    select.val("");
    writeCantonToUrl();
    updateResetButton();
    onChange({ cantonChanged: false });
  });
  updateResetButton();
}
