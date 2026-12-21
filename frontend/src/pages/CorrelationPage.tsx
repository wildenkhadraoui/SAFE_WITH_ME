import { useCallback, useEffect, useState } from "react";
import { GitMerge, Play, RefreshCw } from "lucide-react";
import { EmptyState } from "../components/EmptyState";
import { OriginBadge, SeverityBadge } from "../components/SeverityBadge";
import {
  fetchCorrelatedIncidents,
  promoteCorrelatedIncident,
  runCorrelationEngine,
} from "../services/api";
import type { PaginatedCorrelatedResponse, RunCorrelationResponse } from "../types/detection";

export function CorrelationPage() {
  const [data, setData] = useState<PaginatedCorrelatedResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [windowMinutes, setWindowMinutes] = useState(30);
  const [running, setRunning] = useState(false);
  const [promotingId, setPromotingId] = useState<string | null>(null);
  const [promotedMsg, setPromotedMsg] = useState<string | null>(null);
  const [runResult, setRunResult] = useState<RunCorrelationResponse | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchCorrelatedIncidents({ sort_by: "risk_score", sort_order: "desc" });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load correlated incidents");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleRun = async () => {
    setRunning(true);
    setError(null);
    setRunResult(null);
    try {
      const res = await runCorrelationEngine(windowMinutes);
      setRunResult(res);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Correlation run failed");
    } finally {
      setRunning(false);
    }
  };

  const handlePromote = async (correlatedId: string) => {
    setPromotingId(correlatedId);
    setError(null);
    setPromotedMsg(null);
    try {
      const created = await promoteCorrelatedIncident(correlatedId);
      setPromotedMsg(`Promoted to managed incident case "${created.title}" (${created.id.slice(0, 8)}). Open the Incidents page to investigate.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to promote correlated incident");
    } finally {
      setPromotingId(null);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-100">
            Event Correlation
          </h1>
          <p className="mt-0.5 text-xs text-slate-400">
            Groups related alerts by time proximity, shared host, user, and IP address with full traceability
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-1.5 text-xs text-slate-400">
            Window (min)
            <input
              type="number"
              min={1}
              max={1440}
              value={windowMinutes}
              onChange={(e) => setWindowMinutes(Number(e.target.value) || 30)}
              className="w-16 rounded border border-soc-border bg-soc-bg px-2 py-1 font-mono text-xs text-slate-100"
            />
          </label>
          <button
            type="button"
            onClick={() => void handleRun()}
            disabled={running}
            className="inline-flex items-center gap-1.5 rounded-md bg-teal-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-teal-500 disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            {running ? "Correlating..." : "Run Correlation"}
          </button>
          <button
            type="button"
            onClick={() => void loadData()}
            className="inline-flex items-center gap-1.5 rounded-md border border-soc-border bg-soc-elevated px-3 py-1.5 text-xs text-slate-200"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {runResult && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-950/30 px-4 py-2.5 text-xs text-emerald-200">
          Analyzed <strong>{runResult.alerts_analyzed}</strong> alerts ({runResult.window_minutes}m window) → Created{" "}
          <strong>{runResult.incidents_created}</strong> cluster(s), skipped{" "}
          <strong>{runResult.duplicates_skipped}</strong> duplicate(s).
        </div>
      )}

      {promotedMsg && (
        <div className="rounded-lg border border-cyan-500/30 bg-cyan-950/25 px-4 py-2.5 text-xs text-cyan-200">
          {promotedMsg}
        </div>
      )}

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-950/30 px-4 py-3 text-xs text-rose-200">
          {error}
        </div>
      )}

      {!loading && data && data.items.length === 0 && (
        <EmptyState
          icon={GitMerge}
          title="No correlated incidents yet"
          description="Generate alerts first, then click Run Correlation to group related activity across hosts, users, and IP addresses."
          phaseLabel="Phase 3 Correlation Ready"
        />
      )}

      <div className="space-y-3">
        {data?.items.map((inc) => (
          <div key={inc.id} className="rounded-lg border border-soc-border bg-soc-surface p-4 space-y-3">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <SeverityBadge severity={inc.severity} />
                  <OriginBadge origin={inc.data_origin} isSynthetic={inc.is_synthetic} />
                  <span className="font-mono text-xs font-semibold text-cyan-300">
                    Risk: {inc.risk_score.toFixed(1)}/100
                  </span>
                </div>
                <h2 className="mt-1.5 text-sm font-semibold text-slate-100">{inc.title}</h2>
              </div>
              <div className="flex flex-col items-end gap-1.5">
                <span className="font-mono text-[10px] text-slate-400">
                  {inc.alert_ids.length} alert(s) · {inc.event_ids.length} event(s) · {inc.window_minutes}m window
                </span>
                <button
                  type="button"
                  disabled={promotingId === inc.id}
                  onClick={() => void handlePromote(inc.id)}
                  className="rounded border border-cyan-500/40 bg-cyan-500/10 px-2 py-0.5 text-[10px] text-cyan-200 hover:bg-cyan-500/20 disabled:opacity-50"
                >
                  {promotingId === inc.id ? "Promoting..." : "Promote to Incident Case"}
                </button>
              </div>
            </div>
            <p className="rounded border border-soc-border bg-soc-bg/60 p-2.5 text-xs text-slate-300">
              {inc.correlation_reason}
            </p>
            <div className="flex flex-wrap gap-4 font-mono text-[11px] text-slate-400">
              <span>Hosts: <strong className="text-slate-200">{inc.affected_hosts.join(", ") || "—"}</strong></span>
              <span>IPs: <strong className="text-slate-200">{inc.related_ips.join(", ") || "—"}</strong></span>
              <span>Users: <strong className="text-slate-200">{inc.related_users.join(", ") || "—"}</strong></span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
