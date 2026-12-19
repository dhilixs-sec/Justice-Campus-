"""Application configuration loaded from environment variables."""
from __future__ import annotations

import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
FRONTEND_DIR = BASE_DIR / "frontend"

load_dotenv(BASE_DIR / ".env")

DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def _load_or_create_secret() -> str:
    env_secret = os.getenv("JWT_SECRET", "").strip()
    if env_secret:
        if len(env_secret) < 32:
            raise RuntimeError("JWT_SECRET must be at least 32 characters long.")
        return env_secret

    secret_file = DATA_DIR / ".jwt_secret"
    if secret_file.exists():
        stored = secret_file.read_text(encoding="utf-8").strip()
        if len(stored) >= 32:
            return stored

    generated = secrets.token_urlsafe(48)
    secret_file.write_text(generated, encoding="utf-8")
    try:
        os.chmod(secret_file, 0o600)
    except OSError:
        pass
    return generated


APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
APP_HOST = os.getenv("APP_HOST", "127.0.0.1").strip()
APP_PORT = int(os.getenv("APP_PORT", "8000"))

JWT_SECRET = _load_or_create_secret()
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256").strip()
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "480"))
SESSION_COOKIE_NAME = "jc_session"
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").strip().lower() == "true"

DATABASE_URL = os.getenv("DATABASE_URL", "").strip() or f"sqlite:///{(DATA_DIR / 'justice_campus.db').as_posix()}"

ALLOW_ANONYMOUS_REPORTING = os.getenv("ALLOW_ANONYMOUS_REPORTING", "true").strip().lower() == "true"
ANONYMOUS_ALLOWED_CATEGORIES = {
    c.strip()
    for c in os.getenv(
        "ANONYMOUS_ALLOWED_CATEGORIES",
        "Bullying,Harassment,Discrimination,Campus Facilities,Other Issues",
    ).split(",")
    if c.strip()
}

SLA_SUBMITTED_HOURS = int(os.getenv("SLA_SUBMITTED_HOURS", "48"))
SLA_UNDER_REVIEW_HOURS = int(os.getenv("SLA_UNDER_REVIEW_HOURS", "72"))
SLA_IN_PROGRESS_HOURS = int(os.getenv("SLA_IN_PROGRESS_HOURS", "168"))

MAX_EVIDENCE_FILES = 3
MAX_EVIDENCE_BYTES = 5 * 1024 * 1024  # 5 MB

COMPLAINT_CATEGORIES = [
    "Bullying",
    "Harassment",
    "Discrimination",
    "Academic Issues",
    "Hostel Issues",
    "Campus Facilities",
    "Other Issues",
]

COMPLAINT_STATUSES = [
    "Submitted",
    "Under Review",
    "In Progress",
    "Resolved",
    "Closed",
]

COMPLAINT_PRIORITIES = ["Low", "Medium", "High", "Critical"]

ALLOWED_STATUS_TRANSITIONS = {
    "Submitted": {"Under Review", "In Progress", "Resolved", "Closed"},
    "Under Review": {"In Progress", "Resolved", "Closed", "Submitted"},
    "In Progress": {"Under Review", "Resolved", "Closed"},
    "Resolved": {"Closed", "In Progress"},
    "Closed": set(),
}

ALLOWED_UPLOAD_TYPES = {
    ".png": {"mime": "image/png", "magic": [b"\x89PNG\r\n\x1a\n"]},
    ".jpg": {"mime": "image/jpeg", "magic": [b"\xff\xd8\xff"]},
    ".jpeg": {"mime": "image/jpeg", "magic": [b"\xff\xd8\xff"]},
    ".pdf": {"mime": "application/pdf", "magic": [b"%PDF-"]},
    ".txt": {"mime": "text/plain", "magic": []},
}
