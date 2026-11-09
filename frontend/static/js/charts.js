// Chart.js bar chart: number of points per canton.
let cantonChart;

function renderCantonChart(items, label) {
  if (cantonChart) {
    cantonChart.destroy();
  }
  cantonChart = new Chart(document.getElementById("canton-chart"), {
    type: "bar",
    data: {
      labels: items.map((item) => item.canton),
      datasets: [{ label, data: items.map((item) => item.count), backgroundColor: "#1665A8", borderRadius: 4 }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: { x: { grid: { display: false } }, y: { beginAtZero: true } }
    }
  });
}
