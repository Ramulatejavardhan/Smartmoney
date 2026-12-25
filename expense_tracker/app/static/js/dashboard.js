// Charts are drawn from JSON that the server builds from the user's database records.
(function () {
  if (typeof Chart === "undefined") return;
  var data = JSON.parse(document.getElementById("chart-data").textContent);
  var NAVY = "#172554", TEAL = "#0D9488", GREEN = "#16A34A", RED = "#DC2626", GRID = "#E2E8F0", SLATE = "#64748B";
  var PALETTE = ["#172554", "#0D9488", "#64748B", "#3B82F6", "#F59E0B", "#8B5CF6", "#EC4899", "#14B8A6", "#94A3B8", "#A16207"];

  Chart.defaults.font.family = "Inter, system-ui, sans-serif";
  Chart.defaults.color = SLATE;

  function rupees(v) { return "₹" + Number(v).toLocaleString("en-IN", { maximumFractionDigits: 2 }); }
  function compact(v) { return "₹" + Number(v).toLocaleString("en-IN", { notation: "compact", maximumFractionDigits: 1 }); }
  var tooltip = { callbacks: { label: function (c) { return " " + (c.dataset.label ? c.dataset.label + ": " : c.label + ": ") + rupees(c.parsed.y !== undefined && c.parsed.y !== null ? c.parsed.y : c.parsed); } } };
  var yAxis = { beginAtZero: true, grid: { color: GRID }, border: { display: false }, ticks: { callback: compact } };

  var el = document.getElementById("categoryChart");
  if (el) {
    new Chart(el, {
      type: "doughnut",
      data: { labels: data.categories.labels, datasets: [{ data: data.categories.values, backgroundColor: PALETTE, borderColor: "#fff", borderWidth: 2 }] },
      options: { maintainAspectRatio: false, cutout: "62%",
        plugins: { legend: { position: "bottom", labels: { boxWidth: 10, usePointStyle: true } },
          tooltip: { callbacks: { label: function (c) { return " " + c.label + ": " + rupees(c.parsed); } } } } }
    });
  }

  el = document.getElementById("monthlyChart");
  if (el) {
    new Chart(el, {
      type: "bar",
      data: { labels: data.monthly.labels, datasets: [
        { label: "Income", data: data.monthly.income, backgroundColor: GREEN, borderRadius: 4, maxBarThickness: 28 },
        { label: "Expenses", data: data.monthly.expense, backgroundColor: RED, borderRadius: 4, maxBarThickness: 28 } ] },
      options: { maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
        plugins: { legend: { position: "bottom", labels: { boxWidth: 10, usePointStyle: true } }, tooltip: tooltip },
        scales: { x: { grid: { display: false } }, y: yAxis } }
    });
  }

  el = document.getElementById("trendChart");
  if (el) {
    new Chart(el, {
      type: "line",
      data: { labels: data.trend.labels, datasets: [{ label: "Spent", data: data.trend.values, borderColor: TEAL, backgroundColor: "rgba(13,148,136,0.10)",
        fill: true, tension: 0.3, pointRadius: 2, pointHoverRadius: 5, borderWidth: 2 }] },
      options: { maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
        plugins: { legend: { display: false }, tooltip: tooltip },
        scales: { x: { grid: { display: false }, ticks: { maxTicksLimit: 8 } }, y: yAxis } }
    });
  }
})();
