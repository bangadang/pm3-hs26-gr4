// Shared helpers for both pages: JSON requests, number format and the status line.
const LOAD_ERROR_MESSAGE = "Daten konnten nicht geladen werden. Bitte später erneut versuchen.";
const NUMBER_FORMAT = new Intl.NumberFormat("de-CH");

function formatCount(value) {
  return NUMBER_FORMAT.format(value);
}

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

function showLoadError(error) {
  console.error(error);
  setStatus(LOAD_ERROR_MESSAGE, true);
}
