/**
 * Render live Chart.js visualizations on the Dashboard page from backend JSON data.
 */
document.addEventListener("DOMContentLoaded", () => {
    const dataNode = document.getElementById("dashboardChartData");
    if (!dataNode || typeof Chart === "undefined") return;

    const payload = JSON.parse(dataNode.textContent);
    const currency = payload.currencySymbol || "₹";

    const fmtMoney = (val) =>
        `${currency}${Number(val || 0).toLocaleString(undefined, {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
        })}`;

    // Category Doughnut Chart (Current Month)
    const catCanvas = document.getElementById("dashboardCategoryChart");
    if (catCanvas && payload.categoryChart.labels.length > 0) {
        new Chart(catCanvas, {
            type: "doughnut",
            data: {
                labels: payload.categoryChart.labels,
                datasets: [
                    {
                        data: payload.categoryChart.values,
                        backgroundColor: payload.categoryChart.colors,
                        borderWidth: 2,
                        borderColor: "#ffffff",
                        hoverOffset: 8,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: "66%",
                plugins: {
                    legend: {
                        position: "bottom",
                        labels: {
                            usePointStyle: true,
                            padding: 14,
                            font: { size: 12 },
                        },
                    },
                    tooltip: {
                        callbacks: {
                            label: (ctx) => {
                                const total = ctx.dataset.data.reduce((a, b) => a + b, 0);
                                const pct = total > 0 ? ((ctx.raw / total) * 100).toFixed(1) : "0.0";
                                return ` ${ctx.label}: ${fmtMoney(ctx.raw)} (${pct}%)`;
                            },
                        },
                    },
                },
            },
        });
    }

    // Monthly Overview Bar Chart (Current Year)
    const monthlyCanvas = document.getElementById("dashboardMonthlyChart");
    if (monthlyCanvas) {
        new Chart(monthlyCanvas, {
            type: "bar",
            data: {
                labels: payload.monthlyChart.labels,
                datasets: [
                    {
                        label: `${payload.currentYear} Spending`,
                        data: payload.monthlyChart.values,
                        backgroundColor: "rgba(37, 99, 235, 0.85)",
                        hoverBackgroundColor: "#1d4ed8",
                        borderRadius: 8,
                        maxBarThickness: 36,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label: (ctx) => ` ${fmtMoney(ctx.raw)}`,
                        },
                    },
                },
                scales: {
                    x: {
                        grid: { display: false },
                    },
                    y: {
                        beginAtZero: true,
                        grid: { color: "#f1f5f9" },
                        ticks: {
                            callback: (v) => `${currency}${Number(v).toLocaleString()}`,
                        },
                    },
                },
            },
        });
    }
});
