# PERSONAL EXPENSE TRACKER: DESIGN AND DEPLOYMENT USING DOCKER AND GITHUB ACTIONS CI/CD PIPELINE

## A DevOps Mini Project Report (v2.0 — FinPulse Suite)

> **Academic Reference Note:** Replace bracketed placeholders (`[Student Name]`, `[USN / Roll Number]`, `[Institution Name]`, `[Guide Name]`, `[Academic Year]`) with your official institutional details before final PDF export.

---

## Preliminary Pages

### 1. Cover Page
- **Title:** Personal Expense Tracker: Design and Deployment Using Docker and GitHub Actions CI/CD Pipeline
- **Subtitle:** Full-Stack Financial Management Platform (v2.0 — FinPulse Suite) with Containerization, Automated Testing, CI/CD, and Prometheus/Grafana Observability
- **Degree:** Bachelor of Engineering / Bachelor of Technology in Computer Science and Engineering
- **Course:** DevOps Mini Project
- **Submitted by:** `[Student Name]` (`[USN / Roll Number]`)
- **Under the Guidance of:** `[Faculty Guide Name]`, `[Designation]`
- **Department:** Department of Computer Science and Engineering
- **Institution:** `[Institution Name]`
- **Academic Year:** `[Academic Year]`

### 2. Certificate
This is to certify that the DevOps Mini Project report entitled **"Personal Expense Tracker: Design and Deployment Using Docker and GitHub Actions CI/CD Pipeline"** is a bona fide work carried out by **`[Student Name]`** (`[USN]`) in partial fulfillment of the requirements for the degree of Bachelor of Engineering in Computer Science and Engineering at **`[Institution Name]`** during **`[Academic Year]`**.

| Signature of Guide | Signature of HOD | External Examiner |
| --- | --- | --- |
| `[Guide Name]` | `[HOD Name]` | `[Examiner Name]` |

### 3. Acknowledgement
I express my sincere gratitude to `[Institution Name]`, the Department of Computer Science and Engineering, and my project guide `[Guide Name]` for their guidance and encouragement throughout the design, implementation, testing, containerization, and documentation of this project. I also thank the open-source communities behind Python, Flask, MySQL, Bootstrap, Chart.js, Docker, GitHub Actions, Prometheus, and Grafana.

### 4. Abstract
Modern personal finance demands structured tracking, predictive insight, strong security, and reliable deployment. This project presents **Personal Expense Tracker v2.0 (FinPulse Suite)**, a full-stack web application built with **Python (Flask)**, **MySQL 8.0 (`InnoDB`)**, **Bootstrap 5.3**, and **Chart.js 4**, engineered end-to-end with **DevOps** practices: Git branching workflows (`main`, `develop`, `feature/*`), **Docker Compose** multi-container orchestration with persistent volumes and health checks, **GitHub Actions CI/CD** (chained `ci.yml` → `cd.yml` with real MySQL 8.0 service testing and GHCR publishing), and **Prometheus + Grafana** observability.

The system exposes **43 routes across 12 modular Flask Blueprints** backed by **7 normalized relational tables**: user authentication & timed password reset, dashboard KPIs, validated expense CRUD across 9 categories, filtered/paginated history, 5 interactive analytics charts, **Smart Budgets** with run-rate alerts, **Income & Cash Flow** with savings rate, **Recurring Bills** with one-click auto-posting, **Savings Goals** with inline contributions, an **AI Financial Intelligence Engine** (0–100 Health Score, blended forecast, z-score/IQR anomaly detection, category momentum, actionable tips), **CSV/JSON export & bulk import**, **printable A4 statements**, **Cyber-Slate Dark Mode**, a **`Ctrl+K` Command Palette**, and a **Security & Activity Audit Timeline**. Verification executed **30 automated `pytest` tests** (100% passing, **83% coverage**) and zero-issue **`flake8`** linting.

