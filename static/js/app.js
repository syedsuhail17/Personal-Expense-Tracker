function toggleSidebar() {
  const sidebar = document.getElementById("sidebar");
  if (sidebar) {
    sidebar.classList.toggle("open");
  }
}

async function loadExpenseCharts() {
  try {
    const response = await fetch("/api/reports-data");
    if (!response.ok) return;
    const data = await response.json();

    const dailyCtx = document.getElementById("dailyChart");
    if (dailyCtx) {
      new Chart(dailyCtx, {
        type: "bar",
        data: {
          labels: data.daily.map((d) => d.label),
          datasets: [{
            label: "Daily Spend (₹)",
            data: data.daily.map((d) => d.total),
            backgroundColor: "#0f766e",
            borderRadius: 4,
          }],
        },
        options: { responsive: true, plugins: { legend: { display: false } } },
      });
    }

    const categoryCtx = document.getElementById("categoryChart");
    if (categoryCtx) {
      new Chart(categoryCtx, {
        type: "doughnut",
        data: {
          labels: data.by_category.map((c) => c.label),
          datasets: [{
            data: data.by_category.map((c) => c.total),
            backgroundColor: [
              "#0f766e", "#0284c7", "#d97706", "#7c3aed",
              "#dc2626", "#16a34a", "#475569", "#94a3b8"
            ],
          }],
        },
        options: { responsive: true },
      });
    }

    const weeklyCtx = document.getElementById("weeklyChart");
    if (weeklyCtx) {
      new Chart(weeklyCtx, {
        type: "line",
        data: {
          labels: data.weekly.map((w) => w.label),
          datasets: [{
            label: "Weekly Spend (₹)",
            data: data.weekly.map((w) => w.total),
            borderColor: "#0284c7",
            backgroundColor: "rgba(2, 132, 199, 0.12)",
            fill: true,
            tension: 0.3,
          }],
        },
        options: { responsive: true, plugins: { legend: { display: false } } },
      });
    }

    const monthlyCtx = document.getElementById("monthlyChart");
    if (monthlyCtx) {
      new Chart(monthlyCtx, {
        type: "bar",
        data: {
          labels: data.monthly.map((m) => m.label),
          datasets: [{
            label: "Monthly Spend (₹)",
            data: data.monthly.map((m) => m.total),
            backgroundColor: "#334155",
            borderRadius: 4,
          }],
        },
        options: { responsive: true, plugins: { legend: { display: false } } },
      });
    }
  } catch (err) {
    console.error("Failed to load report charts:", err);
  }
}
