# FinPulse v2.0 Architecture & Feature Matrix

This document summarizes the v2.0 **FinPulse** upgrade to the Personal Expense Tracker, including the new personal finance modules, AI Financial Intelligence Center, JSON API surface, and optional Prometheus + Grafana observability stack.

## System Architecture

```mermaid
flowchart LR
    User["User Browser"] -->|HTTPS / HTTP :5000| Web["Flask Web App (web:5000)"]

    subgraph Core["FinPulse v2.0 Application"]
        Web --> Auth["Auth & Profile Blueprint"]
        Web --> Dash["Dashboard & Analytics"]
        Web --> Exp["Expenses, CSV Import & Reports"]
        Web --> Bud["Smart Budgets"]
        Web --> Inc["Income & Cash Flow"]
        Web --> Rec["Recurring Bills Scheduler"]
        Web --> Goals["Savings Goals"]
        Web --> AI["AI Financial Intelligence"]
        Web --> Metrics["/metrics (Prometheus Exporter)"]
        Web --> Health["/health (Readiness Probe)"]
    end

    Core -->|SQL / Connection Pool| DB[("MySQL 8.0 (db:3306)")]

    subgraph Obs["Optional Monitoring Overlay (docker-compose.monitoring.yml)"]
        Prom["Prometheus (:9090)"] -->|Scrape every 15s| Metrics
        Graf["Grafana (:3000)"] -->|PromQL Queries| Prom
    end
```

## Feature Matrix

| Module | Route / Blueprint | Template | Key Capabilities |
| :--- | :--- | :--- | :--- |
| **Smart Budgets** | `/budgets` (`budgets.*`) | `app/templates/budgets/index.html` | Overall & per-category monthly caps, alert threshold %, healthy/warning/exceeded status pills, month-end spend projection, safe daily allowance, CSRF-protected CRUD. |
| **Income & Cash Flow** | `/income` (`income.*`) | `app/templates/income/index.html` | Monthly income vs. expenses KPIs, net cash flow, savings rate %, multi-source income ledger (Salary, Freelance, Investment, Gift, Refund, Other). |
| **Recurring Bills** | `/recurring` (`recurring.*`) | `app/templates/recurring/index.html` | Daily/weekly/monthly/yearly rules, overdue/due-today badges, Pause/Resume toggle, single **Post Now**, and bulk **Process All Due Bills** auto-poster. |
| **Savings Goals** | `/goals` (`goals.*`) | `app/templates/goals/index.html` | Target date, icon & accent color customization, progress bar, milestone badges, remaining/months-left/required-monthly math, inline **Contribute** form. |
| **AI Insights Center** | `/insights` (`insights.*`) | `app/templates/insights/index.html` | Radial financial health score (0–100), 4 component bars + radar chart, month-end forecast & cash flow charts, recommendations, category momentum chips, anomaly detector, upcoming bills. |
| **CSV Bulk Import** | `/expenses/import` (`expenses.import_csv`) | `app/templates/expenses/import.html` | Drag-and-drop CSV upload, expected format guide, downloadable starter CSV template, imported/skipped summary with row-level error details. |
| **Monthly Statement** | `/expenses/report` (`expenses.report`) | `app/templates/expenses/report.html` | Month/year selector, print-friendly CSS (`@media print`, `.d-print-none`), income/expense/savings summary, category breakdown, full itemized ledger. |

## New API & Operational Endpoints

| Endpoint | Method | Purpose |
| :--- | :--- | :--- |
| `/health` | `GET` | Docker & CI readiness probe returning database connectivity status (`200` / `503`). |
| `/metrics` | `GET` | Prometheus scrape endpoint (`web:5000/metrics`, scraped every `15s`). |
| `/budgets/save` | `POST` | Create or update overall or category monthly budget limit and alert threshold. |
| `/budgets/<budget_id>/delete` | `POST` | Delete a budget rule (CSRF protected). |
| `/income/add` | `POST` | Record a new income entry. |
| `/income/<income_id>/delete` | `POST` | Remove an income entry (CSRF protected). |
| `/recurring/add` | `POST` | Create a new recurring bill rule. |
| `/recurring/process-all` | `POST` | Auto-post all currently due active recurring bills into expenses. |
| `/recurring/<bill_id>/process` | `POST` | Manually post a single recurring bill now. |
| `/recurring/<bill_id>/toggle` | `POST` | Pause or resume a recurring bill rule. |
| `/recurring/<bill_id>/delete` | `POST` | Delete a recurring bill rule. |
| `/goals/add` | `POST` | Create a new savings goal. |
| `/goals/<goal_id>/contribute` | `POST` | Add a contribution amount toward a goal. |
| `/goals/<goal_id>/delete` | `POST` | Delete a savings goal. |
| `/expenses/import` | `GET` / `POST` | Render CSV import page and process uploaded CSV files. |
| `/expenses/report` | `GET` | Render printable monthly financial statement for selected `month` and `year`. |
| `/insights` | `GET` | Render AI Financial Intelligence Center with hydrated `#insightsInitialData` JSON payload. |

## Running the Observability Stack

Start the core application together with Prometheus and Grafana using the Compose overlay:

```bash
docker compose -f docker-compose.yml -f docker-compose.monitoring.yml up -d
```

- **App**: `http://localhost:5000`
- **Prometheus**: `http://localhost:9090` (scrapes `web:5000/metrics` every `15s` via `monitoring/prometheus.yml`)
- **Grafana**: `http://localhost:3000` (default credentials configured via `GRAFANA_ADMIN_USER` / `GRAFANA_ADMIN_PASSWORD`)

Both monitoring services attach to the shared `expense_net` Docker bridge network so Prometheus can resolve `web:5000` directly by service name.
