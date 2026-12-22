"""Application entry point for local development and Gunicorn WSGI server."""

import logging
import os
from app import create_app
from app.db import wait_for_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

app = create_app()

# Perform startup retry only when running directly or when explicitly requested
if os.environ.get("WAIT_FOR_DB_ON_START", "false").lower() in {"1", "true", "yes"}:
    wait_for_db(app)

if __name__ == "__main__":
    wait_for_db(app)
    port = int(os.environ.get("APP_PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=app.config.get("DEBUG", False))