### 5. Table of Contents
- Preliminary Pages (Cover Page, Certificate, Acknowledgement, Abstract, Table of Contents, List of Figures, List of Tables)
- Chapter 1 — Introduction
- Chapter 2 — Literature Review and Background Study
- Chapter 3 — Problem Definition, Objectives and Methodology
- Chapter 4 — Work Carried Out
- Chapter 5 — Results and Discussion (with 12 Genuine Application Screenshots)
- Chapter 6 — Conclusions and Scope for Future Work
- Chapter 7 — References
- Chapter 8 — Appendix / Annexure

### 6. List of Figures
*(Mermaid sources maintained in [`docs/diagrams/diagrams.md`](../diagrams/diagrams.md).)*
- **Figure 1:** Overall System Architecture
- **Figure 2:** User Workflow
- **Figure 3:** Entity Relationship Diagram (ERD)
- **Figure 4:** Database Architecture
- **Figure 5:** CRUD Operations Workflow
- **Figure 6:** Authentication Workflow
- **Figure 7:** DevOps Lifecycle
- **Figure 8:** Technology Stack
- **Figure 9:** Docker Deployment Architecture
- **Figure 10:** End-to-End CI/CD Pipeline Architecture (`Developer → Git Push → GitHub → Actions → Build → Test → Docker → Deploy`)
- **Figure 10b:** Detailed GitHub Actions CI/CD Workflow (`ci.yml` → `cd.yml`)
- **Figure 11:** Application Deployment Workflow
- **Figure 12:** Future Enhancement Roadmap

### 7. List of Tables
- **Table 1:** Comparison of Existing and Proposed Systems
- **Table 2:** Development Tools and Technologies
- **Table 3:** Software and Hardware Requirements
- **Table 4:** Application Modules and Blueprint Mapping (12 Blueprints, 43 Routes)
- **Table 5:** Database Dictionary (All 7 Tables)
- **Table 6:** Automated Test Suite & Quality Verification Record (30 Tests)
- **Table 7:** Security Risks and Implemented Mitigations
- **Table 8:** Phase 1–13 Completion & Traceability Matrix

---

## Chapter 1 — Introduction

### 1.1 Introduction
The **Personal Expense Tracker (v2.0 — FinPulse Suite)** is a secure, containerized, full-stack financial management application paired with an automated **GitHub Actions CI/CD pipeline** and **Prometheus/Grafana observability**. It serves both as an everyday personal finance tool and as a complete, verifiable DevOps mini-project demonstrating modern software delivery from source control to container orchestration and continuous deployment.

### 1.2 Background of the Study
With digital payments and recurring subscriptions proliferating, individuals struggle to track micro-transactions, enforce budgets, measure true savings rates, and spot anomalous spending. Simultaneously, software teams rely on **DevOps** automation—containerization, automated testing, and continuous integration/deployment—to eliminate manual errors and "works on my machine" failures.

### 1.3 Need for the Project
Manual notebooks and spreadsheets lack authentication, CSRF defense, relational constraints, anomaly detection, and deployment repeatability. Commercial apps often lock insights behind paywalls or require linking sensitive bank credentials. A self-hostable, open-architecture, CI/CD-verified web app addresses both gaps.

### 1.4 Problem Statement
To build a private, multi-user personal finance platform capable of tracking expenses, income, budgets, recurring bills, goals, and predictive analytics—while proving reproducible delivery using Git branching, Docker Compose, automated `pytest` suites against MySQL 8.0, GitHub Actions CI/CD, and runtime monitoring.

### 1.5 Aim & 1.6 Objectives
1. Implement hardened authentication (registration, salted hashing, session rotation, timed email reset tokens, audit logging).
2. Design a normalized **7-table MySQL 8.0 (`InnoDB`)** schema enforcing foreign keys, `DECIMAL(12,2)` precision, `CHECK` constraints, and composite indexes.
3. Deliver complete CRUD, filtering, pagination, CSV/JSON export & import, and printable monthly statements.
4. Build the **v2.0 FinPulse Suite**: Smart Budgets, Income & Cash Flow, Recurring Bills Auto-Post, Savings Goals, and pure-Python AI Insights.
5. Package the stack with **Docker Compose** (persistent volume, internal bridge network, health checks, startup retry) plus an optional **Prometheus + Grafana** monitoring overlay.
6. Automate code quality, testing, Docker builds, GHCR publishing, and secret-gated CD via **GitHub Actions** (`ci.yml` + `cd.yml`).

