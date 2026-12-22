# Step-by-Step DevOps & CI/CD Guide (Windows, VS Code & PowerShell)

This guide walks through every **real, verifiable DevOps step** for:

> **Personal Expense Tracker: Design and Deployment Using Docker and GitHub Actions CI/CD Pipeline**

---

## 1. Local Git Branching & Repository Workflow

This repository uses a structured branching model:

- `main` — stable, deployable branch (triggers **CI -> GHCR publish -> CD**).
- `develop` — integration branch for completed features.
- `feature/*` — individual feature/DevOps work branches.
- `demo/*` — temporary branch for demonstrating a genuine failed CI run.

### Push to a New GitHub Repository

1. Open GitHub and create a **new empty repository** (do **not** initialize with README or `.gitignore`), e.g. `personal-expense-tracker-devops`.
2. In VS Code PowerShell inside `d:\codes\devops`:

```powershell
# Inspect local branches and commit graph
git branch -a
git log --graph --oneline --decorate --all

# Connect remote GitHub repository (replace placeholders)
git remote add origin https://github.com/<YOUR-USERNAME>/<YOUR-REPO>.git

# Push main and develop branches
git push -u origin main
git push -u origin develop
```

3. **Capture Screenshot 1:** GitHub repository page showing all folders, `Dockerfile`, `docker-compose.yml`, and `.github/workflows/`.
4. **Capture Screenshot 2:** GitHub **Commits** history (or `git log --graph --oneline --decorate --all`).

---

## 2. Running & Verifying Docker Compose (Persistent Storage)

### Prerequisites
- Open **Docker Desktop** on Windows and wait until its status shows **Engine running**.

### Option A — Automated Verification Script (Recommended)

```powershell
.\scripts\verify_docker.ps1 -VerifyPersistence
```

### Option B — Manual PowerShell Commands

```powershell
# 1. Create your local .env from the template
Copy-Item .env.example .env
notepad .env   # Required: SECRET_KEY, DB_PASSWORD, and MYSQL_ROOT_PASSWORD
               # Public deployment: DEMO_LOGIN_ENABLED=false and set METRICS_TOKEN

# 2. Validate compose configuration
docker compose config --quiet

# 3. Build and start Flask + MySQL 8.0 with a single command
docker compose up --build -d

# 4. Check container status (both should show healthy)
docker compose ps

# 5. Verify live Flask <-> MySQL connectivity
Invoke-RestMethod http://localhost:5000/health

# 6. Verify MySQL tables were created from database/schema.sql
docker compose exec db sh -c 'mysql -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" "$MYSQL_DATABASE" -e "SHOW TABLES;"'
```

### Proving Persistent Database Storage

1. Open `http://localhost:5000`, register a user, and add 2–3 expenses.
2. Stop and restart the containers (**without** `-v`):
   ```powershell
   docker compose down
   docker compose up -d
   ```
3. Log back in at `http://localhost:5000` — **all users and expenses are still there**, stored in the named Docker volume `mysql_data`!
4. Inspect volume:
   ```powershell
   docker volume ls --filter "name=mysql_data"
   ```

> **Capture Screenshot 3:** PowerShell showing `docker compose up --build -d` and `docker compose ps` (both containers `healthy`).
> **Capture Screenshot 4:** Docker Desktop **Containers** & **Volumes** tabs showing `expense_tracker_web`, `expense_tracker_mysql`, and `mysql_data`.

---

## 3. Continuous Integration (CI) with GitHub Actions

Workflow file: [`.github/workflows/ci.yml`](../.github/workflows/ci.yml)

It runs **automatically** on every push/pull request to `main`, `master`, `develop`, and `demo/**`:

1. **Checkout & Python 3.12 Setup** (with pip cache).
2. **Flake8 Code Quality Check**.
3. **Real MySQL 8.0 Service Container** initialized from `database/schema.sql`.
4. **Automated Testing with Pytest** + XML coverage & JUnit artifact upload (`pytest-reports`).
5. **Flask Route & Import Validation**.
6. **Docker Compose Validation + Docker Image Build**.
7. **Container Smoke Check** probing `/health`.
8. **GHCR Image Publish** (only on pushes to `main`).

> **Capture Screenshot 5:** GitHub **Actions** tab showing a green **Personal Expense Tracker CI** run with both jobs (`build-and-test` and `docker-build`) passing.
> **Capture Screenshot 6:** Expanded Pytest step log showing all 46 tests `PASSED` against MySQL 8.0 + downloadable `pytest-reports` artifact.

