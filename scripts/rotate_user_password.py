"""Interactive operator password-rotation utility for SAFE_WITH_ME.

Security guarantees:
- NEVER accepts passwords as CLI arguments (prevents shell history / ps leakage).
- Reads passwords interactively via getpass() with confirmation.
- Enforces app.security.passwords.validate_password_strength() and bcrypt(cost=12).
- Revokes all active sessions for the rotated account and writes an AuditLog row.
- NEVER prints plaintext passwords or password hashes.
"""

from __future__ import annotations

import argparse
import getpass
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sqlalchemy import select

from app.database.session import SessionLocal
from app.models.auth import User, UserSession
from app.models.foundation import AuditLog
from app.security.passwords import hash_password, validate_password_strength


def main() -> int:
    parser = argparse.ArgumentParser(description="Securely rotate a SAFE_WITH_ME user password.")
    parser.add_argument("--username", required=True, help="Target username to rotate.")
    parser.add_argument(
        "--actor",
        default="local-operator",
        help="Audit log actor name recorded for this rotation.",
    )
    args = parser.parse_args()

    target_username = args.username.strip().lower()
    pw1 = getpass.getpass(f"New strong password for '{target_username}': ")
    pw2 = getpass.getpass("Confirm new password: ")
    if pw1 != pw2:
        print("Error: passwords do not match.", file=sys.stderr)
        return 1

    policy_errors = validate_password_strength(pw1)
    if policy_errors:
        print("Error: password policy unmet: " + " ".join(policy_errors), file=sys.stderr)
        return 1

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == target_username))
        if user is None:
            print(f"Error: user '{target_username}' not found.", file=sys.stderr)
            return 1

        now = datetime.now(UTC)
        user.password_hash = hash_password(pw1)
        user.failed_login_attempts = 0
        user.locked_until = None

        revoked = 0
        for sess in db.scalars(
            select(UserSession).where(
                UserSession.user_id == user.id,
                UserSession.revoked_at.is_(None),
            )
        ).all():
            sess.revoked_at = now
            revoked += 1

        db.add(
            AuditLog(
                actor=args.actor[:64],
                action="operator.password_rotate",
                resource_type="user",
                resource_id=user.id,
                outcome="success",
                details=f"sessions_revoked={revoked} method=interactive_cli",
            )
        )
        db.commit()

    print(f"Password rotated for '{target_username}'; {revoked} active session(s) revoked.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
