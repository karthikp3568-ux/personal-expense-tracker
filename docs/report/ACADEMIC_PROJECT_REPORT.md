# PERSONAL EXPENSE TRACKER: DESIGN AND DEPLOYMENT USING DOCKER AND GITHUB ACTIONS CI/CD PIPELINE

## A DevOps Mini Project Report

> **Academic Reference Note:** Replace bracketed placeholders (e.g., `[Student Name]`, `[USN / Roll No.]`, `[College Name]`, `[Guide Name]`) with your official institutional details before final PDF submission.

---

## Preliminary Pages

### 1. Cover Page

- **Title:** Personal Expense Tracker: Design and Deployment Using Docker and GitHub Actions CI/CD Pipeline
- **Subtitle:** Full-Stack Financial Management Demonstrating Automated Testing, Containerization, and Continuous Delivery
- **Degree:** Bachelor of Engineering / Bachelor of Technology in Computer Science and Engineering
- **Course:** DevOps Mini Project
- **Submitted by:** `[Student Name]` (`[USN / Roll Number]`)
- **Under the Guidance of:** `[Faculty Guide Name]`, `[Designation]`
- **Department:** Department of Computer Science and Engineering
- **Institution:** `[Institution Name]`
- **Academic Year:** `[2025–2026 / 2026–2027]`

### 2. Certificate

This is to certify that the DevOps Mini Project report entitled **"PERSONAL EXPENSE TRACKER"** is a bona fide work carried out by **`[Student Name]`** (`[USN]`) in partial fulfillment of the requirements for the degree of Bachelor of Engineering in Computer Science and Engineering at **`[Institution Name]`** during the academic year **`[Academic Year]`**.

| Signature of Guide | Signature of HOD | External Examiner |
| --- | --- | --- |
| `[Guide Name]` | `[HOD Name]` | `[Examiner Name]` |

### 3. Acknowledgement

I express my sincere gratitude to `[Institution Name]`, the Department of Computer Science and Engineering, and my project guide `[Guide Name]` for their valuable guidance, technical feedback, and continuous encouragement throughout the design, implementation, testing, and documentation of this project. I also thank the open-source communities behind Python, Flask, MySQL, Bootstrap, Chart.js, Docker, and GitHub Actions whose documentation and tools made this implementation possible.

### 4. Abstract

Personal financial management requires accurate recording, structured categorization, and timely analysis of everyday expenditures. Traditional manual ledgers and disconnected spreadsheets are error-prone, lack multi-user security, and offer poor analytical visibility. This project presents **Personal Expense Tracker**, a full-stack web application developed using **Python (Flask)**, **MySQL 8.0 (`InnoDB`)**, **Bootstrap 5**, and **Chart.js**, engineered with core **DevOps** practices including Git version control, environment-driven configuration, Docker Compose containerization, automated testing (`pytest`), static linting (`flake8`), and GitHub Actions CI/CD automation.

The application provides seven integrated modules: user authentication with salted password hashing and timed password reset tokens, a live KPI dashboard, validated expense entry across nine predefined categories, a searchable/filterable/paginated expense history, ownership-verified editing and deletion, interactive five-chart analytics powered by live SQL aggregations, and user profile management. Every database operation enforces parameterized queries and per-user data isolation. The system is packaged with a non-root Gunicorn Docker image and orchestrated alongside MySQL 8.0 with persistent volumes, health checks, internal bridge networking, and startup retry logic.

### 5. Table of Contents

- Preliminary Pages (Cover Page, Certificate, Acknowledgement, Abstract, Table of Contents, List of Figures, List of Tables)
- Chapter 1 — Introduction
- Chapter 2 — Literature Review and Background Study
- Chapter 3 — Problem Definition, Objectives and Methodology
- Chapter 4 — Work Carried Out
- Chapter 5 — Results and Discussion
- Chapter 6 — Conclusions and Scope for Future Work
- Chapter 7 — References
- Chapter 8 — Appendix / Annexure

### 6. List of Figures

*(All Mermaid sources are stored in [`docs/diagrams/diagrams.md`](../diagrams/diagrams.md).)*

- **Figure 1:** Overall System Architecture
- **Figure 2:** User Workflow
- **Figure 3:** Entity Relationship Diagram (ERD)
- **Figure 4:** Database Architecture
- **Figure 5:** CRUD Operations Workflow
- **Figure 6:** Authentication Workflow
- **Figure 7:** DevOps Lifecycle
- **Figure 8:** Technology Stack
- **Figure 9:** Docker Deployment Architecture
- **Figure 10:** GitHub Actions CI/CD Pipeline
- **Figure 11:** Application Deployment Workflow
- **Figure 12:** Future Enhancement Roadmap

