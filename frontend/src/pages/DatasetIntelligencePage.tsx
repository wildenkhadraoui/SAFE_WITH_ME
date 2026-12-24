import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Database,
  Download,
  ExternalLink,
  FlaskConical,
  Play,
  RefreshCw,
  ShieldAlert,
  Split,
  Trash2,
  Upload,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { EmptyState } from "../components/EmptyState";
import {
  deleteDataset,
  downloadDatasetExport,
  evaluateDataset,
  fetchDatasetCatalog,
  fetchDatasetDetail,
  fetchDatasetEvaluations,
  fetchDatasets,
  importDatasetFile,
  splitDataset,
} from "../services/api";
import type {
  CatalogDatasetItem,
  DatasetDetail,
  DatasetEvaluationResponse,
  DatasetQualityReport,
  DatasetSummary,
} from "../types/datasets";

const VERIFICATION_STYLES: Record<string, string> = {
  VERIFIED: "border-emerald-400/35 bg-emerald-500/12 text-[#6ee7b7]",
  PARTIALLY_VERIFIED: "border-amber-400/40 bg-amber-400/12 text-amber-200",
  UNVERIFIED: "border-[#ff2e7a]/45 bg-[#ff2e7a]/15 text-[#ff8cb8]",
};

const SOURCE_KIND_STYLES: Record<string, string> = {
  public_benchmark: "border-[#00d4ff]/40 bg-[#00d4ff]/12 text-[#7be6ff]",
  synthetic: "border-[#ff2e97]/35 bg-[#00d4ff]/12 text-[#ff93ca]",
  operational: "border-soc-border bg-soc-elevated text-[#e2e8ff]",
};

const LABEL_COLORS: Record<string, string> = {
  benign: "#0d74bd",
  suspicious: "#d97706",
  malicious: "#d03460",
  unknown: "#6b46d9",
};

function fmtMetric(v: number | null | undefined): string {
  if (v === null || v === undefined) return "N/A";
  return `${(v * 100).toFixed(1)}%`;
}

