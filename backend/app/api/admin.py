"""Phase 8 Administrator API: user/role management, sessions, immutable audit logs, security config."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import check_database_connection, get_db
from app.models.auth import User, UserSession
from app.models.foundation import AuditLog
from app.security.deps import require_permission
from app.security.passwords import hash_password, validate_password_strength
from app.security.rbac import ROLE_LABELS, ROLE_PERMISSIONS, VALID_ROLES

router = APIRouter(prefix="/admin", tags=["Administration"])


class AdminUserUpdateRequest(BaseModel):
    role: str | None = None
    is_active: bool | None = None
    is_approved: bool | None = None
    unlock: bool = False


class AdminPasswordResetRequest(BaseModel):
    new_password: str = Field(..., min_length=1, max_length=128)


class AdminUserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    username: str
    email: str
    full_name: str
    role: str
    is_active: bool
    is_approved: bool
    failed_login_attempts: int
    locked_until: datetime | None = None
    last_login_at: datetime | None = None
    created_at: datetime


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    actor: str
    action: str
    resource_type: str
    resource_id: str | None = None
    outcome: str
    details: str | None = None
    created_at: datetime


@router.get("/users", response_model=list[AdminUserResponse], summary="List all registered accounts (admin only)")
def list_users(
    _admin: User = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
) -> list[AdminUserResponse]:
    rows = db.scalars(select(User).order_by(desc(User.created_at))).all()
    return [AdminUserResponse.model_validate(u) for u in rows]


@router.patch("/users/{user_id}", response_model=AdminUserResponse, summary="Update role, approval, active status, or unlock user")
def update_user(
    user_id: str,
    payload: AdminUserUpdateRequest,
    admin: User = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
) -> AdminUserResponse:
    target = db.scalar(select(User).where(User.id == user_id))
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    changes: list[str] = []
    if payload.role is not None:
        norm_role = payload.role.strip().lower()
        if norm_role not in VALID_ROLES:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Invalid role '{payload.role}'. Allowed: {sorted(VALID_ROLES)}.",
            )
        if target.id == admin.id and norm_role != "admin":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Administrators cannot remove their own admin role.",
            )
        if target.role != norm_role:
            changes.append(f"role:{target.role}->{norm_role}")
            target.role = norm_role

    if payload.is_active is not None:
        if target.id == admin.id and payload.is_active is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Administrators cannot deactivate their own active account.",
            )
        changes.append(f"is_active:{target.is_active}->{payload.is_active}")
        target.is_active = payload.is_active
        if not payload.is_active:
            # Immediately revoke active sessions upon deactivation.
            now = datetime.now(UTC)
            for s in db.scalars(
                select(UserSession).where(UserSession.user_id == target.id, UserSession.revoked_at.is_(None))
            ).all():
                s.revoked_at = now

    if payload.is_approved is not None:
        changes.append(f"is_approved:{target.is_approved}->{payload.is_approved}")
        target.is_approved = payload.is_approved

    if payload.unlock:
        target.failed_login_attempts = 0
        target.locked_until = None
        changes.append("unlocked=true")

    db.add(
        AuditLog(
            actor=admin.username,
            action="admin.user_update",
            resource_type="user",
            resource_id=target.id,
            outcome="success",
            details=", ".join(changes) or "no_op",
        )
    )
    db.commit()
    db.refresh(target)
    return AdminUserResponse.model_validate(target)


@router.post(
    "/users/{user_id}/reset-password",
    status_code=status.HTTP_200_OK,
    summary="Reset a user's password, unlock account, and revoke all active sessions (admin only)",
)
def reset_user_password(
    user_id: str,
    payload: AdminPasswordResetRequest,
    admin: User = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    target = db.scalar(select(User).where(User.id == user_id))
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    pw_errors = validate_password_strength(payload.new_password)
    if pw_errors:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=" ".join(pw_errors),
        )

    target.password_hash = hash_password(payload.new_password)
    target.failed_login_attempts = 0
    target.locked_until = None
    now = datetime.now(UTC)
    revoked = 0
    for sess in db.scalars(
        select(UserSession).where(
            UserSession.user_id == target.id,
            UserSession.revoked_at.is_(None),
        )
    ).all():
        sess.revoked_at = now
        revoked += 1

    db.add(
        AuditLog(
            actor=admin.username,
            action="admin.password_reset",
            resource_type="user",
            resource_id=target.id,
            outcome="success",
            details=f"target={target.username} sessions_revoked={revoked}",
        )
    )
    db.commit()
    return {
        "status": "password_reset",
        "username": target.username,
        "sessions_revoked": revoked,
    }


@router.get("/sessions", summary="List active non-revoked sessions (never exposes token digests)")
def list_active_sessions(
    _admin: User = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    now = datetime.now(UTC)
    rows = db.execute(
        select(UserSession, User.username, User.role)
        .join(User, UserSession.user_id == User.id)
        .where(UserSession.revoked_at.is_(None), UserSession.expires_at > now)
        .order_by(desc(UserSession.created_at))
        .limit(100)
    ).all()
    return [
        {
            "id": sess.id,
            "username": username,
            "role": role,
            "client_ip": sess.client_ip,
            "user_agent": sess.user_agent,
            "created_at": sess.created_at.isoformat(),
            "expires_at": sess.expires_at.isoformat(),
        }
        for sess, username, role in rows
    ]


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Revoke a session (admin only)")
def revoke_session(
    session_id: str,
    admin: User = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
) -> None:
    sess = db.scalar(select(UserSession).where(UserSession.id == session_id))
    if sess is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    sess.revoked_at = datetime.now(UTC)
    db.add(
        AuditLog(
            actor=admin.username,
            action="admin.session_revoke",
            resource_type="session",
            resource_id=session_id,
            outcome="success",
        )
    )
    db.commit()


@router.get("/audit-logs", response_model=list[AuditLogResponse], summary="Immutable audit log viewer (admin only)")
def list_audit_logs(
    action: str | None = Query(default=None, max_length=100),
    actor: str | None = Query(default=None, max_length=120),
    outcome: str | None = Query(default=None, max_length=32),
    limit: int = Query(default=100, ge=1, le=500),
    _admin: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
) -> list[AuditLogResponse]:
    stmt = select(AuditLog)
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"%{action.strip()}%"))
    if actor:
        stmt = stmt.where(AuditLog.actor.ilike(f"%{actor.strip()}%"))
    if outcome:
        stmt = stmt.where(AuditLog.outcome == outcome.strip().lower())
    rows = db.scalars(stmt.order_by(desc(AuditLog.created_at)).limit(limit)).all()
    return [AuditLogResponse.model_validate(r) for r in rows]


@router.get("/security-status", summary="Security configuration posture and RBAC matrix (no secrets)")
def security_status(
    _admin: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    settings = get_settings()
    db_ok, db_err = check_database_connection()
    user_count = int(db.scalar(select(func.count(User.id))) or 0)
    audit_count = int(db.scalar(select(func.count(AuditLog.id))) or 0)
    return {
        "database_connected": db_ok,
        "database_error": db_err,
        "users_total": user_count,
        "audit_logs_total": audit_count,
        "password_hashing": "bcrypt (cost=12)",
        "session_mechanism": "Opaque random bearer tokens stored as SHA-256 digests",
        "session_ttl_minutes": settings.session_ttl_minutes,
        "login_rate_limit": f"{settings.login_rate_limit_max} per {settings.login_rate_limit_window_seconds}s",
        "account_lockout": f"{settings.account_lockout_threshold} failures -> {settings.account_lockout_minutes}m",
        "autonomous_response_enabled": settings.enable_autonomous_response,
        "response_simulation_mode": settings.response_simulation_mode,
        "cors_origins": settings.cors_origin_list,
        "roles": {r: {"label": ROLE_LABELS[r], "permissions": sorted(p)} for r, p in ROLE_PERMISSIONS.items()},
    }
