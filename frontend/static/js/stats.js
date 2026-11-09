// Statistics page: canton chart and total. KPIs and further sections follow later.
const STATS_TYPE = "drinking_water";

async function loadCantonChart() {
  const items = await getJson(`/api/stats/by-canton?type=${encodeURIComponent(STATS_TYPE)}`);
  renderCantonChart(items, "Trinkwasserstellen");
  const total = items.reduce((sum, item) => sum + item.count, 0);
  $("#kpi-total").text(new Intl.NumberFormat("de-CH").format(total));
  setStatus("");
}

$(function () {
  loadCantonChart().catch(showLoadError);
});
