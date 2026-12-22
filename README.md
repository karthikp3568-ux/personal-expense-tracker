# Personal Expense Tracker: Design and Deployment Using Docker and GitHub Actions CI/CD Pipeline

A production-style, full-stack, multi-user **Personal Expense Tracker (v2.0 — FinPulse Suite)** built with **Python (Flask)**, **MySQL 8.0 (`InnoDB`)**, **Bootstrap 5**, **Chart.js**, **Docker & Docker Compose**, **Prometheus + Grafana**, and **GitHub Actions CI/CD**.

---

## Core & v2.0 FinPulse Features

### Expense Tracking & Authentication
- **User Authentication & Security:** Registration (duplicate email/username checks, password rules, `Werkzeug` salted hashing), hardened sessions (`HttpOnly`, `SameSite=Lax`, session rotation, CSRF protection), timed password reset tokens (`itsdangerous` + `Flask-Mail`), and strict `user_id` ownership isolation across all routes (IDOR prevention).
- **Financial Dashboard:** Live KPI cards (monthly spend, yearly spend, total transactions, top category), recent transactions table, monthly overview bar chart, and category breakdown doughnut chart.
- **Expense Management (CRUD):** Validated expenses across 9 categories, full history with month/year/category filters, description search, safe allow-listed sorting, filtered totals, and pagination.
- **Interactive Expense Analytics:** 5 live Chart.js visualizations powered by `/analytics/api/summary` (category pie, monthly bar, year-over-year comparison, daily line, category comparison).

### v2.0 FinPulse Fintech Suite
- **Smart Budgets (`/budgets`):** Per-category & overall monthly caps with animated progress bars (`healthy` / `warning` / `exceeded`), month-end run-rate projection, and safe daily allowance.
- **Income & Net Cash Flow (`/income`):** Track income streams (`Salary`, `Freelance`, `Investment`, `Gift`, `Refund`, `Other`), compute **Net Balance** and **Savings Rate (%)**, and visualize monthly cashflow.
- **Recurring Bills Scheduler (`/recurring`):** Manage `daily`/`weekly`/`monthly`/`yearly` bills with due/overdue alerts, pause/resume toggles, safe month-end/leap-year date clamping, and one-click **Process Due Bills** creating real expense transactions.
- **Savings Goals (`/goals`):** Goal cards with progress bars, remaining amounts, months left, required monthly savings, inline contributions, and milestone badges.
- **AI Financial Intelligence (`/insights` & `/insights/api/intelligence`):** Pure-Python statistical engine computing **Financial Health Score (0–100)**, **month-end spend forecast**, **anomaly detection (z-score / IQR)**, **category momentum alerts**, and **actionable recommendations**.
- **Data Portability & Statements:** Filtered **CSV Export** (formula-injection sanitized), **JSON Backup**, validated **CSV Bulk Import** (`/expenses/import`), and **A4 Printable Monthly Statement** (`/expenses/report`).
- **Futuristic UI & UX:** Optional **Cyber-Slate Dark Mode** toggle (flash-free persistence in `localStorage`), global **`Ctrl+K` Command Palette**, glassmorphism surfaces, animated counters, and mobile drawer sidebar.
- **Security & Activity Audit Timeline:** Live account event log displayed on `/profile` (`audit_logs` table).

### DevOps, CI/CD & Observability
- **Docker & Compose:** Hardened non-root `python:3.12-slim` + **Gunicorn** image orchestrated with **MySQL 8.0**, persistent `mysql_data` volume, `expense_net` bridge network, health checks, and startup retry loop.
- **Observability Stack:** `/health/live`, `/health/ready`, Prometheus `/metrics` endpoint, plus optional **Prometheus (`:9090`) + Grafana (`:3000`)** overlay via `docker-compose.monitoring.yml`.
- **GitHub Actions CI/CD:** Chained [`ci.yml`](.github/workflows/ci.yml) (`flake8` → real `mysql:8.0` service → `pytest` w/ JUnit & coverage → Docker build + `/health` smoke check → GHCR publish) and [`cd.yml`](.github/workflows/cd.yml) (Render Blueprint hook or SSH Docker Compose via GitHub Secrets).

---

## Project Structure

