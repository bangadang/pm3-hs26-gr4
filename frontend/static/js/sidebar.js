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

function selectedCategories() {
  return $("#category-list input[type=checkbox]:checked").map((index, input) => input.value).get();
}

function enableCategory(category) {
  $(`#category-list input[value=${category}]`).prop("checked", true).trigger("change");
}

function initCategoryToggles(onToggle) {
  $("#category-list input[type=checkbox]")
    .prop("disabled", false)
    .on("change", function () {
      onToggle(this.value, this.checked);
    });
}
