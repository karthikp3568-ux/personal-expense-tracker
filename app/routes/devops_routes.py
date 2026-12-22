"""DevOps Showcase route explaining every DevOps feature implemented in this project."""

import os
import platform
import time
from flask import Blueprint, current_app, render_template
from app import db as db_module
from app.routes import ops_routes

devops_bp = Blueprint("devops", __name__)

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

DEVOPS_ARTIFACTS = [
    ("Dockerfile", "Hardened non-root Python 3.12-slim + Gunicorn container image", "Containerization"),
    ("docker-compose.yml", "Multi-container Flask + MySQL 8.0 with volume & health checks", "Orchestration"),
    ("docker-compose.monitoring.yml", "Optional Prometheus (:9090) & Grafana (:3000) stack", "Observability"),
    ("monitoring/prometheus.yml", "15s scrape config targeting Flask /metrics endpoint", "Observability"),
    (".github/workflows/ci.yml", "Flake8, MySQL 8.0, migration check, Pytest, Docker build, GHCR", "CI Pipeline"),
    (".github/workflows/cd.yml", "Chained deployment gated on CI success via GitHub Secrets", "CD Pipeline"),
    ("render.yaml", "Infrastructure-as-Code Blueprint for Docker cloud hosting", "IaC / Hosting"),
    ("database/schema.sql", "15 normalized MySQL 8.0 InnoDB tables with constraints & indexes", "Database"),
    ("database/migrations/001_v3_expansion.sql", "Idempotent MySQL 8.0 upgrade migration script", "Migrations"),
    ("scripts/verify_docker.ps1", "Automated PowerShell Compose, DB & persistence verifier", "Automation"),
    (".flake8", "Enforced PEP 8 / code-quality linting configuration", "Code Quality"),
    (".env.example", "Secret-free environment configuration template", "Config / DevSecOps"),
]

DEVOPS_PILLARS = [
    {
        "title": "Version Control & Git Branching",
        "badge": "Git + GitHub",
        "icon": "bi-git",
        "color": "#f97316",
        "why": (
            "Every feature is isolated on its own branch before merging through pull/integration gates "
            "so broken code never lands directly on main."
        ),
        "points": [
            "Structured main <- develop <- feature/* branching model",
            "Descriptive conventional commits across every release",
            "Secret-free repo enforced via .gitignore (.env and *.db excluded)",
            "Synced live to GitHub (origin/main & origin/develop)",
        ],
    },
    {
        "title": "Docker Containerization",
        "badge": "Dockerfile",
        "icon": "bi-box-seam",
        "color": "#0ea5e9",
        "why": (
            "Packages Python, dependencies, Gunicorn, and source code into one immutable image "
            "— eliminating 'works on my machine' errors."
        ),
        "points": [
            "Slim python:3.12-slim base image with layer-cached pip install",
            "Runs as non-root appuser for hardened container security",
            "Gunicorn WSGI server (--workers 1 --threads 8) for consistent metrics",
            "Built-in Docker HEALTHCHECK probing /health every 30s",
        ],
    },
    {
        "title": "Multi-Container Orchestration",
        "badge": "Docker Compose",
        "icon": "bi-diagram-3",
        "color": "#2563eb",
        "why": (
            "Starts the entire application and MySQL 8.0 database together using a single command: "
            "docker compose up --build."
        ),
        "points": [
            "Isolated internal bridge network (expense_net)",
            "Persistent named volume (mysql_data) surviving container restarts",
            "MySQL mysqladmin ping health check + depends_on service_healthy",
            "Application-level wait_for_db() startup retry loop",
        ],
    },
    {
        "title": "Continuous Integration (CI)",
        "badge": "GitHub Actions",
        "icon": "bi-arrow-repeat",
        "color": "#10b981",
        "why": (
            "Every push and pull request automatically verifies code quality, database migrations, "
            "automated tests, and Docker build integrity."
        ),
        "points": [
            "Flake8 static code quality linting across app/ and tests/",
            "Real MySQL 8.0 service container initialized from database/schema.sql",
            "Idempotency check running 001_v3_expansion.sql twice on MySQL 8.0",
            "Automated Pytest suite with JUnit XML & coverage report artifacts",
            "Docker Buildx image build + /health/live & /metrics smoke checks",
        ],
    },
    {
        "title": "Continuous Deployment (CD)",
        "badge": "workflow_run",
        "icon": "bi-rocket-takeoff",
        "color": "#8b5cf6",
        "why": (
            "Releases happen automatically ONLY after CI passes on main — keeping credentials "
            "strictly inside GitHub Secrets."
        ),
        "points": [
            "Chained cd.yml triggered strictly on CI success on main",
            "Publishes SHA-tagged & latest images to GHCR (lowercase repo ref)",
            "Supports Render Blueprint hook OR SSH Docker Compose rollout",
            "Retry health probe confirms deployed app is healthy post-rollout",
        ],
    },
    {
        "title": "Automated Testing & Quality Gates",
        "badge": "Pytest + Flake8",
        "icon": "bi-check2-all",
        "color": "#14b8a6",
        "why": (
            "Prevents regressions across authentication, financial math, security boundaries, "
            "and UI integrations before any release."
        ),
        "points": [
            "Automated suite covering Auth, CRUD, Budgets, Income, Recurring & Goals",
            "v3.0 tests for Subscriptions, Notifications, Shared Splits, Assistant & Exports",
            "Dedicated CSRF-enabled test and cross-user IDOR isolation tests",
            "Peer-review regression tests (backslash redirects, Command Palette URLs)",
        ],
    },
    {
        "title": "Observability & Monitoring",
        "badge": "Prometheus + Grafana",
        "icon": "bi-activity",
        "color": "#ec4899",
        "why": (
            "Gives real-time visibility into uptime, database availability, and HTTP traffic "
            "so operators detect outages before users do."
        ),
        "points": [
            "Kubernetes-style /health/live and /health/ready probes",
            "Prometheus exposition endpoint at /metrics (version, uptime, db_up, requests)",
            "5-second TTL cache on DB probe inside /metrics to prevent scrape DoS",
            "Optional docker-compose.monitoring.yml adding Prometheus & Grafana",
        ],
    },
    {
        "title": "DevSecOps & Security Hardening",
        "badge": "Security First",
        "icon": "bi-shield-lock",
        "color": "#ef4444",
        "why": (
            "Embeds security controls directly into code, config, and CI instead of bolting "
            "them on after deployment."
        ),
        "points": [
            "Werkzeug salted password hashing & HttpOnly/SameSite session cookies",
            "Global Flask-WTF CSRF protection & shared safe-redirect validator",
            "100% parameterized SQL queries & strict per-user IDOR scoping",
            "MAX_CONTENT_LENGTH (8 MB), Pillow bomb guards & CSV formula neutralization",
            "Optional DB_SSL_CA TLS connections & METRICS_TOKEN bearer auth",
        ],
    },
    {
        "title": "Config, Migrations & Automation",
        "badge": "IaC & Scripts",
        "icon": "bi-sliders",
        "color": "#6366f1",
        "why": (
            "Eliminates manual setup steps and ensures every environment (local Windows, Docker, "
            "CI, cloud) behaves consistently."
        ),
        "points": [
            "Environment-driven config.py (dev / testing / production classes)",
            "MySQL 8.0 compatible idempotent SQL migration (001_v3_expansion.sql)",
            "Render Infrastructure-as-Code Blueprint (render.yaml)",
            "PowerShell verification script (scripts/verify_docker.ps1)",
        ],
    },
]

