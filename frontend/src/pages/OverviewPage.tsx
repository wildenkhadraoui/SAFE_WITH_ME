import { useState } from "react";
import {
  Activity,
  AlertTriangle,
  Database,
  FlaskConical,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { fetchDependenciesHealth, type DependenciesHealthResponse } from "../services/api";
import type { SystemStatusResponse } from "../types/system";
import { EmptyState } from "../components/EmptyState";

interface OverviewPageProps {
  data: SystemStatusResponse | null;
  loading: boolean;
  error: string | null;
  onRefresh: () => void;
}

function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    active: "border-emerald-600/35 bg-emerald-50 text-emerald-800",
    healthy: "border-emerald-600/35 bg-emerald-50 text-emerald-800",
    configured: "border-[#6b46d9]/40 bg-[#efeafd] text-[#4e2db3]",
    degraded: "border-amber-500/45 bg-amber-50 text-amber-900",
    disabled: "border-amber-500/45 bg-amber-50 text-amber-900",
    unavailable: "border-[#d03460]/45 bg-[#fdecef] text-[#a82248]",
    not_configured: "border-soc-border bg-soc-elevated text-[#453c61]",
    planned: "border-soc-border bg-soc-bg text-soc-muted",
  };
  return (
    <span
      className={`rounded-full border px-2 py-0.5 font-mono text-[11px] uppercase tracking-wide ${
        styles[status] ?? styles.planned
      }`}
    >
      {status.replace("_", " ")}
    </span>
  );
}