### 1.7 Scope & Responsible Use
In scope: multi-user finance management, statistical insights (zero external AI API keys required), Docker Compose, CI/CD workflows, and observability endpoints. Out of scope: live banking/UPI API integration, payment processing, and certified financial advice.

---

## Chapter 2 — Literature Review and Background Study

### 2.1 Existing Expense Tracking Approaches
Paper ledgers, spreadsheet templates, and commercial SaaS apps offer trade-offs between privacy, automation, and analytical depth.

### 2.2 Web Technologies, Flask & MySQL
**Flask 3.1** (Application Factory + 12 Blueprints) paired with **PyMySQL** and **MySQL 8.0 (`InnoDB`)** provides explicit SQL control, exact `DECIMAL(12,2)` arithmetic, and clean testability. **Bootstrap 5.3** and **Chart.js 4** power a responsive light/dark UI with interactive charts.

### 2.3 DevOps, Docker, CI/CD & Observability
- **Git & GitHub:** Feature-branching workflow (`main`, `develop`, `feature/*`).
- **Docker & Compose:** Immutable runtime packaging (`python:3.12-slim` + non-root `Gunicorn`) orchestrated with MySQL 8.0.
- **GitHub Actions:** Automated fail-fast pipelines (`ci.yml`) chained to conditional deployment (`cd.yml`).
- **Prometheus & Grafana:** Pull-based metrics scraping from `/metrics` for uptime, database availability, and HTTP request volume.

**Table 1: Comparison of Existing and Proposed Systems**

| Feature / Criterion | Manual / Notebook | Spreadsheets | Proposed v2.0 FinPulse |
| --- | --- | --- | --- |
| Auth, Hashing & User Isolation | None | Weak | Werkzeug + CSRF + `user_id` IDOR defense |
| Budgets, Income, Recurring, Goals | Manual | Complex formulas | Full relational CRUD + Auto-Post scheduler |
| Predictive Insights & Anomalies | None | None | Pure-Python Health Score, Forecast & Z-Score |
| Export / Import / Print Report | Manual | Basic | Sanitized CSV/JSON, bulk import, A4 print |
| Dark Mode & Command Palette | N/A | N/A | Cyber-Slate Dark Mode + `Ctrl+K` launcher |
| Docker + CI/CD + Prometheus | N/A | N/A | Compose + Actions CI/CD + `/metrics` stack |

---

## Chapter 3 — Problem Definition, Objectives and Methodology

An iterative **13-phase engineering methodology** was executed using parallel modular development (separating Models/Services, Routes/Observability, UI/JS, and Templates/Monitoring).

**Table 2: Development Tools and Technologies**

| Layer | Technologies |
| --- | --- |
| Frontend | HTML5, CSS3 (Cyber-Slate Dark/Light), JS ES6, Bootstrap 5.3.3, Bootstrap Icons 1.11.3, Chart.js 4.4.7 |
| Backend | Python 3.12 (Docker) / 3.13 (Host), Flask 3.1.0, Flask-WTF 1.2.2, Flask-Mail 0.10.0, Gunicorn 23.0.0 |
| Security | Werkzeug 3.1.3, itsdangerous 2.2.0, CSRFProtect, Parameterized SQL, Formula-injection sanitization |
| Database | MySQL 8.0 (`InnoDB`, `utf8mb4`), PyMySQL 1.1.1, cryptography 44.0.1 |
| Testing & Lint | pytest 8.3.4, pytest-cov 6.0.0, flake8 7.1.1 |
| DevOps & Ops | Git, GitHub, Docker, Docker Compose, GitHub Actions, Render Blueprint (`render.yaml`), Prometheus, Grafana |

