"""Password hashing (bcrypt), policy enforcement, and opaque session token helpers."""

from __future__ import annotations

import hashlib
import re
import secrets

import bcrypt

_COMMON_WEAK = frozenset({"password", "password123!", "admin12345!", "qwerty12345!", "safewithme1!"})


def validate_password_strength(password: str) -> list[str]:
    """Return list of unmet password-policy requirements (empty list = valid)."""
    errors: list[str] = []
    if len(password) < 10:
        errors.append("Password must be at least 10 characters long.")
    if len(password) > 128:
        errors.append("Password must not exceed 128 characters.")
    if not re.search(r"[A-Z]", password):
        errors.append("Password must contain at least one uppercase letter.")
    if not re.search(r"[a-z]", password):
        errors.append("Password must contain at least one lowercase letter.")
    if not re.search(r"\d", password):
        errors.append("Password must contain at least one digit.")
    if not re.search(r"[^A-Za-z0-9]", password):
        errors.append("Password must contain at least one special character.")
    if password.lower() in _COMMON_WEAK:
        errors.append("Password is too common.")
    return errors


def hash_password(password: str) -> str:
    """Hash password with bcrypt (random salt, cost factor 12)."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Constant-time bcrypt password verification."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )
    except (ValueError, TypeError):
        return False


def generate_session_token() -> tuple[str, str]:
    """Generate a cryptographically random opaque bearer token and its SHA-256 digest."""
    raw = secrets.token_urlsafe(32)
    digest = hash_session_token(raw)
    return raw, digest


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