export function DatasetIntelligencePage() {
  const [catalog, setCatalog] = useState<CatalogDatasetItem[]>([]);
  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<DatasetDetail | null>(null);
  const [evaluations, setEvaluations] = useState<DatasetEvaluationResponse[]>([]);

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [search, setSearch] = useState("");
  const [verificationFilter, setVerificationFilter] = useState("");
  const [sourceKindFilter, setSourceKindFilter] = useState("");

  // Import form state
  const [file, setFile] = useState<File | null>(null);
  const [dsName, setDsName] = useState("");
  const [dsSourceKind, setDsSourceKind] = useState("public_benchmark");
  const [dsVerification, setDsVerification] = useState("UNVERIFIED");
  const [dsRepoId, setDsRepoId] = useState("");
  const [dsPublisher, setDsPublisher] = useState("");
  const [dsLicense, setDsLicense] = useState("");
  const [evalSplit, setEvalSplit] = useState<"test" | "validation" | "train" | "all">("test");

  const loadList = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [cat, list] = await Promise.all([
        fetchDatasetCatalog(),
        fetchDatasets({
          q: search,
          source_kind: sourceKindFilter || undefined,
          verification_status: verificationFilter || undefined,
        }),
      ]);
      setCatalog(cat);
      setDatasets(list.items);
      if (list.items.length > 0 && !selectedId) {
        setSelectedId(list.items[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load datasets");
    } finally {
      setLoading(false);
    }
  }, [search, sourceKindFilter, verificationFilter, selectedId]);

  const loadDetail = useCallback(async (id: string) => {
    try {
      const [d, evs] = await Promise.all([
        fetchDatasetDetail(id),
        fetchDatasetEvaluations(id),
      ]);
      setDetail(d);
      setEvaluations(evs);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dataset detail");
    }
  }, []);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  useEffect(() => {
    if (selectedId) {
      void loadDetail(selectedId);
    } else {
      setDetail(null);
      setEvaluations([]);
    }
  }, [selectedId, loadDetail]);

  const handleImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await importDatasetFile(file, {
        name: dsName || undefined,
        source_kind: dsSourceKind,
        verification_status: dsVerification,
        huggingface_repo_id: dsRepoId || undefined,
        original_publisher: dsPublisher || undefined,
        license_name: dsLicense || undefined,
      });
      setNotice(
        `Imported "${res.dataset.name}" (${res.dataset.valid_record_count} valid, ${res.dataset.duplicate_record_count} duplicates, ${res.dataset.rejected_record_count} rejected).`
      );
      setFile(null);
      setDsName("");
      setDsRepoId("");
      setDsPublisher("");
      setDsLicense("");
      setSelectedId(res.dataset.id);
      await loadList();
      await loadDetail(res.dataset.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Dataset import failed");
    } finally {
      setBusy(false);
    }
  };

  const handleSplit = async () => {
    if (!selectedId) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const meta = await splitDataset(selectedId, { seed: 42, prefer_temporal: true });
      setNotice(
        `Created reproducible split (${String(meta.strategy)}, overlap=${String(meta.cross_split_duplicate_hashes)}).`
      );
      await loadDetail(selectedId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Splitting failed");
    } finally {
      setBusy(false);
    }
  };

  const handleEvaluate = async () => {
    if (!selectedId) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const ev = await evaluateDataset(selectedId, evalSplit);
      setNotice(
        `Evaluation complete on split "${ev.split_evaluated}" (${ev.records_evaluated} records evaluated, ${ev.excluded_unknown_labels} unknown excluded).`
      );
      await loadDetail(selectedId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Evaluation failed");
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async (id: string) => {
    setBusy(true);
    setError(null);
    try {
      await deleteDataset(id);
      setNotice("Dataset deleted.");
      if (selectedId === id) {
        setSelectedId(null);
      }
      await loadList();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    } finally {
      setBusy(false);
    }
  };

  const quality = detail?.quality_report as DatasetQualityReport | undefined;
  const labelChartData = Object.entries(quality?.normalized_label_distribution ?? {}).map(
    ([label, count]) => ({ label, count })
  );
  const latestEval = evaluations[0] ?? null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-soc-ink">
            Dataset Intelligence
          </h1>
          <p className="mt-0.5 text-xs text-soc-muted">
            SAFE_WITH_ME Phase 6 — Provenance-verified Hugging Face datasets, quality profiling,
            leakage-free splits, and detection-rule evaluation (no threshold tuning, no fine-tuning).
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadList()}
          className="inline-flex items-center gap-1.5 rounded-md border border-soc-border bg-soc-surface px-3 py-1.5 text-xs font-medium text-[#e2e8ff] hover:bg-soc-elevated"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-md border border-[#ff2e7a]/45 bg-[#ff2e7a]/15 px-3 py-2 text-xs text-[#ff8cb8]"
        >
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

      {/* Import Form */}
      <section className="rounded-lg border border-soc-border bg-soc-surface p-4">
        <div className="mb-3 flex items-center gap-2 text-xs font-semibold text-[#e2e8ff]">
          <Upload className="h-4 w-4 text-soc-accent" />
          <span>Import Dataset (CSV, JSON, JSONL, TXT)</span>
        </div>
        <form onSubmit={handleImport} className="grid grid-cols-1 gap-3 md:grid-cols-4">
          <input
            aria-label="Dataset file"
            type="file"
            accept=".csv,.json,.jsonl,.txt"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            className="rounded border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-[#e2e8ff] file:mr-2 file:rounded file:border-0 file:bg-[#00d4ff]/12 file:px-2 file:py-1 file:text-xs file:text-[#7be6ff] md:col-span-2"
          />
          <input
            aria-label="Dataset name"
            type="text"
            placeholder="Dataset name (optional)"
            value={dsName}
            onChange={(e) => setDsName(e.target.value)}
            className="rounded border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-[#e2e8ff]"
          />
          <select
            aria-label="Source kind"
            value={dsSourceKind}
            onChange={(e) => setDsSourceKind(e.target.value)}
            className="rounded border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-[#e2e8ff]"
          >
            <option value="public_benchmark">public_benchmark</option>
            <option value="synthetic">synthetic</option>
            <option value="operational">operational</option>
          </select>
          <select
            aria-label="Verification status"
            value={dsVerification}
            onChange={(e) => setDsVerification(e.target.value)}
            className="rounded border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-[#e2e8ff]"
          >
            <option value="UNVERIFIED">UNVERIFIED</option>
            <option value="PARTIALLY_VERIFIED">PARTIALLY_VERIFIED</option>
            <option value="VERIFIED">VERIFIED</option>
          </select>
          <input
            type="text"
            placeholder="HF repo ID (e.g. Mireu-Lab/UNSW-NB15)"
            value={dsRepoId}
            onChange={(e) => setDsRepoId(e.target.value)}
            className="rounded border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-[#e2e8ff]"
          />
          <input
            type="text"
            placeholder="Original publisher"
            value={dsPublisher}
            onChange={(e) => setDsPublisher(e.target.value)}
            className="rounded border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-[#e2e8ff]"
          />
          <input
            type="text"
            placeholder="License"
            value={dsLicense}
            onChange={(e) => setDsLicense(e.target.value)}
            className="rounded border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-[#e2e8ff]"
          />
          <div className="md:col-span-4 flex items-center justify-between gap-2">
            <span className="text-[11px] text-[#7882b0]">
              All imported rows are treated as untrusted passive data. SHA-256 deduplication enforced.
            </span>
            <button
              type="submit"
              disabled={!file || busy}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#00d4ff]/40 bg-[#00d4ff]/12 px-3 py-1.5 text-xs font-medium text-[#7be6ff] hover:bg-[#00d4ff]/20 disabled:opacity-50"
            >
              <Upload className="h-3.5 w-3.5" />
              {busy ? "Importing..." : "Import Dataset"}
            </button>
          </div>
        </form>
      </section>

      {/* Registered Datasets Table */}
      <section className="rounded-lg border border-soc-border bg-soc-surface p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-xs font-semibold text-[#e2e8ff]">
            <Database className="h-4 w-4 text-soc-accent" />
            <span>Registered Datasets ({datasets.length})</span>
          </div>
          <div className="flex flex-wrap gap-2">
            <input
              type="search"
              placeholder="Search registry..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="rounded border border-soc-border bg-soc-bg px-2.5 py-1 text-xs text-[#e2e8ff]"
            />
            <select
              aria-label="Filter by source kind"
              value={sourceKindFilter}
              onChange={(e) => setSourceKindFilter(e.target.value)}
              className="rounded border border-soc-border bg-soc-bg px-2 py-1 text-xs text-[#e2e8ff]"
            >
              <option value="">All origins</option>
              <option value="public_benchmark">public_benchmark</option>
              <option value="synthetic">synthetic</option>
              <option value="operational">operational</option>
            </select>
            <select
              aria-label="Filter by verification status"
              value={verificationFilter}
              onChange={(e) => setVerificationFilter(e.target.value)}
              className="rounded border border-soc-border bg-soc-bg px-2 py-1 text-xs text-[#e2e8ff]"
            >
              <option value="">All verification</option>
              <option value="VERIFIED">VERIFIED</option>
              <option value="PARTIALLY_VERIFIED">PARTIALLY_VERIFIED</option>
              <option value="UNVERIFIED">UNVERIFIED</option>
            </select>
          </div>
        </div>

        {datasets.length === 0 ? (
          <EmptyState
            icon={FlaskConical}
            title="No datasets registered yet"
            description="Upload a CSV, JSON, JSONL, or TXT dataset above or inspect the verified Hugging Face catalog below."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-soc-border text-[11px] uppercase text-soc-muted">
                <tr>
                  <th className="py-2 pr-3">Name</th>
                  <th className="py-2 pr-3">Origin</th>
                  <th className="py-2 pr-3">Verification</th>
                  <th className="py-2 pr-3">Valid / Dup / Rej</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-soc-border/60">
                {datasets.map((ds) => {
                  const selected = ds.id === selectedId;
                  return (
                    <tr
                      key={ds.id}
                      onClick={() => setSelectedId(ds.id)}
                      className={`cursor-pointer transition ${
                        selected ? "bg-[#00d4ff]/12" : "hover:bg-soc-elevated/60"
                      }`}
                    >
                      <td className="py-2 pr-3">
                        <div className="font-medium text-soc-ink">{ds.name}</div>
                        <div className="font-mono text-[10px] text-soc-muted">
                          {ds.huggingface_repo_id || ds.filename || ds.file_format}
                        </div>
                      </td>
                      <td className="py-2 pr-3">
                        <span
                          className={`rounded border px-1.5 py-0.5 font-mono text-[10px] ${
                            SOURCE_KIND_STYLES[ds.source_kind] ??
                            "border-soc-border bg-soc-elevated text-[#b8c2ea]"
                          }`}
                        >
                          {ds.source_kind}
                        </span>
                      </td>
                      <td className="py-2 pr-3">
                        <span
                          className={`rounded border px-1.5 py-0.5 font-mono text-[10px] ${
                            VERIFICATION_STYLES[ds.verification_status] ??
                            VERIFICATION_STYLES.UNVERIFIED
                          }`}
                        >
                          {ds.verification_status}
                        </span>
                      </td>
                      <td className="py-2 pr-3 font-mono text-[11px] text-[#b8c2ea]">
                        {ds.valid_record_count} / {ds.duplicate_record_count} /{" "}
                        {ds.rejected_record_count}
                      </td>
                      <td className="py-2 pr-3 font-mono text-[11px] text-soc-muted">
                        {ds.import_status} · {ds.validation_status}
                      </td>
                      <td className="py-2 text-right">
                        <button
                          type="button"
                          aria-label={`Delete ${ds.name}`}
                          onClick={(e) => {
                            e.stopPropagation();
                            void handleDelete(ds.id);
                          }}
                          className="rounded p-1 text-soc-muted hover:bg-[#ff2e7a]/25 hover:text-[#ff8cb8]"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Selected Dataset Detail: Quality + Splits + Detection Evaluation */}
      {detail && (
        <section className="space-y-4 rounded-lg border border-soc-border bg-soc-surface p-4">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-soc-border pb-3">
            <div>
              <h2 className="text-sm font-semibold text-soc-ink">{detail.name}</h2>
              <p className="mt-0.5 font-mono text-[10px] text-soc-muted">
                SHA-256: {detail.file_sha256 || "N/A"} · License: {detail.license_name}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleSplit()}
                className="inline-flex items-center gap-1 rounded border border-soc-border bg-soc-bg px-2.5 py-1 text-xs text-[#e2e8ff] hover:bg-soc-elevated disabled:opacity-50"
              >
                <Split className="h-3.5 w-3.5" />
                Split (70/15/15)
              </button>
              <select
                aria-label="Evaluation split"
                value={evalSplit}
                onChange={(e) =>
                  setEvalSplit(e.target.value as "test" | "validation" | "train" | "all")
                }
                className="rounded border border-soc-border bg-soc-bg px-2 py-1 text-xs text-[#e2e8ff]"
              >
                <option value="test">test</option>
                <option value="validation">validation</option>
                <option value="train">train</option>
                <option value="all">all</option>
              </select>
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleEvaluate()}
                className="inline-flex items-center gap-1 rounded border border-[#00d4ff]/40 bg-[#00d4ff]/12 px-2.5 py-1 text-xs font-medium text-[#7be6ff] hover:bg-[#00d4ff]/20 disabled:opacity-50"
              >
                <Play className="h-3.5 w-3.5" />
                Evaluate Rules
              </button>
              <button
                type="button"
                onClick={() => void downloadDatasetExport(detail.id, "json")}
                className="inline-flex items-center gap-1 rounded border border-soc-border bg-soc-bg px-2 py-1 text-xs text-[#b8c2ea] hover:bg-soc-elevated"
              >
                <Download className="h-3 w-3" /> JSON
              </button>
              <button
                type="button"
                onClick={() => void downloadDatasetExport(detail.id, "csv")}
                className="inline-flex items-center gap-1 rounded border border-soc-border bg-soc-bg px-2 py-1 text-xs text-[#b8c2ea] hover:bg-soc-elevated"
              >
                <Download className="h-3 w-3" /> CSV
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {/* Label distribution chart */}
            <div className="rounded border border-soc-border bg-soc-bg/60 p-3">
              <div className="mb-2 text-xs font-medium text-[#b8c2ea]">
                Normalized Label Distribution
              </div>
              {labelChartData.length === 0 ? (
                <p className="text-xs text-[#7882b0]">No label statistics available yet.</p>
              ) : (
                <div className="h-44">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={labelChartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#252b5c" />
                      <XAxis dataKey="label" tick={{ fill: "#8f99c9", fontSize: 11 }} />
                      <YAxis tick={{ fill: "#8f99c9", fontSize: 11 }} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#0c0f24",
                          border: "1px solid #252b5c",
                          color: "#eef3ff",
                          borderRadius: 8,
                          fontSize: 12,
                        }}
                      />
                      <Bar dataKey="count">
                        {labelChartData.map((entry) => (
                          <Cell
                            key={entry.label}
                            fill={LABEL_COLORS[entry.label] ?? "#6b46d9"}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
              {detail.split_metadata?.strategy && (
                <p className="mt-2 font-mono text-[10px] text-soc-muted">
                  Split: {detail.split_metadata.strategy} · seed={detail.split_metadata.seed} ·
                  cross-split overlap={detail.split_metadata.cross_split_duplicate_hashes ?? 0}
                </p>
              )}
            </div>

            {/* Confusion Matrix & Metrics */}
            <div className="rounded border border-soc-border bg-soc-bg/60 p-3">
              <div className="mb-2 flex items-center justify-between text-xs font-medium text-[#b8c2ea]">
                <span>Detection Rule Evaluation</span>
                {latestEval && (
                  <span
                    className={`rounded border px-1.5 py-0.5 font-mono text-[10px] ${
                      latestEval.is_primary_eligible
                        ? "border-emerald-400/35 bg-emerald-500/12 text-[#6ee7b7]"
                        : "border-amber-400/40 bg-amber-400/12 text-amber-200"
                    }`}
                  >
                    {latestEval.is_primary_eligible ? "Primary Eligible" : "Informational Only"}
                  </span>
                )}
              </div>
              {!latestEval ? (
                <p className="text-xs text-[#7882b0]">
                  No evaluation run yet. Click &quot;Evaluate Rules&quot; to measure existing
                  SAFE_WITH_ME rules without modifying thresholds.
                </p>
              ) : (
                <div className="space-y-3">
                  <div className="grid grid-cols-5 gap-2 text-center font-mono text-[11px]">
                    <div className="rounded border border-soc-border bg-soc-surface p-2">
                      <div className="text-[10px] text-soc-muted">Precision</div>
                      <div className="text-soc-ink">{fmtMetric(latestEval.precision)}</div>
                    </div>
                    <div className="rounded border border-soc-border bg-soc-surface p-2">
                      <div className="text-[10px] text-soc-muted">Recall</div>
                      <div className="text-soc-ink">{fmtMetric(latestEval.recall)}</div>
                    </div>
                    <div className="rounded border border-soc-border bg-soc-surface p-2">
                      <div className="text-[10px] text-soc-muted">F1</div>
                      <div className="text-soc-ink">{fmtMetric(latestEval.f1_score)}</div>
                    </div>
                    <div className="rounded border border-soc-border bg-soc-surface p-2">
                      <div className="text-[10px] text-soc-muted">Accuracy</div>
                      <div className="text-soc-ink">{fmtMetric(latestEval.accuracy)}</div>
                    </div>
                    <div className="rounded border border-soc-border bg-soc-surface p-2">
                      <div className="text-[10px] text-soc-muted">FPR</div>
                      <div className="text-soc-ink">
                        {fmtMetric(latestEval.false_positive_rate)}
                      </div>
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-2 text-center font-mono text-xs">
                    <div className="rounded border border-emerald-400/35 bg-emerald-500/12 p-2 text-[#6ee7b7]">
                      TP: {latestEval.confusion_matrix.tp}
                    </div>
                    <div className="rounded border border-amber-400/40 bg-amber-400/12 p-2 text-amber-200">
                      FP: {latestEval.confusion_matrix.fp}
                    </div>
                    <div className="rounded border border-[#ff2e7a]/45 bg-[#ff2e7a]/15 p-2 text-[#ff8cb8]">
                      FN: {latestEval.confusion_matrix.fn}
                    </div>
                    <div className="rounded border border-[#00d4ff]/40 bg-[#00d4ff]/12 p-2 text-[#7be6ff]">
                      TN: {latestEval.confusion_matrix.tn}
                    </div>
                  </div>
                  {latestEval.limitations.length > 0 && (
                    <ul className="space-y-1 text-[11px] text-amber-200/90">
                      {latestEval.limitations.map((lim) => (
                        <li key={lim} className="flex items-start gap-1.5">
                          <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                          <span>{lim}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </div>
          </div>

          {latestEval && latestEval.per_rule_results.length > 0 && (
            <div className="overflow-x-auto">
              <div className="mb-1.5 text-xs font-medium text-[#b8c2ea]">
                Per-Rule Performance (split: {latestEval.split_evaluated})
              </div>
              <table className="w-full text-left text-[11px]">
                <thead className="border-b border-soc-border text-soc-muted">
                  <tr>
                    <th className="py-1.5 pr-3">Rule</th>
                    <th className="py-1.5 pr-3">Status</th>
                    <th className="py-1.5 pr-3">Severity</th>
                    <th className="py-1.5 pr-3">TP / FP / TN / FN</th>
                    <th className="py-1.5 pr-3">Precision</th>
                    <th className="py-1.5 pr-3">Recall</th>
                    <th className="py-1.5">FPR</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-soc-border/50 font-mono">
                  {latestEval.per_rule_results.map((r) => (
                    <tr key={r.rule_key} title={r.applicability_reason || undefined}>
                      <td className="py-1.5 pr-3 text-[#e2e8ff]">{r.rule_key}</td>
                      <td className="py-1.5 pr-3">
                        <span
                          className={`rounded border px-1.5 py-0.5 text-[9px] ${
                            r.status === "NOT_APPLICABLE"
                              ? "border-soc-border bg-soc-elevated text-soc-muted"
                              : "border-emerald-400/35 bg-emerald-500/12 text-[#6ee7b7]"
                          }`}
                        >
                          {r.status ?? "APPLICABLE"}
                        </span>
                      </td>
                      <td className="py-1.5 pr-3 text-soc-muted">{r.severity}</td>
                      <td className="py-1.5 pr-3 text-[#b8c2ea]">
                        {r.status === "NOT_APPLICABLE"
                          ? "—"
                          : `${r.tp} / ${r.fp} / ${r.tn} / ${r.fn}`}
                      </td>
                      <td className="py-1.5 pr-3">{fmtMetric(r.precision)}</td>
                      <td className="py-1.5 pr-3">{fmtMetric(r.recall)}</td>
                      <td className="py-1.5">{fmtMetric(r.false_positive_rate)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {/* Curated Hugging Face Catalog */}
      <section className="rounded-lg border border-soc-border bg-soc-surface p-4">
        <div className="mb-3 flex items-center gap-2 text-xs font-semibold text-[#e2e8ff]">
          <FlaskConical className="h-4 w-4 text-soc-accent" />
          <span>Curated Hugging Face Dataset Catalog ({catalog.length})</span>
        </div>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {catalog.map((item) => (
            <div
              key={item.huggingface_repo_id ?? item.name}
              className="rounded border border-soc-border bg-soc-bg/60 p-3"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-xs font-semibold text-soc-ink">{item.name}</div>
                  <div className="font-mono text-[10px] text-[#7be6ff]">
                    {item.huggingface_repo_id}
                  </div>
                </div>
                <span
                  className={`shrink-0 rounded border px-1.5 py-0.5 font-mono text-[10px] ${
                    VERIFICATION_STYLES[item.verification_status] ?? VERIFICATION_STYLES.UNVERIFIED
                  }`}
                >
                  {item.verification_status}
                </span>
              </div>
              <p className="mt-1.5 text-[11px] text-soc-muted">{item.notes}</p>
              <div className="mt-2 flex flex-wrap items-center justify-between gap-2 font-mono text-[10px] text-[#7882b0]">
                <span>License: {item.license_name}</span>
                {item.original_url && (
                  <a
                    href={item.original_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-[#7be6ff] hover:underline"
                  >
                    Source <ExternalLink className="h-3 w-3" />
                  </a>
                )}
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