**Table 3: Software and Hardware Requirements**

| Category | Minimum | Recommended |
| --- | --- | --- |
| CPU / RAM / Storage | Dual-core, 4 GB RAM, 2 GB disk | Quad-core, 8 GB+ RAM, 5 GB+ SSD |
| OS & Tooling | Windows 10/11, Python 3.11+, Git, VS Code | Windows 11 w/ WSL2 + Docker Desktop |

---

## Chapter 4 — Work Carried Out

### 4.1 System Architecture & Blueprints
**Table 4: Application Modules and Blueprint Mapping (12 Blueprints, 43 Routes)**

| Blueprint | Key Routes | Responsibility |
| --- | --- | --- |
| `main_bp` | `/`, `/profile`, `/profile/change-password` | Landing, profile, lifetime stats, password change, Audit Timeline |
| `auth_bp` | `/register`, `/login`, `/logout`, `/forgot-password`, `/reset-password/<token>` | Auth, hashing, session rotation, timed reset tokens |
| `dashboard_bp` | `/dashboard` | Live KPI cards, monthly/category charts, recent ledger |
| `expense_bp` | `/expenses/add`, `/expenses/history`, `/expenses/<id>/edit`, `/expenses/<id>/delete` | Validated CRUD, filter, search, sort, pagination |
| `transfer_bp` | `/expenses/export/csv`, `/expenses/export/json`, `/expenses/import`, `/expenses/report` | Sanitized CSV/JSON export, bulk CSV import, A4 print statement |
| `analytics_bp` | `/analytics`, `/analytics/api/summary` | 5 interactive MySQL-aggregated Chart.js charts |
| `budget_bp` | `/budgets`, `/budgets/<id>/delete` | Monthly caps, threshold alerts, run-rate projection, safe daily allowance |
| `income_bp` | `/income`, `/income/<id>/delete` | Income streams, Net Cash Flow, Savings Rate % |
| `recurring_bp` | `/recurring`, `/recurring/<id>/process`, `/recurring/process-all`, `/toggle`, `/delete` | Scheduled bills with month-end/Feb-29 clamping & auto-posting |
| `goal_bp` | `/goals`, `/goals/<id>/contribute`, `/goals/<id>/delete` | Savings targets, milestone badges, inline contributions |
| `insights_bp` | `/insights`, `/insights/api/intelligence` | Health Score (0–100), forecast, z-score/IQR anomalies, momentum, tips |
| `ops_bp` | `/health/live`, `/health/ready`, `/metrics`, `/api/v2/overview` | K8s-style probes, Prometheus exposition metrics, v2 summary API |

### 4.2 Database Dictionary (7 Normalized Tables in `database/schema.sql`)

**Table 5: Database Dictionary Summary**

| Table | Engine / Charset | Primary & Foreign Keys | Key Constraints & Indexes |
| --- | --- | --- | --- |
| `users` | `InnoDB` / `utf8mb4` | PK: `id` | `UNIQUE(email)`, `UNIQUE(username)` |
| `transactions` | `InnoDB` / `utf8mb4` | PK: `id`, FK: `user_id -> users.id` | `CHECK(amount > 0)`, `CHECK(category IN 9 presets)`, 3 composite indexes |
| `budgets` | `InnoDB` / `utf8mb4` | PK: `id`, FK: `user_id -> users.id` | `UNIQUE(user_id, category)`, `CHECK(monthly_limit > 0)`, `CHECK(alert_threshold 10..100)` |
| `income` | `InnoDB` / `utf8mb4` | PK: `id`, FK: `user_id -> users.id` | `CHECK(amount > 0)`, `CHECK(source IN 6 sources)`, `idx_income_user_date` |
| `recurring_expenses` | `InnoDB` / `utf8mb4` | PK: `id`, FK: `user_id -> users.id` | `CHECK(amount > 0)`, `CHECK(frequency IN 4 values)`, `idx_recurring_user_due` |
| `goals` | `InnoDB` / `utf8mb4` | PK: `id`, FK: `user_id -> users.id` | `CHECK(target_amount > 0)`, `CHECK(current_amount >= 0)`, `idx_goals_user_target` |
| `audit_logs` | `InnoDB` / `utf8mb4` | PK: `id`, FK: `user_id -> users.id` | `idx_audit_user_created` |