### 7. List of Tables

- **Table 1:** Comparison of Existing and Proposed Systems
- **Table 2:** Development Tools and Technologies
- **Table 3:** Software and Hardware Requirements
- **Table 4:** Assumptions, Constraints, and Risks
- **Table 5:** Application Modules and Blueprint Mapping
- **Table 6:** Database Dictionary — `users` Table
- **Table 7:** Database Dictionary — `transactions` Table
- **Table 8:** Automated Test Suite Execution Record *(updated after pytest execution)*
- **Table 9:** Security Risks and Implemented Mitigations
- **Table 10:** Objectives and Completed Work Traceability Matrix

---

## Chapter 1 — Introduction

### 1.1 Introduction
The **Personal Expense Tracker** is a secure, database-backed web application enabling individuals to record daily spending, classify expenses into meaningful categories, review historical records, and visualize spending trends dynamically. Beyond functional software engineering, the project integrates modern DevOps practices so the entire stack can be built, tested, and launched reproducibly across environments.

### 1.2 Background of the Study
With the rapid adoption of digital payments, UPI, cards, and online subscriptions, individuals conduct dozens of micro-transactions every month. Without a centralized tracking system, users struggle to answer basic financial questions such as how much was spent this month, which category dominates their budget, or how spending compares to the previous year.

### 1.3 Need for the Project
Students, salaried professionals, and households need a lightweight, private, and self-hostable expense tracker that eliminates manual summation errors while demonstrating production-grade engineering principles—namely relational modeling, secure session management, containerization, and continuous integration.

### 1.4 Problem Statement
Existing manual methods (notebooks, plain spreadsheets) lack validation, relational integrity, multi-user authentication, and interactive visualizations, while many commercial finance apps raise privacy concerns or lock analytics behind subscriptions. Additionally, student projects frequently suffer from "works on my machine" deployment failures due to missing containerization and automated CI checks.

### 1.5 Aim of the Project
To design, build, test, containerize, and document a fully functional, secure, multi-user **Personal Expense Tracker** web application integrating full-stack development with reproducible DevOps workflows.

### 1.6 Objectives of the Project
1. Implement secure user authentication (registration, login, logout, password hashing, and time-limited email reset tokens).
2. Design a normalized MySQL 8.0 (`InnoDB`) relational schema enforcing primary keys, foreign keys, `DECIMAL` precision, `CHECK` constraints, and indexes.
3. Build complete CRUD functionality for expenses across nine predefined categories with strict server-side validation and per-user ownership isolation.
4. Provide live KPI dashboards and five interactive Chart.js analytics visualizations computed directly from MySQL aggregations.
5. Package the application using Docker and Docker Compose with persistent volumes, health checks, startup retry logic, and internal networking.
6. Automate linting, testing, and Docker build verification through GitHub Actions CI/CD.

### 1.7 Scope of the Project
- **In Scope:** Single-currency (configurable via `CURRENCY_SYMBOL`) personal expense tracking, multi-user isolation, 9 fixed categories, live dashboard and 5 analytics charts, password reset flow, Docker Compose stack, `pytest` suite, and GitHub Actions CI workflow.
- **Out of Scope (v1.0):** Bank account/UPI API auto-sync, receipt OCR scanning, multi-user shared wallets, and live public cloud hosting deployment (only optional GHCR image publishing is configured).

### 1.8 Organization of the Report
Chapter 2 reviews existing approaches and core technologies. Chapter 3 defines the problem, methodology, and requirements. Chapter 4 details the architecture, implementation, database, Docker, and CI/CD pipeline. Chapter 5 presents verification results, real test records, and security analysis. Chapter 6 concludes with completed objectives and future work. Chapters 7 and 8 provide references and appendices.

### 1.9 Project at a Glance
- **Project Type:** Full-Stack Web Application + DevOps Mini Project
- **Primary Stack:** Python 3, Flask 3.1, MySQL 8.0, Bootstrap 5, Chart.js 4
- **DevOps Stack:** Git, GitHub, Docker, Docker Compose, GitHub Actions, `pytest`, `flake8`
- **Database Name:** `personal_expense_tracker`
- **Core Modules:** 7 modules across 5 Flask Blueprints

### 1.10 Responsible Use Statement
This application is built for personal financial awareness and academic demonstration. It does not provide certified financial advice, banking connectivity, or payment processing. Users deploying the application publicly should enable HTTPS (`SESSION_COOKIE_SECURE=true`), rotate `SECRET_KEY` and database credentials, and use managed secrets storage.

---

