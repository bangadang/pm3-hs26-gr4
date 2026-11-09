// Popup with the details of one point. Built from DOM nodes and textContent only,
// never from HTML strings: names and tags are user data from OSM.

const TYPE_LABELS = {
  drinking_water: "Trinkwasser",
  water_point: "Wasserstelle",
  restaurant: "Restaurant",
  cafe: "Café",
  bar: "Bar",
  pub: "Pub",
  supermarket: "Supermarkt"
};

const UNNAMED_LABELS = {
  drinking_water: "Brunnen ohne Namen",
  water_point: "Wasserstelle ohne Namen"
};

const TAG_VALUES = { yes: "ja", no: "nein", limited: "eingeschränkt" };

const OSM_ELEMENT_TYPES = ["node", "way", "relation"];

const POPUP_ROWS = [
  { label: "Flasche füllbar", tag: "bottle" },
  { label: "Saisonal", tag: "seasonal" },
  { label: "Rollstuhlgängig", tag: "wheelchair" }
];

function typeLabel(amenity) {
  return TYPE_LABELS[amenity] || amenity;
}

function displayName(properties) {
  if (properties.name) {
    return properties.name;
  }
  return UNNAMED_LABELS[properties.amenity] || `${typeLabel(properties.amenity)} ohne Namen`;
}

// "yes" -> "ja"; values OSM has no translation for are shown as they are.
function tagValue(tags, key) {
  const value = tags[key];
  if (!value) {
    return null;
  }
  return TAG_VALUES[value] || value;
}

// "Bahnhofstrasse 1, 8001 Zürich" from the addr:* tags, or null.
function addressOf(tags) {
  const street = [tags["addr:street"], tags["addr:housenumber"]].filter(Boolean).join(" ");
  const place = [tags["addr:postcode"], tags["addr:city"]].filter(Boolean).join(" ");
  return [street, place].filter(Boolean).join(", ") || null;
}

function osmUrl(properties) {
  if (!OSM_ELEMENT_TYPES.includes(properties.type) || !Number.isInteger(properties.osm_id)) {
    return null;
  }
  return `https://www.openstreetmap.org/${properties.type}/${properties.osm_id}`;
}

function coordinates(latlng) {
  return `${latlng.lat.toFixed(6)},${latlng.lng.toFixed(6)}`;
}

// Walking route on openstreetmap.org. Without a known start the user enters it there.
function routeUrl(to, from) {
  const start = from ? coordinates(from) : "";
  return `https://www.openstreetmap.org/directions?engine=fossgis_osrm_foot&route=${start}%3B${coordinates(to)}`;
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) {
    node.className = className;
  }
  if (text !== undefined) {
    node.textContent = text;
  }
  return node;
}

function detailRow(list, label, value) {
  list.appendChild(element("dt", null, label));
  list.appendChild(element("dd", null, value));
}

function linkButton(text, href, className) {
  const link = element("a", `button ${className}`, text);
  link.href = href;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  return link;
}

// routeStart: the user's position if known, else null.
function popupFor(properties, latlng, routeStart) {
  const tags = properties.tags || {};
  const box = element("div", "poi");

  const head = element("div", "poi-head");
  head.appendChild(element("h3", "poi-title", displayName(properties)));
  const reference = OSM_ELEMENT_TYPES.includes(properties.type) ? `, ${properties.type}/${properties.osm_id}` : "";
  head.appendChild(element("p", "poi-subtitle", `${typeLabel(properties.amenity)}${reference}`));
  box.appendChild(head);

  if (tags.drinking_water === "no") {
    box.appendChild(element("p", "poi-warning", "Laut OSM kein Trinkwasser."));
  }

  // Only what OSM actually knows; most points carry no extra tags.
  const known = POPUP_ROWS
    .map((row) => ({ label: row.label, value: tagValue(tags, row.tag) }))
    .filter((row) => row.value);
  if (tags.opening_hours) {
    known.push({ label: "Öffnungszeiten", value: tags.opening_hours });
  }
  const address = addressOf(tags);
  if (address) {
    known.push({ label: "Adresse", value: address });
  }
  if (known.length === 0) {
    box.appendChild(element("p", "poi-hint", "Keine Zusatzangaben in OSM."));
  }
  const details = element("dl", "poi-details");
  known.forEach((row) => detailRow(details, row.label, row.value));
  if (properties.canton) {
    detailRow(details, "Kanton", properties.canton);
  }
  box.appendChild(details);

  const actions = element("div", "poi-actions");
  actions.appendChild(linkButton("Route", routeUrl(latlng, routeStart), "button-primary"));
  const osmLink = osmUrl(properties);
  if (osmLink) {
    actions.appendChild(linkButton("In OSM öffnen", osmLink, "button-secondary"));
  }
  box.appendChild(actions);
  return box;
}