### 4.3 Git Branching, Docker, CI/CD & Observability
- **Git Branching:** Structured `main` ← `develop` ← `feature/*` merge history (`--no-ff`) verified in `git log --graph`.
- **Docker Compose:** `Dockerfile` (`python:3.12-slim`, non-root `appuser`, Gunicorn) + `docker-compose.yml` (MySQL 8.0, `mysql_data` volume, `expense_net` bridge network, health check, `wait_for_db()` startup retry).
- **Observability Overlay:** `docker-compose.monitoring.yml` + `monitoring/prometheus.yml` scrapes `web:5000/metrics` every 15s and launches **Prometheus (`:9090`)** and **Grafana (`:3000`)**.
- **CI/CD Pipelines:**
  - `.github/workflows/ci.yml`: Push/PR → `flake8` → `mysql:8.0` service initialized from `schema.sql` → `pytest` (JUnit & coverage artifacts) → route check → Compose check → Docker build + `/health` smoke test → GHCR publish on `main`.
  - `.github/workflows/cd.yml`: Triggered via `workflow_run` **only after CI passes on `main`**; supports Render (`render.yaml` + `RENDER_DEPLOY_HOOK_URL`) or SSH Docker Compose secrets, logging a safe notice when unconfigured.

---

## Chapter 5 — Results and Discussion

### 5.1 Application Outputs and Genuine Screenshots
All screenshots below were captured live from the running v2.0 FinPulse application using headless Microsoft Edge (`1440px` desktop viewport):

#### Figure S1 — Public Landing Page (`/`)
![Landing Page](screenshots/01_landing.png)

#### Figure S2 — Sign In Page (`/login`)
![Login Page](screenshots/02_login.png)

#### Figure S3 — Registration Page (`/register`)
![Register Page](screenshots/03_register.png)

#### Figure S4 — Financial Dashboard (`/dashboard`)
![Financial Dashboard](screenshots/04_dashboard.png)

#### Figure S5 — Expense History with Filters & Data Tools (`/expenses/history`)
![Expense History](screenshots/05_history.png)

#### Figure S6 — Smart Budgets & Run-Rate Alerts (`/budgets`)
![Smart Budgets](screenshots/06_budgets.png)

#### Figure S7 — Income & Net Cash Flow (`/income`)
![Income and Cash Flow](screenshots/07_income.png)

#### Figure S8 — Recurring Bills & Auto-Post Scheduler (`/recurring`)
![Recurring Bills](screenshots/08_recurring.png)

#### Figure S9 — Savings Goals & Milestone Tracker (`/goals`)
![Savings Goals](screenshots/09_goals.png)

#### Figure S10 — AI Financial Intelligence Center (`/insights`)
![AI Financial Intelligence](screenshots/10_insights.png)

#### Figure S11 — Interactive Expense Analytics (`/analytics`)
![Expense Analytics](screenshots/11_analytics.png)

#### Figure S12 — User Profile & Security Audit Timeline (`/profile`)
![Profile and Audit Timeline](screenshots/12_profile.png)

### 5.2 Bugs Discovered & Resolved During Visual + Automated Verification
1. `ExpenseForm.amount`: Replaced `DataRequired` with `InputRequired` so `Decimal("0")` triggers the explicit positive-amount error.
2. `transfer_routes.import_csv`: Aligned upload field name (`csv_file` / `file`) and `import_result` template context.
3. `budgets/index.html`, `income/index.html`, `recurring/index.html`: Aligned context keys (`statuses`, `month_expense`, `net_savings`, `due_count`, `monthly_commitment`).
4. `insights/index.html` + `insights.js`: Mapped exact `intelligence_service.py` forecast keys (`spend_so_far`, `blended_forecast`, `weighted_avg_3m`) and `budget_adherence` axis on the Health Radar polygon.
5. `intelligence_service.py`: Replaced hardcoded `$` in recommendation messages with dynamic `_cur()` reading `CURRENCY_SYMBOL` (`₹`).

