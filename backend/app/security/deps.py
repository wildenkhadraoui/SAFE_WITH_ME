"""FastAPI authentication and RBAC authorization dependencies (fail-closed)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.auth import User, UserSession
from app.models.foundation import AuditLog
from app.security.passwords import hash_session_token
from app.security.rbac import has_permission


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def extract_bearer_token(request: Request) -> str | None:
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        tok = auth[7:].strip()
        return tok if tok else None
    return None


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    """Resolve authenticated, active, approved user from opaque SHA-256 hashed Bearer session."""
    token = extract_bearer_token(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token_digest = hash_session_token(token)
    session_row = db.scalar(select(UserSession).where(UserSession.token_hash == token_digest))
    now = datetime.now(UTC)
    if session_row is None or session_row.revoked_at is not None or _as_utc(session_row.expires_at) <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.scalar(select(User).where(User.id == session_row.user_id))
    if user is None or not user.is_active or not user.is_approved:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive or pending administrator approval.",
        )
    return user


def require_permission(permission: str) -> Callable[..., User]:
    """Dependency enforcing backend RBAC permission checks and auditing denied attempts."""

    def _checker(
        request: Request,
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        if not has_permission(user.role, permission):
            db.add(
                AuditLog(
                    actor=user.username,
                    action="authz.denied",
                    resource_type="endpoint",
                    resource_id=request.url.path,
                    outcome="denied",
                    details=f"role={user.role} required_permission={permission}",
                )
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions (requires '{permission}').",
            )
        return user

    return _checker
