import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  KeyRound,
  LogOut,
  RefreshCw,
  ScrollText,
  ShieldCheck,
  UserCheck,
  Users,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import {
  fetchAdminAuditLogs,
  fetchAdminSecurityStatus,
  fetchAdminSessions,
  fetchAdminUsers,
  getStoredAuthToken,
  registerUser,
  revokeAdminSession,
  updateAdminUser,
} from "../services/api";

interface AdminUser {
  id: string;
  username: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  is_approved: boolean;
  failed_login_attempts: number;
  locked_until: string | null;
  last_login_at: string | null;
}

interface AuditEntry {
  id: string;
  actor: string;
  action: string;
  resource_type: string;
  resource_id: string | null;
  outcome: string;
  details: string | null;
  created_at: string;
}

interface SessionEntry {
  id: string;
  username: string;
  role: string;
  client_ip: string | null;
  created_at: string;
  expires_at: string;
}

export function AdminPage() {
  const { token, signIn, signOut } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [regEmail, setRegEmail] = useState("");
  const [mode, setMode] = useState<"login" | "register">("login");

  const [users, setUsers] = useState<AdminUser[]>([]);
  const [sessions, setSessions] = useState<SessionEntry[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditEntry[]>([]);
  const [secStatus, setSecStatus] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const loadAdmin = useCallback(async () => {
    if (!getStoredAuthToken()) return;
    setLoading(true);
    setError(null);
    try {
      const [u, s, a, st] = await Promise.all([
        fetchAdminUsers(),
        fetchAdminSessions(),
        fetchAdminAuditLogs(50),
        fetchAdminSecurityStatus(),
      ]);
      setUsers(u as unknown as AdminUser[]);
      setSessions(s as unknown as SessionEntry[]);
      setAuditLogs(a as unknown as AuditEntry[]);
      setSecStatus(st);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load admin console");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (token) {
      void loadAdmin();
    }
  }, [token, loadAdmin]);

  const handleAuthSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      if (mode === "register") {
        await registerUser({ username, email: regEmail, password });
        setNotice("Account registered. First user is bootstrap admin; others require admin approval.");
        setMode("login");
        setPassword("");
      } else {
        await signIn(username, password);
        setPassword("");
        setNotice(`Signed in as ${username}.`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    }
  };

  const handleLogout = async () => {
    try {
      await signOut();
    } finally {
      setUsers([]);
      setSessions([]);
      setAuditLogs([]);
      setSecStatus(null);
      setNotice("Signed out and session revoked.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-soc-ink">
            Security &amp; Administration
          </h1>
          <p className="mt-0.5 text-xs text-soc-muted">
            SAFE_WITH_ME Phase 8 — Authentication, RBAC (4 roles), session revocation, immutable
            audit logs, and security posture monitoring.
          </p>
        </div>
        {token && (
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => void loadAdmin()}
              className="inline-flex items-center gap-1.5 rounded-md border border-soc-border bg-soc-surface px-3 py-1.5 text-xs text-[#e2e8ff] hover:bg-soc-elevated"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              Refresh
            </button>
            <button
              type="button"
              onClick={() => void handleLogout()}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#ff2e7a]/45 bg-[#ff2e7a]/15 px-3 py-1.5 text-xs text-[#ff8cb8] hover:bg-[#ff2e7a]/25"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sign Out
            </button>
          </div>
        )}
      </div>

      {error && (
        <div role="alert" className="flex items-center gap-2 rounded-md border border-[#ff2e7a]/45 bg-[#ff2e7a]/15 px-3 py-2 text-xs text-[#ff8cb8]">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {notice && (
        <div className="flex items-center gap-2 rounded-md border border-emerald-400/35 bg-emerald-500/12 px-3 py-2 text-xs text-[#6ee7b7]">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {!token ? (
        <section className="mx-auto max-w-md rounded-lg border border-soc-border bg-soc-surface p-5">
          <div className="mb-4 flex items-center gap-2 text-sm font-semibold text-soc-ink">
            <KeyRound className="h-4 w-4 text-soc-accent" />
            <span>{mode === "login" ? "Sign in to SAFE_WITH_ME" : "Register Account"}</span>
          </div>
          <form onSubmit={handleAuthSubmit} className="space-y-3 text-xs">
            <input
              aria-label="Username"
              type="text"
              required
              placeholder="Username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="w-full rounded border border-soc-border bg-soc-bg px-3 py-2 text-soc-ink"
            />
            {mode === "register" && (
              <input
                aria-label="Email"
                type="email"
                required
                placeholder="Email"
                value={regEmail}
                onChange={(e) => setRegEmail(e.target.value)}
                className="w-full rounded border border-soc-border bg-soc-bg px-3 py-2 text-soc-ink"
              />
            )}
            <input
              aria-label="Password"
              type="password"
              required
              placeholder="Password (min 10 chars, mixed + symbol)"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded border border-soc-border bg-soc-bg px-3 py-2 text-soc-ink"
            />
            <button
              type="submit"
              className="w-full rounded-md border border-[#00d4ff]/40 bg-[#00d4ff]/12 px-3 py-2 font-medium text-[#7be6ff] hover:bg-[#00d4ff]/20"
            >
              {mode === "login" ? "Sign In" : "Create Account"}
            </button>
            <button
              type="button"
              onClick={() => setMode(mode === "login" ? "register" : "login")}
              className="w-full text-[11px] text-soc-muted hover:text-[#7be6ff]"
            >
              {mode === "login" ? "Need an account? Register" : "Already registered? Sign in"}
            </button>
          </form>
        </section>
      ) : (
        <>
          {secStatus && (
            <section className="grid grid-cols-1 gap-3 md:grid-cols-4">
              <div className="rounded-lg border border-soc-border bg-soc-surface p-3 text-xs">
                <div className="text-[10px] uppercase text-soc-muted">Password Hashing</div>
                <div className="mt-1 font-mono text-[#6ee7b7]">{String(secStatus.password_hashing)}</div>
              </div>
              <div className="rounded-lg border border-soc-border bg-soc-surface p-3 text-xs">
                <div className="text-[10px] uppercase text-soc-muted">Login Rate Limit</div>
                <div className="mt-1 font-mono text-[#7be6ff]">{String(secStatus.login_rate_limit)}</div>
              </div>
              <div className="rounded-lg border border-soc-border bg-soc-surface p-3 text-xs">
                <div className="text-[10px] uppercase text-soc-muted">Account Lockout</div>
                <div className="mt-1 font-mono text-amber-200">{String(secStatus.account_lockout)}</div>
              </div>
              <div className="rounded-lg border border-soc-border bg-soc-surface p-3 text-xs">
                <div className="text-[10px] uppercase text-soc-muted">Autonomous Actions</div>
                <div className="mt-1 font-mono text-[#6ee7b7]">
                  {secStatus.autonomous_response_enabled ? "ENABLED" : "DISABLED (SAFE)"}
                </div>
              </div>
            </section>
          )}

          <section className="rounded-lg border border-soc-border bg-soc-surface p-4">
            <div className="mb-3 flex items-center gap-2 text-xs font-semibold text-[#e2e8ff]">
              <Users className="h-4 w-4 text-soc-accent" />
              <span>User Management ({users.length})</span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-soc-border text-[10px] uppercase text-soc-muted">
                  <tr>
                    <th className="py-1.5 pr-3">User</th>
                    <th className="py-1.5 pr-3">Role</th>
                    <th className="py-1.5 pr-3">Approved</th>
                    <th className="py-1.5 pr-3">Active</th>
                    <th className="py-1.5">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-soc-border/50">
                  {users.map((u) => (
                    <tr key={u.id}>
                      <td className="py-2 pr-3 font-mono text-[#e2e8ff]">
                        {u.username} <span className="text-[10px] text-[#7882b0]">({u.email})</span>
                      </td>
                      <td className="py-2 pr-3">
                        <select
                          aria-label={`Role for ${u.username}`}
                          value={u.role}
                          onChange={async (e) => {
                            await updateAdminUser(u.id, { role: e.target.value });
                            await loadAdmin();
                          }}
                          className="rounded border border-soc-border bg-soc-bg px-2 py-1 text-[11px] text-[#e2e8ff]"
                        >
                          <option value="admin">admin</option>
                          <option value="security_engineer">security_engineer</option>
                          <option value="soc_analyst">soc_analyst</option>
                          <option value="viewer">viewer</option>
                        </select>
                      </td>
                      <td className="py-2 pr-3 font-mono text-[11px]">
                        {u.is_approved ? "Yes" : "Pending"}
                      </td>
                      <td className="py-2 pr-3 font-mono text-[11px]">
                        {u.is_active ? "Active" : "Disabled"}
                      </td>
                      <td className="py-2 flex gap-2">
                        {!u.is_approved && (
                          <button
                            type="button"
                            onClick={async () => {
                              await updateAdminUser(u.id, { is_approved: true });
                              await loadAdmin();
                            }}
                            className="inline-flex items-center gap-1 rounded border border-emerald-400/35 bg-emerald-500/12 px-2 py-0.5 text-[10px] text-[#6ee7b7]"
                          >
                            <UserCheck className="h-3 w-3" /> Approve
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={async () => {
                            await updateAdminUser(u.id, { is_active: !u.is_active });
                            await loadAdmin();
                          }}
                          className="rounded border border-soc-border bg-soc-bg px-2 py-0.5 text-[10px] text-[#b8c2ea]"
                        >
                          {u.is_active ? "Deactivate" : "Reactivate"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="rounded-lg border border-soc-border bg-soc-surface p-4">
            <div className="mb-3 flex items-center gap-2 text-xs font-semibold text-[#e2e8ff]">
              <ShieldCheck className="h-4 w-4 text-soc-blue" />
              <span>Active Sessions ({sessions.length})</span>
            </div>
            <div className="space-y-1.5 font-mono text-[11px]">
              {sessions.map((s) => (
                <div key={s.id} className="flex flex-wrap items-center justify-between gap-2 rounded border border-soc-border bg-soc-bg/60 px-3 py-1.5">
                  <span className="text-[#e2e8ff]">
                    {s.username} ({s.role}) · {s.client_ip ?? "n/a"} · expires {s.expires_at.slice(0, 19)}
                  </span>
                  <button
                    type="button"
                    onClick={async () => {
                      await revokeAdminSession(s.id);
                      await loadAdmin();
                    }}
                    className="rounded border border-[#ff2e7a]/45 bg-[#ff2e7a]/15 px-2 py-0.5 text-[10px] text-[#ff8cb8]"
                  >
                    Revoke
                  </button>
                </div>
              ))}
            </div>
          </section>

          <section className="rounded-lg border border-soc-border bg-soc-surface p-4">
            <div className="mb-3 flex items-center gap-2 text-xs font-semibold text-[#e2e8ff]">
              <ScrollText className="h-4 w-4 text-soc-accent" />
              <span>Immutable Audit Logs ({auditLogs.length})</span>
            </div>
            <div className="max-h-64 overflow-y-auto">
              <table className="w-full text-left text-[11px] font-mono">
                <thead className="border-b border-soc-border text-soc-muted">
                  <tr>
                    <th className="py-1 pr-2">Time</th>
                    <th className="py-1 pr-2">Actor</th>
                    <th className="py-1 pr-2">Action</th>
                    <th className="py-1 pr-2">Outcome</th>
                    <th className="py-1">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-soc-border/40">
                  {auditLogs.map((log) => (
                    <tr key={log.id}>
                      <td className="py-1 pr-2 text-[#7882b0]">{log.created_at.slice(11, 19)}</td>
                      <td className="py-1 pr-2 text-[#e2e8ff]">{log.actor}</td>
                      <td className="py-1 pr-2 text-[#7be6ff]">{log.action}</td>
                      <td className="py-1 pr-2 text-[#b8c2ea]">{log.outcome}</td>
                      <td className="py-1 text-soc-muted">{log.details}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