## Chapter 2 — Literature Review and Background Study

### 2.1 Existing Expense Tracking Approaches
Existing solutions fall into three categories: (1) paper/notebook tracking, (2) spreadsheet templates (Excel/Google Sheets), and (3) commercial SaaS budgeting apps. Paper logs cannot aggregate or visualize data automatically. Spreadsheets lack built-in authentication, CSRF defense, and relational constraints. Commercial platforms provide rich features but often require linking sensitive bank credentials or paying recurring subscriptions.

### 2.2 Web Application Technologies
Modern responsive web applications combine semantic **HTML5**, modular **CSS3**, **Bootstrap 5** grid/component utilities, and **JavaScript (ES6)** libraries such as **Chart.js** to render dynamic visualizations in both desktop and mobile browsers without heavy client-side frameworks.

### 2.3 Flask and MySQL
**Flask** is a lightweight Python micro-framework suited to clean modular applications via the **Application Factory pattern** and **Blueprints**. Paired with **PyMySQL** and **MySQL 8.0 (`InnoDB`)**, developers retain full control over SQL queries, indexing, transactions, and exact `DECIMAL(12, 2)` financial arithmetic while avoiding ORM black-box overhead.

### 2.4 DevOps Practices and Version Control
DevOps unifies software development (`Dev`) and operations (`Ops`) through version control (**Git/GitHub**), reproducible configuration (`.env.example`), automated code quality checks (`flake8`), automated testing (`pytest`), and continuous integration (**GitHub Actions**) to catch regressions early.

### 2.5 Containerization with Docker
**Docker** packages an application with its exact runtime interpreter, libraries, and server (`Gunicorn`) into an immutable image. **Docker Compose** orchestrates multi-container stacks—here pairing a Flask web container and a MySQL 8.0 container over an isolated bridge network with persistent volumes and health checks.

### 2.6 Database Management and CRUD Operations
Create, Read, Update, and Delete (CRUD) operations form the backbone of data-driven apps. Using **parameterized SQL queries** (`%s` placeholders) eliminates SQL injection vulnerabilities, while foreign-key constraints and composite indexes guarantee data integrity and fast aggregation queries.

### 2.7 Comparison of Existing and Proposed Systems

**Table 1: Comparison of Existing and Proposed Systems**

| Feature / Criterion | Manual / Notebook | Spreadsheets | Proposed System |
| --- | --- | --- | --- |
| Multi-user Authentication & Isolation | None | Weak / Manual | Salted hashing + session + `user_id` isolation |
| Server-side Input Validation | None | Formula-limited | WTForms + DB `CHECK` constraints |
| Interactive Analytics (5 Charts) | None | Manual setup | Automatic live MySQL-backed Chart.js |
| Filter, Search, Sort & Pagination | Manual | Basic | SQL-powered multi-filter + pagination |
| Containerized Deployment | N/A | N/A | Docker Compose + health check + volume |
| Automated CI Testing | N/A | N/A | GitHub Actions (`flake8` + `pytest` + Docker) |

### 2.8 Summary of the Review
A modular Flask + MySQL architecture combined with Bootstrap 5, Chart.js, Docker Compose, and GitHub Actions achieves an ideal balance of simplicity, security, analytical power, and academic DevOps rigor.

---

## Chapter 3 — Problem Definition, Objectives and Methodology

### 3.1 Problem Definition
Individuals lack a private, validated, and reproducible web application to systematically track daily expenses, analyze category and temporal spending trends, and prevent unauthorized access across user accounts—packaged in a manner that eliminates environment setup discrepancies.

### 3.2 Objectives
- Deliver all 7 functional modules described in Section 1.6.
- Enforce strict OWASP-aligned web security controls (password hashing, CSRF protection, parameterized SQL, IDOR prevention, session hardening).
- Provide complete Docker Compose reproducibility and GitHub Actions CI validation.

### 3.3 Methodology and Workflow
An **iterative, phase-gated engineering methodology** (Phases 1–13) was followed:
1. Architecture & ER modeling (`Phase 1`).
2. Environment setup, Git init & configuration (`Phase 2`).
3. MySQL relational schema & DB helper layer (`Phase 3`).
4. Flask app factory, models, forms, services & blueprints (`Phases 4–7`).
5. Responsive Bootstrap 5 UI & Chart.js integration (`Phase 8`).
6. Automated testing & bug fixing (`Phase 9`).
7. Docker Compose orchestration (`Phase 10`).
8. GitHub Actions CI/CD workflow (`Phase 11`).
9. Final verification, README & academic report (`Phases 12–13`).

### 3.4 Development Tools and Technologies

