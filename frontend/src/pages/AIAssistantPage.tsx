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
        <span className="rounded border border-[#00d4ff]/40 bg-[#00d4ff]/12 px-2 py-0.5 text-[#7be6ff]">
          {modelName ?? "local-model"}
        </span>
        {fallbackUsed ? (
          <span className="rounded border border-amber-400/40 bg-amber-400/12 px-2 py-0.5 text-amber-200">
            FALLBACK (NO LLM INFERENCE)
          </span>
        ) : (
          <span className="rounded border border-emerald-400/35 bg-emerald-500/12 px-2 py-0.5 text-[#6ee7b7]">
            LOCAL OLLAMA
          </span>
        )}
        {citations && citations.length > 0 && (
          <span className="rounded border border-[#ff2e97]/35 bg-[#00d4ff]/12 px-2 py-0.5 text-[#ff93ca]">
            RAG: {citations.length} source(s)
          </span>
        )}
        {latencyMs !== null && (
          <span className="text-[#7882b0]">{Math.round(latencyMs)} ms</span>
        )}
        <span className="inline-flex items-center gap-1 rounded border border-soc-border bg-soc-bg px-2 py-0.5 text-soc-muted">
          <ShieldCheck className="h-3 w-3 text-soc-blue" />
          Human review required
        </span>
      </div>

      <p className="text-sm font-medium leading-relaxed text-soc-ink">
        {output.summary}
      </p>

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
        <div className="rounded-md border border-emerald-400/35 bg-emerald-500/12 p-3">
          <div className="mb-1.5 flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-[#6ee7b7]">
            <Database className="h-3.5 w-3.5" />
            Observed Evidence (Database)
          </div>
          {output.observed_evidence.length === 0 ? (
            <p className="text-[11px] text-soc-muted">No structured evidence items returned.</p>
          ) : (
            <ul className="list-disc space-y-1 pl-4 text-[11px] text-[#e2e8ff]">
              {output.observed_evidence.map((item, idx) => (
                <li key={idx}>{item}</li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-md border border-[#ff2e97]/35 bg-[#191038]/80 p-3">
          <div className="mb-1.5 flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-[#ff93ca]">
            <BookOpen className="h-3.5 w-3.5" />
            Retrieved Cybersecurity Knowledge (RAG)
          </div>
          {retrievedList.length === 0 ? (
            <p className="text-[11px] text-soc-muted">
              No knowledge base documents retrieved for this response.
            </p>
          ) : (
            <ul className="list-disc space-y-1 pl-4 text-[11px] text-[#e2e8ff]">
              {retrievedList.map((item, idx) => (
                <li key={idx}>{item}</li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-md border border-[#00d4ff]/40 bg-[#191038]/80 p-3">
          <div className="mb-1.5 flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-[#7be6ff]">
            <Sparkles className="h-3.5 w-3.5" />
            AI Interpretation
          </div>
          <p className="whitespace-pre-wrap text-[11px] leading-relaxed text-[#e2e8ff]">
            {output.ai_interpretation}
          </p>
        </div>

        <div className="rounded-md border border-amber-400/40 bg-amber-400/12 p-3">
          <div className="mb-1.5 flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-amber-200">
            <HelpCircle className="h-3.5 w-3.5" />
            Uncertainty & Limitations
          </div>
          <ul className="list-disc space-y-1 pl-4 text-[11px] text-[#b8c2ea]">
            {output.uncertainty.map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>

        <div className="rounded-md border border-[#2f80ff]/45 bg-[#0d1c3d]/80 p-3 lg:col-span-2">
          <div className="mb-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-[#93c5fd]">
            Suggested Next Steps (Human-Reviewed)
          </div>
          <ul className="list-disc space-y-1 pl-4 text-[11px] text-[#e2e8ff]">
            {output.suggested_next_steps.map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>
      </div>

      {citations && citations.length > 0 && (
        <div className="rounded-md border border-soc-border bg-soc-bg/70 p-2.5">
          <div className="mb-1 font-mono text-[10px] uppercase tracking-wider text-soc-muted">
            Source Citations
          </div>
          <div className="flex flex-wrap gap-1.5">
            {citations.map((c, i) => (
              <span
                key={i}
                className="rounded border border-[#ff2e97]/35 bg-[#191038]/80 px-2 py-0.5 font-mono text-[10px] text-[#ff93ca]"
              >
                {String(c.filename ?? "doc")}
                {c.section ? ` · ${String(c.section)}` : ""} (score {Number(c.score ?? 0).toFixed(2)})
              </span>
            ))}
          </div>
        </div>
      )}

      <p className="text-[10px] text-[#7882b0]">{output.confidence_note}</p>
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
      ? "border-emerald-400/35 bg-emerald-500/12 text-[#6ee7b7]"
      : "border-amber-400/40 bg-amber-400/12 text-amber-200";

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-semibold tracking-tight text-soc-ink">
            <BrainCircuit className="h-5 w-5 text-soc-accent" />
            AI Security Analyst
          </h1>
          <p className="mt-0.5 text-xs text-soc-muted">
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
            className="inline-flex items-center gap-1.5 rounded-md border border-soc-border bg-soc-elevated px-3 py-1.5 text-xs text-[#e2e8ff] hover:border-[#00d4ff]/40"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Check Status
          </button>
        </div>
      </div>

      {health && health.status !== "ready" && (
        <div className="flex items-start gap-2 rounded-lg border border-amber-400/40 bg-amber-400/12 px-4 py-3 text-xs text-amber-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <strong>{health.status.toUpperCase()}:</strong> {health.message} Requests will still return
            observed database evidence safely in fallback mode.
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 rounded-lg border border-soc-border bg-soc-surface p-3 md:grid-cols-6">
        <div className="text-[11px] text-soc-muted md:col-span-1">
          Context Type
          <select
            aria-label="Context type"
            value={contextKind}
            onChange={(e) => {
              setContextKind(e.target.value as typeof contextKind);
              setSelectedTargetId("");
            }}
            className="mt-1 block w-full rounded border border-soc-border bg-soc-bg px-2 py-1.5 text-xs text-[#e2e8ff]"
          >
            <option value="alert">Alert Analysis</option>
            <option value="event">Event Explanation</option>
            <option value="incident">Incident Summary</option>
            <option value="risk">EGAP Risk Breakdown</option>
          </select>
        </div>
        <div className="text-[11px] text-soc-muted md:col-span-4">
          Select Existing Database Record
          <select
            aria-label="Target record"
            value={selectedTargetId}
            onChange={(e) => setSelectedTargetId(e.target.value)}
            className="mt-1 block w-full rounded border border-soc-border bg-soc-bg px-2 py-1.5 text-xs text-[#e2e8ff]"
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
            className="w-full rounded-md bg-[#7c3aed] px-3 py-1.5 text-xs font-medium text-white transition hover:bg-[#9333ea] disabled:opacity-50"
          >
            Analyze Record
          </button>
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-[#ff2e7a]/45 bg-[#2c0a1e]/75 px-4 py-3 text-xs text-[#ff8cb8]">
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
            className="mb-3 inline-flex w-full items-center justify-center gap-1.5 rounded-md border border-[#00d4ff]/40 bg-[#00d4ff]/12 px-3 py-1.5 text-xs font-medium text-[#7be6ff] hover:bg-[#00d4ff]/20"
          >
            <MessageSquarePlus className="h-3.5 w-3.5" />
            New Session
          </button>
          <div className="text-[10px] font-semibold uppercase tracking-wider text-[#7882b0]">
            Saved Sessions
          </div>
          <div className="mt-2 max-h-[420px] flex-1 space-y-1 overflow-y-auto">
            {conversations.length === 0 ? (
              <p className="py-4 text-center text-[11px] text-[#7882b0]">
                No conversations yet.
              </p>
            ) : (
              conversations.map((c) => (
                <div
                  key={c.id}
                  className={`group flex items-center justify-between gap-1 rounded px-2 py-1.5 text-[11px] ${
                    activeConvId === c.id
                      ? "bg-[#00d4ff]/12 text-[#7be6ff]"
                      : "text-soc-muted hover:bg-soc-elevated hover:text-[#e2e8ff]"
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
                    className="opacity-60 hover:text-[#ff8cb8] hover:opacity-100"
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
                  <p className="text-sm font-medium text-[#e2e8ff]">
                    Ask the local SAFE_WITH_ME AI Security Analyst
                  </p>
                  <p className="mt-1 text-xs text-soc-muted">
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
                      className="rounded-md border border-soc-border bg-soc-elevated/70 p-3 text-left text-xs text-[#b8c2ea] transition hover:border-[#00d4ff]/40 hover:text-[#7be6ff]"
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
                  <div className="max-w-xl rounded-lg border border-[#00d4ff]/40 bg-[#191038]/80 px-4 py-2.5 text-xs text-soc-ink">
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
                      <p className="text-xs text-[#e2e8ff]">{msg.content}</p>
                    )}
                  </div>
                )}
              </div>
            ))}

            {sending && (
              <div className="flex items-center gap-2 text-xs text-[#7be6ff]">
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
            <div className="flex flex-wrap items-center gap-3 text-[11px] text-soc-muted">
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
                  className="rounded border border-soc-border bg-soc-bg px-2 py-0.5 font-mono text-[10px] text-[#b8c2ea]"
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
                className="flex-1 rounded-md border border-soc-border bg-soc-bg px-3 py-2 text-xs text-soc-ink placeholder:text-[#7882b0]"
              />
              <button
                type="submit"
                disabled={!prompt.trim() || sending}
                className="inline-flex items-center gap-1.5 rounded-md bg-[#0099d6] px-4 py-2 text-xs font-medium text-white transition hover:bg-[#00b4f5] disabled:opacity-50"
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
