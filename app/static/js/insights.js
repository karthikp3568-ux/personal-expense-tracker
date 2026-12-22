/**
 * Interactive AI Insights & Financial Intelligence visualizations powered by Chart.js.
 * Consumes JSON from <script id="insightsInitialData" type="application/json">...</script>
 * and live-updates colors when light/dark theme toggles.
 */
document.addEventListener("DOMContentLoaded", () => {
    const dataNode = document.getElementById("insightsInitialData");
    if (!dataNode || typeof Chart === "undefined") return;

    let payload = {};
    try {
        payload = JSON.parse(dataNode.textContent || "{}");
    } catch (err) {
        console.error("Insights JSON parse error:", err);
        return;
    }

    const currency =
        payload.currencySymbol ||
        payload.currency_symbol ||
        dataNode.getAttribute("data-currency") ||
        "₹";

    const fmtMoney = (val) =>
        `${currency}${Number(val || 0).toLocaleString(undefined, {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
        })}`;

    const fmtCompactMoney = (val) =>
        `${currency}${Number(val || 0).toLocaleString()}`;

    /* ----------------------------------------------------------------------
       Theme-Aware Palette Helper
       ---------------------------------------------------------------------- */
    const getThemePalette = () => {
        const isDark =
            document.documentElement.getAttribute("data-theme") === "dark";
        return {
            isDark,
            text: isDark ? "#cbd5e1" : "#334155",
            muted: isDark ? "#94a3b8" : "#64748b",
            grid: isDark ? "rgba(148, 163, 184, 0.14)" : "#e2e8f0",
            angleLine: isDark ? "rgba(148, 163, 184, 0.2)" : "#cbd5e1",
            tooltipBg: isDark ? "rgba(15, 23, 42, 0.94)" : "rgba(15, 23, 42, 0.92)",
            tooltipBorder: isDark
                ? "rgba(56, 189, 248, 0.35)"
                : "rgba(148, 163, 184, 0.2)",
            pointBorder: isDark ? "#0f172a" : "#ffffff",
            incomeBar: isDark
                ? "rgba(52, 211, 153, 0.78)"
                : "rgba(16, 185, 129, 0.82)",
            incomeBorder: isDark ? "#34d399" : "#059669",
            expenseBar: isDark
                ? "rgba(248, 113, 113, 0.78)"
                : "rgba(239, 68, 68, 0.80)",
            expenseBorder: isDark ? "#f87171" : "#dc2626",
            savingsLine: isDark ? "#22d3ee" : "#2563eb",
            savingsFill: isDark
                ? "rgba(34, 211, 238, 0.14)"
                : "rgba(37, 99, 235, 0.10)",
            forecastActual: isDark
                ? "rgba(56, 189, 248, 0.86)"
                : "rgba(37, 99, 235, 0.86)",
            forecastProjected: isDark
                ? "rgba(251, 191, 36, 0.84)"
                : "rgba(217, 119, 6, 0.84)",
            forecastAvg: isDark
                ? "rgba(129, 140, 248, 0.82)"
                : "rgba(99, 102, 241, 0.78)",
            radarStroke: isDark ? "#22d3ee" : "#4f46e5",
            radarFill: isDark
                ? "rgba(34, 211, 238, 0.22)"
                : "rgba(79, 70, 229, 0.18)",
            radarTickBackdrop: isDark ? "rgba(15, 23, 42, 0.65)" : "rgba(255, 255, 255, 0.75)",
        };
    };

    /* ----------------------------------------------------------------------
       Normalize Input Data Safely
       ---------------------------------------------------------------------- */
    const normalizeCashflow = () => {
        const src = payload.cashflow || payload.cashflow_chart || {};
        const labels = Array.isArray(src.labels) ? src.labels : [];
        const income = Array.isArray(src.income)
            ? src.income.map(Number)
            : Array.isArray(src.incomes)
            ? src.incomes.map(Number)
            : labels.map(() => 0);
        const expenses = Array.isArray(src.expenses)
            ? src.expenses.map(Number)
            : Array.isArray(src.spending)
            ? src.spending.map(Number)
            : labels.map(() => 0);
        const netSavings = Array.isArray(src.net_savings)
            ? src.net_savings.map(Number)
            : Array.isArray(src.netSavings)
            ? src.netSavings.map(Number)
            : Array.isArray(src.net)
            ? src.net.map(Number)
            : labels.map((_, idx) => (income[idx] || 0) - (expenses[idx] || 0));
        return { labels, income, expenses, netSavings };
    };

    const normalizeForecast = () => {
        const src = payload.forecast || payload.forecast_chart || {};
        if (Array.isArray(src.labels) && Array.isArray(src.values)) {
            return {
                labels: src.labels,
                values: src.values.map(Number),
            };
        }
        const actual = Number(
            src.spend_so_far ?? src.spent_so_far ?? src.actual ?? src.actual_spend ?? src.current ?? 0
        );
        const projected = Number(
            src.blended_forecast ?? src.linear_projection ?? src.projected ?? src.projected_spend ?? 0
        );
        const avg3m = Number(
            src.weighted_avg_3m ?? src.three_month_avg ?? src.avg_3m ?? src.avg3m ?? src.average ?? 0
        );
        const labels = Array.isArray(src.labels) && src.labels.length === 3
            ? src.labels
            : ["Actual Spend", "Projected Spend", "3-Month Avg"];
        return {
            labels,
            values: [actual, projected, avg3m],
        };
    };

    const normalizeHealthRadar = () => {
        const defaultLabels = [
            "Savings Rate",
            "Budget Discipline",
            "Consistency",
            "Goal Progress",
        ];
        const src =
            payload.health_radar ||
            payload.healthRadar ||
            (payload.health_score && payload.health_score.components) ||
            (payload.health && payload.health.breakdown) ||
            (payload.health_score && payload.health_score.breakdown) ||
            {};

        if (Array.isArray(src.labels) && Array.isArray(src.values)) {
            return {
                labels: src.labels,
                values: src.values.map((v) =>
                    Math.max(0, Math.min(100, Number(v || 0)))
                ),
            };
        }

        if (Array.isArray(src)) {
            return {
                labels: defaultLabels,
                values: src.map((v) => Math.max(0, Math.min(100, Number(v || 0)))),
            };
        }

        return {
            labels: defaultLabels,
            values: [
                Number(src.savings_rate ?? src.savingsRate ?? 0),
                Number(src.budget_adherence ?? src.budget_discipline ?? src.budgetDiscipline ?? 0),
                Number(src.consistency ?? 0),
                Number(src.goal_progress ?? src.goalProgress ?? 0),
            ].map((v) => Math.max(0, Math.min(100, v))),
        };
    };

    const chartInstances = {};

    const baseTooltipOptions = (palette) => ({
        backgroundColor: palette.tooltipBg,
        titleColor: "#f8fafc",
        bodyColor: "#e2e8f0",
        borderColor: palette.tooltipBorder,
        borderWidth: 1,
        padding: 11,
        cornerRadius: 10,
        boxPadding: 5,
    });

    /* ----------------------------------------------------------------------
       1. Cashflow Chart: Income vs Expenses vs Net Savings (Bar + Line)
       ---------------------------------------------------------------------- */
    const buildCashflowChart = (palette) => {
        const canvas = document.getElementById("cashflowChart");
        if (!canvas) return;
        const cf = normalizeCashflow();
        if (!cf.labels.length) return;

        chartInstances.cashflow = new Chart(canvas, {
            data: {
                labels: cf.labels,
                datasets: [
                    {
                        type: "bar",
                        label: "Income",
                        data: cf.income,
                        backgroundColor: palette.incomeBar,
                        borderColor: palette.incomeBorder,
                        borderWidth: 1,
                        borderRadius: 7,
                        maxBarThickness: 28,
                        order: 2,
                    },
                    {
                        type: "bar",
                        label: "Expenses",
                        data: cf.expenses,
                        backgroundColor: palette.expenseBar,
                        borderColor: palette.expenseBorder,
                        borderWidth: 1,
                        borderRadius: 7,
                        maxBarThickness: 28,
                        order: 2,
                    },
                    {
                        type: "line",
                        label: "Net Savings",
                        data: cf.netSavings,
                        borderColor: palette.savingsLine,
                        backgroundColor: palette.savingsFill,
                        borderWidth: 2.5,
                        tension: 0.38,
                        fill: false,
                        pointRadius: 4,
                        pointHoverRadius: 6,
                        pointBackgroundColor: palette.savingsLine,
                        pointBorderColor: palette.pointBorder,
                        pointBorderWidth: 2,
                        order: 1,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: { mode: "index", intersect: false },
                plugins: {
                    legend: {
                        position: "top",
                        labels: {
                            color: palette.text,
                            usePointStyle: true,
                            padding: 16,
                            font: { size: 12, weight: "600" },
                        },
                    },
                    tooltip: {
                        ...baseTooltipOptions(palette),
                        callbacks: {
                            label: (ctx) =>
                                ` ${ctx.dataset.label}: ${fmtMoney(ctx.raw)}`,
                        },
                    },
                },
                scales: {
                    x: {
                        grid: { display: false },
                        ticks: { color: palette.muted, font: { size: 11 } },
                    },
                    y: {
                        grid: { color: palette.grid },
                        ticks: {
                            color: palette.muted,
                            font: { size: 11 },
                            callback: (v) => fmtCompactMoney(v),
                        },
                    },
                },
            },
        });
    };

    /* ----------------------------------------------------------------------
       2. Forecast Chart: Actual vs Projected Spend vs 3-Month Avg
       ---------------------------------------------------------------------- */
    const buildForecastChart = (palette) => {
        const canvas = document.getElementById("forecastChart");
        if (!canvas) return;
        const fc = normalizeForecast();
        if (!fc.labels.length) return;

        const barColors = [
            palette.forecastActual,
            palette.forecastProjected,
            palette.forecastAvg,
        ];

        chartInstances.forecast = new Chart(canvas, {
            type: "bar",
            data: {
                labels: fc.labels,
                datasets: [
                    {
                        label: "Amount",
                        data: fc.values,
                        backgroundColor: fc.values.map(
                            (_, i) => barColors[i % barColors.length]
                        ),
                        borderRadius: 10,
                        maxBarThickness: 56,
                        borderSkipped: false,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        ...baseTooltipOptions(palette),
                        callbacks: {
                            label: (ctx) => ` ${fmtMoney(ctx.raw)}`,
                        },
                    },
                },
                scales: {
                    x: {
                        grid: { display: false },
                        ticks: {
                            color: palette.text,
                            font: { size: 12, weight: "600" },
                        },
                    },
                    y: {
                        beginAtZero: true,
                        grid: { color: palette.grid },
                        ticks: {
                            color: palette.muted,
                            font: { size: 11 },
                            callback: (v) => fmtCompactMoney(v),
                        },
                    },
                },
            },
        });
    };

    /* ----------------------------------------------------------------------
       3. Financial Health Score Breakdown Radar Chart
       ---------------------------------------------------------------------- */
    const buildHealthRadarChart = (palette) => {
        const canvas = document.getElementById("healthRadarChart");
        if (!canvas) return;
        const hr = normalizeHealthRadar();

        chartInstances.healthRadar = new Chart(canvas, {
            type: "radar",
            data: {
                labels: hr.labels,
                datasets: [
                    {
                        label: "Health Score",
                        data: hr.values,
                        borderColor: palette.radarStroke,
                        backgroundColor: palette.radarFill,
                        borderWidth: 2.5,
                        pointRadius: 4.5,
                        pointHoverRadius: 7,
                        pointBackgroundColor: palette.radarStroke,
                        pointBorderColor: palette.pointBorder,
                        pointBorderWidth: 2,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        ...baseTooltipOptions(palette),
                        callbacks: {
                            label: (ctx) =>
                                ` ${ctx.label}: ${Number(ctx.raw || 0).toFixed(0)} / 100`,
                        },
                    },
                },
                scales: {
                    r: {
                        beginAtZero: true,
                        min: 0,
                        max: 100,
                        ticks: {
                            stepSize: 25,
                            color: palette.muted,
                            backdropColor: palette.radarTickBackdrop,
                            font: { size: 10 },
                        },
                        grid: {
                            color: palette.grid,
                            circular: true,
                        },
                        angleLines: {
                            color: palette.angleLine,
                        },
                        pointLabels: {
                            color: palette.text,
                            font: { size: 12, weight: "600" },
                        },
                    },
                },
            },
        });
    };

    /* ----------------------------------------------------------------------
       Live Theme Re-Styling Without Reloading Charts
       ---------------------------------------------------------------------- */
    const applyThemeToCharts = () => {
        const p = getThemePalette();

        if (chartInstances.cashflow) {
            const c = chartInstances.cashflow;
            c.data.datasets[0].backgroundColor = p.incomeBar;
            c.data.datasets[0].borderColor = p.incomeBorder;
            c.data.datasets[1].backgroundColor = p.expenseBar;
            c.data.datasets[1].borderColor = p.expenseBorder;
            c.data.datasets[2].borderColor = p.savingsLine;
            c.data.datasets[2].backgroundColor = p.savingsFill;
            c.data.datasets[2].pointBackgroundColor = p.savingsLine;
            c.data.datasets[2].pointBorderColor = p.pointBorder;
            c.options.plugins.legend.labels.color = p.text;
            Object.assign(c.options.plugins.tooltip, baseTooltipOptions(p));
            c.options.scales.x.ticks.color = p.muted;
            c.options.scales.y.ticks.color = p.muted;
            c.options.scales.y.grid.color = p.grid;
            c.update("none");
        }

        if (chartInstances.forecast) {
            const c = chartInstances.forecast;
            const barColors = [p.forecastActual, p.forecastProjected, p.forecastAvg];
            c.data.datasets[0].backgroundColor = c.data.datasets[0].data.map(
                (_, i) => barColors[i % barColors.length]
            );
            Object.assign(c.options.plugins.tooltip, baseTooltipOptions(p));
            c.options.scales.x.ticks.color = p.text;
            c.options.scales.y.ticks.color = p.muted;
            c.options.scales.y.grid.color = p.grid;
            c.update("none");
        }

        if (chartInstances.healthRadar) {
            const c = chartInstances.healthRadar;
            c.data.datasets[0].borderColor = p.radarStroke;
            c.data.datasets[0].backgroundColor = p.radarFill;
            c.data.datasets[0].pointBackgroundColor = p.radarStroke;
            c.data.datasets[0].pointBorderColor = p.pointBorder;
            Object.assign(c.options.plugins.tooltip, baseTooltipOptions(p));
            c.options.scales.r.ticks.color = p.muted;
            c.options.scales.r.ticks.backdropColor = p.radarTickBackdrop;
            c.options.scales.r.grid.color = p.grid;
            c.options.scales.r.angleLines.color = p.angleLine;
            c.options.scales.r.pointLabels.color = p.text;
            c.update("none");
        }
    };

    // Initial render
    const initialPalette = getThemePalette();
    buildCashflowChart(initialPalette);
    buildForecastChart(initialPalette);
    buildHealthRadarChart(initialPalette);

    // React to theme toggles from futuristic.js OR direct data-theme attribute mutations
    if (window.PETTheme && typeof window.PETTheme.onChange === "function") {
        window.PETTheme.onChange(applyThemeToCharts);
    }

    if ("MutationObserver" in window) {
        const themeObserver = new MutationObserver((mutations) => {
            for (const m of mutations) {
                if (m.attributeName === "data-theme") {
                    applyThemeToCharts();
                    break;
                }
            }
        });
        themeObserver.observe(document.documentElement, {
            attributes: true,
            attributeFilter: ["data-theme"],
        });
    }
});
