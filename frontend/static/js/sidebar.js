// Sidebar of the map page: categories, filters and the "In der Nähe" list.
// The controls are placeholders for now; the next steps wire them up.

function formatCount(value) {
  return new Intl.NumberFormat("de-CH").format(value);
}

// Points per category ("main", "fallback") from /api/stats?group_by=canton.
function renderCategoryCounts(cantonStats) {
  const totals = { main: 0, fallback: 0 };
  cantonStats.forEach((item) => {
    totals.main += item.by_category.main;
    totals.fallback += item.by_category.fallback;
  });
  $(".category-count").each(function () {
    const category = $(this).data("category");
    $(this).text(formatCount(totals[category] || 0));
  });
}