export function OverviewPage({
  data,
  loading,
  error,
  onRefresh,
}: OverviewPageProps) {
  const metrics = data?.metrics;
  const [depsHealth, setDepsHealth] = useState<DependenciesHealthResponse | null>(null);
  const [depsLoading, setDepsLoading] = useState(false);
  const [depsError, setDepsError] = useState<string | null>(null);

  const checkDeps = async () => {
    setDepsLoading(true);
    setDepsError(null);
    try {
      setDepsHealth(await fetchDependenciesHealth());
    } catch (err) {
      setDepsError(err instanceof Error ? err.message : "Dependency health probe failed");
    } finally {
      setDepsLoading(false);
    }
  };

  const cards = [
    {
      label: "Security Events",
      value: metrics ? metrics.security_events : "—",
      icon: Activity,
      note:
        metrics && metrics.security_events > 0
          ? `${metrics.real_events ?? 0} real · ${metrics.synthetic_events ?? 0} synthetic`
          : "No events ingested yet",
    },
    {
      label: "Active Alerts",
      value: metrics ? metrics.active_alerts : "—",
      icon: AlertTriangle,
      note: "Detection engine active (7 rules)",
    },
    {
      label: "Open Incidents",
      value: metrics ? metrics.open_incidents : "—",
      icon: ShieldAlert,
      note:
        metrics && metrics.critical_incidents > 0
          ? `${metrics.critical_incidents} critical incident(s)`
          : "No open correlated incidents",
    },
    {
      label: "RAG Documents",
      value: metrics ? metrics.rag_documents : "—",
      icon: Database,
      note: "ChromaDB + ONNX CPU embeddings",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-soc-ink">
            SOC Overview
          </h1>
          <p className="mt-0.5 text-xs text-soc-muted">
            SAFE_WITH_ME — AI-Powered Security Operations and Threat Intelligence
            Platform
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => void checkDeps()}
            disabled={depsLoading}
            className="inline-flex items-center gap-2 rounded-md border border-soc-border bg-soc-surface px-3 py-1.5 text-xs font-medium text-[#2c224a] transition hover:border-[#6b46d9]/40 hover:text-[#4e2db3] disabled:opacity-50"
          >
            <ShieldCheck className="h-3.5 w-3.5 text-soc-accent" />
            {depsLoading ? "Checking..." : "Check Dependencies"}
          </button>
          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-md border border-soc-border bg-soc-elevated px-3 py-1.5 text-xs font-medium text-[#2c224a] transition hover:border-[#6b46d9]/40 hover:text-[#4e2db3] disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh Status
          </button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-[#d03460]/45 bg-[#fdf1f4] px-4 py-3 text-xs text-[#a82248]"
        >
          <strong className="font-semibold">Backend unreachable:</strong> {error}.
          Ensure FastAPI is running on port 8000 (or configure{" "}
          <code className="font-mono text-[#a82248]">VITE_API_BASE_URL</code>).
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.label}
              className="rounded-lg border border-soc-border bg-soc-surface p-4"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-soc-muted">
                  {card.label}
                </span>
                <Icon className="h-4 w-4 text-soc-accent" />
              </div>
              <div className="mt-2 font-mono text-2xl font-semibold text-soc-ink">
                {card.value}
              </div>
              <p className="mt-1 text-[11px] text-[#6e6685]">{card.note}</p>
            </div>
          );
        })}
      </div>

      {depsError && (
        <div role="alert" className="rounded-lg border border-amber-500/45 bg-amber-50 px-4 py-2.5 text-xs text-amber-900">
          {depsError}
        </div>
      )}

      {depsHealth && (
        <section className="rounded-lg border border-soc-border bg-soc-surface p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-soc-muted">
                Live Dependency Health
              </h2>
              <StatusBadge status={depsHealth.overall_status} />
            </div>
            <span className="font-mono text-[10px] text-[#6e6685]">
              Checked {new Date(depsHealth.checked_at_utc).toLocaleTimeString()}
              {depsHealth.cached ? " (cached)" : ""}
            </span>
          </div>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {Object.entries(depsHealth.dependencies).map(([key, info]) => (
              <div key={key} className="rounded border border-soc-border bg-soc-bg/60 p-2.5 text-xs">
                <div className="flex items-center justify-between gap-1">
                  <span className="font-mono text-[11px] font-medium text-[#2c224a]">
                    {key.replace("_", " ")}
                  </span>
                  <StatusBadge status={info.status} />
                </div>
                <p className="mt-1 truncate text-[10px] text-soc-muted" title={info.detail}>
                  {info.detail}
                </p>
              </div>
            ))}
          </div>
        </section>
      )}

      {data && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <div className="rounded-lg border border-soc-border bg-soc-surface p-4">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-soc-muted">
              Platform Health
            </h2>
            <dl className="mt-3 space-y-2 text-xs">
              <div className="flex items-start justify-between gap-3">
                <dt className="shrink-0 text-soc-muted">Current Phase</dt>
                <dd className="text-right font-mono text-[#4e2db3]">{data.current_phase}</dd>
              </div>
              <div className="flex items-center justify-between">
                <dt className="text-soc-muted">API Version</dt>
                <dd className="font-mono text-[#2c224a]">v{data.version}</dd>
              </div>
              <div className="flex items-center justify-between">
                <dt className="text-soc-muted">Database</dt>
                <dd
                  className={`font-mono ${
                    data.database_connected ? "text-emerald-800" : "text-amber-900"
                  }`}
                >
                  {data.database_connected
                    ? "Connected"
                    : `Disconnected (${data.database_error ?? "unavailable"})`}
                </dd>
              </div>
              <div className="flex items-center justify-between">
                <dt className="text-soc-muted">Autonomous Response</dt>
                <dd className="inline-flex items-center gap-1 font-mono text-emerald-800">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  {data.safety.autonomous_response_enabled ? "Enabled" : "Disabled"}
                </dd>
              </div>
              <div className="flex items-center justify-between">
                <dt className="text-soc-muted">Response Mode</dt>
                <dd className="font-mono text-[#2c224a]">
                  {data.safety.simulation_mode ? "Simulation Only" : "Live"}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3">
                <dt className="text-soc-muted">A/B AI Experiment</dt>
                <dd
                  className="inline-flex items-center gap-1 text-right font-mono text-[#453c61]"
                  title="RAG vs baseline benchmarks are available in AI Model Laboratory; no fine-tuned LoRA adapter comparison is active."
                >
                  <FlaskConical className="h-3.5 w-3.5 shrink-0 text-soc-accent" />
                  {data.ai_experiment_status === "no_active_comparison"
                    ? "No active comparison"
                    : data.ai_experiment_status.toUpperCase()}
                </dd>
              </div>
            </dl>
          </div>

          <div className="rounded-lg border border-soc-border bg-soc-surface p-4 lg:col-span-2">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-soc-muted">
              Integration Status
            </h2>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-soc-border text-soc-muted">
                    <th className="pb-2 font-medium">Integration</th>
                    <th className="pb-2 font-medium">Category</th>
                    <th className="pb-2 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-soc-border/60">
                  {data.integrations.map((item) => (
                    <tr key={item.name}>
                      <td className="py-2 text-[#2c224a]">{item.name}</td>
                      <td className="py-2 font-mono text-[11px] text-soc-muted">
                        {item.category}
                      </td>
                      <td className="py-2">
                        <StatusBadge status={item.status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {data && (
        <section className="rounded-lg border border-soc-border bg-soc-surface p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-soc-muted">
            Module Implementation Roadmap
          </h2>
          <div className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-2">
            {data.modules.map((mod) => (
              <div
                key={mod.key}
                className="rounded-md border border-soc-border bg-soc-elevated/60 p-3"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-xs font-semibold text-[#2c224a]">
                      {mod.name}
                    </div>
                    <div className="mt-0.5 font-mono text-[10px] text-soc-accent">
                      {mod.phase}
                    </div>
                  </div>
                  <StatusBadge status={mod.status} />
                </div>
                <p className="mt-2 text-[11px] leading-relaxed text-soc-muted">
                  {mod.details}
                </p>
              </div>
            ))}
          </div>
        </section>
      )}

      {!loading && !error && data?.metrics.security_events === 0 && (
        <EmptyState
          icon={Activity}
          title="No security telemetry ingested yet"
          description="SAFE_WITH_ME never fabricates events, alerts, or evaluation metrics. Connect Wazuh, Sysmon, or Suricata in Phase 2 to populate live operational telemetry."
          phaseLabel="Phase 1 Foundation Active"
        />
      )}
    </div>
  );
}
