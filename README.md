# Personal Expense Tracker: Design and Deployment Using Docker and GitHub Actions CI/CD Pipeline

A production-style, full-stack, multi-user **Personal Expense Tracker (v3.0)** built with **Python (Flask)**, **MySQL 8.0 (`InnoDB`)**, **Bootstrap 5**, **Chart.js**, **Docker & Docker Compose**, **Prometheus + Grafana**, and **GitHub Actions CI/CD**.

---

## Core, v2.0 & v3.0 Features

### Expense Tracking & Authentication
- **User Authentication & Security:** Registration (duplicate email/username checks, password rules, `Werkzeug` salted hashing), hardened sessions (`HttpOnly`, `SameSite=Lax`, session rotation, CSRF protection), timed password reset tokens (`itsdangerous` + `Flask-Mail`), backslash-safe redirect guards, and strict `user_id` ownership isolation across all tables.
- **Financial Dashboard:** Live KPI cards (monthly spend, yearly spend, total transactions, top category), recent transactions table, monthly overview bar chart, and category breakdown doughnut chart.
- **Expense Management (CRUD):** Validated expenses across 9 categories, full history with month/year/category filters, description search, safe allow-listed sorting, filtered totals, and pagination.
- **Interactive Expense Analytics:** 5 live Chart.js visualizations powered by `/analytics/api/summary` (category pie, monthly bar, year-over-year comparison, daily line, category comparison).

### Fintech & Intelligence Suite (v2.0 + v3.0)
- **Smart Budgets (`/budgets`):** Per-category & overall monthly caps with animated progress bars (`healthy` / `warning` / `exceeded`), month-end run-rate projection, and safe daily allowance.
- **Income & Net Cash Flow (`/income`):** Track income streams (`Salary`, `Freelance`, `Investment`, `Gift`, `Refund`, `Other`), compute **Net Balance** and **Savings Rate (%)**, and visualize monthly cashflow.
- **Recurring Bills Scheduler (`/recurring`):** Manage `daily`/`weekly`/`monthly`/`yearly` bills with overdue/due-today badges, pause/resume toggles, safe month-end/leap-year date clamping, and one-click **Process Due Bills**.
- **Subscription Management (`/subscriptions`):** Track active/cancelled subscriptions (`weekly`/`monthly`/`quarterly`/`yearly`), normalized monthly & yearly costs, and upcoming renewals.
- **Lend & Borrow (`/lend-borrow`):** Record money lent or borrowed. Entries with the same name add up ("Kiran owes you ₹200"), with full or partial payback.
- **Bank Messages (`/bank-messages`):** Reads UPI and card payments from bank SMS, pasted in or sent by an Android phone through a secret link. Learns categories, skips repeats, and asks when unsure. Message text is never stored.
- **Savings Goals (`/goals`):** Goal cards with progress bars, remaining amounts, months left, required monthly savings, inline contributions, and milestone badges.
- **Shared Expenses / Split Groups (`/shared`):** Group creation, member linking, penny-balanced equal & custom splits, live net balances, greedy simplified debt settlements, and strict group-member authorization.
- **AI Financial Intelligence (`/insights` & `/insights/api/intelligence`):** Pure-Python statistical engine computing **Financial Health Score (0–100)**, **month-end spend forecast**, **anomaly detection (z-score / IQR)**, **category momentum alerts**, and **actionable recommendations**.
- **Finance Assistant (`/assistant`):** Authenticated zero-paid-API NLP bot answering monthly/yearly/category spend, comparisons, remaining budget, upcoming bills & renewals, savings, goals, and health score. Speak or type "I spent 200 on lunch" or "I lent Kiran 100" to add entries, with Undo.
- **Receipt Scanning (`/receipts/scan`):** Pillow-validated image upload (`8 MB` cap + bomb guards) with optional local Tesseract OCR (honest manual-review fallback when Tesseract binary is absent in container/host).
- **Notification Center (`/notifications`):** Deduplicated alerts for 75%/90%/100% budgets, recurring bills, upcoming & overdue subscriptions, goal milestones, and monthly summaries + live topbar unread badge.
- **Data Portability & Statements:** Filtered **CSV** (formula-injection sanitized), **Excel (`.xlsx`)**, **PDF (`.pdf`)**, **JSON Backup**, validated **CSV Bulk Import** (`/expenses/import`), and **A4 Printable Monthly Statement** (`/expenses/report`).
- **Advanced User Settings (`/settings`):** Profile editing, per-user **currency symbol**, **Cyber-Slate Dark/Light Theme**, notification preference toggles, personal JSON data archive export, and confirmed account deletion.
- **Security & Activity Audit Timeline:** Live account event log displayed on `/profile` (`audit_logs` table).

