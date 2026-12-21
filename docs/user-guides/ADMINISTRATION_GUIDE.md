# SAFE_WITH_ME — Administration Guide

1. **User Lifecycle:** Approve pending registrations, assign roles (`admin`, `security_engineer`, `soc_analyst`, `viewer`), unlock accounts, and deactivate unused accounts (immediately revokes active sessions). Administrators cannot self-demote or self-deactivate (`400`).
2. **Password Management:**
   - Self-service: `POST /api/v1/auth/change-password` (revokes other active sessions).
   - Admin reset: `POST /api/v1/admin/users/{id}/reset-password` (revokes all active sessions + unlocks).
   - Interactive operator CLI (never accepts passwords via args):
     ```powershell
     docker cp scripts\rotate_user_password.py safe_with_me_backend:/tmp/rotate_user_password.py
     docker exec -it safe_with_me_backend python /tmp/rotate_user_password.py --username p13_admin --actor operator
     docker exec safe_with_me_backend rm -f /tmp/rotate_user_password.py
     ```
3. **Session & Audit Oversight:** Inspect active sessions (token digests are never exposed), revoke compromised sessions, and review immutable `audit_logs`.
4. **Settings & Integrations:** Verify live health across Wazuh, Suricata, Windows, Linux, Ollama, ChromaDB, and optional TI providers with zero secrets displayed.
