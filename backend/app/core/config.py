"""Configuration (variables d'environnement) et journalisation."""
import logging
import os
from datetime import datetime, timezone

# SQLite gives a zero-setup local run; Docker Compose overrides this with PostgreSQL.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./waternettwin.db")
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:8080").split(",")]
TWIN_EPOCH = datetime.fromisoformat(os.getenv("TWIN_EPOCH", "2026-12-10T00:00:00+00:00"))
DEFAULT_CREWS = int(os.getenv("MAINTENANCE_CREWS", "3"))
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")


def setup_logging():
    logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(levelname)s %(name)s | %(message)s")
    for noisy in ("wntr", "matplotlib"):
        logging.getLogger(noisy).setLevel(logging.ERROR)


def utcnow():
    return datetime.now(timezone.utc)