### 5.3 Testing and Verification Record

**Table 6: Automated Test Suite & Quality Verification Record**

| Verification Check | Command | Actual Result |
| --- | --- | --- |
| Flake8 Linting | `.\.venv\Scripts\flake8.exe app config.py run.py tests` | `PASS` (exit code `0`, 0 issues) |
| Flask Route Registration | `python -c "from app import create_app; ..."` | `PASS` (**43 routes** across 12 Blueprints) |
| Pytest Suite (v1.0 + v2.0 + IDOR) | `$env:TEST_DB_BACKEND="sqlite"; pytest -v` | `PASS` (**30 passed in 22.01s**, 83% coverage) |
| Docker Compose Validation | `docker compose config --quiet` | `PASS` (exit code `0`) |
| Monitoring YAML Validation | `yaml.safe_load()` on `prometheus.yml` & monitoring compose | `PASS` |
| PowerShell Verify Script | AST parse of `scripts/verify_docker.ps1` | `PASS` (`PS1_SYNTAX=OK`) |
| Live Local Server Smoke Test | `/`, `/health/live`, `/health/ready`, `/metrics` | `PASS` (`HTTP 200`, `db_up=1`, `v2.0.0`) |
| Live Docker Desktop Build | `docker compose up --build -d` | *Requires starting Docker Desktop daemon locally* |
| GitHub Actions Cloud Run | Push to GitHub remote (`ci.yml` + `cd.yml`) | *Configured — triggers on push/PR to GitHub* |

### 5.4 Security Risks and Implemented Mitigations

**Table 7: Security Risks and Mitigations**

| Security Risk | Mitigation |
| --- | --- |
| Password Compromise | `Werkzeug` salted password hashing |
| SQL Injection | 100% parameterized `%s` queries + allow-listed `ORDER BY` |
| CSRF | Global `Flask-WTF` `CSRFProtect` on all POST forms |
| Cross-User IDOR (All 7 tables) | Every query scopes by `user_id`; verified by `test_strict_user_data_isolation_idor_prevention` & `test_v2_cross_user_idor_isolation` |
| CSV Formula Injection | Export neutralizes leading `=`, `+`, `-`, `@` cells |
| Secret Leakage | `.env` and `*.db` gitignored; `.env.example` committed |
| Session Fixation / Open Redirect | `session.clear()` on login + `HttpOnly`, `SameSite=Lax` + safe local redirect checks |

---

## Chapter 6 — Conclusions and Scope for Future Work

### 6.1 Conclusion
The **Personal Expense Tracker v2.0 (FinPulse Suite)** delivers a polished, secure, futuristic, multi-user financial platform backed by a real relational database design, **30 passing automated tests**, **12 genuine live screenshots**, Docker Compose orchestration, Prometheus/Grafana observability, and chained GitHub Actions CI/CD pipelines.

### 6.2 Phase 1–13 Completion & Traceability Matrix

**Table 8: Phase Completion Matrix**

