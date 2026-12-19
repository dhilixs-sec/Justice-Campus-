"""Security primitives: Argon2id hashing, JWT sessions, HttpOnly cookies, CSRF guard, RBAC, and rate limiting."""
from __future__ import annotations

import base64
import hashlib
import re
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Deque, Dict, Optional, Tuple

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from backend.config import (
    ALLOWED_UPLOAD_TYPES,
    COOKIE_SECURE,
    JWT_ALGORITHM,
    JWT_EXPIRE_MINUTES,
    JWT_SECRET,
    MAX_EVIDENCE_BYTES,
    SESSION_COOKIE_NAME,
    UPLOAD_DIR,
)
from backend.database import get_db
from backend.models import AuditLog, Complaint, User

_hasher = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)

# Simple in-memory sliding-window rate limiter for auth endpoints
_RATE_BUCKETS: Dict[str, Deque[float]] = defaultdict(deque)


def check_rate_limit(key: str, max_attempts: int = 12, window_seconds: int = 60) -> None:
    now = time.monotonic()
    bucket = _RATE_BUCKETS[key]
    cutoff = now - window_seconds
    while bucket and bucket[0] < cutoff:
        bucket.popleft()
    if len(bucket) >= max_attempts:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Please wait a minute and try again.",
        )
    bucket.append(now)


def reset_rate_limits() -> None:
    _RATE_BUCKETS.clear()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, ValueError):
        return False


def create_access_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=JWT_EXPIRE_MINUTES)
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "scope": user.admin_scope or "",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.PyJWTError:
        return None


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        max_age=JWT_EXPIRE_MINUTES * 60,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        path="/",
    )


def extract_token_from_request(request: Request) -> Optional[str]:
    cookie_token = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie_token:
        return cookie_token
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:].strip() or None
    return None


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    if request.client:
        return str(request.client.host)[:64]
    return "unknown"


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = extract_token_from_request(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid. Please sign in again.",
        )
    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account not found or inactive.",
        )
    return user


def require_student(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "student":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student access required.",
        )
    return current_user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authorized administrator access required.",
        )
    return current_user


def require_super_admin(current_user: User = Depends(require_admin)) -> User:
    if current_user.admin_scope != "super_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chief Grievance Officer (Super Admin) permission required.",
        )
    return current_user


def admin_can_access_complaint(user: User, complaint: Complaint) -> bool:
    if user.role != "admin":
        return False
    if user.admin_scope == "super_admin":
        return True
    if user.department_id is None:
        return False
    return complaint.assigned_authority_id == user.department_id


def verify_complaint_access(user: User, complaint: Complaint) -> None:
    if user.role == "student":
        if complaint.student_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You can only view your own complaints.",
            )
        return
    if user.role == "admin":
        if not admin_can_access_complaint(user, complaint):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. This complaint is outside your assigned authority permissions.",
            )
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")


def log_audit(
    db: Session,
    action: str,
    user: Optional[User] = None,
    target_type: str = "",
    target_id: str = "",
    details: str = "",
    ip_address: str = "",
) -> None:
    entry = AuditLog(
        actor_user_id=user.id if user else None,
        actor_email=user.email if user else "system",
        actor_role=user.role if user else "system",
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        details=details[:1000],
        ip_address=ip_address[:64],
    )
    db.add(entry)


def sanitize_filename(name: str) -> str:
    base = Path(name).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned[:160] or "evidence"


def save_validated_evidence(filename: str, data_base64: str) -> Tuple[str, str, str, int, str]:
    """Validate extension, size, and magic bytes before saving outside the web root.

    Returns (safe_original_name, stored_filename, mime_type, size_bytes, sha256_hex).
    """
    safe_original = sanitize_filename(filename)
    ext = Path(safe_original).suffix.lower()
    if ext not in ALLOWED_UPLOAD_TYPES:
        allowed = ", ".join(sorted(ALLOWED_UPLOAD_TYPES.keys()))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: {allowed}.",
        )

    payload_b64 = data_base64.strip()
    if "," in payload_b64 and payload_b64.startswith("data:"):
        payload_b64 = payload_b64.split(",", 1)[1]

    # Guard before decoding huge payloads
    if len(payload_b64) > int(MAX_EVIDENCE_BYTES * 1.4) + 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Evidence file exceeds the 5 MB size limit.",
        )

    try:
        raw = base64.b64decode(payload_b64, validate=True)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid base64 encoding for evidence file.",
        )

    if len(raw) == 0:
        raise HTTPException(status_code=400, detail="Evidence file is empty.")
    if len(raw) > MAX_EVIDENCE_BYTES:
        raise HTTPException(status_code=400, detail="Evidence file exceeds the 5 MB size limit.")

    spec = ALLOWED_UPLOAD_TYPES[ext]
    magics = spec["magic"]
    if magics and not any(raw.startswith(m) for m in magics):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File content does not match the '{ext}' file format.",
        )
    if ext == ".txt":
        try:
            raw.decode("utf-8")
        except UnicodeDecodeError:
            raise HTTPException(status_code=400, detail="Text evidence must be valid UTF-8.")

    stored_name = f"{uuid.uuid4().hex}{ext}"
    dest = (UPLOAD_DIR / stored_name).resolve()
    if UPLOAD_DIR.resolve() not in dest.parents:
        raise HTTPException(status_code=400, detail="Invalid upload destination.")

    dest.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    return safe_original, stored_name, spec["mime"], len(raw), digest