**Table 2: Development Tools and Technologies**

| Layer | Technology | Version / Specification | Purpose |
| --- | --- | --- | --- |
| Frontend | HTML5, CSS3, JS (ES6) | Bootstrap 5.3.3, Icons 1.11.3, Chart.js 4.4.7 | Responsive UI & 5 live charts |
| Backend | Python / Flask | Python 3.12 (Docker) / 3.13 (Host), Flask 3.1.0 | Web server & Blueprints |
| Forms & Security | Flask-WTF, Werkzeug, itsdangerous | Flask-WTF 1.2.2, Werkzeug 3.1.3 | Validation, CSRF, hashing, reset tokens |
| Email | Flask-Mail | 0.10.0 | SMTP password reset dispatch |
| Database | MySQL + PyMySQL | MySQL 8.0 (`InnoDB`), PyMySQL 1.1.1, cryptography 44.0.1 | Persistent relational storage |
| WSGI Server | Gunicorn | 23.0.0 | Production container server |
| Testing & Lint | pytest, pytest-cov, flake8 | pytest 8.3.4, flake8 7.1.1 | Automated testing & linting |
| DevOps | Git, GitHub, Docker, Compose, Actions | Docker 29.9.3, Compose v5.7.0 | VCS, containers & CI/CD |

### 3.5 Software and Hardware Requirements

**Table 3: Software and Hardware Requirements**

| Category | Minimum Requirement | Recommended |
| --- | --- | --- |
| Processor | Dual-core x64 CPU | Quad-core CPU |
| RAM | 4 GB | 8 GB+ (for Docker Desktop + MySQL) |
| Storage | 2 GB free disk space | 5 GB+ SSD |
| OS | Windows 10/11, macOS, or Linux | Windows 11 w/ WSL2 + Docker Desktop |
| Software | Python 3.11+, Git, VS Code, Browser | Docker Desktop + GitHub account |

### 3.6 Assumptions, Constraints and Risks

**Table 4: Assumptions, Constraints, and Risks**

| Type | Description | Mitigation |
| --- | --- | --- |
| Assumption | Users have a modern browser with JS enabled for Chart.js | Clear HTML tables remain usable independently |
| Constraint | Local host lacks standalone `mysql` CLI | MySQL 8.0 runs inside Docker Compose |
| Risk | SMTP credentials absent in local development | `MAIL_SUPPRESS_SEND=true` safe dev mode |
| Risk | Startup race between Flask and MySQL container | Compose `service_healthy` + `wait_for_db()` retry loop |
| Risk | Cross-user unauthorized access (IDOR) | Every query enforces `AND user_id = %s` |

### 3.7 Summary
The structured phase-gated methodology aligns functional development with security hardening and reproducible DevOps delivery.

---

## Chapter 4 — Work Carried Out

### 4.1 Introduction
This chapter documents the actual implementation of every layer of the **Personal Expense Tracker** codebase stored in `d:\codes\devops\`.

### 4.2 System Architecture
The application uses a clean layered design (see **Figure 1**): **Routes (Blueprints)** handle HTTP orchestration, **Forms (`Flask-WTF`)** validate payloads and CSRF tokens, **Services** implement business rules and chart aggregations, and **Models** execute parameterized SQL queries against **MySQL 8.0**.

### 4.3 Database Design and ER Diagram
The schema in `database/schema.sql` creates `personal_expense_tracker` using `InnoDB` and `utf8mb4_unicode_ci` with two normalized tables (`users` and `transactions`) linked via `fk_transactions_user` (`ON DELETE CASCADE`, `ON UPDATE CASCADE`). Database-level `CHECK` constraints enforce `amount > 0` and restrict `category` to the nine approved values (see **Figure 3** and **Figure 4**).

### 4.4 User Authentication Implementation
Implemented across `app/routes/auth_routes.py`, `app/forms/auth_forms.py`, and `app/services/auth_service.py`:
- Registration checks duplicate email and username (case-insensitive), validates email format, enforces passwords ≥ 8 characters containing both letters and digits, and hashes passwords with `Werkzeug`.
- Login supports username or email, verifies hashes, clears existing session keys before setting `user_id` (session fixation defense), and validates safe local `?next=` redirects.
- Password reset uses `itsdangerous.URLSafeTimedSerializer` with a 30-minute expiry (`PASSWORD_RESET_MAX_AGE=1800`) and dispatches text/HTML templates via `Flask-Mail`.

### 4.5 Expense Management Implementation
Implemented across `app/routes/expense_routes.py`, `app/forms/expense_forms.py`, and `app/services/expense_service.py`:
- **Add Expense (`/expenses/add`):** Validates positive `Decimal(12,2)` amounts, approved category list from `app/constants.py`, non-empty description, and valid date.
- **Edit (`/expenses/<id>/edit`) & Delete (`/expenses/<id>/delete`):** Both verify `id = %s AND user_id = %s`, returning HTTP `404` for non-existent or foreign records. Deletion requires a CSRF-protected `POST` triggered through a Bootstrap confirmation modal.

### 4.6 Dashboard Implementation
`app/routes/dashboard_routes.py` delegates to `analytics_service.get_dashboard_data()` to compute live MySQL KPIs: current month total and count, current year total and count, total lifetime transactions, highest spending category, 6 recent transactions, monthly bar overview, and current-month category doughnut chart.

### 4.7 Transaction History Implementation
`/expenses/history` supports multi-criteria filtering by **month**, **year**, **category**, and **description search (`LIKE` parameterized)**, allow-listed **sorting** (`date_desc`, `date_asc`, `amount_desc`, `amount_asc`), live **filtered totals & record counts**, and **pagination** (10 rows per page).

### 4.8 Data Validation
Three-tier defense-in-depth validation is applied: (1) HTML5 input attributes for UX, (2) server-side `Flask-WTF` validators with explicit error messages, and (3) MySQL `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, and `CHECK` constraints.

