// Chart.js bar chart: one value per canton.
let cantonChart;

function renderCantonChart(items, label, formatValue = formatCount) {
  if (cantonChart) {
    cantonChart.destroy();
  }
  cantonChart = new Chart(document.getElementById("canton-chart"), {
    type: "bar",
    data: {
      labels: items.map((item) => item.canton),
      datasets: [{ label, data: items.map((item) => item.value), backgroundColor: "#1665A8", borderRadius: 4 }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: (context) => `${label}: ${formatValue(context.parsed.y)}` } }
      },
      scales: {
        x: { grid: { display: false } },
        y: { beginAtZero: true, ticks: { callback: (value) => formatValue(value) } }
      }
    }
  });
}