---

## 4. Demonstrating a Genuine Failed CI Execution (Required for Viva/Report)

To prove the CI pipeline genuinely catches bugs and blocks broken merges:

```powershell
# 1. Create a temporary demo branch
git checkout -b demo/ci-failure-check develop

# 2. Add a temporarily failing test
Add-Content -Path tests/test_security.py -Value "`n`ndef test_intentional_ci_failure_demo():`n    assert 1 == 2, 'Intentional failure to verify CI pipeline catches regressions'`n"

# 3. Commit and push to trigger GitHub Actions
git add tests/test_security.py
git commit -m "test: intentional failure demo for CI verification"
git push -u origin demo/ci-failure-check
```

1. Open GitHub → **Actions** tab and wait for **Personal Expense Tracker CI** to fail (red **X** on `build-and-test`, and notice `docker-build` is **skipped** because it depends on `build-and-test`!).
2. **Capture Screenshot 7:** Failed CI workflow run showing the failing assertion in Pytest and skipped Docker build job.
3. Clean up the demo branch when done:
   ```powershell
   git checkout develop
   git branch -D demo/ci-failure-check
   git push origin --delete demo/ci-failure-check
   ```

---

## 5. Continuous Deployment (CD) with GitHub Actions

Workflow file: [`.github/workflows/cd.yml`](../.github/workflows/cd.yml)

This workflow runs **automatically after `Personal Expense Tracker CI` succeeds on `main`** (and never deploys if CI fails).

### Option A: Cloud Deployment on Render (Recommended — Free Tier + Managed MySQL)

1. Create a free MySQL 8 database (e.g., [Aiven for MySQL](https://aiven.io/mysql) or [Railway](https://railway.app/)) and import [`database/schema.sql`](../database/schema.sql).
2. In [Render](https://render.com/), click **New → Blueprint** and connect your GitHub repository (Render reads [`render.yaml`](../render.yaml)).
3. Supply `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD` in Render's Environment Variables page.
4. Copy your **Deploy Hook URL** from Render Service **Settings → Deploy Hook**.
5. In GitHub repo → **Settings → Secrets and variables → Actions → New repository secret**:
   - Name: `RENDER_DEPLOY_HOOK_URL`
   - Value: *(paste the Render Deploy Hook URL)*
6. Push a change to `main` (or run **Actions → Personal Expense Tracker CD → Run workflow**).

### Option B: VPS / Linux Server Deployment via SSH + Docker Compose

1. On your server, clone this repo to `/opt/personal-expense-tracker` and configure `.env`.
2. Add these GitHub repository Secrets:
   - `DEPLOY_HOST` — server IP or domain
   - `DEPLOY_USER` — SSH username
   - `DEPLOY_SSH_KEY` — private SSH key matching the server's `authorized_keys`
   - `DEPLOY_PATH` *(optional)* — defaults to `/opt/personal-expense-tracker`
   - `DEPLOY_PORT` *(optional)* — defaults to `22`

> **Safe Dry-Run Behavior:** If neither Option A nor Option B secrets are configured yet, `cd.yml` logs a clear notice explaining which secrets to add instead of fabricating a deployment or crashing the repository.

> **Capture Screenshot 8:** GitHub **Actions** showing green **Personal Expense Tracker CD** run + live deployed URL responding in the browser (`/dashboard` and `/health`).

---

## 6. Complete Screenshot Checklist for Academic Report

| # | Screenshot | Where to Capture |
| --- | --- | --- |
| 1 | GitHub repo structure & files | GitHub Code tab |
| 2 | Git branching & commit history | GitHub Commits tab / `git log --graph` |
| 3 | Docker Compose build & `ps` | PowerShell terminal |
| 4 | Running containers & `mysql_data` volume | Docker Desktop UI |
| 5 | Passing CI workflow graph | GitHub Actions tab |
| 6 | Pytest passing against MySQL 8.0 | GitHub Actions job log |
| 7 | Failing CI demo & skipped Docker job | GitHub Actions tab (`demo/ci-failure-check`) |
| 8 | CD pipeline & live deployed app | GitHub Actions CD + live browser |
| 9 | Working app UI pages | Landing, Login, Dashboard, History, Analytics (5 charts), Profile |