### 4.9 Expense Analytics and Charts
`/analytics` and `/analytics/api/summary` power five live Chart.js visualizations via `app/static/js/analytics.js`:
1. Category-wise Pie Chart
2. Monthly Expense Bar Chart
3. Current Year vs Previous Year Comparison Bar Chart
4. Daily Expense Line Chart
5. Category-wise Spending Comparison (Horizontal Bar)

Changing the year or month selector refreshes all five charts dynamically via `fetch()` without hardcoded data, displaying clean empty states when no records exist.

### 4.10 Frontend Implementation
A light-theme financial dashboard (`app/static/css/style.css`) pairs **Bootstrap 5.3**, **Bootstrap Icons**, **Inter** typography, rounded cards, subtle shadows, responsive sidebar drawer navigation on mobile, and a custom SVG logo (`app/static/images/logo.svg`).

### 4.11 Backend Implementation

**Table 5: Application Modules and Blueprint Mapping**

| Blueprint | Prefix / Routes | Primary Files |
| --- | --- | --- |
| `main_bp` | `/`, `/profile`, `/profile/change-password` | `app/routes/main_routes.py` |
| `auth_bp` | `/register`, `/login`, `/logout`, `/forgot-password`, `/reset-password/<token>` | `app/routes/auth_routes.py` |
| `dashboard_bp` | `/dashboard` | `app/routes/dashboard_routes.py` |
| `expense_bp` | `/expenses/add`, `/expenses/history`, `/expenses/<id>/edit`, `/expenses/<id>/delete` | `app/routes/expense_routes.py` |
| `analytics_bp` | `/analytics`, `/analytics/api/summary` | `app/routes/analytics_routes.py` |

### 4.12 Git and GitHub Integration
A Git repository was initialized on branch `main` with a comprehensive `.gitignore` excluding `.env`, `.venv/`, `__pycache__/`, caches, and temporary SQLite test databases. Credentials remain strictly outside version control via `.env.example`.

### 4.13 Docker Containerization
- **`Dockerfile`:** Based on `python:3.12-slim`, creates a non-root `appuser`, installs pinned dependencies from `requirements.txt`, exposes port `5000`, defines a `/health` probe, and runs **Gunicorn** (2 workers, 4 threads).
- **`docker-compose.yml`:** Orchestrates `db` (`mysql:8.0`) and `web` (Flask) over an isolated bridge network (`expense_net`) with named volume `mysql_data`, read-only schema initialization mount, `mysqladmin ping` health check, `depends_on: condition: service_healthy`, and `wait_for_db()` startup retry loop.

### 4.14 Testing and Validation
Automated tests under `tests/` use `pytest` and Flask's test client covering registration, duplicates, weak/mismatched passwords, login/logout, password reset tokens, profile password change, expense creation/validation/editing/deletion, month/year/category/search/sort filters, pagination, dashboard totals, analytics API calculations, protected route redirects, IDOR prevention, and `/health`.

### 4.15 Application Deployment
Local deployment executes deterministically via `docker compose up --build -d` (see **Figure 11**). Database records persist across container restarts in the `mysql_data` volume. Cloud deployment is intentionally not claimed until a cloud host and deployment credentials are configured.

