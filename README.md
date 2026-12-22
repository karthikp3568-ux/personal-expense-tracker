# Personal Expense Tracker — DevOps Mini Project

A full-stack, multi-user **Personal Expense Tracker** web application built with **Python (Flask)**, **MySQL 8.0 (`InnoDB`)**, **Bootstrap 5**, **Chart.js**, **Docker & Docker Compose**, and **GitHub Actions CI/CD**.

---

## Features

- **User Authentication & Security**
  - Registration with duplicate email/username checks, password strength rules, and salted password hashing (`Werkzeug`).
  - Session-hardened login/logout (`HttpOnly`, `SameSite=Lax`, session rotation, CSRF-protected forms).
  - Forgot password & password reset using cryptographically signed, time-limited tokens (`itsdangerous` + `Flask-Mail`).
  - Protected routes (`@login_required`) and strict per-user data isolation (IDOR prevention).
- **Financial Dashboard**
  - Live MySQL-calculated KPIs: current month spend, current year spend, total transaction count, and highest spending category.
  - Recent transactions table with quick edit/delete actions.
  - Monthly overview bar chart and current-month category breakdown doughnut chart.
- **Expense Management (CRUD)**
  - Add expenses with server-side validation across 9 approved categories (`Miscellaneous`, `Food`, `Transportation`, `Groceries`, `Clothing`, `Household`, `Rent`, `Bills and Taxes`, `Vacations`).
  - Transaction history with **month**, **year**, **category** filters, **description search**, **sort by date/amount**, **filtered totals**, **record counts**, and **pagination**.
  - Ownership-verified editing and modal-confirmed deletion.
- **Interactive Expense Analytics**
  - Five live Chart.js charts backed by `/analytics/api/summary`:
    1. Category-wise pie chart
    2. Monthly expense bar chart
    3. Current year vs previous year comparison chart
    4. Daily expense line chart
    5. Category-wise spending comparison (year-over-year)
- **User Profile**
  - Account information, lifetime transaction statistics, password change, and safe logout.
- **DevOps & Automation**
  - Modular Flask architecture + standalone `database/schema.sql`.
  - Dockerized Flask (`Gunicorn`, non-root user) + MySQL 8.0 with persistent volume, health check, startup retry logic, and internal bridge network.
  - Automated `pytest` test suite & `flake8` linting.
  - GitHub Actions CI/CD pipeline (`.github/workflows/ci.yml`).

---

## Project Structure

```text
.
├── app/
│   ├── __init__.py              # Flask application factory, extensions, /health, error handlers
│   ├── constants.py             # Categories, icons, palette, safe SQL sort allow-list
│   ├── db.py                    # PyMySQL connection manager, parameterized helpers, startup retry
│   ├── decorators.py            # @login_required & @guest_only decorators
│   ├── models/                  # Parameterized SQL repositories (users, transactions)
│   ├── services/                # Auth, expense CRUD, dashboard & analytics services
│   ├── forms/                   # Flask-WTF validation forms
│   ├── routes/                  # Modular Flask Blueprints
│   ├── templates/               # Responsive Jinja2 + Bootstrap 5 templates
│   └── static/                  # Custom CSS, Chart.js scripts, brand SVG logo
├── database/
│   └── schema.sql               # MySQL 8 InnoDB schema, constraints & indexes
├── tests/                       # Automated pytest suite (auth, CRUD, analytics, security)
├── docs/
│   ├── diagrams/                # 12 Mermaid technical architecture diagrams
│   └── report/                  # Complete academic mini-project report
├── .github/workflows/ci.yml     # GitHub Actions CI/CD pipeline
├── Dockerfile                   # Non-root Python 3.12-slim + Gunicorn image
├── docker-compose.yml           # MySQL 8.0 + Flask orchestration
├── .env.example                 # Safe environment variable template
├── .flake8                      # Linting rules
├── config.py                    # Environment-driven configuration classes
├── requirements.txt             # Runtime Python dependencies
├── requirements-dev.txt         # Dev/testing Python dependencies
└── run.py                       # Application entry point
```

---

## Quick Start with Docker Compose (Recommended)

### Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) running on Windows / macOS / Linux.

### Steps (Windows PowerShell)

```powershell
# 1. Copy the environment template
Copy-Item .env.example .env

# 2. Edit .env and set strong values for SECRET_KEY, DB_PASSWORD, and MYSQL_ROOT_PASSWORD
notepad .env

# 3. Build and start MySQL 8 + Flask application
docker compose up --build -d

# 4. Check container health status
docker compose ps

# 5. View application logs
docker compose logs -f web
```

Open your browser at:
- Application: `http://localhost:5000`
- Health check: `http://localhost:5000/health`

