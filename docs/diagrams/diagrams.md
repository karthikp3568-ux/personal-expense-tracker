# Technical Architecture & System Diagrams

All 12 diagrams required for the **Personal Expense Tracker** DevOps Mini Project report are maintained here in Mermaid format.

---

### Figure 1: Overall System Architecture

```mermaid
flowchart TB
    User["End User (Desktop / Mobile Browser)"]
    subgraph Frontend["Presentation Layer"]
        HTML["HTML5 / Jinja2 Templates"]
        BS["Bootstrap 5 + Bootstrap Icons"]
        Chart["Chart.js v4 Interactive Charts"]
    end

    subgraph Backend["Application Layer (Flask + Gunicorn)"]
        BP["Blueprints (main, auth, dashboard, expenses, analytics)"]
        Forms["Flask-WTF Forms & CSRF Protection"]
        Services["Service Layer (Auth, Expense, Analytics)"]
        Models["Repository Layer (Parameterized SQL via PyMySQL)"]
        Mail["Flask-Mail + itsdangerous Tokens"]
    end

    subgraph Data["Persistence Layer"]
        MySQL[("MySQL 8.0 (InnoDB)<br/>personal_expense_tracker")]
        Vol[("Named Volume: mysql_data")]
    end

    User --> HTML
    HTML --- BS
    HTML --- Chart
    HTML -->|"HTTP GET/POST"| BP
    Chart -->|"Fetch JSON (/analytics/api/summary)"| BP
    BP --> Forms
    BP --> Services
    Services --> Models
    Services --> Mail
    Models -->|"Parameterized Queries (%s)"| MySQL
    MySQL --- Vol
```

**Explanation:** Illustrates the three-tier architecture connecting browser clients to modular Flask Blueprints, business services, parameterized PyMySQL repositories, and persistent MySQL 8.0 storage.

---

### Figure 2: User Workflow

```mermaid
flowchart TD
    Start(["Visit Landing Page (/)"]) --> HasAcc{"Has Account?"}
    HasAcc -- "No" --> Reg["Register (/register)"] --> Login["Sign In (/login)"]
    HasAcc -- "Yes" --> Login
    Login --> Valid{"Credentials Valid?"}
    Valid -- "No" --> Forgot{"Forgot Password?"}
    Forgot -- "Yes" --> Reset["Request Reset Token (/forgot-password)<br/>Set New Password (/reset-password/token)"] --> Login
    Forgot -- "No" --> Login
    Valid -- "Yes" --> Dash["View Dashboard (/dashboard)"]
    Dash --> Add["Add Expense (/expenses/add)"]
    Dash --> Hist["Browse/Filter History (/expenses/history)"]
    Hist --> Edit["Edit / Delete Expense"]
    Dash --> An["Interactive Analytics (/analytics)"]
    Dash --> Prof["Profile & Password Change (/profile)"]
    Prof --> Logout["Sign Out (POST /logout)"] --> Start
```

**Explanation:** Traces the complete end-to-end journey of a user from initial discovery through authentication, expense tracking, analytics exploration, and secure logout.

---

### Figure 3: Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    USERS ||--o{ TRANSACTIONS : "creates & owns"

    USERS {
        int id PK "UNSIGNED AUTO_INCREMENT"
        varchar(50) first_name "NOT NULL"
        varchar(50) last_name "NOT NULL"
        varchar(120) email UK "UNIQUE NOT NULL"
        varchar(50) username UK "UNIQUE NOT NULL"
        varchar(255) password_hash "NOT NULL"
        timestamp created_at "DEFAULT CURRENT_TIMESTAMP"
    }

    TRANSACTIONS {
        int id PK "UNSIGNED AUTO_INCREMENT"
        int user_id FK "REFERENCES users(id) ON DELETE CASCADE"
        decimal(12_2) amount "NOT NULL, CHECK (amount > 0)"
        varchar(50) category "NOT NULL, CHECK (9 categories)"
        varchar(255) description "NOT NULL"
        date transaction_date "NOT NULL"
        timestamp created_at "DEFAULT CURRENT_TIMESTAMP"
        timestamp updated_at "ON UPDATE CURRENT_TIMESTAMP"
    }
```

**Explanation:** Captures the normalized `1:N` relational schema ensuring referential integrity, strict positive decimal amounts, and category constraints.

---

### Figure 4: Database Architecture

```mermaid
flowchart LR
    subgraph AppPool["Flask Request Context (g.db)"]
        Conn["PyMySQL Connection (DictCursor, utf8mb4)"]
    end

    subgraph Schema["MySQL 8.0 - InnoDB Engine"]
        U["users Table<br/>PK: id<br/>UQ: email, username"]
        T["transactions Table<br/>PK: id, FK: user_id<br/>IDX: (user_id, transaction_date)<br/>IDX: (user_id, category)<br/>IDX: (user_id, amount)"]
    end

    subgraph Storage["Docker Persistent Layer"]
        Disk[("/var/lib/mysql<br/>Volume: mysql_data")]
    end

    Conn -->|"Parameterized SELECT / INSERT / UPDATE / DELETE"| U
    Conn -->|"Scoped WHERE user_id = %s"| T
    U -->|"1:N Cascade"| T
    Schema --> Disk