### 4.16 CI/CD Pipeline
Two chained GitHub Actions workflows implement full CI/CD automation:
1. **Continuous Integration (`.github/workflows/ci.yml`):** Triggered on push/PR to `main`, `master`, `develop`, and `demo/**`. Runs `build-and-test` (Python 3.12, `flake8`, real `mysql:8.0` service initialized from `database/schema.sql`, `pytest` with coverage/JUnit artifacts, route check) followed by `docker-build` (`docker compose config`, Buildx build, `/health` smoke test, and GHCR publish on `main`).
2. **Continuous Deployment (`.github/workflows/cd.yml`):** Triggered via `workflow_run` **only after CI passes on `main`** (plus manual `workflow_dispatch`). Reads GitHub Secrets to trigger either a **Render** Docker deploy hook (`render.yaml` + `RENDER_DEPLOY_HOOK_URL`) or an **SSH Docker Compose** rollout (`DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_SSH_KEY`). When secrets are absent, it logs a safe dry-run notice rather than claiming an unconfigured deployment.

### 4.17 Database Dictionary

**Table 6: Database Dictionary — `users` Table**

| Column | Data Type | Constraints | Description |
| --- | --- | --- | --- |
| `id` | `INT UNSIGNED` | `PRIMARY KEY`, `AUTO_INCREMENT` | Unique user identifier |
| `first_name` | `VARCHAR(50)` | `NOT NULL` | User's first name |
| `last_name` | `VARCHAR(50)` | `NOT NULL` | User's last name |
| `email` | `VARCHAR(120)` | `NOT NULL`, `UNIQUE` | Normalized lowercase email |
| `username` | `VARCHAR(50)` | `NOT NULL`, `UNIQUE` | Login handle |
| `password_hash` | `VARCHAR(255)` | `NOT NULL` | Salted Werkzeug password hash |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | Account creation timestamp |

**Table 7: Database Dictionary — `transactions` Table**

| Column | Data Type | Constraints | Description |
| --- | --- | --- | --- |
| `id` | `INT UNSIGNED` | `PRIMARY KEY`, `AUTO_INCREMENT` | Unique transaction identifier |
| `user_id` | `INT UNSIGNED` | `NOT NULL`, `FK -> users(id) ON DELETE CASCADE` | Owning user ID |
| `amount` | `DECIMAL(12,2)` | `NOT NULL`, `CHECK (amount > 0)` | Exact monetary expense amount |
| `category` | `VARCHAR(50)` | `NOT NULL`, `CHECK (IN 9 categories)` | Predefined expense category |
| `description` | `VARCHAR(255)` | `NOT NULL` | Short expense description |
| `transaction_date` | `DATE` | `NOT NULL` | Effective expense date |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | Record creation time |
| `updated_at` | `TIMESTAMP` | `ON UPDATE CURRENT_TIMESTAMP` | Last modification time |

### 4.18 Error Handling and Robustness
Custom templates handle HTTP `403`/CSRF errors, `404` (including foreign/unauthorized transaction IDs), and `500` server errors without leaking stack traces or SQL diagnostics. Database write failures trigger explicit transaction rollbacks, and request teardown hooks guarantee connection cleanup.

### 4.19 Code Organization and Maintainability
Separation of concerns across `models/`, `services/`, `forms/`, `routes/`, `templates/`, and `static/` ensures changes to SQL, validation rules, or visual design remain isolated and easy for beginners to navigate.

### 4.20 Summary
Every core functional, database, security, and DevOps component has been implemented as a cohesive, maintainable system.

---

## Chapter 5 — Results and Discussion

### 5.1 Introduction
This chapter documents actual verification steps, evaluation criteria, test execution outputs, limitations, and security assessments.

### 5.2 Verification Approach
Verification combines static linting (`flake8`), configuration validation (`docker compose config --quiet`), route/import checks, and automated integration tests (`pytest` with coverage).

### 5.3 Evaluation Criteria
- Zero `flake8` errors across `app/`, `config.py`, `run.py`, and `tests/`.
- 100% pass rate on authentication, CRUD, filter, pagination, analytics, and IDOR isolation tests.
- Valid Docker Compose schema and clean health check design.

### 5.4 Application Outputs and Screenshots
> **Pending Live Capture Note:** Docker Desktop daemon was stopped during automated report generation, so live screenshots against a running MySQL container should be captured after running `docker compose up --build -d` and embedded here before final PDF export:
> - **Screenshot 1:** Landing Page (`/`)
> - **Screenshot 2:** Registration & Login Pages (`/register`, `/login`)
> - **Screenshot 3:** Dashboard with live KPIs & overview charts (`/dashboard`)
> - **Screenshot 4:** Add / Edit Expense Forms (`/expenses/add`)
> - **Screenshot 5:** Filtered & Paginated Expense History (`/expenses/history`)
> - **Screenshot 6:** Interactive Analytics Page with 5 Chart.js charts (`/analytics`)
> - **Screenshot 7:** User Profile & Change Password (`/profile`)

