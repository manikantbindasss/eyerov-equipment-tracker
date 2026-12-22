"""Simple authentication helpers using Python's standard library.

Uses PBKDF2-HMAC-SHA256 for password hashing and HMAC-SHA256 signed tokens
so the project stays lightweight and easy to read with zero extra crypto deps.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path

from fastapi import Depends, Header, HTTPException, status

TOKEN_TTL_SECONDS = 60 * 60 * 12  # 12 hours
DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _load_or_create_secret() -> str:
    env_secret = os.getenv("APP_SECRET")
    if env_secret:
        return env_secret

    secret_file = Path(os.getenv("EQUIPMENT_SECRET_PATH", DEFAULT_DATA_DIR / ".secret"))
    secret_file.parent.mkdir(parents=True, exist_ok=True)
    if secret_file.exists():
        stored = secret_file.read_text(encoding="utf-8").strip()
        if stored:
            return stored

    generated = secrets.token_hex(32)
    secret_file.write_text(generated, encoding="utf-8")
    try:
        os.chmod(secret_file, 0o600)
    except OSError:
        pass
    return generated


SECRET_KEY = _load_or_create_secret().encode("utf-8")


def hash_password(password: str, salt: str | None = None) -> str:
    """Hash a plain-text password with a random salt."""
    if salt is None:
        salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        100_000,
    ).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plain-text password against a stored salt$hash string."""
    try:
        salt, _ = stored_hash.split("$", 1)
    except ValueError:
        return False
    candidate = hash_password(password, salt=salt)
    return hmac.compare_digest(candidate, stored_hash)


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def create_access_token(username: str, role: str) -> str:
    """Create an HMAC-signed token containing username, role, and expiry."""
    payload = {
        "sub": username,
        "role": role,
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }
    encoded_payload = _b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signature = hmac.new(SECRET_KEY, encoded_payload.encode("ascii"), hashlib.sha256).digest()
    return f"{encoded_payload}.{_b64encode(signature)}"


def decode_access_token(token: str) -> dict | None:
    """Validate token signature and expiration. Returns payload dict or None."""
    try:
        encoded_payload, encoded_sig = token.split(".", 1)
    except ValueError:
        return None

    expected_sig = _b64encode(
        hmac.new(SECRET_KEY, encoded_payload.encode("ascii"), hashlib.sha256).digest()
    )
    if not hmac.compare_digest(expected_sig, encoded_sig):
        return None

    try:
        payload = json.loads(_b64decode(encoded_payload).decode("utf-8"))
    except (ValueError, json.JSONDecodeError):
        return None

    if payload.get("exp", 0) < int(time.time()):
        return None
    if not payload.get("sub"):
        return None
    return payload


def get_current_user(authorization: str | None = Header(default=None)) -> dict:
    """FastAPI dependency that validates the Authorization: Bearer <token> header."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Please sign in to access equipment records.",
        )

    token = authorization.split(" ", 1)[1].strip()
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid. Please sign in again.",
        )

    return {"username": payload["sub"], "role": payload.get("role", "operator")}
