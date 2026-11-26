// Statistics page: canton chart and KPIs, filtered by amenity type and reference size.
// All data is loaded once; switching filters only recalculates in the browser.
const RATIO_FORMAT = new Intl.NumberFormat("de-CH", { maximumFractionDigits: 2 });
const PERCENT_FORMAT = new Intl.NumberFormat("de-CH", { maximumFractionDigits: 1 });
const DATE_FORMAT = new Intl.DateTimeFormat("de-CH", { day: "2-digit", month: "2-digit", year: "numeric" });

// Plural labels for headings and KPIs; keys match the "amenity" field in MongoDB.
const STATS_TYPE_LABELS = {
  all: "Orte (alle Typen)",
  drinking_water: "Trinkwasserstellen",
  water_point: "Wasserstellen",
  restaurant: "Restaurants",
  cafe: "Cafés",
  bar: "Bars",
  pub: "Pubs",
  supermarket: "Supermärkte"
};

// How a canton's count is related to its size. Returns null when the reference is unknown.
const REFERENCES = {
  absolute: { suffix: "", value: (count) => count, format: formatCount },
  population: {
    suffix: " pro 10 000 Einw.",
    value: (count, row) => (row.population ? (count / row.population) * 10000 : null),
    format: (value) => RATIO_FORMAT.format(value)
  },
  area: {
    suffix: " pro 100 km²",
    value: (count, row) => (row.area_km2 ? (count / row.area_km2) * 100 : null),
    format: (value) => RATIO_FORMAT.format(value)
  }
};

// Attributes shown under "Vollständigkeit" per selected type; tag -> label.
const TAG_LABELS = {
  name: "Name",
  opening_hours: "Öffnungszeiten",
  wheelchair: "Rollstuhlgängigkeit",
  bottle: "Flasche füllbar",
  fountain: "Brunnentyp",
  fee: "Gebühr",
  access: "Zugang",
  seasonal: "Saisonal",
  operator: "Betreiber",
  website: "Website",
  "addr:street": "Adresse"
};
const MAIN_TAGS = ["name", "bottle", "fountain", "wheelchair", "fee", "access", "seasonal", "operator"];
const FALLBACK_TAGS = ["name", "opening_hours", "wheelchair", "website", "addr:street", "operator"];
const COMPLETENESS_TAGS_BY_TYPE = {
  all: ["name", "wheelchair", "opening_hours", "access", "operator"],
  drinking_water: MAIN_TAGS,
  water_point: MAIN_TAGS,
  restaurant: FALLBACK_TAGS,
  cafe: FALLBACK_TAGS,
  bar: FALLBACK_TAGS,
  pub: FALLBACK_TAGS,
  supermarket: FALLBACK_TAGS
};
const TOP_MUNICIPALITIES = 10;

const statsState = { rows: [], amenity: "drinking_water", reference: "absolute" };

function countFor(row, amenity) {
  return amenity === "all" ? row.total : row.by_amenity[amenity] || 0;
}

// Points of the selected type whose wheelchair tag has any value.
function wheelchairCountFor(row, amenity) {
  const counts = row.wheelchair_by_amenity || {};
  if (amenity === "all") {
    return Object.values(counts).reduce((sum, count) => sum + count, 0);
  }
  return counts[amenity] || 0;
}

function renderStats() {
  const { rows, amenity, reference } = statsState;
  const typeLabel = STATS_TYPE_LABELS[amenity] || amenity;
  const ref = REFERENCES[reference];
  const title = `${typeLabel}${ref.suffix}`;

  const items = rows
    .map((row) => ({ canton: row.canton, value: ref.value(countFor(row, amenity), row) }))
    .filter((item) => item.value !== null)
    .sort((a, b) => b.value - a.value);
  renderCantonChart(items, title, ref.format);

  $("#canton-chart-heading").text(`${title} pro Kanton`);
  $("#canton-chart").attr("aria-label", `${title} pro Kanton`);
  $("#kpi-total-label").text(`${typeLabel} total`);

  const total = rows.reduce((sum, row) => sum + countFor(row, amenity), 0);
  const area = rows.reduce((sum, row) => sum + (row.area_km2 || 0), 0);
  $("#kpi-total").text(formatCount(total));
  $("#kpi-density").text(area ? RATIO_FORMAT.format((total / area) * 100) : "–");
  const wheelchair = rows.reduce((sum, row) => sum + wheelchairCountFor(row, amenity), 0);
  $("#kpi-wheelchair").text(total ? `${PERCENT_FORMAT.format((wheelchair / total) * 100)} %` : "– %");
  setStatus(`Angezeigt: ${title}`);
}