```text
.
├── app/
│   ├── __init__.py              # App factory, 12 Blueprints (43 routes), security headers, metrics
│   ├── constants.py             # Categories, income sources, goal icons, colors, sort allow-list
│   ├── db.py                    # PyMySQL connection manager, parameterized helpers, startup retry
│   ├── decorators.py            # @login_required & @guest_only guards
│   ├── models/                  # Parameterized SQL repositories (7 MySQL tables)
│   ├── services/                # Auth, expense, analytics, intelligence (AI) & export/import
│   ├── forms/                   # Flask-WTF validation forms (core + fintech)
│   ├── routes/                  # 12 modular Flask Blueprints (incl. /metrics & /api/v2/overview)
│   ├── templates/               # Responsive Jinja2 + Bootstrap 5.3 views (incl. print report)
│   └── static/                  # Cyber-Slate CSS, futuristic.js (Ctrl+K), Chart.js scripts, SVG logo
├── database/schema.sql          # MySQL 8.0 InnoDB schema (7 normalized tables)
├── monitoring/prometheus.yml    # Prometheus scrape config targeting web:5000/metrics
├── scripts/
│   ├── verify_docker.ps1        # PowerShell Docker Compose + DB + persistence checker
│   └── run_local_preview.py     # Zero-setup local SQLite preview launcher (demo/Demo1234)
├── tests/                       # 30 automated pytest checks (auth, CRUD, v2.0, IDOR, metrics)
├── docs/
│   ├── DEVOPS_GUIDE.md          # Windows/VS Code/PowerShell Git, Docker, CI failure demo & CD guide
│   ├── V2_ARCHITECTURE.md       # FinPulse v2.0 architecture & API summary
│   ├── diagrams/diagrams.md     # 13 Mermaid architecture & CI/CD diagrams
│   └── report/                  # Complete Academic Report + live captured screenshots
├── .github/workflows/           # ci.yml (CI) & cd.yml (CD)
├── Dockerfile                   # Non-root Python 3.12-slim + Gunicorn
├── docker-compose.yml           # MySQL 8.0 + Flask orchestration
├── docker-compose.monitoring.yml# Optional Prometheus + Grafana stack
├── render.yaml                  # Render Docker hosting blueprint
├── config.py                    # Environment-driven Dev / Test / Prod configs
├── requirements.txt             # Runtime dependencies
├── requirements-dev.txt         # Dev & CI dependencies
└── run.py                       # Production/local MySQL entry point
```

---

## Quick Start

### Option 1: Docker Compose (Recommended — Real MySQL 8.0)

```powershell
Copy-Item .env.example .env
notepad .env   # Set strong SECRET_KEY, DB_PASSWORD, MYSQL_ROOT_PASSWORD

# App + MySQL 8.0
docker compose up --build -d

# App + MySQL 8.0 + Prometheus (:9090) + Grafana (:3000)
docker compose -f docker-compose.yml -f docker-compose.monitoring.yml up --build -d

# Automated verification script (health, DB tables, volume persistence)
.\scripts\verify_docker.ps1 -VerifyPersistence
```

### Option 2: Zero-Setup Local Preview (No Docker/MySQL Config Needed)

```powershell
.\.venv\Scripts\python.exe scripts\run_local_preview.py
```

Open `http://127.0.0.1:5000` and sign in with `demo` / `Demo1234` (persistent `local_preview.db` pre-seeded with realistic expenses, budgets, income, recurring bills, goals, and anomaly data).

### Option 3: Local Development Against MySQL 8.0

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env   # Set DB_HOST=127.0.0.1 and your MySQL credentials
mysql -u root -p < database/schema.sql
python run.py
```

---

## Testing & Code Quality

```powershell
# Linting
.\.venv\Scripts\flake8.exe app config.py run.py tests

# Automated tests against real MySQL 8.0 (used in GitHub Actions CI)
.\.venv\Scripts\pytest.exe -v --cov=app --cov-report=term-missing

# Offline test harness (no local MySQL required)
$env:TEST_DB_BACKEND="sqlite"
.\.venv\Scripts\pytest.exe -v --cov=app --cov-report=term-missing
```

---

## CI/CD Pipeline (GitHub Actions)

```text
Developer -> Git Push -> GitHub Repo -> GitHub Actions -> Build (deps + flake8) -> Automated Testing (Pytest + MySQL 8) -> Docker Image Build (/health smoke + GHCR) -> CD Deployment
```

- **[`.github/workflows/ci.yml`](.github/workflows/ci.yml):** Linting, MySQL 8.0 service container, pytest with JUnit/coverage artifact upload, Docker build + `/health` smoke check, conditional GHCR push on `main`.
- **[`.github/workflows/cd.yml`](.github/workflows/cd.yml):** Triggered via `workflow_run` **only after CI passes on `main`**. Deploys via `RENDER_DEPLOY_HOOK_URL` (Render) or SSH Docker Compose secrets, or logs a safe dry-run notice if unconfigured.

See **[`docs/DEVOPS_GUIDE.md`](docs/DEVOPS_GUIDE.md)** for full Windows/PowerShell walkthroughs including branch workflows, proving database persistence, and running a genuine **failed CI demo**.

---

## License

Developed for academic coursework (Computer Science and Engineering — DevOps Mini Project).