| Phase | Deliverable | Status |
| --- | --- | --- |
| Phase 1 | Architecture, ER diagram, folder structure, execution plan | Completed |
| Phase 2 | Environment setup, Git init, `.venv`, configs, `.env.example` | Completed |
| Phase 3 | MySQL 8.0 schema (`database/schema.sql`, 7 tables) & DB retry helper | Completed |
| Phase 4 | Flask app factory, 12 Blueprints (43 routes), error handlers | Completed |
| Phase 5 | Authentication, hashing, session security, timed reset tokens, audit logs | Completed |
| Phase 6 | Expense CRUD, filters, search, sort, pagination, CSV/JSON export & import | Completed |
| Phase 7 | Dashboard KPIs, 5 analytics charts & AI Financial Intelligence Engine | Completed |
| Phase 8 | Cyber-Slate Dark/Light UI, `Ctrl+K` Command Palette, Smart Budgets, Income, Recurring, Goals | Completed |
| Phase 9 | Automated `pytest` suite (**30 passed**), visual QA bug fixes, IDOR checks | Completed |
| Phase 10 | `Dockerfile`, `docker-compose.yml`, `docker-compose.monitoring.yml` (Prometheus + Grafana) | Completed *(Compose validated; daemon start required for runtime)* |
| Phase 11 | GitHub Actions `ci.yml` + `cd.yml` + `render.yaml` | Completed *(executes on GitHub push)* |
| Phase 12 | `README.md`, `DEVOPS_GUIDE.md`, `V2_ARCHITECTURE.md`, `verify_docker.ps1` | Completed |
| Phase 13 | 13 Mermaid diagrams, 12 genuine live screenshots & v2.0 Academic Report | Completed *(institutional placeholders ready to fill)* |

### 6.3 Future Enhancements
- Alembic database schema migrations.
- Receipt OCR upload and multi-currency exchange-rate API.
- Automated TLS reverse proxy (Caddy/Nginx) and Trivy container vulnerability scanning in CI.
- Live cloud hosting deployment (Render Blueprint) with custom domain and managed MySQL 8.0.

---

## Chapter 7 — References

1. Flask Documentation: https://flask.palletsprojects.com/
2. Python 3 Documentation: https://docs.python.org/3/
3. MySQL 8.0 Reference Manual: https://dev.mysql.com/doc/refman/8.0/en/
4. PyMySQL Documentation: https://pymysql.readthedocs.io/
5. Flask-WTF Documentation: https://flask-wtf.readthedocs.io/
6. Flask-Mail & Werkzeug Security: https://werkzeug.palletsprojects.com/
7. Bootstrap 5.3 & Icons: https://getbootstrap.com/docs/5.3/
8. Chart.js v4 Documentation: https://www.chartjs.org/docs/latest/
9. Docker & Docker Compose: https://docs.docker.com/compose/
10. GitHub Actions Documentation: https://docs.github.com/en/actions
11. Prometheus Documentation: https://prometheus.io/docs/
12. Grafana Documentation: https://grafana.com/docs/
13. pytest Documentation: https://docs.pytest.org/

---

## Chapter 8 — Appendix / Annexure

- **Key Files:** [`database/schema.sql`](../../database/schema.sql), [`app/__init__.py`](../../app/__init__.py), [`app/services/intelligence_service.py`](../../app/services/intelligence_service.py), [`Dockerfile`](../../Dockerfile), [`docker-compose.yml`](../../docker-compose.yml), [`docker-compose.monitoring.yml`](../../docker-compose.monitoring.yml), [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml), [`.github/workflows/cd.yml`](../../.github/workflows/cd.yml), [`render.yaml`](../../render.yaml)
- **Step-by-Step Windows / PowerShell Guide (incl. Failing CI Demo):** [`docs/DEVOPS_GUIDE.md`](../DEVOPS_GUIDE.md)
- **Complete Technical Diagrams:** [`docs/diagrams/diagrams.md`](../diagrams/diagrams.md)
- **Quick Commands:**
  ```powershell
  # Docker + Monitoring Stack
  docker compose -f docker-compose.yml -f docker-compose.monitoring.yml up --build -d
  .\scripts\verify_docker.ps1 -VerifyPersistence

  # Local Zero-Setup Preview (create your own account)
  .\.venv\Scripts\python.exe scripts\run_local_preview.py

  # Lint & Tests
  .\.venv\Scripts\flake8.exe app config.py run.py tests
  $env:TEST_DB_BACKEND="sqlite"; .\.venv\Scripts\pytest.exe -v
  ```
