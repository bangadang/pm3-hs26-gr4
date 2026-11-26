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
  "addr:street": "Adresse",
  drinking_water: "Trinkbarkeit"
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

// Tags shown under "Was die Attribute aussagen" per selected type.
const MAIN_VALUE_TAGS = ["drinking_water", "bottle", "fee", "access", "seasonal", "wheelchair", "fountain"];
const FALLBACK_VALUE_TAGS = ["wheelchair", "access"];
const VALUE_TAGS_BY_TYPE = {
  all: FALLBACK_VALUE_TAGS,
  drinking_water: MAIN_VALUE_TAGS,
  water_point: MAIN_VALUE_TAGS,
  restaurant: FALLBACK_VALUE_TAGS,
  cafe: FALLBACK_VALUE_TAGS,
  bar: FALLBACK_VALUE_TAGS,
  pub: FALLBACK_VALUE_TAGS,
  supermarket: FALLBACK_VALUE_TAGS
};
const UNUSUAL_SHOWN = 12;

const REFERENCE_RANK_LABELS = { absolute: "absolut", population: "pro 10 000 Einw.", area: "pro 100 km²" };

// Majority language per canton; bilingual cantons go to their majority (FR, VS -> fr; BE, GR -> de).
const LANGUAGE_REGIONS = {
  de: { label: "Deutschschweiz", cantons: ["ZH", "BE", "LU", "UR", "SZ", "OW", "NW", "GL", "ZG", "SO", "BS", "BL", "SH", "AR", "AI", "SG", "GR", "AG", "TG"] },
  fr: { label: "Romandie", cantons: ["FR", "VD", "VS", "NE", "GE", "JU"] },
  it: { label: "Svizzera italiana", cantons: ["TI"] }
};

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

function cantonValues(rows, amenity, reference) {
  const ref = REFERENCES[reference];
  return rows
    .map((row) => ({ canton: row.canton, value: ref.value(countFor(row, amenity), row) }))
    .filter((item) => item.value !== null)
    .sort((a, b) => b.value - a.value);
}

// canton -> { absolute: rank, population: rank, area: rank } for the selected type.
function rankAll(rows, amenity) {
  const ranks = {};
  Object.keys(REFERENCES).forEach((reference) => {
    cantonValues(rows, amenity, reference).forEach((item, index) => {
      ranks[item.canton] = { ...ranks[item.canton], [reference]: index + 1 };
    });
  });
  return ranks;
}

// Swiss value as one overall ratio (total / total size), not a mean of canton ratios.
function swissValue(rows, amenity, reference) {
  const total = rows.reduce((sum, row) => sum + countFor(row, amenity), 0);
  const size = (key) => rows.reduce((sum, row) => sum + (row[key] || 0), 0);
  if (reference === "population") {
    return (total / size("population")) * 10000;
  }
  if (reference === "area") {
    return (total / size("area_km2")) * 100;
  }
  return null;
}

function renderInsights(items, rows, amenity, reference) {
  const ref = REFERENCES[reference];
  const present = items.filter((item) => item.value > 0);
  if (!present.length) {
    $("#canton-insights").text("Keine Einträge für diesen Typ.");
    return;
  }
  const top = present[0];
  const bottom = present[present.length - 1];
  const show = (item) => `${item.canton} (${ref.format(item.value)})`;
  if (reference === "absolute") {
    $("#canton-insights").text(`Am meisten: ${show(top)} · Am wenigsten: ${show(bottom)}`);
    return;
  }
  const parts = [`Spitze: ${show(top)}`, `Schluss: ${show(bottom)}`,
    `Schweiz: ${ref.format(swissValue(rows, amenity, reference))}`];
  if (top !== bottom) {
    parts.push(`Faktor ${RATIO_FORMAT.format(top.value / bottom.value)}`);
  }
  $("#canton-insights").text(parts.join(" · "));
}

