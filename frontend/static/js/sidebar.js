// Sidebar of the map page: categories, filters and the "In der Nähe" list.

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

// Enables the category checkboxes; onToggle(category, checked) runs on every change.
function initCategoryToggles(onToggle) {
  $("#category-list input[type=checkbox]")
    .prop("disabled", false)
    .on("change", function () {
      onToggle(this.value, this.checked);
    });
}
