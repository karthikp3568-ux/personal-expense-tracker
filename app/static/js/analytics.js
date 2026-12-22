/**
 * Interactive Expense Analytics page powered by Chart.js and live /analytics/api/summary JSON.
 */
document.addEventListener("DOMContentLoaded", () => {
    const dataNode = document.getElementById("analyticsInitialData");
    if (!dataNode || typeof Chart === "undefined") return;

    let currency = dataNode.getAttribute("data-currency") || "₹";
    let charts = {};

    const fmtMoney = (val) =>
        `${currency}${Number(val || 0).toLocaleString(undefined, {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
        })}`;

    const destroyChart = (key) => {
        if (charts[key]) {
            charts[key].destroy();
            delete charts[key];
        }
    };

    const toggleEmptyState = (canvasId, emptyId, hasData) => {
        const canvas = document.getElementById(canvasId);
        const empty = document.getElementById(emptyId);
        if (canvas) canvas.parentElement.classList.toggle("d-none", !hasData);
        if (empty) empty.classList.toggle("d-none", hasData);
    };

    const hasPositiveValues = (arr) => Array.isArray(arr) && arr.some((v) => Number(v) > 0);

    const renderSummaryCards = (payload) => {
        const yearTotalEl = document.getElementById("anYearTotal");
        const prevTotalEl = document.getElementById("anPrevYearTotal");
        const monthTotalEl = document.getElementById("anMonthTotal");
        const avgMonthlyEl = document.getElementById("anAvgMonthly");
        const yearLabelEls = document.querySelectorAll(".js-selected-year");
        const prevYearLabelEls = document.querySelectorAll(".js-prev-year");
        const monthNameEls = document.querySelectorAll(".js-selected-month");

        if (yearTotalEl) yearTotalEl.textContent = fmtMoney(payload.summary.year_total);
        if (prevTotalEl) prevTotalEl.textContent = fmtMoney(payload.summary.prev_year_total);
        if (monthTotalEl) monthTotalEl.textContent = fmtMoney(payload.summary.month_total);
        if (avgMonthlyEl) avgMonthlyEl.textContent = fmtMoney(payload.summary.avg_monthly);

        yearLabelEls.forEach((el) => (el.textContent = payload.selected_year));
        prevYearLabelEls.forEach((el) => (el.textContent = payload.previous_year));
        monthNameEls.forEach((el) => (el.textContent = payload.selected_month_name));
    };

    const renderCharts = (payload) => {
        renderSummaryCards(payload);

        // 1. Category-wise Pie Chart
        const hasCatPie = hasPositiveValues(payload.category_pie.values);
        toggleEmptyState("categoryPieChart", "categoryPieEmpty", hasCatPie);
        destroyChart("categoryPie");
        if (hasCatPie) {
            charts.categoryPie = new Chart(document.getElementById("categoryPieChart"), {
                type: "pie",
                data: {
                    labels: payload.category_pie.labels,
                    datasets: [
                        {
                            data: payload.category_pie.values,
                            backgroundColor: payload.category_pie.colors,
                            borderColor: "#ffffff",
                            borderWidth: 2,
                            hoverOffset: 8,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: "bottom",
                            labels: { usePointStyle: true, padding: 14 },
                        },
                        tooltip: {
                            callbacks: {
                                label: (ctx) => {
                                    const sum = ctx.dataset.data.reduce((a, b) => a + b, 0);
                                    const pct = sum > 0 ? ((ctx.raw / sum) * 100).toFixed(1) : "0.0";
                                    const count = payload.category_pie.counts[ctx.dataIndex] || 0;
                                    return ` ${ctx.label}: ${fmtMoney(ctx.raw)} (${pct}%, ${count} tx)`;
                                },
                            },
                        },
                    },
                },
            });
        }

        // 2. Monthly Expense Bar Chart
        const hasMonthly = hasPositiveValues(payload.monthly_bar.values);
        toggleEmptyState("monthlyBarChart", "monthlyBarEmpty", hasMonthly);
        destroyChart("monthlyBar");
        if (hasMonthly) {
            charts.monthlyBar = new Chart(document.getElementById("monthlyBarChart"), {
                type: "bar",
                data: {
                    labels: payload.monthly_bar.labels,
                    datasets: [
                        {
                            label: `${payload.selected_year} Expenses`,
                            data: payload.monthly_bar.values,
                            backgroundColor: "rgba(37, 99, 235, 0.85)",
                            borderRadius: 8,
                            maxBarThickness: 38,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: false },
                        tooltip: {
                            callbacks: { label: (ctx) => ` ${fmtMoney(ctx.raw)}` },
                        },
                    },
                    scales: {
                        x: { grid: { display: false } },
                        y: {
                            beginAtZero: true,
                            grid: { color: "#f1f5f9" },
                            ticks: { callback: (v) => `${currency}${Number(v).toLocaleString()}` },
                        },
                    },
                },
            });
        }

        // 3. Current Year vs Previous Year Comparison Chart
        const hasYearComp =
            hasPositiveValues(payload.year_comparison.current_values) ||
            hasPositiveValues(payload.year_comparison.previous_values);
        toggleEmptyState("yearComparisonChart", "yearComparisonEmpty", hasYearComp);
        destroyChart("yearComparison");
        if (hasYearComp) {
            charts.yearComparison = new Chart(
                document.getElementById("yearComparisonChart"),
                {
                    type: "bar",
                    data: {
                        labels: payload.year_comparison.labels,
                        datasets: [
                            {
                                label: `${payload.year_comparison.current_year}`,
                                data: payload.year_comparison.current_values,
                                backgroundColor: "rgba(37, 99, 235, 0.88)",
                                borderRadius: 6,
                            },
                            {
                                label: `${payload.year_comparison.previous_year}`,
                                data: payload.year_comparison.previous_values,
                                backgroundColor: "rgba(148, 163, 184, 0.72)",
                                borderRadius: 6,
                            },
                        ],
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: {
                            legend: { position: "top", labels: { usePointStyle: true } },
                            tooltip: {
                                callbacks: {
                                    label: (ctx) => ` ${ctx.dataset.label}: ${fmtMoney(ctx.raw)}`,
                                },
                            },
                        },
                        scales: {
                            x: { grid: { display: false } },
                            y: {
                                beginAtZero: true,
                                grid: { color: "#f1f5f9" },
                                ticks: { callback: (v) => `${currency}${Number(v).toLocaleString()}` },
                            },
                        },
                    },
                }
            );
        }

        // 4. Daily Expense Line Chart
        const hasDaily = hasPositiveValues(payload.daily_line.values);
        toggleEmptyState("dailyLineChart", "dailyLineEmpty", hasDaily);
        destroyChart("dailyLine");
        if (hasDaily) {
            charts.dailyLine = new Chart(document.getElementById("dailyLineChart"), {
                type: "line",
                data: {
                    labels: payload.daily_line.labels,
                    datasets: [
                        {
                            label: `${payload.selected_month_name} ${payload.selected_year}`,
                            data: payload.daily_line.values,
                            borderColor: "#0d9488",
                            backgroundColor: "rgba(13, 148, 136, 0.14)",
                            fill: true,
                            tension: 0.3,
                            pointRadius: 3,
                            pointHoverRadius: 6,
                            pointBackgroundColor: "#0d9488",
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
                                title: (items) =>
                                    `${payload.selected_month_name} ${items[0].label}, ${payload.selected_year}`,
                                label: (ctx) => ` ${fmtMoney(ctx.raw)}`,
                            },
                        },
                    },
                    scales: {
                        x: { grid: { display: false } },
                        y: {
                            beginAtZero: true,
                            grid: { color: "#f1f5f9" },
                            ticks: { callback: (v) => `${currency}${Number(v).toLocaleString()}` },
                        },
                    },
                },
            });
        }

        // 5. Category-wise Spending Comparison (Current vs Previous Year)
        const hasCatComp =
            hasPositiveValues(payload.category_comparison.current_values) ||
            hasPositiveValues(payload.category_comparison.previous_values);
        toggleEmptyState("categoryComparisonChart", "categoryComparisonEmpty", hasCatComp);
        destroyChart("categoryComparison");
        if (hasCatComp) {
            charts.categoryComparison = new Chart(
                document.getElementById("categoryComparisonChart"),
                {
                    type: "bar",
                    data: {
                        labels: payload.category_comparison.labels,
                        datasets: [
                            {
                                label: `${payload.selected_year}`,
                                data: payload.category_comparison.current_values,
                                backgroundColor: "rgba(13, 148, 136, 0.85)",
                                borderRadius: 6,
                            },
                            {
                                label: `${payload.previous_year}`,
                                data: payload.category_comparison.previous_values,
                                backgroundColor: "rgba(148, 163, 184, 0.65)",
                                borderRadius: 6,
                            },
                        ],
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        indexAxis: "y",
                        plugins: {
                            legend: { position: "top", labels: { usePointStyle: true } },
                            tooltip: {
                                callbacks: {
                                    label: (ctx) => ` ${ctx.dataset.label}: ${fmtMoney(ctx.raw)}`,
                                },
                            },
                        },
                        scales: {
                            x: {
                                beginAtZero: true,
                                grid: { color: "#f1f5f9" },
                                ticks: { callback: (v) => `${currency}${Number(v).toLocaleString()}` },
                            },
                            y: { grid: { display: false } },
                        },
                    },
                }
            );
        }
    };

    // Initial render
    const initialPayload = JSON.parse(dataNode.textContent);
    renderCharts(initialPayload);

    // Dynamic filter refresh via API without page reload
    const filterForm = document.getElementById("analyticsFilterForm");
    if (filterForm) {
        const reloadFromApi = async () => {
            const yearVal = document.getElementById("analyticsYearSelect")?.value;
            const monthVal = document.getElementById("analyticsMonthSelect")?.value;
            const params = new URLSearchParams({ year: yearVal, month: monthVal });
            try {
                const resp = await fetch(`/analytics/api/summary?${params.toString()}`, {
                    headers: { Accept: "application/json" },
                });
                if (!resp.ok) throw new Error("Failed to load analytics");
                const payload = await resp.json();
                renderCharts(payload);
                const newUrl = `${window.location.pathname}?${params.toString()}`;
                window.history.replaceState({}, "", newUrl);
            } catch (err) {
                console.error("Analytics refresh error:", err);
            }
        };

        filterForm.addEventListener("submit", (e) => {
            e.preventDefault();
            reloadFromApi();
        });
        document.getElementById("analyticsYearSelect")?.addEventListener("change", reloadFromApi);
        document.getElementById("analyticsMonthSelect")?.addEventListener("change", reloadFromApi);
    }
});
