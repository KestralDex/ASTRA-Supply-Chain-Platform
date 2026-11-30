"""Secure Authentication & Session Management for ASTRA.

Uses PBKDF2-HMAC-SHA256 password hashing with per-user random salts,
HMAC-SHA256 signed session tokens, constant-time signature verification,
and in-memory login rate limiting.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

from fastapi import HTTPException, Request, Response

PROJECT_ROOT = Path(__file__).resolve().parents[2]
USERS_STORE_PATH = PROJECT_ROOT / "logs" / "users.jsonl"

SESSION_COOKIE_NAME = "astra_session"
SESSION_TTL_SECONDS = 60 * 60 * 12  # 12 hours
PBKDF2_ITERATIONS = 210_000

# In-memory brute-force protection: {email: [failure_timestamps]}
_FAILED_LOGINS: dict[str, list[float]] = defaultdict(list)
MAX_FAILURES = 5
LOCKOUT_WINDOW_SECONDS = 300  # 5 minutes

EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")


def _get_signing_secret() -> bytes:
    secret = os.getenv("ASTRA_AUTH_SECRET")
    if secret:
        return secret.encode("utf-8")
    # Ephemeral fallback for local dev if env var not set
    return _EPHEMERAL_DEV_SECRET


_EPHEMERAL_DEV_SECRET = secrets.token_bytes(32)


def validate_email(email: str) -> str:
    cleaned = email.strip().lower()
    if not EMAIL_RE.match(cleaned):
        raise HTTPException(status_code=400, detail="Please enter a valid work email address.")
    return cleaned


def validate_password_strength(password: str) -> None:
    if len(password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters.")
    if not any(c.isupper() for c in password):
        raise HTTPException(status_code=400, detail="Password must include an uppercase letter.")
    if not any(c.islower() for c in password):
        raise HTTPException(status_code=400, detail="Password must include a lowercase letter.")
    if not any(c.isdigit() for c in password):
        raise HTTPException(status_code=400, detail="Password must include a number.")


def hash_password(password: str, salt: bytes | None = None) -> tuple[str, str]:
    salt_bytes = salt or secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_bytes, PBKDF2_ITERATIONS)
    return base64.b64encode(salt_bytes).decode("ascii"), base64.b64encode(dk).decode("ascii")


def verify_password(password: str, salt_b64: str, hash_b64: str) -> bool:
    salt_bytes = base64.b64decode(salt_b64.encode("ascii"))
    _, computed = hash_password(password, salt=salt_bytes)
    return hmac.compare_digest(computed, hash_b64)


def _load_users() -> dict[str, dict[str, Any]]:
    users: dict[str, dict[str, Any]] = {}
    if not USERS_STORE_PATH.is_file():
        return users
    with USERS_STORE_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            raw = line.strip()
            if not raw:
                continue
            try:
                rec = json.loads(raw)
                users[rec["email"]] = rec
            except Exception:
                continue
    return users


def _append_user(record: dict[str, Any]) -> None:
    USERS_STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with USERS_STORE_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def register_user(full_name: str, email: str, organization: str, password: str) -> dict[str, Any]:
    clean_email = validate_email(email)
    validate_password_strength(password)
    clean_name = full_name.strip()
    if len(clean_name) < 2:
        raise HTTPException(status_code=400, detail="Full name must be at least 2 characters.")

    users = _load_users()
    if clean_email in users:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    salt_b64, hash_b64 = hash_password(password)
    record = {
        "user_id": f"USR-{secrets.token_hex(4).upper()}",
        "full_name": clean_name,
        "email": clean_email,
        "organization": organization.strip() or "Enterprise Ops",
        "role": "Operations Analyst",
        "salt": salt_b64,
        "password_hash": hash_b64,
        "created_at": int(time.time()),
    }
    _append_user(record)
    return {k: v for k, v in record.items() if k not in ("salt", "password_hash")}


def authenticate_user(email: str, password: str) -> dict[str, Any]:
    clean_email = validate_email(email)
    now = time.time()

    # Check rate limit
    recent_failures = [t for t in _FAILED_LOGINS[clean_email] if now - t < LOCKOUT_WINDOW_SECONDS]
    _FAILED_LOGINS[clean_email] = recent_failures
    if len(recent_failures) >= MAX_FAILURES:
        raise HTTPException(
            status_code=429,
            detail="Too many failed login attempts. Please wait 5 minutes before trying again.",
        )

    users = _load_users()
    user = users.get(clean_email)
    if not user or not verify_password(password, user["salt"], user["password_hash"]):
        _FAILED_LOGINS[clean_email].append(now)
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    _FAILED_LOGINS.pop(clean_email, None)
    return {k: v for k, v in user.items() if k not in ("salt", "password_hash")}


def create_session_token(user_public: dict[str, Any]) -> str:
    payload = {
        "sub": user_public["user_id"],
        "email": user_public["email"],
        "full_name": user_public["full_name"],
        "organization": user_public["organization"],
        "role": user_public["role"],
        "exp": int(time.time()) + SESSION_TTL_SECONDS,
    }
    payload_b64 = base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("ascii")
    sig = hmac.new(_get_signing_secret(), payload_b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{payload_b64}.{sig}"


def verify_session_token(token: str | None) -> dict[str, Any] | None:
    if not token or "." not in token:
        return None
    try:
        payload_b64, sig = token.split(".", 1)
        expected_sig = hmac.new(
            _get_signing_secret(), payload_b64.encode("ascii"), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            return None
        payload = json.loads(base64.urlsafe_b64decode(payload_b64.encode("ascii")).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=os.getenv("ASTRA_COOKIE_SECURE", "false").lower() == "true",
        max_age=SESSION_TTL_SECONDS,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")


def get_current_user_from_request(request: Request) -> dict[str, Any] | None:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
    return verify_session_token(token)
