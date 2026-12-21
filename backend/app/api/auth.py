"""Phase 8 Authentication API: registration (admin-approved), login, logout, and session info."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.models.auth import User, UserSession
from app.models.foundation import AuditLog
from app.security.deps import extract_bearer_token, get_current_user
from app.security.passwords import (
    generate_session_token,
    hash_password,
    hash_session_token,
    validate_password_strength,
    verify_password,
)
from app.security.rate_limit import login_rate_limiter
from app.security.rbac import ROLE_LABELS, permissions_for_role

router = APIRouter(prefix="/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_.\-]+$")
    email: str = Field(..., min_length=5, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    full_name: str = Field(default="", max_length=120)
    password: str = Field(..., min_length=1, max_length=128)


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=1, max_length=128)


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    username: str
    email: str
    full_name: str
    role: str
    role_label: str = ""
    is_active: bool
    is_approved: bool
    permissions: list[str] = Field(default_factory=list)
    last_login_at: datetime | None = None
    created_at: datetime


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserProfileResponse


def _serialize_user(user: User) -> UserProfileResponse:
    return UserProfileResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        role_label=ROLE_LABELS.get(user.role, user.role),
        is_active=user.is_active,
        is_approved=user.is_approved,
        permissions=permissions_for_role(user.role),
        last_login_at=user.last_login_at,
        created_at=user.created_at,
    )


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


@router.post(
    "/register",
    response_model=UserProfileResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account (pending administrator approval except first bootstrap admin)",
)
def register_user(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    settings = get_settings()
    pw_errors = validate_password_strength(payload.password)
    if pw_errors:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=" ".join(pw_errors),
        )

    username_norm = payload.username.strip().lower()
    email_norm = str(payload.email).strip().lower()
    existing = db.scalar(
        select(User).where(or_(User.username == username_norm, User.email == email_norm))
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username or email is already registered.",
        )

    user_count = int(db.scalar(select(func.count(User.id))) or 0)
    is_first_admin = user_count == 0 and settings.allow_first_user_bootstrap_admin

    user = User(
        username=username_norm,
        email=email_norm,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role="admin" if is_first_admin else "viewer",
        is_active=True,
        is_approved=is_first_admin,
    )
    db.add(user)
    db.flush()
    db.add(
        AuditLog(
            actor=user.username,
            action="auth.register",
            resource_type="user",
            resource_id=user.id,
            outcome="success",
            details=f"role={user.role} approved={user.is_approved} bootstrap={is_first_admin}",
        )
    )
    db.commit()
    db.refresh(user)
    return _serialize_user(user)


@router.post("/login", response_model=LoginResponse, summary="Authenticate and issue opaque server-side session token")
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> LoginResponse:
    settings = get_settings()
    client_ip = request.client.host if request.client else "unknown"
    allowed, retry_after = login_rate_limiter.check(
        f"login:{client_ip}",
        max_requests=settings.login_rate_limit_max,
        window_seconds=settings.login_rate_limit_window_seconds,
    )
    if not allowed:
        db.add(
            AuditLog(
                actor=payload.username[:64],
                action="auth.login_rate_limited",
                resource_type="session",
                outcome="denied",
                details=f"ip={client_ip} retry_after={retry_after}s",
            )
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )

    ident = payload.username.strip().lower()
    user = db.scalar(select(User).where(or_(User.username == ident, User.email == ident)))
    now = datetime.now(UTC)

    if user is None:
        # Constant-ish rejection without revealing account existence.
        db.add(
            AuditLog(
                actor=ident[:64] or "unknown",
                action="auth.login_failed",
                resource_type="session",
                outcome="denied",
                details=f"ip={client_ip} reason=invalid_credentials",
            )
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials.",
        )

    if user.locked_until is not None and _as_utc(user.locked_until) > now:
        db.add(
            AuditLog(
                actor=user.username,
                action="auth.login_locked",
                resource_type="user",
                resource_id=user.id,
                outcome="denied",
                details=f"ip={client_ip}",
            )
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Account is temporarily locked due to repeated failed login attempts.",
        )

    if not verify_password(payload.password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= settings.account_lockout_threshold:
            user.locked_until = now + timedelta(minutes=settings.account_lockout_minutes)
        db.add(
            AuditLog(
                actor=user.username,
                action="auth.login_failed",
                resource_type="user",
                resource_id=user.id,
                outcome="denied",
                details=f"ip={client_ip} attempts={user.failed_login_attempts}",
            )
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials.",
        )

    if not user.is_active or not user.is_approved:
        db.add(
            AuditLog(
                actor=user.username,
                action="auth.login_blocked",
                resource_type="user",
                resource_id=user.id,
                outcome="denied",
                details=f"ip={client_ip} active={user.is_active} approved={user.is_approved}",
            )
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated or pending administrator approval.",
        )

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now

    raw_token, token_digest = generate_session_token()
    expires_at = now + timedelta(minutes=settings.session_ttl_minutes)
    sess = UserSession(
        user_id=user.id,
        token_hash=token_digest,
        client_ip=client_ip[:64],
        user_agent=(request.headers.get("User-Agent") or "")[:255] or None,
        expires_at=expires_at,
    )
    db.add(sess)
    db.add(
        AuditLog(
            actor=user.username,
            action="auth.login",
            resource_type="session",
            resource_id=sess.id,
            outcome="success",
            details=f"ip={client_ip} role={user.role}",
        )
    )
    db.commit()
    return LoginResponse(
        access_token=raw_token,
        expires_at=expires_at,
        user=_serialize_user(user),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Revoke the active session token")
def logout(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    token = extract_bearer_token(request)
    if token:
        digest = hash_session_token(token)
        sess = db.scalar(select(UserSession).where(UserSession.token_hash == digest))
        if sess is not None and sess.revoked_at is None:
            sess.revoked_at = datetime.now(UTC)
            db.add(
                AuditLog(
                    actor=user.username,
                    action="auth.logout",
                    resource_type="session",
                    resource_id=sess.id,
                    outcome="success",
                )
            )
            db.commit()


@router.post(
    "/change-password",
    status_code=status.HTTP_200_OK,
    summary="Change the authenticated user's password and revoke all other active sessions",
)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    if not verify_password(payload.current_password, user.password_hash):
        db.add(
            AuditLog(
                actor=user.username,
                action="auth.password_change_failed",
                resource_type="user",
                resource_id=user.id,
                outcome="denied",
                details="reason=invalid_current_password",
            )
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password is incorrect.",
        )

    pw_errors = validate_password_strength(payload.new_password)
    if pw_errors:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=" ".join(pw_errors),
        )
    if payload.new_password == payload.current_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must differ from current password.",
        )

    user.password_hash = hash_password(payload.new_password)
    current_token = extract_bearer_token(request)
    current_digest = hash_session_token(current_token) if current_token else None
    now = datetime.now(UTC)
    revoked = 0
    for sess in db.scalars(
        select(UserSession).where(
            UserSession.user_id == user.id,
            UserSession.revoked_at.is_(None),
        )
    ).all():
        if current_digest is None or sess.token_hash != current_digest:
            sess.revoked_at = now
            revoked += 1

    db.add(
        AuditLog(
            actor=user.username,
            action="auth.password_change",
            resource_type="user",
            resource_id=user.id,
            outcome="success",
            details=f"other_sessions_revoked={revoked}",
        )
    )
    db.commit()
    return {"status": "password_updated", "other_sessions_revoked": revoked}


@router.get("/me", response_model=UserProfileResponse, summary="Return current authenticated user profile & permissions")
def me(user: User = Depends(get_current_user)) -> UserProfileResponse:
    return _serialize_user(user)
