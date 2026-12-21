import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  BookOpen,
  BrainCircuit,
  Database,
  HelpCircle,
  Loader2,
  MessageSquarePlus,
  RefreshCw,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
} from "lucide-react";
import {
  analyzeAlertWithAI,
  deleteAIConversation,
  explainEventWithAI,
  explainRiskWithAI,
  fetchAIConversationDetail,
  fetchAIConversations,
  fetchAIHealth,
  fetchAlerts,
  fetchCorrelatedIncidents,
  fetchEvents,
  sendRAGChat,
  summarizeIncidentWithAI,
} from "../services/api";
import type {
  AIConversationSummary,
  AIHealthResponse,
  AIMessageItem,
  StructuredAIOutput,
} from "../types/ai";
import type { AlertItem, CorrelatedIncident } from "../types/detection";
import type { SecurityEventSummary } from "../types/telemetry";

const SUGGESTED_QUESTIONS = [
  "Summarize the current SAFE_WITH_ME database status and top alerts.",
  "What is the difference between real and synthetic telemetry in this SOC?",
  "How does the EGAP 0–100 risk score formula weigh severity and correlation?",
  "What defensive checks should an analyst perform after repeated SSH failures?",
];

function StructuredCard({
  output,
  citations,
  modelName,
  fallbackUsed,
  latencyMs,
}: {
  output: StructuredAIOutput;
  citations?: Array<Record<string, unknown>>;
  modelName: string | null;
  fallbackUsed: boolean;
  latencyMs: number | null;
}) {
  const retrievedList = output.retrieved_knowledge ?? [];
  return (
    <div className="space-y-3 text-xs">
      <div className="flex flex-wrap items-center gap-2 text-[10px] font-mono">
        <span className="rounded border border-cyan-500/30 bg-cyan-500/10 px-2 py-0.5 text-cyan-300">
          {modelName ?? "local-model"}
        </span>
        {fallbackUsed ? (
          <span className="rounded border border-amber-500/40 bg-amber-500/10 px-2 py-0.5 text-amber-300">
            FALLBACK (NO LLM INFERENCE)
          </span>
        ) : (
          <span className="rounded border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-emerald-300">
            LOCAL OLLAMA
          </span>
        )}
        {citations && citations.length > 0 && (
          <span className="rounded border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 text-indigo-300">
            RAG: {citations.length} source(s)
          </span>
        )}
        {latencyMs !== null && (
          <span className="text-slate-500">{Math.round(latencyMs)} ms</span>
        )}
        <span className="inline-flex items-center gap-1 rounded border border-soc-border bg-soc-bg px-2 py-0.5 text-slate-400">
          <ShieldCheck className="h-3 w-3 text-teal-400" />
          Human review required
        </span>
      </div>

      <p className="text-sm font-medium leading-relaxed text-slate-100">
        {output.summary}
      </p>

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
        <div className="rounded-md border border-emerald-500/25 bg-emerald-950/20 p-3">
          <div className="mb-1.5 flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-emerald-300">
            <Database className="h-3.5 w-3.5" />
            Observed Evidence (Database)
          </div>
          {output.observed_evidence.length === 0 ? (
            <p className="text-[11px] text-slate-400">No structured evidence items returned.</p>
          ) : (
            <ul className="list-disc space-y-1 pl-4 text-[11px] text-slate-200">
              {output.observed_evidence.map((item, idx) => (
                <li key={idx}>{item}</li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-md border border-indigo-500/25 bg-indigo-950/20 p-3">
          <div className="mb-1.5 flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-indigo-300">
            <BookOpen className="h-3.5 w-3.5" />
            Retrieved Cybersecurity Knowledge (RAG)
          </div>
          {retrievedList.length === 0 ? (
            <p className="text-[11px] text-slate-400">
              No knowledge base documents retrieved for this response.
            </p>
          ) : (
            <ul className="list-disc space-y-1 pl-4 text-[11px] text-slate-200">
              {retrievedList.map((item, idx) => (
                <li key={idx}>{item}</li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-md border border-cyan-500/25 bg-cyan-950/20 p-3">
          <div className="mb-1.5 flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-cyan-300">
            <Sparkles className="h-3.5 w-3.5" />
            AI Interpretation
          </div>
          <p className="whitespace-pre-wrap text-[11px] leading-relaxed text-slate-200">
            {output.ai_interpretation}
          </p>
        </div>

        <div className="rounded-md border border-amber-500/25 bg-amber-950/20 p-3">
          <div className="mb-1.5 flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-amber-300">
            <HelpCircle className="h-3.5 w-3.5" />
            Uncertainty & Limitations
          </div>
          <ul className="list-disc space-y-1 pl-4 text-[11px] text-slate-300">
            {output.uncertainty.map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>

        <div className="rounded-md border border-teal-500/25 bg-teal-950/20 p-3 lg:col-span-2">
          <div className="mb-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-teal-300">
            Suggested Next Steps (Human-Reviewed)
          </div>
          <ul className="list-disc space-y-1 pl-4 text-[11px] text-slate-200">
            {output.suggested_next_steps.map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>
      </div>

      {citations && citations.length > 0 && (
        <div className="rounded-md border border-soc-border bg-soc-bg/70 p-2.5">
          <div className="mb-1 font-mono text-[10px] uppercase tracking-wider text-slate-400">
            Source Citations
          </div>
          <div className="flex flex-wrap gap-1.5">
            {citations.map((c, i) => (
              <span
                key={i}
                className="rounded border border-indigo-500/30 bg-indigo-950/30 px-2 py-0.5 font-mono text-[10px] text-indigo-200"
              >
                {String(c.filename ?? "doc")}
                {c.section ? ` · ${String(c.section)}` : ""} (score {Number(c.score ?? 0).toFixed(2)})
              </span>
            ))}
          </div>
        </div>
      )}

      <p className="text-[10px] text-slate-500">{output.confidence_note}</p>
    </div>
  );
}

export function AIAssistantPage() {
  const [health, setHealth] = useState<AIHealthResponse | null>(null);
  const [conversations, setConversations] = useState<AIConversationSummary[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<AIMessageItem[]>([]);

  const [events, setEvents] = useState<SecurityEventSummary[]>([]);
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [incidents, setIncidents] = useState<CorrelatedIncident[]>([]);

  const [contextKind, setContextKind] = useState<"event" | "alert" | "incident" | "risk">("alert");
  const [selectedTargetId, setSelectedTargetId] = useState("");

  const [prompt, setPrompt] = useState("");
  const [useRag, setUseRag] = useState(true);
  const [retrievalMode, setRetrievalMode] = useState<"hybrid" | "semantic" | "keyword">("hybrid");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadMeta = useCallback(async () => {
    try {
      const [h, convs, evRes, alRes, incRes] = await Promise.all([
        fetchAIHealth(),
        fetchAIConversations().catch(() => []),
        fetchEvents({ page_size: 20 }).catch(() => null),
        fetchAlerts({ page_size: 20 }).catch(() => null),
        fetchCorrelatedIncidents({ page_size: 20 }).catch(() => null),
      ]);
      setHealth(h);
      setConversations(convs);
      setEvents(evRes?.items ?? []);
      setAlerts(alRes?.items ?? []);
      setIncidents(incRes?.items ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load AI status");
    }
  }, []);

  useEffect(() => {
    void loadMeta();
  }, [loadMeta]);

  const handleOpenConversation = async (id: string) => {
    setError(null);
    try {
      const detail = await fetchAIConversationDetail(id);
      setActiveConvId(detail.id);
      setMessages(detail.messages);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load conversation");
    }
  };

  const handleDeleteConversation = async (id: string) => {
    try {
      await deleteAIConversation(id);
      if (activeConvId === id) {
        setActiveConvId(null);
        setMessages([]);
      }
      setConversations((prev) => prev.filter((c) => c.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete conversation");
    }
  };

  const handleSend = async (textOverride?: string) => {
    const content = (textOverride ?? prompt).trim();
    if (!content || sending) return;
    setSending(true);
    setError(null);
    setPrompt("");
    const optimisticUser: AIMessageItem = {
      id: `tmp-${Date.now()}`,
      role: "user",
      content,
      structured_response: null,
      observed_evidence: null,
      model_name: null,
      fallback_used: false,
      latency_ms: null,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUser]);
    try {
      const res = await sendRAGChat({
        message: content,
        conversation_id: activeConvId,
        use_rag: useRag,
        retrieval_mode: retrievalMode,
        include_platform_context: true,
      });
      setActiveConvId(res.conversation_id);
      const detail = await fetchAIConversationDetail(res.conversation_id);
      setMessages(detail.messages);
      setConversations(await fetchAIConversations());
    } catch (err) {
      setError(err instanceof Error ? err.message : "AI chat request failed");
    } finally {
      setSending(false);
    }
  };

  const handleContextAnalyze = async () => {
    if (!selectedTargetId || sending) return;
    setSending(true);
    setError(null);
    try {
      let res;
      if (contextKind === "event") {
        res = await explainEventWithAI(selectedTargetId, activeConvId);
      } else if (contextKind === "alert") {
        res = await analyzeAlertWithAI(selectedTargetId, activeConvId);
      } else if (contextKind === "incident") {
        res = await summarizeIncidentWithAI(selectedTargetId, activeConvId);
      } else {
        res = await explainRiskWithAI("alert", selectedTargetId, activeConvId);
      }
      setActiveConvId(res.conversation_id);
      const detail = await fetchAIConversationDetail(res.conversation_id);
      setMessages(detail.messages);
      setConversations(await fetchAIConversations());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Context analysis failed");
    } finally {
      setSending(false);
    }
  };

  const targetOptions =
    contextKind === "event"
      ? events.map((e) => ({
          id: e.id,
          label: `[${e.data_origin}] ${e.source_system}: ${e.description.slice(0, 60)}`,
        }))
      : contextKind === "incident"
      ? incidents.map((i) => ({
          id: i.id,
          label: `[${i.severity}] ${i.title.slice(0, 60)} (risk ${i.risk_score.toFixed(1)})`,
        }))
      : alerts.map((a) => ({
          id: a.id,
          label: `[${a.severity}] ${a.title.slice(0, 60)} (risk ${a.risk_score.toFixed(1)})`,
        }));

  const statusStyle =
    health?.status === "ready"
      ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
      : "border-amber-500/30 bg-amber-500/10 text-amber-300";

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-semibold tracking-tight text-slate-100">
            <BrainCircuit className="h-5 w-5 text-cyan-400" />
            AI Security Analyst
          </h1>
          <p className="mt-0.5 text-xs text-slate-400">
            Local, advisory-only SOC assistant powered by Ollama — never executes autonomous actions
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {health && (
            <span className={`rounded-full border px-3 py-1 font-mono text-[11px] ${statusStyle}`}>
              {health.status.toUpperCase()} · {health.configured_model}
              {health.active_model_info?.quantization_level
                ? ` (${health.active_model_info.quantization_level})`
                : ""}
            </span>
          )}
          <button
            type="button"
            onClick={() => void loadMeta()}
            className="inline-flex items-center gap-1.5 rounded-md border border-soc-border bg-soc-elevated px-3 py-1.5 text-xs text-slate-200 hover:border-cyan-500/40"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Check Status
          </button>
        </div>
      </div>

      {health && health.status !== "ready" && (
        <div className="flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-950/30 px-4 py-3 text-xs text-amber-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <strong>{health.status.toUpperCase()}:</strong> {health.message} Requests will still return
            observed database evidence safely in fallback mode.
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 rounded-lg border border-soc-border bg-soc-surface p-3 md:grid-cols-6">
        <div className="text-[11px] text-slate-400 md:col-span-1">
          Context Type
          <select
            aria-label="Context type"
            value={contextKind}
            onChange={(e) => {
              setContextKind(e.target.value as typeof contextKind);
              setSelectedTargetId("");
            }}
            className="mt-1 block w-full rounded border border-soc-border bg-soc-bg px-2 py-1.5 text-xs text-slate-200"
          >
            <option value="alert">Alert Analysis</option>
            <option value="event">Event Explanation</option>
            <option value="incident">Incident Summary</option>
            <option value="risk">EGAP Risk Breakdown</option>
          </select>
        </div>
        <div className="text-[11px] text-slate-400 md:col-span-4">
          Select Existing Database Record
          <select
            aria-label="Target record"
            value={selectedTargetId}
            onChange={(e) => setSelectedTargetId(e.target.value)}
            className="mt-1 block w-full rounded border border-soc-border bg-soc-bg px-2 py-1.5 text-xs text-slate-200"
          >
            <option value="">Choose a {contextKind} record...</option>
            {targetOptions.map((opt) => (
              <option key={opt.id} value={opt.id}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
        <div className="flex items-end">
          <button
            type="button"
            disabled={!selectedTargetId || sending}
            onClick={() => void handleContextAnalyze()}
            className="w-full rounded-md bg-teal-600 px-3 py-1.5 text-xs font-medium text-white transition hover:bg-teal-500 disabled:opacity-50"
          >
            Analyze Record
          </button>
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-950/30 px-4 py-3 text-xs text-rose-200">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
        <aside className="flex flex-col rounded-lg border border-soc-border bg-soc-surface p-3 lg:col-span-1">
          <button
            type="button"
            onClick={() => {
              setActiveConvId(null);
              setMessages([]);
            }}
            className="mb-3 inline-flex w-full items-center justify-center gap-1.5 rounded-md border border-cyan-500/40 bg-cyan-500/10 px-3 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-500/20"
          >
            <MessageSquarePlus className="h-3.5 w-3.5" />
            New Session
          </button>
          <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
            Saved Sessions
          </div>
          <div className="mt-2 max-h-[420px] flex-1 space-y-1 overflow-y-auto">
            {conversations.length === 0 ? (
              <p className="py-4 text-center text-[11px] text-slate-500">
                No conversations yet.
              </p>
            ) : (
              conversations.map((c) => (
                <div
                  key={c.id}
                  className={`group flex items-center justify-between gap-1 rounded px-2 py-1.5 text-[11px] ${
                    activeConvId === c.id
                      ? "bg-cyan-500/15 text-cyan-200"
                      : "text-slate-400 hover:bg-soc-elevated hover:text-slate-200"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => void handleOpenConversation(c.id)}
                    className="min-w-0 flex-1 truncate text-left"
                  >
                    {c.title}
                  </button>
                  <button
                    type="button"
                    aria-label="Delete conversation"
                    onClick={() => void handleDeleteConversation(c.id)}
                    className="opacity-60 hover:text-rose-300 hover:opacity-100"
                  >
                    <Trash2 className="h-3 w-3" />
                  </button>
                </div>
              ))
            )}
          </div>
        </aside>

        <section className="flex min-h-[520px] flex-col rounded-lg border border-soc-border bg-soc-surface lg:col-span-3">
          <div className="flex-1 space-y-4 overflow-y-auto p-4">
            {messages.length === 0 && (
              <div className="space-y-4 py-6">
                <div className="text-center">
                  <p className="text-sm font-medium text-slate-200">
                    Ask the local SAFE_WITH_ME AI Security Analyst
                  </p>
                  <p className="mt-1 text-xs text-slate-400">
                    Responses always separate database evidence from AI interpretation and uncertainty.
                  </p>
                </div>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {SUGGESTED_QUESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      disabled={sending}
                      onClick={() => void handleSend(q)}
                      className="rounded-md border border-soc-border bg-soc-elevated/70 p-3 text-left text-xs text-slate-300 transition hover:border-cyan-500/40 hover:text-cyan-200"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((msg) => (
              <div
                key={msg.id}
                className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
              >
                {msg.role === "user" ? (
                  <div className="max-w-xl rounded-lg border border-cyan-500/30 bg-cyan-950/40 px-4 py-2.5 text-xs text-slate-100">
                    {msg.content}
                  </div>
                ) : (
                  <div className="w-full rounded-lg border border-soc-border bg-soc-elevated/50 p-4">
                    {msg.structured_response ? (
                      <StructuredCard
                        output={msg.structured_response}
                        citations={
                          Array.isArray(msg.observed_evidence?.rag_citations)
                            ? (msg.observed_evidence.rag_citations as Array<Record<string, unknown>>)
                            : undefined
                        }
                        modelName={msg.model_name}
                        fallbackUsed={msg.fallback_used}
                        latencyMs={msg.latency_ms}
                      />
                    ) : (
                      <p className="text-xs text-slate-200">{msg.content}</p>
                    )}
                  </div>
                )}
              </div>
            ))}

            {sending && (
              <div className="flex items-center gap-2 text-xs text-cyan-300">
                <Loader2 className="h-4 w-4 animate-spin" />
                Running local inference via Ollama ({health?.configured_model ?? "qwen2.5:1.5b"})...
              </div>
            )}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void handleSend();
            }}
            className="space-y-2 border-t border-soc-border p-3"
          >
            <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-400">
              <label className="inline-flex cursor-pointer items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={useRag}
                  onChange={(e) => setUseRag(e.target.checked)}
                  className="accent-indigo-400"
                />
                Use Local RAG Knowledge Base
              </label>
              {useRag && (
                <select
                  aria-label="RAG retrieval mode"
                  value={retrievalMode}
                  onChange={(e) => setRetrievalMode(e.target.value as typeof retrievalMode)}
                  className="rounded border border-soc-border bg-soc-bg px-2 py-0.5 font-mono text-[10px] text-slate-300"
                >
                  <option value="hybrid">Hybrid (Vector+Keyword)</option>
                  <option value="semantic">Semantic Only</option>
                  <option value="keyword">Keyword Only</option>
                </select>
              )}
            </div>
            <div className="flex items-center gap-2">
              <input
                type="text"
                aria-label="Ask AI Security Analyst"
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                placeholder="Ask about events, alerts, playbooks, MITRE techniques, or risk scores..."
                className="flex-1 rounded-md border border-soc-border bg-soc-bg px-3 py-2 text-xs text-slate-100 placeholder:text-slate-500"
              />
              <button
                type="submit"
                disabled={!prompt.trim() || sending}
                className="inline-flex items-center gap-1.5 rounded-md bg-cyan-600 px-4 py-2 text-xs font-medium text-white transition hover:bg-cyan-500 disabled:opacity-50"
              >
                <Send className="h-3.5 w-3.5" />
                Send
              </button>
            </div>
          </form>
        </section>
      </div>
    </div>
  );
}
