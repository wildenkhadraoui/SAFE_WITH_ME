import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertOctagon,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Database,
  Flag,
  FlaskConical,
  FolderClock,
  Lock,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { EmptyState } from "../components/EmptyState";
import { OriginBadge, SeverityBadge } from "../components/SeverityBadge";
import { useAuth } from "../context/AuthContext";
import {
  fetchAlerts,
  fetchDependenciesHealth,
  fetchEvents,
  fetchIncidents,
  type DependenciesHealthResponse,
} from "../services/api";
import type { AlertItem } from "../types/detection";
import type { IncidentCaseSummary } from "../types/operations";
import type { SystemStatusResponse } from "../types/system";
import type { SecurityEventSummary } from "../types/telemetry";

interface OverviewPageProps {
  data: SystemStatusResponse | null;
  loading: boolean;
  error: string | null;
  onRefresh: () => void;
  onNavigate?: (page: string) => void;
}

const SEV_COLORS = {
  critical: "#ff2e7a",
  high: "#ff7a33",
  medium: "#fbbf24",
  low: "#00e0c6",
};

function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    active: "border-emerald-400/35 bg-emerald-500/12 text-[#6ee7b7]",
    healthy: "border-emerald-400/35 bg-emerald-500/12 text-[#6ee7b7]",
    configured: "border-[#00d4ff]/40 bg-[#00d4ff]/12 text-[#7be6ff]",
    degraded: "border-amber-400/40 bg-amber-400/12 text-amber-200",
    disabled: "border-amber-400/40 bg-amber-400/12 text-amber-200",
    unavailable: "border-[#ff2e7a]/45 bg-[#ff2e7a]/15 text-[#ff8cb8]",
    not_configured: "border-soc-border bg-soc-elevated text-[#b8c2ea]",
    planned: "border-soc-border bg-soc-bg text-soc-muted",
  };
  return (
    <span
      className={`rounded-full border px-2 py-0.5 font-mono text-[10px] uppercase tracking-wide ${
        styles[status] ?? styles.planned
      }`}
    >
      {status.replace("_", " ")}
    </span>
  );
}

function fmtShortTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function bucketLabel(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "n/a";
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function severityDotColor(sev: string): string {
  const s = sev.toLowerCase();
  if (s === "critical") return "bg-[#ff2e7a] shadow-[0_0_8px_#ff2e7a]";
  if (s === "high") return "bg-[#ff7a33] shadow-[0_0_8px_#ff7a33]";
  if (s === "medium") return "bg-amber-400 shadow-[0_0_8px_#fbbf24]";
  return "bg-[#00e0c6] shadow-[0_0_8px_#00e0c6]";
}

export function OverviewPage({
  data,
  loading,
  error,
  onRefresh,
  onNavigate,
}: OverviewPageProps) {
  const { user } = useAuth();
  const metrics = data?.metrics;

  const [depsHealth, setDepsHealth] = useState<DependenciesHealthResponse | null>(null);
  const [depsLoading, setDepsLoading] = useState(false);
  const [depsError, setDepsError] = useState<string | null>(null);

  const [recentAlerts, setRecentAlerts] = useState<AlertItem[]>([]);
  const [recentEvents, setRecentEvents] = useState<SecurityEventSummary[]>([]);
  const [recentIncidents, setRecentIncidents] = useState<IncidentCaseSummary[]>([]);
  const [feedLoading, setFeedLoading] = useState(false);

  const loadFeeds = useCallback(async () => {
    if (!user) {
      setRecentAlerts([]);
      setRecentEvents([]);
      setRecentIncidents([]);
      return;
    }
    setFeedLoading(true);
    try {
      const [alRes, evRes, incRes] = await Promise.allSettled([
        fetchAlerts({ page: 1, page_size: 25, sort_by: "last_seen_at", sort_order: "desc" }),
        fetchEvents({ page: 1, page_size: 12, sort_by: "timestamp", sort_order: "desc" }),
        fetchIncidents({ page: 1, page_size: 5 }),
      ]);
      if (alRes.status === "fulfilled") setRecentAlerts(alRes.value.items);
      if (evRes.status === "fulfilled") setRecentEvents(evRes.value.items);
      if (incRes.status === "fulfilled") setRecentIncidents(incRes.value.items);
    } finally {
      setFeedLoading(false);
    }
  }, [user]);

  useEffect(() => {
    void loadFeeds();
  }, [loadFeeds]);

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

  // Compute severity counts honestly from live backend metrics (with alert feed fallback)
  const sevCounts = useMemo(() => {
    const hasBackendSev =
      metrics &&
      (metrics.alerts_critical !== undefined ||
        metrics.alerts_high !== undefined ||
        metrics.alerts_medium !== undefined ||
        metrics.alerts_low !== undefined);
    if (hasBackendSev) {
      return {
        critical: metrics?.alerts_critical ?? 0,
        high: metrics?.alerts_high ?? 0,
        medium: metrics?.alerts_medium ?? 0,
        low: metrics?.alerts_low ?? 0,
      };
    }
    const counts = { critical: 0, high: 0, medium: 0, low: 0 };
    for (const a of recentAlerts) {
      const k = a.severity.toLowerCase();
      if (k in counts) counts[k as keyof typeof counts] += 1;
    }
    return counts;
  }, [metrics, recentAlerts]);

  const sevTotal = sevCounts.critical + sevCounts.high + sevCounts.medium + sevCounts.low;

  const donutData = useMemo(
    () =>
      [
        { key: "critical", name: "Critical", value: sevCounts.critical, color: SEV_COLORS.critical },
        { key: "high", name: "High", value: sevCounts.high, color: SEV_COLORS.high },
        { key: "medium", name: "Medium", value: sevCounts.medium, color: SEV_COLORS.medium },
        { key: "low", name: "Low", value: sevCounts.low, color: SEV_COLORS.low },
      ].filter((d) => d.value > 0),
    [sevCounts]
  );

  // Build real time-series buckets from live alerts & events (never fabricated)
  const alertsTimeline = useMemo(() => {
    const buckets = new Map<string, { time: string; highCrit: number; medLow: number; total: number }>();
    for (const a of [...recentAlerts].reverse()) {
      const label = bucketLabel(a.last_seen_at);
      const curr = buckets.get(label) ?? { time: label, highCrit: 0, medLow: 0, total: 0 };
      const s = a.severity.toLowerCase();
      if (s === "critical" || s === "high") curr.highCrit += 1;
      else curr.medLow += 1;
      curr.total += 1;
      buckets.set(label, curr);
    }
    return Array.from(buckets.values());
  }, [recentAlerts]);

  const volumeTrend = useMemo(() => {
    const buckets = new Map<string, { time: string; events: number; alerts: number }>();
    for (const e of [...recentEvents].reverse()) {
      const label = bucketLabel(e.timestamp);
      const curr = buckets.get(label) ?? { time: label, events: 0, alerts: 0 };
      curr.events += 1;
      buckets.set(label, curr);
    }
    for (const a of [...recentAlerts].reverse()) {
      const label = bucketLabel(a.last_seen_at);
      const curr = buckets.get(label) ?? { time: label, events: 0, alerts: 0 };
      curr.alerts += 1;
      buckets.set(label, curr);
    }
    return Array.from(buckets.values());
  }, [recentEvents, recentAlerts]);

  // Top offenses derived strictly from real active/recent alerts
  const topOffenses = useMemo(() => {
    const freq = new Map<string, { title: string; severity: string; count: number }>();
    for (const a of recentAlerts) {
      const existing = freq.get(a.title);
      if (existing) existing.count += 1;
      else freq.set(a.title, { title: a.title, severity: a.severity, count: 1 });
    }
    return Array.from(freq.values())
      .sort((a, b) => b.count - a.count)
      .slice(0, 5);
  }, [recentAlerts]);

  const maxOffenseCount = topOffenses[0]?.count ?? 1;

  const severityCards = [
    {
      label: "Critical Alerts",
      value: metrics ? sevCounts.critical : "—",
      icon: AlertOctagon,
      shell:
        "from-[#2c0922] via-[#1c0820] to-[#0e0a1f] border-[#ff2e7a]/55 hover:border-[#ff2e7a] hover:shadow-[0_0_24px_-6px_rgba(255,46,122,0.5)]",
      iconColor: "text-[#ff4d94]",
      valueColor: "text-[#ffd6e7]",
      bar: "from-[#ff2e7a] to-[#ff2e97]",
      note: "Immediate triage priority",
    },
    {
      label: "High Alerts",
      value: metrics ? sevCounts.high : "—",
      icon: AlertTriangle,
      shell:
        "from-[#2e1214] via-[#1e0c18] to-[#0e0a1f] border-[#ff7a33]/50 hover:border-[#ff7a33] hover:shadow-[0_0_24px_-6px_rgba(255,122,51,0.45)]",
      iconColor: "text-[#ff8f52]",
      valueColor: "text-[#ffe0cf]",
      bar: "from-[#ff7a33] to-[#ff2e7a]",
      note: "Investigate suspicious patterns",
    },
    {
      label: "Medium Alerts",
      value: metrics ? sevCounts.medium : "—",
      icon: Flag,
      shell:
        "from-[#281c0c] via-[#1a1324] to-[#0e0a1f] border-amber-400/45 hover:border-amber-300 hover:shadow-[0_0_24px_-6px_rgba(251,191,36,0.4)]",
      iconColor: "text-amber-300",
      valueColor: "text-amber-100",
      bar: "from-amber-400 to-[#9d4edd]",
      note: "Review & correlate context",
    },
    {
      label: "Low Alerts",
      value: metrics ? sevCounts.low : "—",
      icon: CheckCircle2,
      shell:
        "from-[#07262d] via-[#0a1630] to-[#0e0a1f] border-[#00e0c6]/45 hover:border-[#00e0c6] hover:shadow-[0_0_24px_-6px_rgba(0,224,198,0.42)]",
      iconColor: "text-[#00e0c6]",
      valueColor: "text-[#ccfcf5]",
      bar: "from-[#00e0c6] to-[#00d4ff]",
      note: "Informational / baseline",
    },
  ];

  const miniStats = [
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
    <div className="space-y-5">
      {/* Header Row */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="bg-gradient-to-r from-[#eef3ff] via-[#7be6ff] to-[#ff93ca] bg-clip-text text-xl font-bold tracking-tight text-transparent">
            SOC Overview
          </h1>
          <p className="mt-0.5 text-xs text-soc-muted">
            SAFE_WITH_ME — Real-Time Defensive Telemetry, Alert Triage &amp; Local AI Intelligence
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => void checkDeps()}
            disabled={depsLoading}
            className="inline-flex items-center gap-2 rounded-md border border-[#00d4ff]/40 bg-[#00d4ff]/10 px-3 py-1.5 text-xs font-medium text-[#7be6ff] transition hover:bg-[#00d4ff]/20 disabled:opacity-50"
          >
            <ShieldCheck className="h-3.5 w-3.5" />
            {depsLoading ? "Checking..." : "Check Dependencies"}
          </button>
          <button
            type="button"
            onClick={() => {
              onRefresh();
              void loadFeeds();
            }}
            disabled={loading || feedLoading}
            className="inline-flex items-center gap-2 rounded-md border border-soc-border bg-soc-elevated px-3 py-1.5 text-xs font-medium text-[#e2e8ff] transition hover:border-[#ff2e97]/50 hover:text-[#ff93ca] disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading || feedLoading ? "animate-spin" : ""}`} />
            Refresh Status
          </button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-[#ff2e7a]/50 bg-[#2c0a1e]/80 px-4 py-3 text-xs text-[#ff9ec2]"
        >
          <strong className="font-semibold">Backend unreachable:</strong> {error}. Ensure FastAPI is
          running on port 8000 (or configure <code className="font-mono">VITE_API_BASE_URL</code>).
        </div>
      )}

      {/* Row 1 — 4 Bold Glowing Severity Cards (Image 1 Layout + Image 2 Cyber Vibe) */}
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        {severityCards.map((card) => {
          const Icon = card.icon;
          return (
            <button
              key={card.label}
              type="button"
              onClick={() => onNavigate?.("alerts")}
              className={`group relative overflow-hidden rounded-xl border bg-gradient-to-br p-4 text-left transition duration-200 ${card.shell}`}
            >
              <div className={`absolute inset-x-0 top-0 h-[2px] bg-gradient-to-r ${card.bar}`} />
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-white/10 bg-black/25">
                    <Icon className={`h-5 w-5 ${card.iconColor}`} />
                  </div>
                  <div>
                    <div className="text-xs font-medium text-[#d2d9f8]">{card.label}</div>
                    <div className={`font-mono text-2xl font-bold leading-tight ${card.valueColor}`}>
                      {card.value}
                    </div>
                  </div>
                </div>
                <ArrowRight className="h-4 w-4 text-soc-muted opacity-0 transition group-hover:translate-x-0.5 group-hover:opacity-100" />
              </div>
              <div className="mt-2.5 text-[10px] text-soc-muted">{card.note}</div>
            </button>
          );
        })}
      </div>

      {/* Compact secondary telemetry strip preserving exact existing KPI labels */}
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        {miniStats.map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.label}
              className="flex items-center justify-between rounded-lg border border-soc-border bg-soc-surface px-3.5 py-2.5"
            >
              <div className="min-w-0">
                <div className="text-[11px] font-medium text-soc-muted">{card.label}</div>
                <div className="mt-0.5 font-mono text-lg font-semibold text-soc-ink">
                  {card.value}
                </div>
                <div className="truncate text-[10px] text-[#7882b0]">{card.note}</div>
              </div>
              <Icon className="h-4 w-4 shrink-0 text-soc-accent/85" />
            </div>
          );
        })}
      </div>

      {/* Live 8-Dependency Health Drawer (when probed) */}
      {depsError && (
        <div
          role="alert"
          className="rounded-lg border border-amber-400/45 bg-amber-400/12 px-4 py-2.5 text-xs text-amber-200"
        >
          {depsError}
        </div>
      )}

      {depsHealth && (
        <section className="rounded-lg border border-[#00d4ff]/35 bg-soc-surface p-4 shadow-soc-glow">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-[#7be6ff]">
                Live Dependency Health
              </h2>
              <StatusBadge status={depsHealth.overall_status} />
            </div>
            <span className="font-mono text-[10px] text-soc-muted">
              Checked {new Date(depsHealth.checked_at_utc).toLocaleTimeString()}
              {depsHealth.cached ? " (cached)" : ""}
            </span>
          </div>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {Object.entries(depsHealth.dependencies).map(([key, info]) => (
              <div
                key={key}
                className="rounded-md border border-soc-border bg-soc-bg/70 p-2.5 text-xs"
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="font-mono text-[11px] font-medium text-[#e2e8ff]">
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

      {/* Row 2 — Active Alerts Table (Left 8) + Alerts Over Time & Severity Donut (Right 4) */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Active Alerts Table */}
        <section className="flex flex-col rounded-lg border border-soc-border bg-soc-surface p-4 lg:col-span-8">
          <div className="mb-3 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-[#ff2e97]" />
              <h2 className="text-sm font-semibold text-soc-ink">Active Alerts</h2>
              <span className="rounded-full border border-soc-border bg-soc-elevated px-2 py-0.5 font-mono text-[10px] text-[#7be6ff]">
                {recentAlerts.length} loaded
              </span>
            </div>
            <button
              type="button"
              onClick={() => onNavigate?.(user ? "alerts" : "admin")}
              className="inline-flex items-center gap-1 text-[11px] font-medium text-[#7be6ff] transition hover:text-[#ff93ca]"
            >
              {user ? "View all alerts" : "Sign in to view"}
              <ArrowRight className="h-3 w-3" />
            </button>
          </div>

          {!user ? (
            <div className="flex flex-1 flex-col items-center justify-center rounded-md border border-dashed border-soc-border bg-soc-bg/40 px-4 py-10 text-center">
              <Lock className="mb-2 h-6 w-6 text-soc-accent" />
              <p className="text-xs font-medium text-[#e2e8ff]">
                RBAC-Protected Live Alert Feed
              </p>
              <p className="mt-1 max-w-sm text-[11px] text-soc-muted">
                Aggregate severity counts above are live. Sign in via Administration to inspect
                active alerts, source IPs, offenses, and the full event timeline.
              </p>
              <button
                type="button"
                onClick={() => onNavigate?.("admin")}
                className="mt-3 rounded-md border border-[#00d4ff]/45 bg-[#00d4ff]/15 px-3 py-1.5 text-xs font-medium text-[#7be6ff] transition hover:bg-[#00d4ff]/25"
              >
                Sign In to SOC Console
              </button>
            </div>
          ) : recentAlerts.length === 0 ? (
            <div className="flex flex-1 items-center justify-center rounded-md border border-dashed border-soc-border bg-soc-bg/40 py-10 text-xs text-soc-muted">
              No active alerts in the database yet. Run detection rules on ingested events.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-soc-border text-[10px] uppercase tracking-wider text-soc-muted">
                  <tr>
                    <th className="py-2 pr-3">Time</th>
                    <th className="py-2 pr-3">Alert Type</th>
                    <th className="py-2 pr-3">Severity</th>
                    <th className="py-2 pr-3">Source</th>
                    <th className="py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-soc-border/50">
                  {recentAlerts.slice(0, 7).map((alert) => (
                    <tr
                      key={alert.id}
                      onClick={() => onNavigate?.("alerts")}
                      className="cursor-pointer transition hover:bg-soc-elevated/70"
                    >
                      <td className="whitespace-nowrap py-2.5 pr-3 font-mono text-[11px] text-soc-muted">
                        <span className="inline-flex items-center gap-2">
                          <span
                            className={`h-2 w-2 rounded-full ${severityDotColor(alert.severity)}`}
                          />
                          {fmtShortTime(alert.last_seen_at)}
                        </span>
                      </td>
                      <td className="max-w-[260px] truncate py-2.5 pr-3 font-medium text-[#eef3ff]">
                        {alert.title}
                      </td>
                      <td className="py-2.5 pr-3">
                        <SeverityBadge severity={alert.severity} />
                      </td>
                      <td className="whitespace-nowrap py-2.5 pr-3 font-mono text-[11px] text-[#9ec5ff]">
                        {alert.source_ip || alert.hostname || "—"}
                      </td>
                      <td className="whitespace-nowrap py-2.5 capitalize text-[#b8c2ea]">
                        {alert.status.replace("_", " ")}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {/* Right Stack: Alerts Over Time + Severity Donut */}
        <div className="flex flex-col gap-4 lg:col-span-4">
          <section className="rounded-lg border border-soc-border bg-soc-surface p-4">
            <div className="mb-2 flex items-center justify-between">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-soc-muted">
                Alerts Over Time
              </h2>
              <span className="font-mono text-[10px] text-[#00d4ff]">Live</span>
            </div>
            {alertsTimeline.length === 0 ? (
              <div className="flex h-36 items-center justify-center rounded border border-dashed border-soc-border text-[11px] text-soc-muted">
                {user ? "No timestamped alerts yet." : "Sign in to plot live alert activity."}
              </div>
            ) : (
              <div className="h-36">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={alertsTimeline}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1f254f" />
                    <XAxis dataKey="time" stroke="#7882b0" fontSize={10} />
                    <YAxis allowDecimals={false} stroke="#7882b0" fontSize={10} width={24} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#0c0f24",
                        border: "1px solid #252b5c",
                        borderRadius: 8,
                        color: "#eef3ff",
                        fontSize: 11,
                      }}
                    />
                    <Line
                      type="monotone"
                      dataKey="highCrit"
                      name="Critical / High"
                      stroke="#ff7a33"
                      strokeWidth={2}
                      dot={{ r: 3, fill: "#ff2e7a" }}
                      isAnimationActive={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="medLow"
                      name="Medium / Low"
                      stroke="#00e0c6"
                      strokeWidth={2}
                      dot={{ r: 3, fill: "#00d4ff" }}
                      isAnimationActive={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </section>

          <section className="rounded-lg border border-soc-border bg-soc-surface p-4">
            <h2 className="mb-2 text-xs font-semibold uppercase tracking-wider text-soc-muted">
              Alert Severity Distribution
            </h2>
            {sevTotal === 0 ? (
              <div className="flex h-36 items-center justify-center rounded border border-dashed border-soc-border text-[11px] text-soc-muted">
                No alerts recorded yet.
              </div>
            ) : (
              <div className="flex items-center gap-3">
                <div className="h-36 w-36 shrink-0">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={donutData}
                        dataKey="value"
                        nameKey="name"
                        innerRadius={36}
                        outerRadius={58}
                        paddingAngle={2}
                        stroke="#0b0d1f"
                        strokeWidth={2}
                        isAnimationActive={false}
                      >
                        {donutData.map((entry) => (
                          <Cell key={entry.key} fill={entry.color} />
                        ))}
                      </Pie>
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#0c0f24",
                          border: "1px solid #252b5c",
                          borderRadius: 8,
                          color: "#eef3ff",
                          fontSize: 11,
                        }}
                      />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
                <ul className="flex-1 space-y-1.5 text-[11px]">
                  {[
                    { label: "Critical", val: sevCounts.critical, color: SEV_COLORS.critical },
                    { label: "High", val: sevCounts.high, color: SEV_COLORS.high },
                    { label: "Medium", val: sevCounts.medium, color: SEV_COLORS.medium },
                    { label: "Low", val: sevCounts.low, color: SEV_COLORS.low },
                  ].map((row) => (
                    <li key={row.label} className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 text-[#d2d9f8]">
                        <span
                          className="h-2.5 w-2.5 rounded-sm"
                          style={{ backgroundColor: row.color }}
                        />
                        {row.label}
                      </span>
                      <span className="font-mono text-soc-muted">
                        {sevTotal > 0 ? `${Math.round((row.val / sevTotal) * 100)}%` : "0%"}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </section>
        </div>
      </div>

      {/* Row 3 — Top Offenses & Recent Incidents (Left 4) + Log Timeline (Right 8) */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="flex flex-col gap-4 lg:col-span-4">
          <section className="rounded-lg border border-soc-border bg-soc-surface p-4">
            <h2 className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-soc-muted">
              <Sparkles className="h-3.5 w-3.5 text-[#00d4ff]" />
              Top Offenses
            </h2>
            {!user ? (
              <p className="text-[11px] text-soc-muted">Sign in to view top detected offenses.</p>
            ) : topOffenses.length === 0 ? (
              <p className="text-[11px] text-soc-muted">No offenses detected yet.</p>
            ) : (
              <ul className="space-y-2.5">
                {topOffenses.map((off) => (
                  <li key={off.title} className="space-y-1">
                    <div className="flex items-center justify-between gap-2 text-xs">
                      <span className="inline-flex min-w-0 items-center gap-2 truncate text-[#e2e8ff]">
                        <span
                          className={`h-1.5 w-1.5 shrink-0 rounded-full ${severityDotColor(
                            off.severity
                          )}`}
                        />
                        <span className="truncate">{off.title}</span>
                      </span>
                      <span className="font-mono text-[10px] text-[#7be6ff]">{off.count}</span>
                    </div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-soc-elevated">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-[#00d4ff] via-[#7c3aed] to-[#ff2e97]"
                        style={{ width: `${Math.max(12, (off.count / maxOffenseCount) * 100)}%` }}
                      />
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="rounded-lg border border-soc-border bg-soc-surface p-4">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-soc-muted">
                <FolderClock className="h-3.5 w-3.5 text-[#ff2e97]" />
                Recent Incidents
              </h2>
              <button
                type="button"
                onClick={() => onNavigate?.("incidents")}
                className="text-[10px] text-[#7be6ff] hover:text-[#ff93ca]"
              >
                Open
              </button>
            </div>
            {!user ? (
              <p className="text-[11px] text-soc-muted">Sign in to inspect incident cases.</p>
            ) : recentIncidents.length === 0 ? (
              <p className="text-[11px] text-soc-muted">No managed incident cases yet.</p>
            ) : (
              <ul className="space-y-2">
                {recentIncidents.map((inc) => (
                  <li
                    key={inc.id}
                    onClick={() => onNavigate?.("incidents")}
                    className="flex cursor-pointer items-start justify-between gap-2 rounded-md border border-soc-border bg-soc-bg/60 px-2.5 py-2 text-xs transition hover:border-[#ff2e97]/45 hover:bg-soc-elevated/60"
                  >
                    <div className="min-w-0">
                      <div className="truncate font-medium text-[#e2e8ff]">{inc.title}</div>
                      <div className="mt-0.5 font-mono text-[10px] text-soc-muted">
                        {inc.status.replace("_", " ")} · {inc.data_origin.replace("_", " ")}
                      </div>
                    </div>
                    <SeverityBadge severity={inc.severity} />
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>

        {/* Log Timeline Table */}
        <section className="rounded-lg border border-soc-border bg-soc-surface p-4 lg:col-span-8">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-soc-ink">Log Timeline</h2>
              <p className="text-[10px] text-soc-muted">
                Recent normalized telemetry activity across Suricata, Sysmon, Linux &amp; Wazuh
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate?.(user ? "events" : "admin")}
              className="inline-flex items-center gap-1 text-[11px] font-medium text-[#7be6ff] transition hover:text-[#ff93ca]"
            >
              {user ? "Explore all logs" : "Sign in"}
              <ArrowRight className="h-3 w-3" />
            </button>
          </div>
          {!user ? (
            <div className="flex h-48 items-center justify-center rounded-md border border-dashed border-soc-border bg-soc-bg/40 text-xs text-soc-muted">
              Sign in to inspect the live telemetry log timeline.
            </div>
          ) : recentEvents.length === 0 ? (
            <div className="flex h-48 items-center justify-center rounded-md border border-dashed border-soc-border bg-soc-bg/40 text-xs text-soc-muted">
              No telemetry events ingested yet.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-soc-border text-[10px] uppercase tracking-wider text-soc-muted">
                  <tr>
                    <th className="py-2 pr-3">Event Time</th>
                    <th className="py-2 pr-3">Event Type</th>
                    <th className="py-2 pr-3">Username</th>
                    <th className="py-2 pr-3">Source IP</th>
                    <th className="py-2 pr-3">Severity</th>
                    <th className="py-2">Origin</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-soc-border/45">
                  {recentEvents.slice(0, 8).map((ev) => (
                    <tr
                      key={ev.id}
                      onClick={() => onNavigate?.("events")}
                      className="cursor-pointer transition hover:bg-soc-elevated/60"
                    >
                      <td className="whitespace-nowrap py-2 pr-3 font-mono text-[11px] text-soc-muted">
                        {fmtShortTime(ev.timestamp)}
                      </td>
                      <td className="max-w-[200px] truncate py-2 pr-3 text-[#eef3ff]">
                        {ev.event_category.replace(/_/g, " ")}
                      </td>
                      <td className="whitespace-nowrap py-2 pr-3 font-mono text-[11px] text-[#c4b5fd]">
                        {ev.username || ev.hostname || "—"}
                      </td>
                      <td className="whitespace-nowrap py-2 pr-3 font-mono text-[11px] text-[#7be6ff]">
                        {ev.source_ip || "—"}
                      </td>
                      <td className="py-2 pr-3">
                        <SeverityBadge severity={ev.severity} />
                      </td>
                      <td className="py-2">
                        <OriginBadge origin={ev.data_origin} isSynthetic={ev.is_synthetic} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>

      {/* Row 4 — Volume Trend Area Chart + Platform Health */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <section className="rounded-lg border border-soc-border bg-soc-surface p-4 lg:col-span-7">
          <h2 className="mb-3 text-xs font-semibold uppercase tracking-wider text-soc-muted">
            Telemetry &amp; Alert Volume Breakdown
          </h2>
          {volumeTrend.length === 0 ? (
            <div className="flex h-44 items-center justify-center rounded border border-dashed border-soc-border text-[11px] text-soc-muted">
              {user
                ? "Ingest telemetry events or generate alerts to populate this chart."
                : "Sign in to view live event/alert volume trends."}
            </div>
          ) : (
            <div className="h-44">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={volumeTrend}>
                  <defs>
                    <linearGradient id="cyberPinkArea" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#ff2e97" stopOpacity={0.55} />
                      <stop offset="95%" stopColor="#ff2e97" stopOpacity={0.02} />
                    </linearGradient>
                    <linearGradient id="cyberCyanArea" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#00d4ff" stopOpacity={0.5} />
                      <stop offset="95%" stopColor="#00d4ff" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1f254f" />
                  <XAxis dataKey="time" stroke="#7882b0" fontSize={10} />
                  <YAxis allowDecimals={false} stroke="#7882b0" fontSize={10} width={28} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0c0f24",
                      border: "1px solid #252b5c",
                      borderRadius: 8,
                      color: "#eef3ff",
                      fontSize: 11,
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="events"
                    name="Events"
                    stroke="#00d4ff"
                    strokeWidth={2}
                    fill="url(#cyberCyanArea)"
                    isAnimationActive={false}
                  />
                  <Area
                    type="monotone"
                    dataKey="alerts"
                    name="Alerts"
                    stroke="#ff2e97"
                    strokeWidth={2}
                    fill="url(#cyberPinkArea)"
                    isAnimationActive={false}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>

        {data && (
          <section className="rounded-lg border border-soc-border bg-soc-surface p-4 lg:col-span-5">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-soc-muted">
              Platform Health &amp; Safety Guardrails
            </h2>
            <dl className="mt-3 space-y-2 text-xs">
              <div className="flex items-start justify-between gap-3">
                <dt className="shrink-0 text-soc-muted">Current Phase</dt>
                <dd className="text-right font-mono text-[#7be6ff]">{data.current_phase}</dd>
              </div>
              <div className="flex items-center justify-between">
                <dt className="text-soc-muted">API Version</dt>
                <dd className="font-mono text-[#e2e8ff]">v{data.version}</dd>
              </div>
              <div className="flex items-center justify-between">
                <dt className="text-soc-muted">Database</dt>
                <dd
                  className={`font-mono ${
                    data.database_connected ? "text-[#6ee7b7]" : "text-amber-200"
                  }`}
                >
                  {data.database_connected
                    ? "Connected"
                    : `Disconnected (${data.database_error ?? "unavailable"})`}
                </dd>
              </div>
              <div className="flex items-center justify-between">
                <dt className="text-soc-muted">Autonomous Response</dt>
                <dd className="inline-flex items-center gap-1 font-mono text-[#6ee7b7]">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  {data.safety.autonomous_response_enabled ? "Enabled" : "Disabled"}
                </dd>
              </div>
              <div className="flex items-center justify-between">
                <dt className="text-soc-muted">Response Mode</dt>
                <dd className="font-mono text-[#e2e8ff]">
                  {data.safety.simulation_mode ? "Simulation Only" : "Live"}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3">
                <dt className="text-soc-muted">A/B AI Experiment</dt>
                <dd
                  className="inline-flex items-center gap-1 text-right font-mono text-[#b8c2ea]"
                  title="RAG vs baseline benchmarks are available in AI Model Laboratory; no fine-tuned LoRA adapter comparison is active."
                >
                  <FlaskConical className="h-3.5 w-3.5 shrink-0 text-soc-accent" />
                  {data.ai_experiment_status === "no_active_comparison"
                    ? "No active comparison"
                    : data.ai_experiment_status.toUpperCase()}
                </dd>
              </div>
            </dl>
          </section>
        )}
      </div>

      {/* Integration Status + Module Roadmap */}
      {data && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <section className="rounded-lg border border-soc-border bg-soc-surface p-4 lg:col-span-5">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-soc-muted">
              Integration Status
            </h2>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-soc-border text-[10px] uppercase text-soc-muted">
                    <th className="pb-2 font-medium">Integration</th>
                    <th className="pb-2 font-medium">Category</th>
                    <th className="pb-2 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-soc-border/50">
                  {data.integrations.map((item) => (
                    <tr key={item.name}>
                      <td className="py-2 text-[#e2e8ff]">{item.name}</td>
                      <td className="py-2 font-mono text-[10px] text-soc-muted">{item.category}</td>
                      <td className="py-2">
                        <StatusBadge status={item.status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="rounded-lg border border-soc-border bg-soc-surface p-4 lg:col-span-7">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-soc-muted">
              Module Implementation Roadmap
            </h2>
            <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              {data.modules.map((mod) => (
                <div
                  key={mod.key}
                  className="rounded-md border border-soc-border bg-soc-bg/65 p-3 transition hover:border-[#00d4ff]/35"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="text-xs font-semibold text-[#eef3ff]">{mod.name}</div>
                      <div className="mt-0.5 font-mono text-[10px] text-[#ff93ca]">{mod.phase}</div>
                    </div>
                    <StatusBadge status={mod.status} />
                  </div>
                  <p className="mt-1.5 text-[11px] leading-relaxed text-soc-muted">{mod.details}</p>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}

      {!loading && !error && data?.metrics.security_events === 0 && (
        <EmptyState
          icon={Activity}
          title="No security telemetry ingested yet"
          description="SAFE_WITH_ME never fabricates events, alerts, or evaluation metrics. Connect Wazuh, Sysmon, or Suricata to populate live operational telemetry."
          phaseLabel="Ready for Telemetry Ingestion"
        />
      )}
    </div>
  );
}
