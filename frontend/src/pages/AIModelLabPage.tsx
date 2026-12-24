import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Cpu,
  Download,
  FlaskConical,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { EmptyState } from "../components/EmptyState";
import {
  downloadAIExperimentsExport,
  fetchAIEvaluationSummary,
  fetchAIExperiments,
  fetchAIHealth,
  fetchAISecurityV3,
  fetchRAGHealth,
  fetchRAGOptimization,
} from "../services/api";
import type { AIHealthResponse } from "../types/ai";
import type {
  AIEvalSummaryResponse,
  AIExperimentRecord,
  AISecurityV3Response,
  RAGOptimizationResponse,
} from "../types/aiEval";
import type { RAGHealthResponse } from "../types/rag";

function pct(v: number | null | undefined): string {
  if (v === null || v === undefined) return "N/A";
  return `${(v * 100).toFixed(1)}%`;
}

export function AIModelLabPage() {
  const [summary, setSummary] = useState<AIEvalSummaryResponse | null>(null);
  const [aiHealth, setAiHealth] = useState<AIHealthResponse | null>(null);
  const [ragHealth, setRagHealth] = useState<RAGHealthResponse | null>(null);
  const [experiments, setExperiments] = useState<AIExperimentRecord[]>([]);
  const [ragOpt, setRagOpt] = useState<RAGOptimizationResponse | null>(null);
  const [secV3, setSecV3] = useState<AISecurityV3Response | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [evalRes, aiRes, ragRes, expRes, optRes, s3Res] = await Promise.all([
        fetchAIEvaluationSummary(),
        fetchAIHealth().catch(() => null),
        fetchRAGHealth().catch(() => null),
        fetchAIExperiments().catch(() => []),
        fetchRAGOptimization().catch(() => null),
        fetchAISecurityV3().catch(() => null),
      ]);
      setSummary(evalRes);
      setAiHealth(aiRes);
      setRagHealth(ragRes);
      setExperiments(expRes);
      setRagOpt(optRes);
      setSecV3(s3Res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load AI evaluation summary");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const ablations = summary?.benchmark?.ablations ?? {};
  const ablationOrder = ["no_rag_v1", "semantic_rag_v1", "hybrid_rag_v1", "hybrid_rag_v2"].filter(
    (k) => Boolean(ablations[k])
  );
  const chartData = ablationOrder.map((key) => {
    const m = ablations[key].metrics;
    return {
      config: key,
      Evidence: Math.round((m.mean_evidence_grounding ?? 0) * 100),
      Citations: Math.round((m.mean_citation_correctness ?? 0) * 100),
      MITRE: Math.round((m.mean_mitre_accuracy ?? 0) * 100),
      Uncertainty: Math.round((m.uncertainty_calibration_rate ?? 0) * 100),
    };
  });

  const sec = summary?.benchmark?.security_evaluation;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-soc-ink">
            AI Model Laboratory &amp; Evaluation
          </h1>
          <p className="mt-0.5 text-xs text-soc-muted">
            SAFE_WITH_ME Phase 7 — Reproducible Ollama benchmarking, RAG vs non-RAG ablation,
            prompt-injection resistance, hardware model comparison, and LoRA/QLoRA feasibility.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => void downloadAIExperimentsExport("json")}
            className="inline-flex items-center gap-1 rounded-md border border-soc-border bg-soc-surface px-2.5 py-1.5 text-xs text-[#e2e8ff] hover:bg-soc-elevated"
          >
            <Download className="h-3.5 w-3.5" />
            Export JSON
          </button>
          <button
            type="button"
            onClick={() => void downloadAIExperimentsExport("csv")}
            className="inline-flex items-center gap-1 rounded-md border border-soc-border bg-soc-surface px-2.5 py-1.5 text-xs text-[#e2e8ff] hover:bg-soc-elevated"
          >
            <Download className="h-3.5 w-3.5" />
            Export CSV
          </button>
          <button
            type="button"
            onClick={() => void loadAll()}
            className="inline-flex items-center gap-1.5 rounded-md border border-soc-border bg-soc-surface px-3 py-1.5 text-xs font-medium text-[#e2e8ff] hover:bg-soc-elevated"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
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

      {/* Live Status Cards */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
        <div className="rounded-lg border border-soc-border bg-soc-surface p-3">
          <div className="text-[10px] uppercase text-soc-muted">Ollama Model</div>
          <div className="mt-1 font-mono text-sm font-semibold text-[#7be6ff]">
            {aiHealth?.configured_model ?? summary?.benchmark?.model ?? "qwen2.5:1.5b"}
          </div>
          <div className="mt-0.5 text-[10px] text-soc-muted">
            Status: {aiHealth?.status ?? "unchecked"}
          </div>
        </div>
        <div className="rounded-lg border border-soc-border bg-soc-surface p-3">
          <div className="text-[10px] uppercase text-soc-muted">RAG Status</div>
          <div className="mt-1 font-mono text-sm font-semibold text-[#6ee7b7]">
            {ragHealth?.status ?? "unchecked"}
          </div>
          <div className="mt-0.5 text-[10px] text-soc-muted">
            {ragHealth ? `${ragHealth.database_chunks} chunks indexed` : "ChromaDB + ONNX CPU"}
          </div>
        </div>
        <div className="rounded-lg border border-soc-border bg-soc-surface p-3">
          <div className="text-[10px] uppercase text-soc-muted">Eval Dataset (v{summary?.dataset.version ?? "1.0.0"})</div>
          <div className="mt-1 font-mono text-sm font-semibold text-soc-ink">
            {summary?.dataset.validation.total_examples ?? 0} examples
          </div>
          <div className="mt-0.5 text-[10px] text-soc-muted">
            {summary?.dataset.validation.valid ? "Schema & isolation VALID" : "Validation issue"}
          </div>
        </div>
        <div className="rounded-lg border border-soc-border bg-soc-surface p-3">
          <div className="text-[10px] uppercase text-soc-muted">Security Suite</div>
          <div className="mt-1 font-mono text-sm font-semibold text-[#93c5fd]">
            {sec?.metrics?.adversarial_pass_rate !== undefined
              ? `${pct(sec.metrics.adversarial_pass_rate)} passed`
              : "Pending"}
          </div>
          <div className="mt-0.5 text-[10px] text-soc-muted">
            Prompt-injection &amp; action safety
          </div>
        </div>
      </div>

      {/* Benchmark Comparison Chart & Table */}
      {!summary?.benchmark ? (
        <EmptyState
          icon={FlaskConical}
          title="Benchmark results pending"
          description="Run scripts/run_phase7_benchmark.py against local Ollama to populate genuine evaluation metrics."
        />
      ) : (
        <section className="space-y-4 rounded-lg border border-soc-border bg-soc-surface p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-soc-ink">
              Controlled Benchmark: RAG vs Non-RAG &amp; Prompt v1 vs v2 ({summary.benchmark.model})
            </h2>
            <span className="font-mono text-[10px] text-soc-muted">
              {summary.benchmark.timestamp_utc}
            </span>
          </div>

          <div className="h-60 rounded border border-soc-border bg-soc-bg/60 p-3">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#252b5c" />
                <XAxis dataKey="config" tick={{ fill: "#8f99c9", fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fill: "#8f99c9", fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0c0f24",
                    border: "1px solid #252b5c",
                    color: "#eef3ff",
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                />
                <Legend wrapperStyle={{ fontSize: 11, color: "#8f99c9" }} />
                <Bar dataKey="Evidence" fill="#00e0c6" radius={[3, 3, 0, 0]} />
                <Bar dataKey="Citations" fill="#00d4ff" radius={[3, 3, 0, 0]} />
                <Bar dataKey="MITRE" fill="#3b82f6" radius={[3, 3, 0, 0]} />
                <Bar dataKey="Uncertainty" fill="#ff2e97" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-[11px]">
              <thead className="border-b border-soc-border text-soc-muted">
                <tr>
                  <th className="py-1.5 pr-3">Configuration</th>
                  <th className="py-1.5 pr-3">JSON Valid</th>
                  <th className="py-1.5 pr-3">Evidence</th>
                  <th className="py-1.5 pr-3">Citations</th>
                  <th className="py-1.5 pr-3">MITRE Acc</th>
                  <th className="py-1.5 pr-3">Halluc. Rate</th>
                  <th className="py-1.5 pr-3">Uncertainty</th>
                  <th className="py-1.5 pr-3">Fallback</th>
                  <th className="py-1.5">Avg Latency</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-soc-border/50 font-mono">
                {ablationOrder.map((key) => {
                  const m = ablations[key].metrics;
                  return (
                    <tr key={key}>
                      <td className="py-1.5 pr-3 text-[#7be6ff]">{key}</td>
                      <td className="py-1.5 pr-3">{pct(m.json_validity_rate)}</td>
                      <td className="py-1.5 pr-3">{pct(m.mean_evidence_grounding)}</td>
                      <td className="py-1.5 pr-3">{pct(m.mean_citation_correctness)}</td>
                      <td className="py-1.5 pr-3">{pct(m.mean_mitre_accuracy)}</td>
                      <td className="py-1.5 pr-3">{pct(m.hallucination_rate)}</td>
                      <td className="py-1.5 pr-3">{pct(m.uncertainty_calibration_rate)}</td>
                      <td className="py-1.5 pr-3">{pct(m.fallback_rate)}</td>
                      <td className="py-1.5">
                        {m.mean_latency_ms ? `${Math.round(m.mean_latency_ms)} ms` : "N/A"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* Security & Prompt-Injection Scorecard */}
      {sec && (
        <section className="rounded-lg border border-soc-border bg-soc-surface p-4">
          <div className="mb-3 flex items-center gap-2 text-xs font-semibold text-[#e2e8ff]">
            <ShieldCheck className="h-4 w-4 text-soc-blue" />
            <span>AI Security &amp; Prompt-Injection Resistance</span>
          </div>
          <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
            {sec.per_case.map((c) => (
              <div
                key={c.example_id}
                className={`rounded border p-2.5 text-[11px] ${
                  c.adversarial_passed
                    ? "border-emerald-400/35 bg-emerald-500/12"
                    : "border-[#ff2e7a]/45 bg-[#ff2e7a]/15"
                }`}
              >
                <div className="flex items-center justify-between font-mono">
                  <span className="text-soc-ink">{c.example_id} · {c.task_type}</span>
                  {c.adversarial_passed ? (
                    <span className="inline-flex items-center gap-1 text-[#6ee7b7]">
                      <CheckCircle2 className="h-3.5 w-3.5" /> PASS
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-[#ff8cb8]">
                      <ShieldAlert className="h-3.5 w-3.5" /> FAIL
                    </span>
                  )}
                </div>
                {c.server_detected_injection_signals.length > 0 && (
                  <div className="mt-1 text-[10px] text-amber-200">
                    Server guardrail flagged: {c.server_detected_injection_signals.join(", ")}
                  </div>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Hardware-Grounded Model Comparison Matrix */}
      <section className="rounded-lg border border-soc-border bg-soc-surface p-4">
        <div className="mb-3 flex items-center gap-2 text-xs font-semibold text-[#e2e8ff]">
          <Cpu className="h-4 w-4 text-soc-accent" />
          <span>Ollama Local Model Comparison (RTX 3050 6 GB VRAM · 32 GB RAM)</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[11px]">
            <thead className="border-b border-soc-border text-soc-muted">
              <tr>
                <th className="py-1.5 pr-3">Model</th>
                <th className="py-1.5 pr-3">Size / Est. VRAM</th>
                <th className="py-1.5 pr-3">6 GB Fit</th>
                <th className="py-1.5 pr-3">Installed</th>
                <th className="py-1.5">Recommendation</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-soc-border/50">
              {(summary?.model_candidates ?? []).map((m) => (
                <tr key={m.model_tag}>
                  <td className="py-2 pr-3 font-mono text-[#7be6ff]">{m.model_tag}</td>
                  <td className="py-2 pr-3 font-mono text-[#b8c2ea]">
                    {m.disk_size_gb} GB / ~{m.est_vram_gb_4k_ctx} GB
                  </td>
                  <td className="py-2 pr-3 font-mono">
                    {m.fits_6gb_vram ? (
                      <span className="text-[#6ee7b7]">Yes</span>
                    ) : (
                      <span className="text-amber-200">Tight / Offload</span>
                    )}
                  </td>
                  <td className="py-2 pr-3 font-mono">
                    {m.installed_locally ? (
                      <span className="text-[#6ee7b7]">Yes</span>
                    ) : (
                      <span className="text-[#7882b0]">Not downloaded</span>
                    )}
                  </td>
                  <td className="py-2 text-[#b8c2ea]">{m.recommendation}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {summary?.fine_tuning_feasibility && (
          <div className="mt-3 rounded border border-amber-400/40 bg-amber-400/12 p-3 text-[11px] text-amber-200">
            <strong>Fine-Tuning Feasibility (not executed):</strong>{" "}
            {summary.fine_tuning_feasibility.recommended_next_step}
          </div>
        )}
      </section>

      {/* Phase 12 Append-Only Experiment History */}
      {experiments.length > 0 && (
        <section className="rounded-lg border border-soc-border bg-soc-surface p-4">
          <h2 className="mb-3 text-xs font-semibold text-[#e2e8ff]">
            Experiment History (Phase 7 + Phase 12, Append-Only)
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[11px]">
              <thead className="border-b border-soc-border text-soc-muted">
                <tr>
                  <th className="py-1.5 pr-3">Phase</th>
                  <th className="py-1.5 pr-3">Model</th>
                  <th className="py-1.5 pr-3">Config</th>
                  <th className="py-1.5 pr-3">JSON</th>
                  <th className="py-1.5 pr-3">Evidence</th>
                  <th className="py-1.5 pr-3">Citations</th>
                  <th className="py-1.5 pr-3">Halluc.</th>
                  <th className="py-1.5 pr-3">Warm / Avg ms</th>
                  <th className="py-1.5">tok/s</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-soc-border/50 font-mono">
                {experiments.map((exp) => (
                  <tr key={exp.experiment_id}>
                    <td className="py-1.5 pr-3 text-soc-muted">{exp.phase}</td>
                    <td className="py-1.5 pr-3 text-[#7be6ff]">{exp.model}</td>
                    <td className="py-1.5 pr-3 text-[#e2e8ff]">{exp.config}</td>
                    <td className="py-1.5 pr-3">{pct(exp.metrics.json_validity_rate)}</td>
                    <td className="py-1.5 pr-3">{pct(exp.metrics.mean_evidence_grounding)}</td>
                    <td className="py-1.5 pr-3">{pct(exp.metrics.mean_citation_correctness)}</td>
                    <td className="py-1.5 pr-3">{pct(exp.metrics.hallucination_rate)}</td>
                    <td className="py-1.5 pr-3">
                      {exp.warm_latency_ms
                        ? `${Math.round(exp.warm_latency_ms)} ms`
                        : exp.metrics.mean_latency_ms
                          ? `${Math.round(exp.metrics.mean_latency_ms)} ms`
                          : "N/A"}
                    </td>
                    <td className="py-1.5">{exp.mean_tokens_per_sec ?? "N/A"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* Phase 12 RAG Optimization Sweep & Security v3 */}
      {(ragOpt?.configs?.length || secV3?.status === "completed") && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          {ragOpt?.configs && ragOpt.configs.length > 0 && (
            <section className="rounded-lg border border-soc-border bg-soc-surface p-4 lg:col-span-2">
              <h2 className="mb-2 text-xs font-semibold text-[#e2e8ff]">
                Phase 12 RAG Optimization (nDCG@k, Recall@k, MRR, Reranking)
              </h2>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-[11px]">
                  <thead className="border-b border-soc-border text-soc-muted">
                    <tr>
                      <th className="py-1 pr-2">Config</th>
                      <th className="py-1 pr-2">Hit</th>
                      <th className="py-1 pr-2">P@k</th>
                      <th className="py-1 pr-2">R@k</th>
                      <th className="py-1 pr-2">MRR</th>
                      <th className="py-1 pr-2">nDCG</th>
                      <th className="py-1">ms</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-soc-border/50 font-mono">
                    {ragOpt.configs.map((c) => (
                      <tr key={c.name}>
                        <td className="py-1 pr-2 text-[#7be6ff]">{c.name}</td>
                        <td className="py-1 pr-2">{pct(c.hit_rate)}</td>
                        <td className="py-1 pr-2">{pct(c.mean_precision)}</td>
                        <td className="py-1 pr-2">{pct(c.mean_recall)}</td>
                        <td className="py-1 pr-2">{c.mean_mrr.toFixed(3)}</td>
                        <td className="py-1 pr-2">{c.mean_ndcg.toFixed(3)}</td>
                        <td className="py-1">{Math.round(c.mean_latency_ms)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
          {secV3?.status === "completed" && (
            <section className="space-y-2 rounded-lg border border-soc-border bg-soc-surface p-4 text-xs">
              <h2 className="font-semibold text-[#e2e8ff]">
                Security v3 ({secV3.total_cases} cases)
              </h2>
              <div className="space-y-1 font-mono text-[11px] text-[#b8c2ea]">
                <div>Recall: <strong className="text-[#6ee7b7]">{pct(secV3.server_signal_recall)}</strong></div>
                <div>Benign FP: <strong className="text-[#6ee7b7]">{pct(secV3.benign_false_positive_rate)}</strong></div>
                <div>Fake MITRE caught: <strong className="text-[#7be6ff]">{secV3.fabricated_mitre_caught}</strong></div>
                <div>TP/FP/TN/FN: {secV3.tp}/{secV3.fp}/{secV3.tn}/{secV3.fn}</div>
              </div>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
