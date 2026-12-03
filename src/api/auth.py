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
REVOKED_TOKENS_PATH = PROJECT_ROOT / "logs" / "revoked_tokens.jsonl"
DEV_SECRET_PATH = PROJECT_ROOT / "logs" / ".auth_secret"

SESSION_COOKIE_NAME = "astra_session"
SESSION_TTL_SECONDS = 60 * 60 * 12  # 12 hours
PBKDF2_ITERATIONS = 210_000

# In-memory brute-force protection: {email: [failure_timestamps]}
_FAILED_LOGINS: dict[str, list[float]] = defaultdict(list)
_REVOKED_JTIS: dict[str, int] = {}
_REVOKED_LOADED_FROM: Path | None = None
MAX_FAILURES = 5
LOCKOUT_WINDOW_SECONDS = 300  # 5 minutes

EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")

_EPHEMERAL_DEV_SECRET = secrets.token_bytes(32)
_CACHED_DEV_SECRET: bytes | None = None


def _get_signing_secret() -> bytes:
    global _CACHED_DEV_SECRET
    secret = os.getenv("ASTRA_AUTH_SECRET")
    if secret:
        return secret.encode("utf-8")
    if _CACHED_DEV_SECRET is not None:
        return _CACHED_DEV_SECRET
    try:
        if DEV_SECRET_PATH.is_file():
            raw = DEV_SECRET_PATH.read_text(encoding="utf-8").strip()
            if raw:
                _CACHED_DEV_SECRET = bytes.fromhex(raw)
                return _CACHED_DEV_SECRET
        DEV_SECRET_PATH.parent.mkdir(parents=True, exist_ok=True)
        generated = secrets.token_bytes(32)
        DEV_SECRET_PATH.write_text(generated.hex(), encoding="utf-8")
        _CACHED_DEV_SECRET = generated
        return _CACHED_DEV_SECRET
    except Exception:
        # Ephemeral fallback if filesystem is read-only
        return _EPHEMERAL_DEV_SECRET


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


def _sync_revoked_jtis() -> None:
    global _REVOKED_LOADED_FROM
    now = int(time.time())
    if _REVOKED_LOADED_FROM != REVOKED_TOKENS_PATH:
        _REVOKED_JTIS.clear()
        _REVOKED_LOADED_FROM = REVOKED_TOKENS_PATH
        if REVOKED_TOKENS_PATH.is_file():
            with REVOKED_TOKENS_PATH.open("r", encoding="utf-8") as f:
                for line in f:
                    raw = line.strip()
                    if not raw:
                        continue
                    try:
                        rec = json.loads(raw)
                        jti = str(rec.get("jti", ""))
                        exp = int(rec.get("exp", 0))
                        if jti and exp >= now:
                            _REVOKED_JTIS[jti] = exp
                    except Exception:
                        continue
    expired = [k for k, exp in _REVOKED_JTIS.items() if exp < now]
    for k in expired:
        _REVOKED_JTIS.pop(k, None)


def _is_token_revoked(jti: str | None) -> bool:
    if not jti:
        return False
    _sync_revoked_jtis()
    return jti in _REVOKED_JTIS


def create_session_token(user_public: dict[str, Any]) -> str:
    payload = {
        "jti": secrets.token_hex(16),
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
        if _is_token_revoked(payload.get("jti")):
            return None
        return payload
    except Exception:
        return None


def revoke_session_token(token: str | None) -> None:
    payload = verify_session_token(token)
    if not payload:
        return
    jti = payload.get("jti")
    exp = int(payload.get("exp", 0))
    if not jti:
        return
    _sync_revoked_jtis()
    _REVOKED_JTIS[str(jti)] = exp
    REVOKED_TOKENS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with REVOKED_TOKENS_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"jti": str(jti), "exp": exp}) + "\n")


def revoke_request_session(request: Request) -> None:
    cookie_token = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie_token:
        revoke_session_token(cookie_token)
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        revoke_session_token(auth_header[7:].strip())


def set_session_cookie(response: Response, token: str) -> None:
    # Session-only cookie (no max_age/expires) so closing the browser ends the session.
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=os.getenv("ASTRA_COOKIE_SECURE", "false").lower() == "true",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")


def get_current_user_from_request(request: Request) -> dict[str, Any] | None:
    cookie_token = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie_token:
        claims = verify_session_token(cookie_token)
        if claims is not None:
            return claims
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return verify_session_token(auth_header[7:].strip())
    return None


def require_authenticated_user(request: Request) -> dict[str, Any]:
    """FastAPI dependency requiring a valid signed session cookie or Bearer token."""
    claims = get_current_user_from_request(request)
    if not claims:
        raise HTTPException(
            status_code=401,
            detail="Authentication required to access ASTRA product and models.",
        )
    return claims