To stop containers while **preserving database data**:
```powershell
docker compose down
```

Data is stored inside the named Docker volume `mysql_data` and persists across restarts.

> **Warning:** Only run `docker compose down -v` if you intentionally want to wipe all database records.

---

## Local Development Setup (Windows PowerShell + VS Code)

```powershell
# 1. Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install development dependencies
pip install -r requirements-dev.txt

# 3. Configure environment variables
Copy-Item .env.example .env
# Update DB_HOST=127.0.0.1 and match your local/Docker MySQL credentials

# 4. Initialize MySQL schema (if using a standalone MySQL 8 server)
mysql -u root -p < database/schema.sql

# 5. Run the Flask development server
python run.py
```

---

## Environment Variables

See `.env.example` for the complete list. Key variables:

| Variable | Description | Default |
| --- | --- | --- |
| `FLASK_ENV` | `development`, `testing`, or `production` | `development` |
| `SECRET_KEY` | Random secret used for session signing & CSRF tokens | *(required)* |
| `CURRENCY_SYMBOL` | Currency prefix shown in UI and charts | `₹` |
| `DB_HOST` / `DB_PORT` | MySQL host (`db` in Docker, `127.0.0.1` locally) | `db` / `3306` |
| `DB_NAME` / `DB_USER` / `DB_PASSWORD` | Application database credentials | `personal_expense_tracker` |
| `MAIL_SERVER` / `MAIL_PORT` / `MAIL_USE_TLS` | SMTP configuration for password reset emails | `smtp.gmail.com` / `587` |
| `MAIL_SUPPRESS_SEND` | Suppress SMTP sends during local development | `true` |

---

## Code Quality & Automated Testing

### Linting
```powershell
.\.venv\Scripts\flake8.exe app config.py run.py tests
```

### Running Tests Against Real MySQL 8
Set `TEST_DB_*` environment variables pointing to a running MySQL 8 test database initialized with `database/schema.sql`, then run:
```powershell
.\.venv\Scripts\pytest.exe -v --cov=app --cov-report=term-missing
```

### Offline Test Harness (No Local MySQL / Docker Daemon Required)
For quick local verification when MySQL is unavailable, `tests/conftest.py` provides an explicit opt-in SQLite backend strictly inside the test harness (the application code itself remains 100% MySQL):
```powershell
$env:TEST_DB_BACKEND="sqlite"
.\.venv\Scripts\pytest.exe -v --cov=app --cov-report=term-missing
```

---

## Git & GitHub Workflow

```powershell
# Check status and stage changes
git status
git add .

# Commit with descriptive conventional messages
git commit -m "feat: add interactive analytics charts and API"

# Push to GitHub to trigger the CI/CD pipeline
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```

---

## CI/CD Pipeline (GitHub Actions)

### Continuous Integration — `.github/workflows/ci.yml`
Runs automatically on pushes and pull requests (`main`, `master`, `develop`, and `demo/**`):

```text
Developer -> Git Push -> GitHub Repo -> GitHub Actions -> Build (deps + flake8) -> Automated Testing (Pytest + MySQL 8) -> Docker Image Build (/health smoke + GHCR) -> CD Deployment
```

1. **Checkout & Python 3.12 Setup** with pip dependency caching.
2. **Code Quality Checks** via `flake8`.
3. **Real MySQL 8.0 Service Container** initialized from `database/schema.sql`.
4. **Automated Tests** via `pytest` with coverage XML and JUnit report artifact (`pytest-reports`).
5. **Application Validation** verifying app factory & route registration.
6. **Docker Build & Smoke Test** validating `docker-compose.yml`, building the image, and probing `/health`.
7. **Conditional Image Publishing** to **GitHub Container Registry (GHCR)** on pushes to `main`.

### Continuous Deployment — `.github/workflows/cd.yml`
Triggered automatically via `workflow_run` **only after CI succeeds on `main`** (never deploys failing code):
- **Option A (Render Blueprint — `render.yaml`):** Set `RENDER_DEPLOY_HOOK_URL` in GitHub Secrets.
- **Option B (VPS / SSH Docker Compose):** Set `DEPLOY_HOST`, `DEPLOY_USER`, and `DEPLOY_SSH_KEY` in GitHub Secrets.
- Safely logs a dry-run notice if no hosting secrets are configured yet (does not fabricate deployments).

See **[`docs/DEVOPS_GUIDE.md`](docs/DEVOPS_GUIDE.md)** for step-by-step Windows/PowerShell instructions covering Git branching, Docker persistence testing (`scripts/verify_docker.ps1`), failing CI demos, CD setup, and report screenshot capture.

---

## License

Developed for academic coursework (Computer Science and Engineering — DevOps Mini Project).
