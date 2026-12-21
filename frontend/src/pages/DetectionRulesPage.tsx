import { useCallback, useEffect, useState } from "react";
import { Play, RefreshCw, Search, ShieldCheck } from "lucide-react";
import { SeverityBadge } from "../components/SeverityBadge";
import {
  fetchDetectionRules,
  runDetectionEngine,
  updateDetectionRule,
} from "../services/api";
import type { DetectionRule, RunDetectionResponse } from "../types/detection";

export function DetectionRulesPage() {
  const [rules, setRules] = useState<DetectionRule[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [running, setRunning] = useState(false);
  const [runResult, setRunResult] = useState<RunDetectionResponse | null>(null);

  const loadRules = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchDetectionRules({
        q: search,
        severity: severityFilter || undefined,
      });
      setRules(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load detection rules");
    } finally {
      setLoading(false);
    }
  }, [search, severityFilter]);

  useEffect(() => {
    void loadRules();
  }, [loadRules]);

  const handleToggle = async (rule: DetectionRule) => {
    try {
      const updated = await updateDetectionRule(rule.rule_key, {
        enabled: !rule.enabled,
      });
      setRules((prev) =>
        prev.map((r) => (r.rule_key === updated.rule_key ? updated : r))
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update rule");
    }
  };

  const handleRunEngine = async () => {
    setRunning(true);
    setError(null);
    setRunResult(null);
    try {
      const res = await runDetectionEngine();
      setRunResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Detection run failed");
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-100">
            Detection Rules
          </h1>
          <p className="mt-0.5 text-xs text-slate-400">
            Configurable rule-based detection engine with MITRE ATT&CK mappings and false-positive notes
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void handleRunEngine()}
            disabled={running}
            className="inline-flex items-center gap-1.5 rounded-md bg-teal-600 px-3 py-1.5 text-xs font-medium text-white transition hover:bg-teal-500 disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            {running ? "Running..." : "Run Detection Engine"}
          </button>
          <button
            type="button"
            onClick={() => void loadRules()}
            className="inline-flex items-center gap-1.5 rounded-md border border-soc-border bg-soc-elevated px-3 py-1.5 text-xs text-slate-200"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {runResult && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-500/30 bg-emerald-950/30 px-4 py-2.5 text-xs text-emerald-200">
          <ShieldCheck className="h-4 w-4 shrink-0" />
          <span>
            Evaluated <strong>{runResult.rules_evaluated}</strong> rules across{" "}
            <strong>{runResult.events_scanned}</strong> events → Created{" "}
            <strong>{runResult.alerts_created}</strong> alert(s), skipped{" "}
            <strong>{runResult.duplicates_skipped}</strong> duplicate(s).
          </span>
        </div>
      )}

      <div className="flex flex-wrap gap-2 rounded-lg border border-soc-border bg-soc-surface p-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-500" />
          <input
            type="text"
            aria-label="Search detection rules"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search rule key, name, category..."
            className="w-full rounded-md border border-soc-border bg-soc-bg py-1.5 pl-8 pr-2.5 text-xs text-slate-200 placeholder:text-slate-500"
          />
        </div>
        <select
          aria-label="Filter rules by severity"
          value={severityFilter}
          onChange={(e) => setSeverityFilter(e.target.value)}
          className="rounded-md border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-slate-200"
        >
          <option value="">All severities</option>
          <option value="critical">CRITICAL</option>
          <option value="high">HIGH</option>
          <option value="medium">MEDIUM</option>
          <option value="low">LOW</option>
        </select>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-950/30 px-4 py-3 text-xs text-rose-200">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-3">
        {rules.map((rule) => (
          <div
            key={rule.id}
            className="rounded-lg border border-soc-border bg-soc-surface p-4"
          >
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs font-semibold text-cyan-300">
                    {rule.rule_key}
                  </span>
                  <SeverityBadge severity={rule.severity} />
                  <span className="rounded-full border border-soc-border bg-soc-elevated px-2 py-0.5 font-mono text-[10px] text-slate-300">
                    {rule.category}
                  </span>
                  <span className="font-mono text-[10px] text-slate-400">
                    confidence: {Math.round(rule.confidence * 100)}%
                  </span>
                </div>
                <h2 className="text-sm font-semibold text-slate-100">{rule.name}</h2>
              </div>
              <button
                type="button"
                onClick={() => void handleToggle(rule)}
                className={`rounded-md border px-3 py-1 font-mono text-[11px] font-medium transition ${
                  rule.enabled
                    ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300 hover:bg-emerald-500/25"
                    : "border-slate-600 bg-slate-800/80 text-slate-400 hover:text-slate-200"
                }`}
              >
                {rule.enabled ? "ENABLED" : "DISABLED"}
              </button>
            </div>
            <p className="mt-2 text-xs leading-relaxed text-slate-300">
              {rule.description}
            </p>
            <div className="mt-3 flex flex-wrap items-center gap-2 text-[11px]">
              <span className="text-slate-500">MITRE:</span>
              {rule.mitre_technique_ids.map((tid) => (
                <span
                  key={tid}
                  className="rounded border border-cyan-500/30 bg-cyan-500/10 px-1.5 py-0.5 font-mono text-[10px] text-cyan-300"
                >
                  {tid}
                </span>
              ))}
              <span className="ml-2 text-slate-500">Required fields:</span>
              <span className="font-mono text-[10px] text-slate-400">
                {rule.required_fields.join(", ")}
              </span>
            </div>
            {rule.false_positive_notes && (
              <p className="mt-2 rounded border border-soc-border/70 bg-soc-bg/60 px-3 py-2 text-[11px] text-slate-400">
                <strong className="text-slate-300">False-positive note:</strong>{" "}
                {rule.false_positive_notes}
              </p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
