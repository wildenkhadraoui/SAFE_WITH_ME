import { useCallback, useEffect, useState } from "react";
import {
  BrainCircuit,
  Download,
  FileText,
  Plus,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  User,
} from "lucide-react";
import { EmptyState } from "../components/EmptyState";
import { OriginBadge, SeverityBadge } from "../components/SeverityBadge";
import {
  addIncidentEvidence,
  addIncidentNote,
  aiSummarizeIncident,
  createIncident,
  decideSimulatedAction,
  downloadIncidentReport,
  fetchIncidentDetail,
  fetchIncidents,
  requestSimulatedAction,
  updateIncident,
} from "../services/api";
import type {
  IncidentCaseDetail,
  IncidentSeverity,
  IncidentStatus,
  PaginatedIncidentsResponse,
  SimulatedActionType,
} from "../types/operations";

const STATUS_OPTIONS: IncidentStatus[] = [
  "new",
  "open",
  "investigating",
  "contained",
  "resolved",
  "closed",
];

const SIM_ACTION_LABELS: Record<SimulatedActionType, string> = {
  isolate_account: "Isolate Account (SIMULATED)",
  contain_host: "Contain Host (SIMULATED)",
  block_ip: "Block IP (SIMULATED)",
  preserve_evidence: "Preserve Evidence (SIMULATED)",
  escalate: "Escalate to Tier-2 (SIMULATED)",
};

