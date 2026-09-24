function renderCityChart(items) {
  new Chart(document.getElementById("city-chart"), {
    type: "bar",
    data: {
      labels: items.map((item) => item.name),
      datasets: [{ label: "Drinking-water points", data: items.map((item) => item.count) }]
    },
    options: { responsive: true, maintainAspectRatio: false }
  });
}