### DevOps, CI/CD & Observability
- **Docker & Compose:** Hardened non-root `python:3.12-slim` + **Gunicorn (`--workers 1 --threads 8`)** image orchestrated with **MySQL 8.0**, persistent `mysql_data` volume, `expense_net` bridge network, health checks, optional `DB_SSL_CA` TLS, and startup retry loop.
- **Observability Stack:** `/health/live`, `/health/ready`, Prometheus `/metrics` (optional `METRICS_TOKEN` bearer auth + 5s TTL DB probe cache + `version="3.0.0"`), plus optional **Prometheus (`:9090`) + Grafana (`:3000`)** overlay via `docker-compose.monitoring.yml`.
- **GitHub Actions CI/CD:** Chained [`ci.yml`](.github/workflows/ci.yml) (`flake8` → real `mysql:8.0` service + idempotent `001_v3_expansion.sql` and `002_lend_borrow.sql` migration tests → `pytest` w/ JUnit & coverage → Docker build + liveness/metrics smoke check → lowercase GHCR publish) and [`cd.yml`](.github/workflows/cd.yml) (Render Blueprint hook or SSH Docker Compose with retry health probe).

---

## Project Structure

```text
.
├── app/
│   ├── __init__.py              # App factory, 20 Blueprints (78 routes), security headers, metrics
│   ├── constants.py             # Categories, income sources, subscriptions, currencies, themes
│   ├── db.py                    # PyMySQL connection manager, DB_SSL_CA TLS, startup retry
│   ├── decorators.py            # @login_required, @guest_only, is_safe_redirect_target
│   ├── models/                  # Parameterized SQL repositories (15 MySQL tables)
│   ├── services/                # Auth, expense, analytics, intelligence, assistant, OCR, export
│   ├── forms/                   # Flask-WTF validation forms (core + fintech + v3)
│   ├── routes/                  # 21 modular Flask Blueprints (incl. /metrics & /api/v2/overview)
│   ├── templates/               # Responsive Jinja2 + Bootstrap 5.3 views (incl. print report)
│   └── static/                  # Cyber-Slate CSS, futuristic.js (Ctrl+K), Chart.js scripts, SVG logo
├── database/
│   ├── schema.sql               # MySQL 8.0 InnoDB schema (19 normalized tables)
│   └── migrations/              # Idempotent upgrades: 001_v3_expansion.sql, 002_lend_borrow.sql, 003_bank_messages.sql
├── monitoring/prometheus.yml    # Prometheus scrape config targeting web:5000/metrics
├── scripts/
│   ├── verify_docker.ps1        # PowerShell Docker Compose + DB + persistence checker
│   └── run_local_preview.py     # Zero-setup local SQLite preview launcher
├── tests/                       # 46 automated pytest checks (auth, CRUD, v2/v3, IDOR, CSRF, review)
├── docs/
│   ├── DEVOPS_GUIDE.md          # Windows/VS Code/PowerShell Git, Docker, CI failure demo & CD guide
│   ├── V2_ARCHITECTURE.md       # FinPulse architecture & API summary
│   ├── diagrams/diagrams.md     # 13 Mermaid architecture & CI/CD diagrams
│   └── report/                  # Academic Report + 12 live captured screenshots
├── .github/workflows/           # ci.yml (CI) & cd.yml (CD)
├── Dockerfile                   # Non-root Python 3.12-slim + Gunicorn
├── docker-compose.yml           # MySQL 8.0 + Flask orchestration
├── docker-compose.monitoring.yml# Optional Prometheus + Grafana stack
├── render.yaml                  # Render Docker hosting blueprint
├── config.py                    # Env-driven Dev/Test/Prod configs (APP_VERSION, MAX_CONTENT_LENGTH)
├── requirements.txt             # Runtime dependencies (incl. openpyxl, fpdf2, Pillow)
├── requirements-dev.txt         # Dev & CI dependencies
└── run.py                       # Production/local MySQL entry point
```

---

## Quick Start

### Option 1: Docker Compose (Recommended — Real MySQL 8.0)

```powershell
Copy-Item .env.example .env
notepad .env   # Required: strong SECRET_KEY, DB_PASSWORD, MYSQL_ROOT_PASSWORD
               # Public deployment: set METRICS_TOKEN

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

Open `http://127.0.0.1:5000` and create an account. Your data is kept in `local_preview.db`.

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
