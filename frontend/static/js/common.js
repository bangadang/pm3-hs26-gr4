const LOAD_ERROR_MESSAGE = "Daten konnten nicht geladen werden. Bitte später erneut versuchen.";
const NUMBER_FORMAT = new Intl.NumberFormat("de-CH");
const KILOMETER_FORMAT = new Intl.NumberFormat("de-CH", { maximumFractionDigits: 1 });

async function getJson(url) {
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`${url} answered ${response.status}`);
  }
  return response.json();
}

function formatCount(value) {
  return NUMBER_FORMAT.format(value);
}

function formatDistance(meters) {
  if (meters < 1000) {
    return `${Math.round(meters)} m`;
  }
  return `${KILOMETER_FORMAT.format(meters / 1000)} km`;
}

// Text only via textContent: names and tags are user data from OSM (no HTML injection).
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

function listItem(child) {
  const item = element("li");
  item.appendChild(child);
  return item;
}

function showMessage(selector, text, isError) {
  $(selector).text(text || "").toggleClass("error", Boolean(isError)).prop("hidden", !text);
}

function setStatus(message, isError) {
  showMessage("#status", message, isError);
}

function showLoadError(error) {
  console.error(error);
  setStatus(LOAD_ERROR_MESSAGE, true);
}