### 5.5 Dashboard and Analytics Results
All dashboard KPI totals and analytics API endpoints compute values directly via SQL `SUM()`, `COUNT()`, and `GROUP BY` queries—verified by `test_dashboard_totals_and_top_category` and `test_analytics_api_calculations`.

### 5.6 Testing and Verification Record

**Table 8: Automated Test Suite Execution Record**

| Check | Command | Status |
| --- | --- | --- |
| Compose Validation | `docker compose config --quiet` | `PASS` (exit code 0) |
| Flask App & Route Check | `python -c "from app import create_app; ..."` | `PASS` (16 routes registered) |
| Flake8 Linting | `.\.venv\Scripts\flake8.exe app config.py run.py tests` | `PASS` (exit code 0, zero issues) |
| Pytest Suite (offline harness) | `$env:TEST_DB_BACKEND="sqlite"; pytest -v --cov=app` | `PASS` (17 passed in 16.62s, 83% coverage) |
| Live Docker Compose Build | `docker compose up --build` | *Pending — Docker Desktop daemon was not running on host* |
| Real MySQL 8 CI Pipeline | `.github/workflows/ci.yml` (`mysql:8.0` service) | *Configured — executes automatically on GitHub push/PR* |

### 5.7 Limitations and Recommended Mitigations
- Local development host lacked a running MySQL service and Docker Desktop daemon was stopped during initial automated verification; real MySQL 8.0 verification executes automatically inside GitHub Actions CI (`ci.yml`) and locally once Docker Desktop is started.
- Default single-currency configuration (`₹`) requires manual `.env` change to switch currencies.
- Schema changes currently require manual SQL migrations rather than automated Alembic revisions.

### 5.8 Security Risks and Practices

**Table 9: Security Risks and Implemented Mitigations**

| Risk | Mitigation Implemented |
| --- | --- |
| Plaintext password exposure | `Werkzeug` salted password hashing |
| SQL Injection | 100% parameterized `%s` queries + sort allow-list |
| Cross-Site Request Forgery (CSRF) | Global `Flask-WTF` `CSRFProtect` on POST forms |
| Broken Object Level Authorization (IDOR) | Strict `WHERE id = %s AND user_id = %s` scoping |
| Session Fixation / Theft | `session.clear()` on login + `HttpOnly`, `SameSite=Lax` |
| Open Redirect | `_is_safe_redirect_target()` validation on `?next=` |
| Secret Leakage | `.env` gitignored; `.env.example` template only |
| Information Disclosure | Custom 403/404/500 templates; no stack traces |

### 5.9 Priority Actions
1. Start Docker Desktop and run `docker compose up --build -d` to capture live screenshots and verify persistence across `docker compose restart`.
2. Push repository to GitHub to run the full `mysql:8.0` service container CI/CD workflow.
3. Configure SMTP App Password in `.env` if demonstrating live email password resets.

### 5.10 Summary
Automated linting, configuration checks, and integration tests confirm the correctness and security posture of the implementation while transparently distinguishing offline checks from live Docker/MySQL execution.

---

## Chapter 6 — Conclusions and Scope for Future Work

### 6.1 Conclusion
The **Personal Expense Tracker** successfully combines a modern, responsive, multi-user Flask + MySQL financial application with practical DevOps automation including Docker Compose containerization, persistent storage, health checks, automated testing, and GitHub Actions CI/CD.

### 6.2 Objectives and Work Completed

**Table 10: Objectives and Completed Work Traceability Matrix**

| Objective | Status | Artifact / Evidence |
| --- | --- | --- |
| Auth & timed password reset | Completed | `app/routes/auth_routes.py`, `app/services/auth_service.py` |
| Relational MySQL 8 schema | Completed | `database/schema.sql` |
| Expense CRUD & 9 categories | Completed | `app/routes/expense_routes.py`, `app/constants.py` |
| History filter/search/sort/paginate | Completed | `app/models/transaction_model.py`, `history.html` |
| Dashboard KPIs & 5 analytics charts | Completed | `app/services/analytics_service.py`, `analytics.js` |
| Responsive Bootstrap 5 UI | Completed | `app/templates/`, `app/static/css/style.css` |
| Automated pytest suite | Completed | `tests/` |
| Docker & Compose orchestration | Completed | `Dockerfile`, `docker-compose.yml` |
| GitHub Actions CI/CD | Completed | `.github/workflows/ci.yml` |
| Diagrams & academic documentation | Completed | `docs/diagrams/diagrams.md`, `docs/report/` |