export function IncidentsPage() {
  const [list, setList] = useState<PaginatedIncidentsResponse | null>(null);
  const [selected, setSelected] = useState<IncidentCaseDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [statusFilter, setStatusFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [search, setSearch] = useState("");

  // Create modal/panel state
  const [showCreate, setShowCreate] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [newCategory, setNewCategory] = useState("intrusion");
  const [newSeverity, setNewSeverity] = useState<IncidentSeverity>("medium");
  const [newOrigin, setNewOrigin] = useState<"operational" | "synthetic" | "public_benchmark">(
    "operational"
  );

  // Detail collaboration forms
  const [ownerInput, setOwnerInput] = useState("");
  const [noteContent, setNoteContent] = useState("");
  const [noteType, setNoteType] = useState<"note" | "comment">("note");
  const [evLabel, setEvLabel] = useState("");
  const [evValue, setEvValue] = useState("");
  const [simType, setSimType] = useState<SimulatedActionType>("block_ip");
  const [simTarget, setSimTarget] = useState("");
  const [simReason, setSimReason] = useState("");
  const [busy, setBusy] = useState(false);

  const loadList = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchIncidents({
        q: search || undefined,
        status: statusFilter || undefined,
        severity: severityFilter || undefined,
        page_size: 25,
      });
      setList(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load incident cases");
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter, severityFilter]);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  const selectCase = async (id: string) => {
    setError(null);
    try {
      const detail = await fetchIncidentDetail(id);
      setSelected(detail);
      setOwnerInput(detail.owner_username ?? "");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load incident detail");
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const created = await createIncident({
        title: newTitle.trim(),
        description: newDesc.trim(),
        category: newCategory.trim() || "intrusion",
        severity: newSeverity,
        data_origin: newOrigin,
      });
      setShowCreate(false);
      setNewTitle("");
      setNewDesc("");
      setSelected(created);
      setOwnerInput(created.owner_username ?? "");
      setNotice(`Incident case "${created.title}" created.`);
      await loadList();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create incident case");
    } finally {
      setBusy(false);
    }
  };

  const handleUpdate = async (patch: { status?: IncidentStatus; owner_username?: string }) => {
    if (!selected) return;
    setBusy(true);
    setError(null);
    try {
      const updated = await updateIncident(selected.id, patch);
      setSelected(updated);
      setOwnerInput(updated.owner_username ?? "");
      setNotice("Incident updated and logged to timeline.");
      await loadList();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update incident");
    } finally {
      setBusy(false);
    }
  };

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !noteContent.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const updated = await addIncidentNote(selected.id, noteContent.trim(), noteType);
      setSelected(updated);
      setNoteContent("");
      setNotice(`Added ${noteType} to investigation timeline.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add note");
    } finally {
      setBusy(false);
    }
  };

  const handleAddEvidence = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !evLabel.trim() || !evValue.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const updated = await addIncidentEvidence(selected.id, {
        label: evLabel.trim(),
        value: evValue.trim(),
        source: "analyst",
      });
      setSelected(updated);
      setEvLabel("");
      setEvValue("");
      setNotice("Evidence item attached and recorded.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to attach evidence");
    } finally {
      setBusy(false);
    }
  };

  const handleAiSummarize = async () => {
    if (!selected) return;
    setBusy(true);
    setError(null);
    try {
      const updated = await aiSummarizeIncident(selected.id);
      setSelected(updated);
      setNotice("Advisory AI summary attached (human review required).");
    } catch (err) {
      setError(err instanceof Error ? err.message : "AI summarization failed");
    } finally {
      setBusy(false);
    }
  };

  const handleRequestSim = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !simTarget.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await requestSimulatedAction(selected.id, {
        action_type: simType,
        target: simTarget.trim(),
        reason: simReason.trim(),
      });
      setSimTarget("");
      setSimReason("");
      await selectCase(selected.id);
      setNotice("SIMULATED response action requested (awaiting explicit analyst approval).");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to request simulated action");
    } finally {
      setBusy(false);
    }
  };

  const handleDecideSim = async (actionId: string, decision: "approve" | "reject") => {
    if (!selected) return;
    setBusy(true);
    setError(null);
    try {
      await decideSimulatedAction(selected.id, actionId, decision);
      await selectCase(selected.id);
      setNotice(`SIMULATED action marked ${decision === "approve" ? "approved_simulated" : "rejected"}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to record decision");
    } finally {
      setBusy(false);
    }
  };

  const sourceBadgeClass = (src: string) => {
    if (src === "ai") return "border-[#ff2e97]/35 bg-[#00d4ff]/12 text-[#ff93ca]";
    if (src === "analyst") return "border-[#00d4ff]/40 bg-[#00d4ff]/12 text-[#7be6ff]";
    return "border-soc-border bg-soc-elevated text-[#b8c2ea]";
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-soc-ink">
            Incident Management & Response Simulation
          </h1>
          <p className="mt-0.5 text-xs text-soc-muted">
            Full incident lifecycle, analyst collaboration timeline, advisory AI summaries, and strictly SIMULATED response approval
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setShowCreate((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#7c3aed] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#9333ea]"
          >
            <Plus className="h-3.5 w-3.5" />
            New Incident
          </button>
          <button
            type="button"
            onClick={() => void loadList()}
            className="inline-flex items-center gap-1.5 rounded-md border border-soc-border bg-soc-elevated px-3 py-1.5 text-xs text-[#e2e8ff]"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      <div className="flex items-center gap-2 rounded-md border border-amber-400/40 bg-amber-400/12 px-3 py-2 text-[11px] text-amber-200">
        <ShieldCheck className="h-4 w-4 shrink-0 text-amber-300" />
        <span>
          <strong>SAFETY GUARDRAIL:</strong> All containment and response actions in SAFE_WITH_ME are strictly{" "}
          <span className="font-mono font-semibold">SIMULATED</span>. No operating-system commands, host isolations, or firewall changes are ever executed.
        </span>
      </div>

      {notice && (
        <div className="rounded-md border border-emerald-400/35 bg-emerald-500/12 px-3 py-2 text-xs text-[#6ee7b7]">
          {notice}
        </div>
      )}
      {error && (
        <div role="alert" className="rounded-md border border-[#ff2e7a]/45 bg-[#2c0a1e]/75 px-3 py-2 text-xs text-[#ff8cb8]">
          {error}
        </div>
      )}

      {showCreate && (
        <form
          onSubmit={(e) => void handleCreate(e)}
          className="grid grid-cols-1 gap-3 rounded-lg border border-soc-border bg-soc-surface p-4 md:grid-cols-4"
        >
          <div className="md:col-span-2">
            <label className="block text-[11px] text-soc-muted">
              Incident Title
              <input
                type="text"
                required
                value={newTitle}
                onChange={(e) => setNewTitle(e.target.value)}
                placeholder="e.g., Repeated SSH authentication failures on bastion-01"
                className="mt-1 w-full rounded border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-soc-ink"
              />
            </label>
          </div>
          <label className="block text-[11px] text-soc-muted">
            Severity
            <select
              value={newSeverity}
              onChange={(e) => setNewSeverity(e.target.value as IncidentSeverity)}
              className="mt-1 w-full rounded border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-soc-ink"
            >
              <option value="low">LOW</option>
              <option value="medium">MEDIUM</option>
              <option value="high">HIGH</option>
              <option value="critical">CRITICAL</option>
            </select>
          </label>
          <label className="block text-[11px] text-soc-muted">
            Data Origin
            <select
              value={newOrigin}
              onChange={(e) => setNewOrigin(e.target.value as typeof newOrigin)}
              className="mt-1 w-full rounded border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-soc-ink"
            >
              <option value="operational">Operational</option>
              <option value="synthetic">Synthetic</option>
              <option value="public_benchmark">Public Benchmark</option>
            </select>
          </label>
          <div className="md:col-span-3">
            <label className="block text-[11px] text-soc-muted">
              Description
              <input
                type="text"
                value={newDesc}
                onChange={(e) => setNewDesc(e.target.value)}
                placeholder="Initial triage summary..."
                className="mt-1 w-full rounded border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-soc-ink"
              />
            </label>
          </div>
          <label className="block text-[11px] text-soc-muted">
            Category
            <input
              type="text"
              value={newCategory}
              onChange={(e) => setNewCategory(e.target.value)}
              className="mt-1 w-full rounded border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-soc-ink"
            />
          </label>
          <div className="flex justify-end gap-2 md:col-span-4">
            <button
              type="button"
              onClick={() => setShowCreate(false)}
              className="rounded border border-soc-border px-3 py-1.5 text-xs text-[#b8c2ea]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={busy}
              className="rounded bg-[#0099d6] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#00b4f5] disabled:opacity-50"
            >
              Create Case
            </button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 gap-2 rounded-lg border border-soc-border bg-soc-surface p-3 md:grid-cols-4">
        <input
          type="text"
          aria-label="Search incidents"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search incidents..."
          className="rounded border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-soc-ink md:col-span-2"
        />
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-soc-ink"
        >
          <option value="">All statuses</option>
          {STATUS_OPTIONS.map((s) => (
            <option key={s} value={s}>
              {s.toUpperCase()}
            </option>
          ))}
        </select>
        <select
          value={severityFilter}
          onChange={(e) => setSeverityFilter(e.target.value)}
          className="rounded border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-soc-ink"
        >
          <option value="">All severities</option>
          <option value="critical">CRITICAL</option>
          <option value="high">HIGH</option>
          <option value="medium">MEDIUM</option>
          <option value="low">LOW</option>
        </select>
      </div>

      {!loading && list && list.items.length === 0 && !selected ? (
        <EmptyState
          icon={ShieldAlert}
          title="No managed incident cases yet"
          description="Create a manual incident case above or promote a correlated incident cluster from the Correlation page."
          phaseLabel="Phase 10 Incident Response Ready"
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <div className="space-y-2 lg:col-span-1">
            {list?.items.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => void selectCase(item.id)}
                className={`w-full rounded-lg border p-3 text-left transition ${
                  selected?.id === item.id
                    ? "border-[#00d4ff]/40 bg-[#191038]/80"
                    : "border-soc-border bg-soc-surface hover:bg-soc-elevated/60"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-1.5">
                  <SeverityBadge severity={item.severity} />
                  <span className="rounded border border-soc-border bg-soc-bg px-1.5 py-0.5 font-mono text-[10px] uppercase text-[#b8c2ea]">
                    {item.status}
                  </span>
                </div>
                <div className="mt-1.5 text-xs font-semibold text-soc-ink">{item.title}</div>
                <div className="mt-1 flex items-center justify-between text-[10px] text-soc-muted">
                  <span className="flex items-center gap-1 font-mono">
                    <User className="h-3 w-3" />
                    {item.owner_username ?? "unassigned"}
                  </span>
                  <OriginBadge origin={item.data_origin} isSynthetic={item.data_origin === "synthetic"} />
                </div>
              </button>
            ))}
          </div>

          <div className="space-y-4 lg:col-span-2">
            {!selected ? (
              <div className="rounded-lg border border-soc-border bg-soc-surface p-6 text-xs text-soc-muted">
                Select an incident case to manage lifecycle status, owner, notes, evidence, timeline, advisory AI summary, and simulated response actions.
              </div>
            ) : (
              <div className="space-y-4 rounded-lg border border-soc-border bg-soc-surface p-4 text-xs">
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-soc-border pb-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <SeverityBadge severity={selected.severity} />
                      <OriginBadge
                        origin={selected.data_origin}
                        isSynthetic={selected.data_origin === "synthetic"}
                      />
                      <span className="font-mono text-[10px] text-[#7882b0]">
                        ID: {selected.id.slice(0, 8)}
                      </span>
                    </div>
                    <h2 className="mt-1.5 text-base font-semibold text-soc-ink">
                      {selected.title}
                    </h2>
                    {selected.description && (
                      <p className="mt-1 text-[#b8c2ea]">{selected.description}</p>
                    )}
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleAiSummarize()}
                      className="inline-flex items-center gap-1 rounded border border-[#ff2e97]/35 bg-[#00d4ff]/12 px-2.5 py-1 text-[11px] text-[#ff93ca] hover:bg-[#00d4ff]/20"
                    >
                      <BrainCircuit className="h-3.5 w-3.5" />
                      AI Summarize
                    </button>
                    <button
                      type="button"
                      onClick={() => void downloadIncidentReport(selected.id, "json")}
                      className="inline-flex items-center gap-1 rounded border border-soc-border bg-soc-bg px-2 py-1 text-[11px] text-[#e2e8ff]"
                    >
                      <Download className="h-3 w-3" />
                      JSON
                    </button>
                    <button
                      type="button"
                      onClick={() => void downloadIncidentReport(selected.id, "csv")}
                      className="inline-flex items-center gap-1 rounded border border-soc-border bg-soc-bg px-2 py-1 text-[11px] text-[#e2e8ff]"
                    >
                      <FileText className="h-3 w-3" />
                      CSV
                    </button>
                  </div>
                </div>

                {/* Lifecycle & assignment */}
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <label className="block text-[11px] text-soc-muted">
                    Lifecycle Status
                    <select
                      aria-label="Incident Status"
                      value={selected.status}
                      disabled={busy}
                      onChange={(e) => void handleUpdate({ status: e.target.value as IncidentStatus })}
                      className="mt-1 w-full rounded border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-soc-ink"
                    >
                      {STATUS_OPTIONS.map((s) => (
                        <option key={s} value={s}>
                          {s.toUpperCase()}
                        </option>
                      ))}
                    </select>
                  </label>
                  <div className="flex items-end gap-2">
                    <label className="block flex-1 text-[11px] text-soc-muted">
                      Assigned Owner
                      <input
                        type="text"
                        value={ownerInput}
                        onChange={(e) => setOwnerInput(e.target.value)}
                        className="mt-1 w-full rounded border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-soc-ink"
                      />
                    </label>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleUpdate({ owner_username: ownerInput })}
                      className="rounded border border-[#00d4ff]/40 bg-[#00d4ff]/12 px-2.5 py-1.5 text-[11px] text-[#7be6ff]"
                    >
                      Assign
                    </button>
                  </div>
                </div>

                {/* Advisory AI Summary */}
                {selected.ai_summary && (
                  <div className="rounded border border-[#ff2e97]/35 bg-[#191038]/80 p-3">
                    <div className="mb-1 flex items-center justify-between text-[11px] font-semibold text-[#ff93ca]">
                      <span>Advisory AI Summary (Human Review Required)</span>
                      <span className="font-mono text-[10px] text-[#ff93ca]">
                        {String(selected.ai_summary.model_name ?? "local")}
                      </span>
                    </div>
                    <p className="text-[#e2e8ff]">
                      {String(
                        (selected.ai_summary.response as Record<string, unknown> | undefined)?.summary ??
                          "Summary attached."
                      )}
                    </p>
                  </div>
                )}

                {/* Controlled Response Simulation */}
                <div className="space-y-2.5 rounded border border-amber-400/40 bg-soc-bg/60 p-3">
                  <div className="text-[11px] font-semibold text-amber-200">
                    Controlled Response Actions (Strictly SIMULATED)
                  </div>
                  <form onSubmit={(e) => void handleRequestSim(e)} className="grid grid-cols-1 gap-2 sm:grid-cols-4">
                    <select
                      aria-label="Simulated Action Type"
                      value={simType}
                      onChange={(e) => setSimType(e.target.value as SimulatedActionType)}
                      className="rounded border border-soc-border bg-soc-surface px-2 py-1 text-[11px] text-[#e2e8ff]"
                    >
                      {(Object.keys(SIM_ACTION_LABELS) as SimulatedActionType[]).map((k) => (
                        <option key={k} value={k}>
                          {SIM_ACTION_LABELS[k]}
                        </option>
                      ))}
                    </select>
                    <input
                      type="text"
                      required
                      aria-label="Simulation Target"
                      value={simTarget}
                      onChange={(e) => setSimTarget(e.target.value)}
                      placeholder="Target (IP, host, user)"
                      className="rounded border border-soc-border bg-soc-surface px-2 py-1 text-[11px] text-[#e2e8ff]"
                    />
                    <input
                      type="text"
                      value={simReason}
                      onChange={(e) => setSimReason(e.target.value)}
                      placeholder="Reason / justification"
                      className="rounded border border-soc-border bg-soc-surface px-2 py-1 text-[11px] text-[#e2e8ff]"
                    />
                    <button
                      type="submit"
                      disabled={busy}
                      className="rounded bg-amber-600 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-amber-700"
                    >
                      Request SIMULATED
                    </button>
                  </form>
                  {selected.response_actions.length > 0 && (
                    <div className="space-y-1.5 pt-1">
                      {selected.response_actions.map((act) => (
                        <div
                          key={act.id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded border border-soc-border bg-soc-surface px-2.5 py-2"
                        >
                          <div className="min-w-0">
                            <div className="font-mono text-[11px] text-soc-ink">
                              <span className="mr-1.5 rounded bg-amber-400/12 px-1 py-0.5 text-[9px] text-amber-200">
                                {act.execution_mode}
                              </span>
                              {act.action_type} → {act.target}
                            </div>
                            <div className="text-[10px] text-soc-muted">{act.simulated_result}</div>
                          </div>
                          <div className="flex items-center gap-1.5">
                            <span className="font-mono text-[10px] uppercase text-[#b8c2ea]">
                              {act.status}
                            </span>
                            {act.status === "pending_approval" && (
                              <>
                                <button
                                  type="button"
                                  disabled={busy}
                                  onClick={() => void handleDecideSim(act.id, "approve")}
                                  className="rounded bg-emerald-600 px-2 py-0.5 text-[10px] text-white"
                                >
                                  Approve (Sim)
                                </button>
                                <button
                                  type="button"
                                  disabled={busy}
                                  onClick={() => void handleDecideSim(act.id, "reject")}
                                  className="rounded bg-[#e11d68] hover:bg-[#f43f82] px-2 py-0.5 text-[10px] text-white"
                                >
                                  Reject
                                </button>
                              </>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Notes & Evidence */}
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  <form onSubmit={(e) => void handleAddNote(e)} className="space-y-2 rounded border border-soc-border bg-soc-bg/50 p-3">
                    <div className="flex items-center justify-between text-[11px] font-semibold text-[#b8c2ea]">
                      <span>Analyst Collaboration Note</span>
                      <select
                        value={noteType}
                        onChange={(e) => setNoteType(e.target.value as "note" | "comment")}
                        className="rounded border border-soc-border bg-soc-surface px-1.5 py-0.5 text-[10px]"
                      >
                        <option value="note">Note</option>
                        <option value="comment">Comment</option>
                      </select>
                    </div>
                    <textarea
                      rows={2}
                      value={noteContent}
                      onChange={(e) => setNoteContent(e.target.value)}
                      placeholder="Record triage findings or handoff context..."
                      className="w-full rounded border border-soc-border bg-soc-surface px-2 py-1.5 text-[11px] text-[#e2e8ff]"
                    />
                    <button
                      type="submit"
                      disabled={busy || !noteContent.trim()}
                      className="rounded bg-[#0099d6] px-2.5 py-1 text-[11px] text-white disabled:opacity-50"
                    >
                      Post {noteType}
                    </button>
                  </form>
                  <form onSubmit={(e) => void handleAddEvidence(e)} className="space-y-2 rounded border border-soc-border bg-soc-bg/50 p-3">
                    <div className="text-[11px] font-semibold text-[#b8c2ea]">Attach Evidence</div>
                    <input
                      type="text"
                      value={evLabel}
                      onChange={(e) => setEvLabel(e.target.value)}
                      placeholder="Label (e.g., SHA-256 hash)"
                      className="w-full rounded border border-soc-border bg-soc-surface px-2 py-1 text-[11px] text-[#e2e8ff]"
                    />
                    <input
                      type="text"
                      value={evValue}
                      onChange={(e) => setEvValue(e.target.value)}
                      placeholder="Observed value"
                      className="w-full rounded border border-soc-border bg-soc-surface px-2 py-1 text-[11px] text-[#e2e8ff]"
                    />
                    <button
                      type="submit"
                      disabled={busy || !evLabel.trim() || !evValue.trim()}
                      className="rounded bg-[#7c3aed] px-2.5 py-1 text-[11px] text-white disabled:opacity-50"
                    >
                      Attach Evidence
                    </button>
                  </form>
                </div>

                {/* Chronological Investigation Timeline */}
                <div>
                  <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-soc-muted">
                    Chronological Investigation Timeline ({selected.activities.length})
                  </h3>
                  <div className="max-h-64 space-y-1.5 overflow-y-auto pr-1">
                    {selected.activities.map((a) => (
                      <div
                        key={a.id}
                        className="flex items-start justify-between gap-2 rounded border border-soc-border/70 bg-soc-bg/60 px-2.5 py-2"
                      >
                        <div className="space-y-0.5">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span
                              className={`rounded border px-1.5 py-0.5 font-mono text-[9px] uppercase ${sourceBadgeClass(a.source_type)}`}
                            >
                              {a.source_type}
                            </span>
                            <span className="font-mono text-[10px] text-soc-muted">{a.actor}</span>
                            <span className="font-mono text-[10px] text-[#7882b0]">
                              {a.activity_type}
                            </span>
                          </div>
                          <p className="text-[11px] text-[#e2e8ff]">{a.summary}</p>
                        </div>
                        <span className="shrink-0 font-mono text-[10px] text-[#7882b0]">
                          {new Date(a.created_at).toLocaleString()}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
