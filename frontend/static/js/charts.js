// Chart.js bar charts: one value per canton.
const charts = {};

// items: [{ canton, value }]; afterLabel(canton) may return extra tooltip lines.
function renderBarChart(canvasId, items, label, formatValue = formatCount, afterLabel = null) {
  if (charts[canvasId]) {
    charts[canvasId].destroy();
  }
  charts[canvasId] = new Chart(document.getElementById(canvasId), {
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
        tooltip: {
          callbacks: {
            label: (context) => `${label}: ${formatValue(context.parsed.y)}`,
            afterLabel: (context) => (afterLabel ? afterLabel(items[context.dataIndex].canton) : [])
          }
        }
      },
      scales: {
        x: { grid: { display: false } },
        y: { beginAtZero: true, ticks: { callback: (value) => formatValue(value) } }
      }
    }
  });
}

function renderCantonChart(items, label, formatValue, afterLabel) {
  renderBarChart("canton-chart", items, label, formatValue, afterLabel);
}