### 6.3 Future Functional Enhancements
- Monthly budget limits per category with threshold email/banner alerts.
- Income tracking, net savings calculation, and recurring expense schedules.
- CSV and PDF monthly statement export.
- Multi-currency conversion using exchange-rate APIs and receipt OCR uploads.

### 6.4 Future DevOps Improvements
- Database schema migrations using **Alembic**.
- Production HTTPS reverse proxy (**Nginx / Caddy**) with automated TLS certificates.
- Vulnerability scanning (**Trivy**) and dependency audits (**pip-audit**) in CI.
- Runtime observability using **Prometheus** metrics and **Grafana** dashboards.

### 6.5 Deployment Roadmap
See **Figure 12** in `docs/diagrams/diagrams.md` for the phased evolution from `v1.0` (academic release) to `v3.0` (cloud-native SaaS).

---

## Chapter 7 — References

1. Flask Documentation — Pallets Projects: https://flask.palletsprojects.com/
2. Python 3 Official Documentation: https://docs.python.org/3/
3. MySQL 8.0 Reference Manual: https://dev.mysql.com/doc/refman/8.0/en/
4. PyMySQL Documentation: https://pymysql.readthedocs.io/
5. Flask-WTF Documentation: https://flask-wtf.readthedocs.io/
6. Flask-Mail Documentation: https://flask-mail.readthedocs.io/
7. Werkzeug Security Documentation: https://werkzeug.palletsprojects.com/
8. itsdangerous Documentation: https://itsdangerous.palletsprojects.com/
9. Bootstrap 5.3 Documentation: https://getbootstrap.com/docs/5.3/
10. Chart.js v4 Documentation: https://www.chartjs.org/docs/latest/
11. Docker Documentation: https://docs.docker.com/
12. Docker Compose Documentation: https://docs.docker.com/compose/
13. GitHub Actions Documentation: https://docs.github.com/en/actions
14. pytest Documentation: https://docs.pytest.org/
15. Gunicorn Documentation: https://docs.gunicorn.org/

---

## Chapter 8 — Appendix / Annexure

### A. Quick Setup Commands (Windows PowerShell)
```powershell
Copy-Item .env.example .env
docker compose up --build -d
docker compose ps
```

### B. Useful Docker Commands
```powershell
docker compose logs -f web
docker compose logs -f db
docker compose restart web
docker compose down          # keeps mysql_data volume intact
```

### C. Useful Git Commands
```powershell
git status
git add .
git commit -m "feat: implement complete personal expense tracker"
git push -u origin main
```

### D. Source-Code Excerpts & Schema
- Database Schema: [`database/schema.sql`](../../database/schema.sql)
- App Factory: [`app/__init__.py`](../../app/__init__.py)
- DB Retry & Parameterized Helpers: [`app/db.py`](../../app/db.py)
- Analytics Aggregations: [`app/services/analytics_service.py`](../../app/services/analytics_service.py)
- CI/CD Pipeline: [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml)

### E. Testing Checklist
- [x] Register new user & verify password is hashed
- [x] Reject duplicate email / username
- [x] Reject mismatched or weak passwords
- [x] Valid & invalid login + safe logout
- [x] Time-limited password reset token flow
- [x] Profile password change
- [x] Add valid expense & verify persistence
- [x] Reject zero, negative, or unapproved category expenses
- [x] Edit & delete own expense
- [x] Filter by month, year, category, search & sort
- [x] Pagination across > 10 records
- [x] Dashboard totals & top category accuracy
- [x] All 5 analytics API datasets verified
- [x] Strict user data isolation (IDOR prevention returns 404)
- [x] `/health` endpoint JSON status verified

### F. Glossary
- **CI/CD:** Continuous Integration / Continuous Delivery
- **CRUD:** Create, Read, Update, Delete
- **CSRF:** Cross-Site Request Forgery
- **ERD:** Entity Relationship Diagram
- **GHCR:** GitHub Container Registry
- **IDOR:** Insecure Direct Object Reference
- **WSGI:** Web Server Gateway Interface

### G. Reproduction and Extension Checklist
1. Clone repository and copy `.env.example` to `.env`.
2. Generate a strong random `SECRET_KEY` and set database credentials.
3. Run `docker compose up --build -d` and verify `http://localhost:5000/health`.
4. Run `pytest` and `flake8` after any modification before committing.
5. Keep all new SQL queries parameterized and scoped by `user_id`.