PIPELINE_STAGES = [
    ("1. Developer", "VS Code / PowerShell", "bi-code-slash", "#2563eb"),
    ("2. Git Push", "main / PR / develop", "bi-git", "#f97316"),
    ("3. GitHub Repo", "Branches & Secrets", "bi-github", "#0f172a"),
    ("4. CI Build", "Python 3.12 + Flake8", "bi-gear", "#0ea5e9"),
    ("5. Automated Tests", "MySQL 8.0 + Pytest", "bi-check2-circle", "#10b981"),
    ("6. Docker Build", "Buildx + /health smoke", "bi-box-seam", "#6366f1"),
    ("7. GHCR + CD", "Image push & deploy", "bi-rocket-takeoff", "#8b5cf6"),
    ("8. Monitor", "Prometheus /metrics", "bi-activity", "#ec4899"),
]


@devops_bp.route("/devops")
def index():
    """Render the interactive DevOps & CI/CD Showcase page."""
    route_count = sum(1 for r in current_app.url_map.iter_rules() if r.endpoint != "static")
    blueprint_count = len(current_app.blueprints)
    db_ok = db_module.check_db_connection(current_app)
    uptime_sec = round(max(time.monotonic() - ops_routes._START_TIME, 0.0), 1)
    with ops_routes._METRICS_LOCK:
        total_requests = ops_routes._TOTAL_REQUESTS

    artifacts = []
    for rel_path, desc, category in DEVOPS_ARTIFACTS:
        full_path = os.path.join(PROJECT_ROOT, rel_path.replace("/", os.sep))
        artifacts.append(
            {
                "path": rel_path,
                "description": desc,
                "category": category,
                "present": os.path.exists(full_path),
            }
        )

    live_stats = {
        "app_version": current_app.config.get("APP_VERSION", "3.0.0"),
        "python_version": platform.python_version(),
        "blueprint_count": blueprint_count,
        "route_count": route_count,
        "db_connected": db_ok,
        "uptime_sec": uptime_sec,
        "total_requests": total_requests,
        "artifacts_present": sum(1 for a in artifacts if a["present"]),
        "artifacts_total": len(artifacts),
    }

    return render_template(
        "devops/index.html",
        pillars=DEVOPS_PILLARS,
        pipeline_stages=PIPELINE_STAGES,
        artifacts=artifacts,
        live_stats=live_stats,
        repo_url="https://github.com/karthikp3568-ux/personal-expense-tracker",
    )