```

**Explanation:** Details how request-scoped PyMySQL connections interact with indexed InnoDB tables persisted to the `mysql_data` volume.

---

### Figure 5: CRUD Operations Workflow

```mermaid
sequenceDiagram
    actor U as Authenticated User
    participant R as Expense Blueprint
    participant F as ExpenseForm (WTForms)
    participant S as Expense Service
    participant M as Transaction Model
    participant DB as MySQL 8.0

    U->>R: POST /expenses/add (or edit/delete)
    R->>F: Validate CSRF token & fields
    alt Validation fails
        F-->>R: Field errors
        R-->>U: HTTP 400 with inline errors
    else Validation succeeds
        R->>S: Call add/update/delete(user_id=session.user_id)
        S->>M: Execute parameterized SQL scoped by user_id
        M->>DB: SQL Query + Commit / Rollback
        DB-->>M: Result / Rowcount
        M-->>S: Record or boolean
        S-->>R: Success or Not Found (foreign ID)
        R-->>U: Flash message & Redirect (or HTTP 404)
    end
```

**Explanation:** Highlights server-side CSRF validation, business rule checks, and strict ownership verification (`AND user_id = %s`) across every write operation.

---

### Figure 6: Authentication Workflow

```mermaid
sequenceDiagram
    actor U as User
    participant A as Auth Blueprint
    participant S as Auth Service
    participant W as Werkzeug / itsdangerous
    participant Mail as Flask-Mail
    participant DB as MySQL users

    U->>A: POST /register
    A->>S: Check email/username uniqueness
    S->>W: generate_password_hash(password)
    S->>DB: INSERT hashed user record
    DB-->>A: Created -> Redirect /login

    U->>A: POST /login
    A->>S: Lookup by username or email
    S->>W: check_password_hash(stored, input)
    alt Valid
        A->>A: session.clear() & set user_id (HttpOnly, SameSite=Lax)
        A-->>U: Redirect /dashboard
    else Invalid
        A-->>U: HTTP 401 generic error message
    end

    U->>A: POST /forgot-password
    A->>S: Generate timed token (30 min expiry)
    S->>Mail: Dispatch reset link email
```

**Explanation:** Demonstrates salted password hashing, session fixation protection, generic error messaging to prevent enumeration, and stateless timed password reset tokens.

---

### Figure 7: DevOps Lifecycle

```mermaid
flowchart LR
    Plan["1. Plan<br/>Requirements & ER Design"] --> Code["2. Code<br/>Flask, MySQL, Bootstrap"]
    Code --> Build["3. Build<br/>Dockerfile & Compose"]
    Build --> Test["4. Test<br/>Flake8 & pytest (MySQL 8)"]
    Test --> Release["5. Release<br/>GitHub Actions & GHCR"]
    Release --> Deploy["6. Deploy<br/>Containerized Runtime"]
    Deploy --> Monitor["7. Operate & Monitor<br/>/health & Container Logs"]
    Monitor --> Plan
```

**Explanation:** Maps the continuous DevOps lifecycle adopted in this mini-project from architecture design to automated health monitoring.

---

### Figure 8: Technology Stack

```mermaid
flowchart TB
    subgraph FE["Frontend Stack"]
        H["HTML5 & CSS3"]
        J["JavaScript (ES6)"]
        B["Bootstrap 5 & Icons"]
        C["Chart.js 4"]
    end

    subgraph BE["Backend Stack"]
        P["Python 3.12 / 3.13"]
        FL["Flask 3.1"]
        FW["Flask-WTF & WTForms"]
        FM["Flask-Mail & itsdangerous"]
        WZ["Werkzeug Hashing"]
        GN["Gunicorn WSGI"]
    end

    subgraph DB["Database Stack"]
        MY["MySQL 8.0 (InnoDB)"]
        PM["PyMySQL + Cryptography"]
    end

    subgraph DO["DevOps Stack"]
        GT["Git & GitHub"]
        DK["Docker & Docker Compose"]
        GA["GitHub Actions CI/CD"]
        PT["pytest & flake8"]
    end

    FE --> BE --> DB
    DO -.-> FE
    DO -.-> BE
    DO -.-> DB
