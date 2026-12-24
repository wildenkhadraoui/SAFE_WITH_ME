import { useCallback, useEffect, useState } from "react";
import { Download, RefreshCw, Settings, ShieldCheck } from "lucide-react";
import { downloadSocReport, fetchPlatformSettings, fetchSocReportSummary } from "../services/api";
import type { PlatformSettingsResponse, SocReportSummary } from "../types/operations";

export function SettingsPage() {
  const [settings, setSettings] = useState<PlatformSettingsResponse | null>(null);
  const [report, setReport] = useState<SocReportSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [s, r] = await Promise.all([fetchPlatformSettings(), fetchSocReportSummary()]);
      setSettings(s);
      setReport(r);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load settings");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-soc-ink">
            Settings & Operational Reporting
          </h1>
          <p className="mt-0.5 text-xs text-soc-muted">
            User profile, RBAC permissions, non-secret AI/RAG/security configuration, and sanitized SOC summary exports
          </p>
        </div>
        <button
          type="button"
          onClick={() => void load()}
          className="inline-flex items-center gap-1.5 rounded-md border border-soc-border bg-soc-elevated px-3 py-1.5 text-xs text-[#e2e8ff]"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-[#ff2e7a]/45 bg-[#2c0a1e]/75 px-4 py-3 text-xs text-[#ff8cb8]">
          {error}
        </div>
      )}

      {settings && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div className="space-y-2 rounded-lg border border-soc-border bg-soc-surface p-4 text-xs">
            <div className="flex items-center gap-2 font-semibold text-soc-ink">
              <Settings className="h-4 w-4 text-soc-accent" />
              User Profile & Role
            </div>
            <div className="space-y-1 font-mono text-[11px] text-[#b8c2ea]">
              <div>Username: {settings.profile.username}</div>
              <div>Email: {settings.profile.email}</div>
              <div>
                Role: <span className="text-[#7be6ff]">{settings.profile.role_label}</span>
              </div>
            </div>
            <div className="pt-1">
              <div className="mb-1 text-[10px] uppercase tracking-wider text-soc-muted">
                Granted Permissions ({settings.profile.permissions.length})
              </div>
              <div className="flex flex-wrap gap-1">
                {settings.profile.permissions.map((perm) => (
                  <span
                    key={perm}
                    className="rounded border border-soc-border bg-soc-bg px-1.5 py-0.5 font-mono text-[10px] text-[#b8c2ea]"
                  >
                    {perm}
                  </span>
                ))}
              </div>
            </div>
          </div>

          <div className="space-y-2 rounded-lg border border-soc-border bg-soc-surface p-4 text-xs">
            <div className="flex items-center gap-2 font-semibold text-soc-ink">
              <ShieldCheck className="h-4 w-4 text-[#34d399]" />
              Security & Runtime Guardrails
            </div>
            <div className="space-y-1.5 font-mono text-[11px] text-[#b8c2ea]">
              <div>
                Phase: <span className="text-soc-ink">{settings.health.current_phase}</span>
              </div>
              <div>
                Database:{" "}
                <span className={settings.health.database_connected ? "text-[#6ee7b7]" : "text-amber-200"}>
                  {settings.health.database_connected ? "Connected" : "Offline"}
                </span>
              </div>
              <div>
                Autonomous Response:{" "}
                <span className="text-[#6ee7b7]">
                  {settings.security_config.autonomous_response_enabled ? "ENABLED" : "DISABLED (SAFE)"}
                </span>
              </div>
              <div>
                Simulation Mode:{" "}
                <span className="text-[#7be6ff]">
                  {settings.security_config.response_simulation_mode ? "SIMULATED" : "LIVE"}
                </span>
              </div>
              <div>Login Rate Limit: {settings.security_config.login_rate_limit}</div>
              <div>Account Lockout: {settings.security_config.account_lockout}</div>
            </div>
          </div>

          <div className="space-y-1.5 rounded-lg border border-soc-border bg-soc-surface p-4 font-mono text-[11px] text-[#b8c2ea]">
            <div className="mb-1 font-sans text-xs font-semibold text-soc-ink">
              Local AI Configuration
            </div>
            <div>Model: {settings.ai_config.base_model_name}</div>
            <div>Endpoint: {settings.ai_config.ollama_base_url}</div>
            <div>Max Tokens: {settings.ai_config.ollama_max_tokens}</div>
            <div>Context Window: {settings.ai_config.ollama_num_ctx}</div>
          </div>

          <div className="space-y-1.5 rounded-lg border border-soc-border bg-soc-surface p-4 font-mono text-[11px] text-[#b8c2ea]">
            <div className="mb-1 font-sans text-xs font-semibold text-soc-ink">
              RAG Configuration
            </div>
            <div>Embedding: {settings.rag_config.embedding_model_name}</div>
            <div>Device: {settings.rag_config.embedding_device}</div>
            <div>Hybrid Alpha: {settings.rag_config.rag_hybrid_alpha}</div>
            <div>Top-K: {settings.rag_config.rag_top_k}</div>
          </div>
        </div>
      )}

      {report && (
        <div className="space-y-3 rounded-lg border border-soc-border bg-soc-surface p-4 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-semibold text-soc-ink">SOC Operational Summary Report</h2>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => void downloadSocReport("json")}
                className="inline-flex items-center gap-1 rounded border border-soc-border bg-soc-bg px-2.5 py-1 text-[11px] text-[#e2e8ff]"
              >
                <Download className="h-3.5 w-3.5" />
                Export JSON
              </button>
              <button
                type="button"
                onClick={() => void downloadSocReport("csv")}
                className="inline-flex items-center gap-1 rounded border border-soc-border bg-soc-bg px-2.5 py-1 text-[11px] text-[#e2e8ff]"
              >
                <Download className="h-3.5 w-3.5" />
                Export CSV
              </button>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-2 font-mono text-[11px] sm:grid-cols-4">
            <div className="rounded bg-soc-bg/70 p-2.5">Events: <strong>{report.events_total}</strong></div>
            <div className="rounded bg-soc-bg/70 p-2.5">Alerts: <strong>{report.alerts_total}</strong></div>
            <div className="rounded bg-soc-bg/70 p-2.5">Incidents: <strong>{report.managed_incidents_total}</strong></div>
            <div className="rounded bg-soc-bg/70 p-2.5">Simulated Actions: <strong>{report.simulated_actions_total}</strong></div>
          </div>
        </div>
      )}
    </div>
  );
}