function renderStats() {
  const { rows, amenity, reference } = statsState;
  const typeLabel = STATS_TYPE_LABELS[amenity] || amenity;
  const ref = REFERENCES[reference];
  const title = `${typeLabel}${ref.suffix}`;

  const items = cantonValues(rows, amenity, reference);
  const ranks = rankAll(rows, amenity);
  const rankLines = (canton) => {
    const rank = ranks[canton] || {};
    return Object.keys(REFERENCES)
      .filter((key) => rank[key])
      .map((key) => `Rang ${rank[key]} ${REFERENCE_RANK_LABELS[key]}`);
  };
  renderCantonChart(items, title, ref.format, rankLines);
  renderInsights(items, rows, amenity, reference);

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
      getJson(`/api/stats/by-municipality?limit=${TOP_MUNICIPALITIES}&${query}`),
      getJson(`/api/stats/tag-values?${query}`)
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
  const [completeness, municipalities, values] = await loadDetails(amenity);
  if (amenity !== statsState.amenity) {
    return; // the user switched type while this was loading
  }
  renderCompleteness(completeness, amenity);
  renderMunicipalities(municipalities, amenity);
  renderTagValues(values, amenity);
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

// One stacked bar per tag: value classes, unusual values and "no value" add up to 100 %.
function stackedRow(label, segments, total) {
  const row = element("li", "stack-row");
  row.appendChild(element("span", "stack-label", label));
  const track = element("span", "stack-track");
  track.setAttribute("aria-hidden", "true");
  const legend = element("span", "stack-legend");
  segments.forEach((segment, index) => {
    if (!segment.count) {
      return;
    }
    const share = segment.count / total;
    const part = element("span", `stack-seg tone-${segment.tone}`);
    const item = element("span", `legend-item tone-${segment.tone}`, `${segment.label} ${PERCENT_FORMAT.format(share * 100)} %`);
    part.style.width = `${share * 100}%`;
    if (segment.tone === "neutral") {
      // Distribution values (fountain types) share one colour in fading shades.
      const shade = String(1 - index * 0.15);
      part.style.opacity = shade;
      item.style.setProperty("--swatch-opacity", shade);
    }
    part.title = `${segment.label}: ${PERCENT_FORMAT.format(share * 100)} %`;
    track.appendChild(part);
    legend.appendChild(item);
  });
  row.append(track, legend);
  return row;
}

function renderTagValues(data, amenity) {
  const list = $("#values-list").empty();
  $("#values-note").text(`Anteil von ${formatCount(data.total)} ${STATS_TYPE_LABELS[amenity] || amenity}`);
  if (!data.total) {
    return;
  }
  (VALUE_TAGS_BY_TYPE[amenity] || VALUE_TAGS_BY_TYPE.all).forEach((tag) => {
    const info = data.tags[tag];
    if (!info) {
      return;
    }
    const segments = [
      ...info.classes,
      { label: "andere Werte", tone: "other", count: info.other },
      { label: "keine Angabe", tone: "missing", count: info.missing }
    ];
    list.append(stackedRow(TAG_LABELS[tag] || tag, segments, data.total));
  });
}

function percentOf(part, total) {
  return total ? `${PERCENT_FORMAT.format((part / total) * 100)} %` : "–";
}

// Opens the point on our map (app.js handles ?focus=).
function mapLink(item) {
  const link = element("a", null, item.name || "ohne Namen");
  link.href = `/?focus=${encodeURIComponent(item.osm_type)}/${encodeURIComponent(item.osm_id)}`;
  return link;
}

function renderDataQuality(data) {
  $("#dq-named").text(percentOf(data.named, data.total));
  $("#dq-described").text(percentOf(data.described, data.total));
  $("#dq-not-drinkable").text(formatCount(data.not_drinkable));
  $("#dq-not-public").text(formatCount(data.not_public));

  const unusual = $("#dq-unusual").empty();
  data.unusual_values.slice(0, UNUSUAL_SHOWN).forEach((item) => {
    const row = element("li", "unusual-row");
    row.append(element("code", null, `${item.tag}=${item.value}`), element("span", "bar-row-value", `${formatCount(item.count)}×`));
    unusual.append(row);
  });
  $("#dq-unusual-empty").prop("hidden", data.unusual_values.length > 0);

  $("#dq-list-summary").text(`${formatCount(data.not_drinkable_items.length)} Trinkwasserstellen, die laut OSM nicht trinkbar sind`);
  const list = $("#dq-not-drinkable-list").empty();
  data.not_drinkable_items.forEach((item) => {
    const row = element("li", "dq-item");
    const place = [item.municipality, item.canton].filter(Boolean).join(", ");
    row.append(mapLink(item), element("small", null, ` ${place} · drinking_water=${item.value}`));
    list.append(row);
  });
}

function loadDataQuality() {
  return getJson("/api/stats/data-quality").then(renderDataQuality).catch((error) => console.error(error));
}

// Fallback places per drinking-water point: independent of the Kategorie filter.
function fallbackRatio(rows) {
  const main = rows.reduce((sum, row) => sum + row.by_category.main, 0);
  const fallback = rows.reduce((sum, row) => sum + row.by_category.fallback, 0);
  return main ? fallback / main : null;
}

function renderFallbackRatio(rows) {
  const items = rows
    .filter((row) => row.by_category.main > 0)
    .map((row) => ({ canton: row.canton, value: row.by_category.fallback / row.by_category.main }))
    .sort((a, b) => b.value - a.value);
  const format = (value) => RATIO_FORMAT.format(value);
  renderBarChart("fallback-chart", items, "Ausweichorte pro Trinkwasserstelle", format);

  const summary = $("#region-summary").empty();
  const regions = Object.values(LANGUAGE_REGIONS).map((region) => ({
    label: region.label,
    value: fallbackRatio(rows.filter((row) => region.cantons.includes(row.canton)))
  }));
  regions.push({ label: "Schweiz", value: fallbackRatio(rows) });
  regions.forEach((region) => {
    const item = element("div", "region-item");
    item.append(element("dt", null, region.label), element("dd", null, region.value === null ? "–" : format(region.value)));
    summary.append(item);
  });
}

function renderWithoutWater(data) {
  if (!data.total) {
    $("#kpi-without-water").text("–");
    $("#without-water-empty").prop("hidden", false);
    return;
  }
  const share = PERCENT_FORMAT.format((data.without_main / data.total) * 100);
  $("#kpi-without-water").text(`${formatCount(data.without_main)} von ${formatCount(data.total)}`);
  $("#kpi-without-water-share").text(` (${share} %)`);

  const list = $("#without-water-list").empty();
  const max = data.items.length ? data.items[0].fallback : 0;
  data.items.forEach((item) => {
    list.append(barRow(item.municipality, formatCount(item.fallback), max ? item.fallback / max : 0, item.canton));
  });
}

function loadWithoutWater() {
  return getJson(`/api/stats/municipalities-without-water?limit=${TOP_MUNICIPALITIES}`)
    .then(renderWithoutWater)
    .catch((error) => console.error(error));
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
  renderFallbackRatio(statsState.rows);
  await renderDetails();
}

$(function () {
  loadStats().catch(showLoadError);
  loadImportInfo();
  loadWithoutWater();
  loadDataQuality();
});