```

**Explanation:** Summarizes the technologies powering each layer of the application and its automated engineering workflow.

---

### Figure 9: Docker Deployment Architecture

```mermaid
flowchart TB
    Host["Host Machine (Windows / Linux)"]
    Port["Port Mapping: localhost:5000 -> web:5000"]

    subgraph Net["Docker Bridge Network: expense_net"]
        Web["Container: expense_tracker_web<br/>Image: python:3.12-slim + Gunicorn<br/>User: appuser (non-root)<br/>Healthcheck: GET /health"]
        DB["Container: expense_tracker_mysql<br/>Image: mysql:8.0<br/>Healthcheck: mysqladmin ping"]
    end

    Vol[("Named Volume: mysql_data<br/>/var/lib/mysql")]
    Init["Bind Mount (ro):<br/>./database/schema.sql"]

    Host --- Port --> Web
    Web -->|"depends_on: service_healthy<br/>DB_HOST=db:3306"| DB
    DB --- Vol
    Init -.->|"First boot init"| DB
```

**Explanation:** Shows container isolation over the internal `expense_net` bridge network, startup ordering via health checks, non-root execution, and volume-backed persistence.

---

### Figure 10: End-to-End CI/CD Pipeline Architecture

```mermaid
flowchart LR
    Dev["Developer<br/>(VS Code)"] --> Push["Git Push<br/>(main / PR)"]
    Push --> Repo["GitHub Repository<br/>(Branches & Secrets)"]
    Repo --> GHA["GitHub Actions<br/>(ci.yml & cd.yml)"]
    GHA --> Build["Build<br/>(Python 3.12 + deps + flake8)"]
    Build --> Test["Automated Testing<br/>(Pytest + MySQL 8.0 Service)"]
    Test --> Docker["Docker Image Build<br/>(Buildx + /health smoke + GHCR)"]
    Docker --> Deploy["Deployment<br/>(Render Hook / SSH Compose)"]
```

**Explanation:** Depicts the complete automated DevOps delivery chain from developer commit through source control, CI build, automated MySQL-backed testing, Docker image packaging, and secret-protected continuous deployment.

---

### Figure 10b: Detailed GitHub Actions CI/CD Workflow

```mermaid
flowchart LR
    Trigger["Push / PR<br/>(main, develop, demo/**)"] --> Lint["Flake8 Lint"]
    Lint --> MySQLSvc["Start MySQL 8.0 Service &<br/>Load database/schema.sql"]
    MySQLSvc --> Pytest["Run pytest + JUnit/Coverage"]
    Pytest --> Pass{"CI Tests<br/>Passed?"}
    Pass -- "No" --> Fail["Fail Fast (Red X)<br/>Skip Docker & Deploy"]
    Pass -- "Yes" --> BuildImg["Build Docker Image &<br/>Smoke Check /health"]
    BuildImg --> Gate{"Push to main?"}
    Gate -- "No" --> Done["CI Complete"]
    Gate -- "Yes" --> Publish["Publish Image to GHCR"]
    Publish --> CD["cd.yml (workflow_run)<br/>Detect GitHub Secrets"]
    CD --> Target["Deploy via Render Hook<br/>or SSH Docker Compose"]
```

**Explanation:** Shows the fail-fast quality gate inside `ci.yml` (preventing broken code from reaching Docker build or deployment) and the chained `cd.yml` workflow triggered via `workflow_run` only on successful `main` builds.

---

### Figure 11: Application Deployment Workflow

```mermaid
flowchart TD
    Env["1. Configure .env from .env.example"] --> Build["2. docker compose up --build -d"]
    Build --> InitDB["3. MySQL starts & executes schema.sql"]
    InitDB --> Healthy{"4. MySQL Healthcheck<br/>Passing?"}
    Healthy -- "Wait" --> InitDB
    Healthy -- "Yes" --> WaitRetry["5. Flask waits via wait_for_db() retry loop"]
    WaitRetry --> Gunicorn["6. Gunicorn serves app on :5000"]
    Gunicorn --> Probe["7. GET /health returns HTTP 200"]
    Probe --> Ready(["Application Ready for Users"])
```

**Explanation:** Details the deterministic boot sequence ensuring MySQL is initialized and healthy before Gunicorn accepts traffic.

---

### Figure 12: Future Enhancement Roadmap

```mermaid
flowchart LR
    V1["Current (v1.0)<br/>Auth, CRUD, 5 Charts,<br/>Docker Compose, CI"] --> V2["Phase A (v1.5)<br/>Monthly Budgets, Alerts,<br/>CSV / PDF Export"]
    V2 --> V3["Phase B (v2.0)<br/>Income Tracking, Recurring<br/>Bills & Alembic Migrations"]
    V3 --> V4["Phase C (v2.5)<br/>Multi-Currency API,<br/>Receipt OCR Upload"]
    V4 --> V5["Phase D (v3.0)<br/>HTTPS Reverse Proxy, Cloud CD,<br/>Prometheus & Grafana"]
```

**Explanation:** Outlines the realistic evolution path from the implemented academic release (`v1.0`) toward full production SaaS and observability capabilities.
