import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, ChevronLeft, ChevronRight, Play, RefreshCw, Search } from "lucide-react";
import { EmptyState } from "../components/EmptyState";
import { OriginBadge, SeverityBadge } from "../components/SeverityBadge";
import {
  bulkUpdateAlertStatus,
  fetchAlerts,
  runDetectionEngine,
  updateAlertStatus,
} from "../services/api";
import type { AlertItem, PaginatedAlertsResponse } from "../types/detection";

export function AlertsPage() {
  const [data, setData] = useState<PaginatedAlertsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [severity, setSeverity] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [origin, setOrigin] = useState("");
  const [sortBy, setSortBy] = useState<"risk_score" | "last_seen_at" | "severity_score">("risk_score");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<AlertItem | null>(null);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [bulkStatus, setBulkStatus] = useState<"investigating" | "resolved" | "false_positive">("investigating");
  const [running, setRunning] = useState(false);

  const loadAlerts = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchAlerts({
        q: appliedSearch,
        severity: severity || undefined,
        status: statusFilter || undefined,
        data_origin: origin || undefined,
        sort_by: sortBy,
        sort_order: "desc",
        page,
        page_size: 15,
      });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load alerts");
    } finally {
      setLoading(false);
    }
  }, [appliedSearch, severity, statusFilter, origin, sortBy, page]);

  useEffect(() => {
    void loadAlerts();
  }, [loadAlerts]);

  const handleRunDetection = async () => {
    setRunning(true);
    try {
      await runDetectionEngine();
      setPage(1);
      await loadAlerts();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run detection engine");
    } finally {
      setRunning(false);
    }
  };

  const handleStatusChange = async (alertId: string, newStatus: string) => {
    try {
      const updated = await updateAlertStatus(alertId, newStatus);
      setSelected(updated);
      await loadAlerts();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update alert status");
    }
  };

  const toggleSelectedId = (alertId: string) => {
    setSelectedIds((prev) =>
      prev.includes(alertId) ? prev.filter((id) => id !== alertId) : [...prev, alertId]
    );
  };

  const handleBulkUpdate = async () => {
    if (selectedIds.length === 0) return;
    setError(null);
    try {
      await bulkUpdateAlertStatus(selectedIds, bulkStatus);
      setSelectedIds([]);
      await loadAlerts();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Bulk alert update failed");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-soc-ink">Alerts</h1>
          <p className="mt-0.5 text-xs text-soc-muted">
            Deduplicated detection alerts with explainable risk scores, evidence, and MITRE mappings
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => void handleRunDetection()}
            disabled={running}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#7c3aed] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#9333ea] disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            {running ? "Evaluating..." : "Evaluate Rules"}
          </button>
          <button
            type="button"
            onClick={() => void loadAlerts()}
            className="inline-flex items-center gap-1.5 rounded-md border border-soc-border bg-soc-elevated px-3 py-1.5 text-xs text-[#e2e8ff]"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          setPage(1);
          setAppliedSearch(search);
        }}
        className="grid grid-cols-1 gap-2 rounded-lg border border-soc-border bg-soc-surface p-3 md:grid-cols-6"
      >
        <div className="relative md:col-span-2">
          <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#7882b0]" />
          <input
            type="text"
            aria-label="Search alerts"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search alert title, host, IP, rule..."
            className="w-full rounded-md border border-soc-border bg-soc-bg py-1.5 pl-8 pr-2.5 text-xs text-[#e2e8ff] placeholder:text-[#7882b0]"
          />
        </div>
        <select
          value={severity}
          onChange={(e) => { setPage(1); setSeverity(e.target.value); }}
          className="rounded-md border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-[#e2e8ff]"
        >
          <option value="">All severities</option>
          <option value="critical">CRITICAL</option>
          <option value="high">HIGH</option>
          <option value="medium">MEDIUM</option>
          <option value="low">LOW</option>
        </select>
        <select
          value={statusFilter}
          onChange={(e) => { setPage(1); setStatusFilter(e.target.value); }}
          className="rounded-md border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-[#e2e8ff]"
        >
          <option value="">All statuses</option>
          <option value="open">Open</option>
          <option value="investigating">Investigating</option>
          <option value="resolved">Resolved</option>
          <option value="false_positive">False Positive</option>
        </select>
        <select
          value={origin}
          onChange={(e) => { setPage(1); setOrigin(e.target.value); }}
          className="rounded-md border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-[#e2e8ff]"
        >
          <option value="">All origins</option>
          <option value="real">Real</option>
          <option value="synthetic">Synthetic</option>
        </select>
        <select
          value={sortBy}
          onChange={(e) => setSortBy(e.target.value as typeof sortBy)}
          className="rounded-md border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-[#e2e8ff]"
        >
          <option value="risk_score">Sort: Risk Score</option>
          <option value="last_seen_at">Sort: Last Seen</option>
          <option value="severity_score">Sort: Severity</option>
        </select>
      </form>

      {error && (
        <div role="alert" className="rounded-lg border border-[#ff2e7a]/45 bg-[#2c0a1e]/75 px-4 py-3 text-xs text-[#ff8cb8]">
          {error}
        </div>
      )}

      {!loading && data && data.items.length === 0 && (
        <EmptyState
          icon={AlertTriangle}
          title="No alerts generated yet"
          description="Ingest security events in Events Explorer, then click Evaluate Rules to run the SAFE_WITH_ME detection engine."
          phaseLabel="Phase 3 Detection Engine Ready"
        />
      )}

      {data && data.items.length > 0 && (
        <div className="space-y-3">
          {selectedIds.length > 0 && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[#00d4ff]/40 bg-[#191038]/80 px-3 py-2 text-xs text-[#7be6ff]">
              <span>{selectedIds.length} alert(s) selected for bulk triage</span>
              <div className="flex items-center gap-2">
                <select
                  aria-label="Bulk triage status"
                  value={bulkStatus}
                  onChange={(e) => setBulkStatus(e.target.value as typeof bulkStatus)}
                  className="rounded border border-soc-border bg-soc-bg px-2 py-1 text-xs text-[#e2e8ff]"
                >
                  <option value="investigating">Investigating</option>
                  <option value="resolved">Resolved</option>
                  <option value="false_positive">False Positive</option>
                </select>
                <button
                  type="button"
                  onClick={() => void handleBulkUpdate()}
                  className="rounded bg-[#0099d6] px-2.5 py-1 text-xs font-medium text-white hover:bg-[#00b4f5]"
                >
                  Apply Bulk Status
                </button>
              </div>
            </div>
          )}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <div className="overflow-hidden rounded-lg border border-soc-border bg-soc-surface lg:col-span-2">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-soc-border bg-soc-elevated/50 text-[11px] uppercase tracking-wider text-soc-muted">
                      <th className="w-8 px-2.5 py-2.5 font-medium" aria-label="Select" />
                      <th className="px-3 py-2.5 font-medium">Risk</th>
                      <th className="px-3 py-2.5 font-medium">Severity</th>
                      <th className="px-3 py-2.5 font-medium">Alert</th>
                      <th className="px-3 py-2.5 font-medium">Origin</th>
                      <th className="px-3 py-2.5 font-medium">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-soc-border/60">
                    {data.items.map((alert) => (
                      <tr
                        key={alert.id}
                        onClick={() => setSelected(alert)}
                        className={`cursor-pointer transition hover:bg-soc-elevated/60 ${
                          selected?.id === alert.id ? "bg-[#191038]/80" : ""
                        }`}
                      >
                        <td
                          className="px-2.5 py-2.5"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <input
                            type="checkbox"
                            aria-label={`Select alert ${alert.title}`}
                            checked={selectedIds.includes(alert.id)}
                            onChange={() => toggleSelectedId(alert.id)}
                            className="h-3.5 w-3.5 accent-cyan-500"
                          />
                        </td>
                        <td className="px-3 py-2.5 font-mono text-xs font-semibold text-[#7be6ff]">
                        {alert.risk_score.toFixed(1)}
                      </td>
                      <td className="px-3 py-2.5">
                        <SeverityBadge severity={alert.severity} />
                      </td>
                      <td className="px-3 py-2.5">
                        <div className="font-medium text-soc-ink">{alert.title}</div>
                        <div className="font-mono text-[10px] text-[#7882b0]">
                          {alert.rule_key} · {alert.event_count} event(s)
                        </div>
                      </td>
                      <td className="px-3 py-2.5">
                        <OriginBadge origin={alert.data_origin} isSynthetic={alert.is_synthetic} />
                      </td>
                      <td className="px-3 py-2.5 font-mono text-[10px] uppercase text-[#b8c2ea]">
                        {alert.status.replace("_", " ")}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="flex items-center justify-between border-t border-soc-border px-4 py-2 text-[11px] text-soc-muted">
              <span>
                Page {data.page} of {data.total_pages || 1} · {data.total} alert(s)
              </span>
              <div className="flex gap-1">
                <button
                  type="button"
                  disabled={data.page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                  className="inline-flex items-center rounded border border-soc-border px-2 py-1 disabled:opacity-40"
                >
                  <ChevronLeft className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  disabled={data.page >= data.total_pages}
                  onClick={() => setPage((p) => p + 1)}
                  className="inline-flex items-center rounded border border-soc-border px-2 py-1 disabled:opacity-40"
                >
                  <ChevronRight className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          </div>

          <div className="rounded-lg border border-soc-border bg-soc-surface p-4 text-xs">
            {!selected ? (
              <p className="text-soc-muted">
                Select an alert to inspect its detection explanation, evidence, MITRE mapping, and risk breakdown.
              </p>
            ) : (
              <div className="space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <h2 className="font-semibold text-soc-ink">{selected.title}</h2>
                  <SeverityBadge severity={selected.severity} />
                </div>
                <p className="rounded border border-soc-border bg-soc-bg/70 p-2.5 leading-relaxed text-[#b8c2ea]">
                  {selected.explanation}
                </p>
                <label className="block text-[11px] text-soc-muted">
                  Alert Status
                  <select
                    value={selected.status}
                    onChange={(e) => void handleStatusChange(selected.id, e.target.value)}
                    className="mt-1 block w-full rounded border border-soc-border bg-soc-bg px-2 py-1.5 text-xs text-[#e2e8ff]"
                  >
                    <option value="open">Open</option>
                    <option value="investigating">Investigating</option>
                    <option value="resolved">Resolved</option>
                    <option value="false_positive">False Positive</option>
                  </select>
                </label>
                <div>
                  <div className="font-semibold text-[#b8c2ea]">
                    Risk Score: <span className="font-mono text-[#7be6ff]">{selected.risk_score.toFixed(1)} / 100</span>
                  </div>
                  <div className="mt-1.5 space-y-1">
                    {Object.entries(selected.risk_breakdown?.contributions ?? {}).map(([k, v]) => (
                      <div key={k} className="flex justify-between font-mono text-[11px]">
                        <span className="text-soc-muted">{k.replace("_", " ")}</span>
                        <span className="text-[#e2e8ff]">+{Number(v).toFixed(2)}</span>
                      </div>
                    ))}
                  </div>
                </div>
                {selected.mitre_mappings.length > 0 && (
                  <div>
                    <div className="mb-1 font-semibold text-[#b8c2ea]">MITRE ATT&CK</div>
                    <div className="flex flex-wrap gap-1.5">
                      {selected.mitre_mappings.map((m) => (
                        <span
                          key={m.technique_id}
                          className="rounded border border-[#00d4ff]/40 bg-[#00d4ff]/12 px-2 py-0.5 font-mono text-[10px] text-[#7be6ff]"
                        >
                          {m.technique_id} · {m.name}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
          </div>
        </div>
      )}
    </div>
  );
}