function barRow(label, valueText, share, note) {
  const row = element("li", "bar-row");
  const name = element("span", "bar-row-label", label);
  if (note) {
    name.append(" ", element("small", null, note));
  }
  const track = element("span", "bar-track");
  track.setAttribute("aria-hidden", "true");
  const fill = element("span", "bar-fill");
  fill.style.width = `${Math.max(0, Math.min(1, share)) * 100}%`;
  track.appendChild(fill);
  row.append(name, element("span", "bar-row-value", valueText), track);
  return row;
}

function typeQuery(amenity) {
  return amenity === "all" ? "" : `type=${encodeURIComponent(amenity)}`;
}

// Per-type answers are cached, so switching back and forth does not refetch.
const detailCache = {};

function loadDetails(amenity) {
  if (!detailCache[amenity]) {
    const query = typeQuery(amenity);
    detailCache[amenity] = Promise.all([
      getJson(`/api/stats/completeness?${query}`),
      getJson(`/api/stats/by-municipality?limit=${TOP_MUNICIPALITIES}&${query}`)
    ]).catch((error) => {
      delete detailCache[amenity];
      throw error;
    });
  }
  return detailCache[amenity];
}

function renderCompleteness(data, amenity) {
  const list = $("#coverage-list").empty();
  $("#coverage-note").text(`Anteil von ${formatCount(data.total)} ${STATS_TYPE_LABELS[amenity] || amenity}`);
  (COMPLETENESS_TAGS_BY_TYPE[amenity] || COMPLETENESS_TAGS_BY_TYPE.all)
    .map((tag) => ({ tag, share: data.total ? (data.tags[tag] || 0) / data.total : 0 }))
    .sort((a, b) => b.share - a.share)
    .forEach(({ tag, share }) => {
      list.append(barRow(TAG_LABELS[tag] || tag, `${PERCENT_FORMAT.format(share * 100)} %`, share));
    });
}

function renderMunicipalities(items, amenity) {
  $("#cities-heading").text(`Gemeinden mit den meisten ${STATS_TYPE_LABELS[amenity] || amenity}`);
  const list = $("#cities-list").empty();
  $("#cities-empty").prop("hidden", items.length > 0);
  const max = items.length ? items[0].count : 0;
  items.forEach((item) => {
    list.append(barRow(item.municipality, formatCount(item.count), max ? item.count / max : 0, item.canton));
  });
}

async function renderDetails() {
  const amenity = statsState.amenity;
  const [completeness, municipalities] = await loadDetails(amenity);
  if (amenity !== statsState.amenity) {
    return; // the user switched type while this was loading
  }
  renderCompleteness(completeness, amenity);
  renderMunicipalities(municipalities, amenity);
}

function bindStatsControls() {
  $("#stats-category").on("change", function () {
    statsState.amenity = this.value;
    renderStats();
    renderDetails().catch(showLoadError);
  });
  $("#stats-reference").on("click", "button[data-reference]", function () {
    statsState.reference = this.dataset.reference;
    $("#stats-reference button").attr("aria-pressed", "false");
    $(this).attr("aria-pressed", "true");
    renderStats();
  });
  $("#stats-category, #stats-reference button").prop("disabled", false);
}

// "Datenstand": the most precise date available, with a label saying which one it is.
const DATE_SOURCES = [
  ["osm_base", "Datenstand (OSM)"],
  ["fetched_at", "Datenstand (Overpass-Abfrage)"],
  ["loaded_at", "Datenstand (Import in DB)"]
];

function renderImportInfo(info) {
  const source = DATE_SOURCES.find(([key]) => info[key]);
  if (source) {
    const [key, label] = source;
    $("#kpi-date-label").text(label);
    $("#kpi-date").text(DATE_FORMAT.format(new Date(info[key])));
  }
}

function loadImportInfo() {
  // A missing date should not break the rest of the page.
  return getJson("/api/stats/meta").then(renderImportInfo).catch((error) => console.error(error));
}

async function loadStats() {
  statsState.rows = await getJson("/api/stats?group_by=canton");
  bindStatsControls();
  renderStats();
  await renderDetails();
}

$(function () {
  loadStats().catch(showLoadError);
  loadImportInfo();
});
