import type {
  IncidentCaseDetail,
  IncidentSeverity,
  IncidentStatus,
  IntegrationHealthItem,
  PaginatedIncidentsResponse,
  PlatformSettingsResponse,
  ResponseAction,
  SimulatedActionType,
  SocReportSummary,
} from "../types/operations";
import type { SystemStatusResponse } from "../types/system";
import type {
  KnowledgeDocumentSummary,
  RAGHealthResponse,
  RAGSearchResponse,
  RAGStatsResponse,
  RAGUploadResponse,
} from "../types/rag";
import type {
  CatalogDatasetItem,
  DatasetDetail,
  DatasetEvaluationResponse,
  DatasetImportResponse,
  PaginatedDatasetsResponse,
} from "../types/datasets";
import type {
  AIAnalysisResponse,
  AIConversationDetail,
  AIConversationSummary,
  AIHealthResponse,
} from "../types/ai";
import type {
  AIEvalSummaryResponse,
  AIExperimentRecord,
  AISecurityV3Response,
  RAGOptimizationResponse,
} from "../types/aiEval";
import type {
  AlertItem,
  DetectionRule,
  MitreTechniqueSummary,
  PaginatedAlertsResponse,
  PaginatedCorrelatedResponse,
  PaginatedIndicatorsResponse,
  RiskBreakdown,
  RiskSummaryResponse,
  RunCorrelationResponse,
  RunDetectionResponse,
  ThreatIndicator,
  ThreatIntelProvider,
} from "../types/detection";
import type {
  DataOrigin,
  EventQueryParams,
  EventStatsResponse,
  IngestionResult,
  PaginatedEventsResponse,
  SecurityEventDetail,
} from "../types/telemetry";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

const AUTH_TOKEN_KEY = "safe_with_me_session_token";

export function getStoredAuthToken(): string | null {
  try {
    return window.sessionStorage.getItem(AUTH_TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setStoredAuthToken(token: string | null): void {
  try {
    if (token) {
      window.sessionStorage.setItem(AUTH_TOKEN_KEY, token);
    } else {
      window.sessionStorage.removeItem(AUTH_TOKEN_KEY);
    }
  } catch {
    // ignore storage errors in restricted contexts
  }
}

export const AUTH_UNAUTHORIZED_EVENT = "safe-with-me:unauthorized";

function withAuthHeaders(headers: HeadersInit = {}): HeadersInit {
  const token = getStoredAuthToken();
  if (!token) return headers;
  return { ...headers, Authorization: `Bearer ${token}` };
}

async function apiFetch(input: string, init: RequestInit = {}): Promise<Response> {
  const response = await fetch(input, {
    ...init,
    headers: withAuthHeaders(init.headers),
  });
  const isAuthEndpoint = input.includes("/auth/login") || input.includes("/auth/register");
  if (response.status === 401 && !isAuthEndpoint) {
    setStoredAuthToken(null);
    if (typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent(AUTH_UNAUTHORIZED_EVENT));
    }
  }
  return response;
}

async function parseResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const errBody = (await response.json()) as { detail?: string };
      if (errBody?.detail) detail = errBody.detail;
    } catch {
      // keep default HTTP status message
    }
    if (response.status === 403) {
      throw new Error(`Access denied (HTTP 403): ${detail}`);
    }
    throw new Error(`Backend responded with ${detail}`);
  }
  return (await response.json()) as T;
}

export interface DependenciesHealthResponse {
  overall_status: "healthy" | "degraded" | "unavailable" | string;
  dependencies: Record<string, { status: string; detail: string }>;
  checked_at_utc: string;
  cached: boolean;
  cache_ttl_seconds: number;
}

export async function fetchDependenciesHealth(): Promise<DependenciesHealthResponse> {
  const resp = await apiFetch(`${API_BASE_URL}/health/dependencies`);
  return parseResponse<DependenciesHealthResponse>(resp);
}

export async function fetchSystemStatus(): Promise<SystemStatusResponse> {
  const response = await apiFetch(`${API_BASE_URL}/system/status`, {
    headers: { Accept: "application/json" },
  });
  return parseResponse<SystemStatusResponse>(response);
}

export async function fetchEvents(
  params: EventQueryParams = {}
): Promise<PaginatedEventsResponse> {
  const qs = new URLSearchParams();
  if (params.q?.trim()) qs.set("q", params.q.trim());
  if (params.source_system) qs.set("source_system", params.source_system);
  if (params.severity) qs.set("severity", params.severity);
  if (params.data_origin) qs.set("data_origin", params.data_origin);
  if (params.sort_by) qs.set("sort_by", params.sort_by);
  if (params.sort_order) qs.set("sort_order", params.sort_order);
  qs.set("page", String(params.page ?? 1));
  qs.set("page_size", String(params.page_size ?? 20));

  const response = await apiFetch(`${API_BASE_URL}/events?${qs.toString()}`, {
    headers: { Accept: "application/json" },
  });
  return parseResponse<PaginatedEventsResponse>(response);
}

export async function fetchEventStats(): Promise<EventStatsResponse> {
  const response = await apiFetch(`${API_BASE_URL}/events/stats`, {
    headers: { Accept: "application/json" },
  });
  return parseResponse<EventStatsResponse>(response);
}

export async function fetchEventDetail(
  eventId: string
): Promise<SecurityEventDetail> {
  const response = await apiFetch(`${API_BASE_URL}/events/${encodeURIComponent(eventId)}`, {
    headers: { Accept: "application/json" },
  });
  return parseResponse<SecurityEventDetail>(response);
}

export type ParserSource = "suricata" | "windows" | "linux" | "wazuh";

export async function ingestRawPayload(
  source: ParserSource,
  payload: string,
  dataOrigin: DataOrigin,
  defaultHostname?: string
): Promise<IngestionResult> {
  const response = await apiFetch(`${API_BASE_URL}/events/ingest/${source}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    body: JSON.stringify({
      payload,
      data_origin: dataOrigin,
      default_hostname: defaultHostname?.trim() || undefined,
    }),
  });
  return parseResponse<IngestionResult>(response);
}

// --- Phase 3: Detection Rules & Alerts ---

export async function fetchDetectionRules(params?: {
  q?: string;
  severity?: string;
  enabled?: boolean;
}): Promise<DetectionRule[]> {
  const qs = new URLSearchParams();
  if (params?.q?.trim()) qs.set("q", params.q.trim());
  if (params?.severity) qs.set("severity", params.severity);
  if (params?.enabled !== undefined) qs.set("enabled", String(params.enabled));
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  const resp = await apiFetch(`${API_BASE_URL}/detection-rules${suffix}`);
  return parseResponse<DetectionRule[]>(resp);
}

export async function updateDetectionRule(
  ruleKey: string,
  payload: { enabled?: boolean; severity?: string; confidence?: number }
): Promise<DetectionRule> {
  const resp = await apiFetch(
    `${API_BASE_URL}/detection-rules/${encodeURIComponent(ruleKey)}`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }
  );
  return parseResponse<DetectionRule>(resp);
}

export async function runDetectionEngine(
  dataOrigin?: string
): Promise<RunDetectionResponse> {
  const resp = await apiFetch(`${API_BASE_URL}/detection/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ data_origin: dataOrigin || null }),
  });
  return parseResponse<RunDetectionResponse>(resp);
}

export async function fetchAlerts(params?: {
  q?: string;
  severity?: string;
  status?: string;
  data_origin?: string;
  sort_by?: "last_seen_at" | "risk_score" | "severity_score" | "event_count";
  sort_order?: "asc" | "desc";
  page?: number;
  page_size?: number;
}): Promise<PaginatedAlertsResponse> {
  const qs = new URLSearchParams();
  if (params?.q?.trim()) qs.set("q", params.q.trim());
  if (params?.severity) qs.set("severity", params.severity);
  if (params?.status) qs.set("status", params.status);
  if (params?.data_origin) qs.set("data_origin", params.data_origin);
  if (params?.sort_by) qs.set("sort_by", params.sort_by);
  if (params?.sort_order) qs.set("sort_order", params.sort_order);
  qs.set("page", String(params?.page ?? 1));
  qs.set("page_size", String(params?.page_size ?? 15));
  const resp = await apiFetch(`${API_BASE_URL}/alerts?${qs.toString()}`);
  return parseResponse<PaginatedAlertsResponse>(resp);
}

export async function updateAlertStatus(
  alertId: string,
  status: string
): Promise<AlertItem> {
  const resp = await apiFetch(
    `${API_BASE_URL}/alerts/${encodeURIComponent(alertId)}/status`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    }
  );
  return parseResponse<AlertItem>(resp);
}

// --- Phase 3: Correlation & Risk Analysis ---

export async function runCorrelationEngine(
  windowMinutes = 30
): Promise<RunCorrelationResponse> {
  const resp = await apiFetch(`${API_BASE_URL}/correlation/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ window_minutes: windowMinutes }),
  });
  return parseResponse<RunCorrelationResponse>(resp);
}

export async function fetchCorrelatedIncidents(params?: {
  q?: string;
  severity?: string;
  sort_by?: "risk_score" | "last_seen_at" | "first_seen_at";
  sort_order?: "asc" | "desc";
  page?: number;
  page_size?: number;
}): Promise<PaginatedCorrelatedResponse> {
  const qs = new URLSearchParams();
  if (params?.q?.trim()) qs.set("q", params.q.trim());
  if (params?.severity) qs.set("severity", params.severity);
  if (params?.sort_by) qs.set("sort_by", params.sort_by);
  if (params?.sort_order) qs.set("sort_order", params.sort_order);
  qs.set("page", String(params?.page ?? 1));
  qs.set("page_size", String(params?.page_size ?? 15));
  const resp = await apiFetch(`${API_BASE_URL}/correlation?${qs.toString()}`);
  return parseResponse<PaginatedCorrelatedResponse>(resp);
}

export async function fetchRiskSummary(): Promise<RiskSummaryResponse> {
  const resp = await apiFetch(`${API_BASE_URL}/risk/summary`);
  return parseResponse<RiskSummaryResponse>(resp);
}

export async function calculateRiskScore(payload: {
  severity: string;
  event_count: number;
  confidence: number;
  correlated_alert_count: number;
  shared_indicator_count: number;
  threat_intel_hits: number;
  asset_criticality?: number | null;
}): Promise<{ risk_score: number; breakdown: RiskBreakdown }> {
  const resp = await apiFetch(`${API_BASE_URL}/risk/calculate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseResponse<{ risk_score: number; breakdown: RiskBreakdown }>(resp);
}

// --- Phase 3: MITRE ATT&CK & Threat Intelligence ---

export async function fetchMitreTechniques(params?: {
  q?: string;
  tactic?: string;
}): Promise<MitreTechniqueSummary[]> {
  const qs = new URLSearchParams();
  if (params?.q?.trim()) qs.set("q", params.q.trim());
  if (params?.tactic) qs.set("tactic", params.tactic);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  const resp = await apiFetch(`${API_BASE_URL}/mitre/techniques${suffix}`);
  return parseResponse<MitreTechniqueSummary[]>(resp);
}

export async function fetchThreatIntelProviders(): Promise<ThreatIntelProvider[]> {
  const resp = await apiFetch(`${API_BASE_URL}/threat-intel/providers`);
  return parseResponse<ThreatIntelProvider[]>(resp);
}

export async function fetchThreatIndicators(params?: {
  q?: string;
  indicator_type?: string;
  severity?: string;
  page?: number;
  page_size?: number;
}): Promise<PaginatedIndicatorsResponse> {
  const qs = new URLSearchParams();
  if (params?.q?.trim()) qs.set("q", params.q.trim());
  if (params?.indicator_type) qs.set("indicator_type", params.indicator_type);
  if (params?.severity) qs.set("severity", params.severity);
  qs.set("page", String(params?.page ?? 1));
  qs.set("page_size", String(params?.page_size ?? 20));
  const resp = await apiFetch(`${API_BASE_URL}/threat-intel/indicators?${qs.toString()}`);
  return parseResponse<PaginatedIndicatorsResponse>(resp);
}

export async function createThreatIndicator(payload: {
  indicator_type: "ip" | "domain" | "url" | "hash";
  value: string;
  severity: string;
  confidence: number;
  threat_label: string;
  source?: string;
  description?: string;
  is_synthetic: boolean;
}): Promise<ThreatIndicator> {
  const resp = await apiFetch(`${API_BASE_URL}/threat-intel/indicators`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseResponse<ThreatIndicator>(resp);
}

// --- Phase 4: Local AI Assistant (Ollama qwen2.5:1.5b) ---

export async function fetchAIHealth(): Promise<AIHealthResponse> {
  const resp = await apiFetch(`${API_BASE_URL}/ai/health`);
  return parseResponse<AIHealthResponse>(resp);
}

export async function sendAIChat(payload: {
  message: string;
  conversation_id?: string | null;
  include_platform_context?: boolean;
}): Promise<AIAnalysisResponse> {
  const resp = await apiFetch(`${API_BASE_URL}/ai/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseResponse<AIAnalysisResponse>(resp);
}

export async function explainEventWithAI(
  eventId: string,
  conversationId?: string | null
): Promise<AIAnalysisResponse> {
  const resp = await apiFetch(
    `${API_BASE_URL}/ai/explain/event/${encodeURIComponent(eventId)}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ conversation_id: conversationId ?? null }),
    }
  );
  return parseResponse<AIAnalysisResponse>(resp);
}

export async function analyzeAlertWithAI(
  alertId: string,
  conversationId?: string | null
): Promise<AIAnalysisResponse> {
  const resp = await apiFetch(
    `${API_BASE_URL}/ai/analyze/alert/${encodeURIComponent(alertId)}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ conversation_id: conversationId ?? null }),
    }
  );
  return parseResponse<AIAnalysisResponse>(resp);
}

export async function summarizeIncidentWithAI(
  incidentId: string,
  conversationId?: string | null
): Promise<AIAnalysisResponse> {
  const resp = await apiFetch(
    `${API_BASE_URL}/ai/summarize/incident/${encodeURIComponent(incidentId)}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ conversation_id: conversationId ?? null }),
    }
  );
  return parseResponse<AIAnalysisResponse>(resp);
}

export async function explainRiskWithAI(
  targetType: "alert" | "incident",
  targetId: string,
  conversationId?: string | null
): Promise<AIAnalysisResponse> {
  const resp = await apiFetch(`${API_BASE_URL}/ai/explain/risk`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      target_type: targetType,
      target_id: targetId,
      conversation_id: conversationId ?? null,
    }),
  });
  return parseResponse<AIAnalysisResponse>(resp);
}

export async function fetchAIConversations(): Promise<AIConversationSummary[]> {
  const resp = await apiFetch(`${API_BASE_URL}/ai/conversations`);
  return parseResponse<AIConversationSummary[]>(resp);
}

export async function fetchAIConversationDetail(
  conversationId: string
): Promise<AIConversationDetail> {
  const resp = await apiFetch(
    `${API_BASE_URL}/ai/conversations/${encodeURIComponent(conversationId)}`
  );
  return parseResponse<AIConversationDetail>(resp);
}

export async function deleteAIConversation(conversationId: string): Promise<void> {
  const resp = await apiFetch(
    `${API_BASE_URL}/ai/conversations/${encodeURIComponent(conversationId)}`,
    { method: "DELETE" }
  );
  if (!resp.ok) {
    throw new Error(`Backend responded with HTTP ${resp.status}`);
  }
}

// --- Phase 5: RAG & Knowledge Intelligence ---

export async function fetchRAGHealth(): Promise<RAGHealthResponse> {
  const resp = await apiFetch(`${API_BASE_URL}/rag/health`);
  return parseResponse<RAGHealthResponse>(resp);
}

export async function fetchRAGStats(): Promise<RAGStatsResponse> {
  const resp = await apiFetch(`${API_BASE_URL}/rag/stats`);
  return parseResponse<RAGStatsResponse>(resp);
}

export async function fetchKnowledgeDocuments(params?: {
  q?: string;
  source_type?: string;
}): Promise<KnowledgeDocumentSummary[]> {
  const qs = new URLSearchParams();
  if (params?.q?.trim()) qs.set("q", params.q.trim());
  if (params?.source_type) qs.set("source_type", params.source_type);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  const resp = await apiFetch(`${API_BASE_URL}/rag/documents${suffix}`);
  return parseResponse<KnowledgeDocumentSummary[]>(resp);
}

export async function uploadKnowledgeDocument(
  file: File,
  meta: { title?: string; source_type?: string; source_reference?: string }
): Promise<RAGUploadResponse> {
  const form = new FormData();
  form.append("file", file);
  if (meta.title?.trim()) form.append("title", meta.title.trim());
  if (meta.source_type?.trim()) form.append("source_type", meta.source_type.trim());
  if (meta.source_reference?.trim()) form.append("source_reference", meta.source_reference.trim());
  const resp = await apiFetch(`${API_BASE_URL}/rag/documents/upload`, {
    method: "POST",
    body: form,
  });
  return parseResponse<RAGUploadResponse>(resp);
}

export async function seedKnowledgeBase(): Promise<{
  indexed: number;
  duplicates_skipped: number;
  errors: string[];
}> {
  const resp = await apiFetch(`${API_BASE_URL}/rag/documents/seed`, {
    method: "POST",
  });
  return parseResponse(resp);
}

export async function deleteKnowledgeDocument(documentId: string): Promise<void> {
  const resp = await apiFetch(
    `${API_BASE_URL}/rag/documents/${encodeURIComponent(documentId)}`,
    { method: "DELETE" }
  );
  if (!resp.ok) {
    throw new Error(`Backend responded with HTTP ${resp.status}`);
  }
}

export async function searchKnowledgeBase(payload: {
  query: string;
  mode: "hybrid" | "semantic" | "keyword";
  top_k?: number;
  min_score?: number;
  source_type?: string;
}): Promise<RAGSearchResponse> {
  const resp = await apiFetch(`${API_BASE_URL}/rag/search`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseResponse<RAGSearchResponse>(resp);
}

export async function sendRAGChat(payload: {
  message: string;
  conversation_id?: string | null;
  use_rag: boolean;
  retrieval_mode?: "hybrid" | "semantic" | "keyword";
  top_k?: number;
  include_platform_context?: boolean;
}): Promise<AIAnalysisResponse> {
  const resp = await apiFetch(`${API_BASE_URL}/rag/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseResponse<AIAnalysisResponse>(resp);
}

// --- Phase 6: Dataset Intelligence & Detection Evaluation ---

export async function fetchDatasetCatalog(): Promise<CatalogDatasetItem[]> {
  const resp = await apiFetch(`${API_BASE_URL}/datasets/catalog`);
  return parseResponse<CatalogDatasetItem[]>(resp);
}

export async function fetchDatasets(params?: {
  q?: string;
  source_kind?: string;
  verification_status?: string;
  page?: number;
  page_size?: number;
}): Promise<PaginatedDatasetsResponse> {
  const qs = new URLSearchParams();
  if (params?.q?.trim()) qs.set("q", params.q.trim());
  if (params?.source_kind) qs.set("source_kind", params.source_kind);
  if (params?.verification_status) qs.set("verification_status", params.verification_status);
  qs.set("page", String(params?.page ?? 1));
  qs.set("page_size", String(params?.page_size ?? 20));
  const resp = await apiFetch(`${API_BASE_URL}/datasets?${qs.toString()}`);
  return parseResponse<PaginatedDatasetsResponse>(resp);
}

export async function fetchDatasetDetail(datasetId: string): Promise<DatasetDetail> {
  const resp = await apiFetch(`${API_BASE_URL}/datasets/${encodeURIComponent(datasetId)}`);
  return parseResponse<DatasetDetail>(resp);
}

export async function importDatasetFile(
  file: File,
  meta: {
    name?: string;
    version?: string;
    source_kind: string;
    huggingface_repo_id?: string;
    original_publisher?: string;
    license_name?: string;
    verification_status: string;
    max_records?: number;
  }
): Promise<DatasetImportResponse> {
  const form = new FormData();
  form.append("file", file);
  if (meta.name?.trim()) form.append("name", meta.name.trim());
  if (meta.version?.trim()) form.append("version", meta.version.trim());
  form.append("source_kind", meta.source_kind);
  if (meta.huggingface_repo_id?.trim()) {
    form.append("huggingface_repo_id", meta.huggingface_repo_id.trim());
  }
  if (meta.original_publisher?.trim()) {
    form.append("original_publisher", meta.original_publisher.trim());
  }
  if (meta.license_name?.trim()) form.append("license_name", meta.license_name.trim());
  form.append("verification_status", meta.verification_status);
  if (meta.max_records) form.append("max_records", String(meta.max_records));
  const resp = await apiFetch(`${API_BASE_URL}/datasets/import`, {
    method: "POST",
    body: form,
  });
  return parseResponse<DatasetImportResponse>(resp);
}

export async function splitDataset(
  datasetId: string,
  payload: {
    train_ratio?: number;
    val_ratio?: number;
    test_ratio?: number;
    seed?: number;
    prefer_temporal?: boolean;
  } = {}
): Promise<Record<string, unknown>> {
  const resp = await apiFetch(
    `${API_BASE_URL}/datasets/${encodeURIComponent(datasetId)}/split`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }
  );
  return parseResponse<Record<string, unknown>>(resp);
}

export async function evaluateDataset(
  datasetId: string,
  split: "train" | "validation" | "test" | "all" = "test"
): Promise<DatasetEvaluationResponse> {
  const resp = await apiFetch(
    `${API_BASE_URL}/datasets/${encodeURIComponent(datasetId)}/evaluate`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ split }),
    }
  );
  return parseResponse<DatasetEvaluationResponse>(resp);
}

export async function fetchDatasetEvaluations(
  datasetId: string
): Promise<DatasetEvaluationResponse[]> {
  const resp = await apiFetch(
    `${API_BASE_URL}/datasets/${encodeURIComponent(datasetId)}/evaluation`
  );
  return parseResponse<DatasetEvaluationResponse[]>(resp);
}

export async function deleteDataset(datasetId: string): Promise<void> {
  const resp = await apiFetch(
    `${API_BASE_URL}/datasets/${encodeURIComponent(datasetId)}`,
    { method: "DELETE" }
  );
  if (!resp.ok) {
    throw new Error(`Backend responded with HTTP ${resp.status}`);
  }
}

export function getDatasetExportUrl(
  datasetId: string,
  format: "json" | "csv",
  includeRecords = false
): string {
  return `${API_BASE_URL}/datasets/${encodeURIComponent(
    datasetId
  )}/export?format=${format}&include_records=${String(includeRecords)}`;
}

// --- Phase 7: AI Model Evaluation, Benchmarking & Comparison ---

export async function fetchAIEvaluationSummary(): Promise<AIEvalSummaryResponse> {
  const resp = await apiFetch(`${API_BASE_URL}/ai/evaluation/summary`, {
    headers: withAuthHeaders(),
  });
  return parseResponse<AIEvalSummaryResponse>(resp);
}

export async function fetchAIExperiments(): Promise<AIExperimentRecord[]> {
  const resp = await apiFetch(`${API_BASE_URL}/ai/evaluation/experiments`);
  return parseResponse<AIExperimentRecord[]>(resp);
}

export async function fetchRAGOptimization(): Promise<RAGOptimizationResponse> {
  const resp = await apiFetch(`${API_BASE_URL}/ai/evaluation/rag-optimization`);
  return parseResponse<RAGOptimizationResponse>(resp);
}

export async function fetchAISecurityV3(): Promise<AISecurityV3Response> {
  const resp = await apiFetch(`${API_BASE_URL}/ai/evaluation/security-v3`);
  return parseResponse<AISecurityV3Response>(resp);
}

export async function downloadAIExperimentsExport(format: "json" | "csv"): Promise<void> {
  const resp = await apiFetch(`${API_BASE_URL}/ai/evaluation/export?format=${format}`);
  if (!resp.ok) throw new Error(`Export failed (HTTP ${resp.status})`);
  const blob = await resp.blob();
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = objUrl;
  a.download = `safe_with_me_ai_experiments.${format}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(objUrl);
}

// --- Phase 8: Authentication & Administration ---

export async function registerUser(payload: {
  username: string;
  email: string;
  password: string;
  full_name?: string;
}): Promise<Record<string, unknown>> {
  const resp = await apiFetch(`${API_BASE_URL}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseResponse(resp);
}

export async function loginUser(payload: {
  username: string;
  password: string;
}): Promise<{ access_token: string; expires_at: string; user: { id: string; username: string; role: string } }> {
  const resp = await apiFetch(`${API_BASE_URL}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseResponse(resp);
}

export async function logoutUser(): Promise<void> {
  await apiFetch(`${API_BASE_URL}/auth/logout`, {
    method: "POST",
    headers: withAuthHeaders(),
  });
}

export async function fetchAdminUsers(): Promise<Array<Record<string, unknown>>> {
  const resp = await apiFetch(`${API_BASE_URL}/admin/users`, { headers: withAuthHeaders() });
  return parseResponse(resp);
}

export async function updateAdminUser(
  userId: string,
  payload: { role?: string; is_active?: boolean; is_approved?: boolean; unlock?: boolean }
): Promise<Record<string, unknown>> {
  const resp = await apiFetch(`${API_BASE_URL}/admin/users/${encodeURIComponent(userId)}`, {
    method: "PATCH",
    headers: withAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  return parseResponse(resp);
}

export async function fetchAdminSessions(): Promise<Array<Record<string, unknown>>> {
  const resp = await apiFetch(`${API_BASE_URL}/admin/sessions`, { headers: withAuthHeaders() });
  return parseResponse(resp);
}

export async function revokeAdminSession(sessionId: string): Promise<void> {
  const resp = await apiFetch(`${API_BASE_URL}/admin/sessions/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
    headers: withAuthHeaders(),
  });
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
}

export async function fetchAdminAuditLogs(limit = 50): Promise<Array<Record<string, unknown>>> {
  const resp = await apiFetch(`${API_BASE_URL}/admin/audit-logs?limit=${limit}`, {
    headers: withAuthHeaders(),
  });
  return parseResponse(resp);
}

export async function fetchAdminSecurityStatus(): Promise<Record<string, unknown>> {
  const resp = await apiFetch(`${API_BASE_URL}/admin/security-status`, {
    headers: withAuthHeaders(),
  });
  return parseResponse(resp);
}

export interface AuthenticatedUser {
  id: string;
  username: string;
  email: string;
  full_name: string;
  role: string;
  role_label: string;
  is_active: boolean;
  is_approved: boolean;
  permissions: string[];
  last_login_at: string | null;
  created_at: string;
}

export async function fetchCurrentUser(): Promise<AuthenticatedUser> {
  const resp = await apiFetch(`${API_BASE_URL}/auth/me`);
  return parseResponse<AuthenticatedUser>(resp);
}

export async function downloadDatasetExport(
  datasetId: string,
  format: "json" | "csv",
  includeRecords = false
): Promise<void> {
  const url = getDatasetExportUrl(datasetId, format, includeRecords);
  const resp = await apiFetch(url);
  if (!resp.ok) {
    throw new Error(`Export failed (HTTP ${resp.status})`);
  }
  const blob = await resp.blob();
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = objUrl;
  a.download = `dataset_${datasetId.slice(0, 8)}_report.${format}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(objUrl);
}

// --- Phase 10: Advanced SOC Operations, Incident Management & Response Simulation ---

export async function bulkUpdateAlertStatus(
  alertIds: string[],
  status: "open" | "investigating" | "resolved" | "false_positive"
): Promise<{ updated: number; status: string }> {
  const resp = await apiFetch(`${API_BASE_URL}/alerts/bulk-status`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ alert_ids: alertIds, status }),
  });
  return parseResponse<{ updated: number; status: string }>(resp);
}

export async function fetchIncidents(params?: {
  q?: string;
  status?: string;
  severity?: string;
  owner?: string;
  page?: number;
  page_size?: number;
}): Promise<PaginatedIncidentsResponse> {
  const qs = new URLSearchParams();
  if (params?.q?.trim()) qs.set("q", params.q.trim());
  if (params?.status) qs.set("status", params.status);
  if (params?.severity) qs.set("severity", params.severity);
  if (params?.owner?.trim()) qs.set("owner", params.owner.trim());
  qs.set("page", String(params?.page ?? 1));
  qs.set("page_size", String(params?.page_size ?? 20));
  const resp = await apiFetch(`${API_BASE_URL}/incidents?${qs.toString()}`);
  return parseResponse<PaginatedIncidentsResponse>(resp);
}

export async function fetchIncidentDetail(incidentId: string): Promise<IncidentCaseDetail> {
  const resp = await apiFetch(`${API_BASE_URL}/incidents/${encodeURIComponent(incidentId)}`);
  return parseResponse<IncidentCaseDetail>(resp);
}

export async function createIncident(payload: {
  title: string;
  description?: string;
  category?: string;
  severity: IncidentSeverity;
  owner_username?: string;
  mitre_technique_ids?: string[];
  tags?: string[];
  data_origin?: "operational" | "synthetic" | "public_benchmark";
}): Promise<IncidentCaseDetail> {
  const resp = await apiFetch(`${API_BASE_URL}/incidents`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseResponse<IncidentCaseDetail>(resp);
}

export async function promoteCorrelatedIncident(correlatedId: string): Promise<IncidentCaseDetail> {
  const resp = await apiFetch(
    `${API_BASE_URL}/incidents/from-correlation/${encodeURIComponent(correlatedId)}`,
    { method: "POST" }
  );
  return parseResponse<IncidentCaseDetail>(resp);
}

export async function updateIncident(
  incidentId: string,
  payload: {
    status?: IncidentStatus;
    severity?: IncidentSeverity;
    category?: string;
    owner_username?: string;
    resolution_notes?: string;
    tags?: string[];
  }
): Promise<IncidentCaseDetail> {
  const resp = await apiFetch(`${API_BASE_URL}/incidents/${encodeURIComponent(incidentId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseResponse<IncidentCaseDetail>(resp);
}

export async function addIncidentNote(
  incidentId: string,
  content: string,
  activityType: "note" | "comment" = "note"
): Promise<IncidentCaseDetail> {
  const resp = await apiFetch(
    `${API_BASE_URL}/incidents/${encodeURIComponent(incidentId)}/notes`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ activity_type: activityType, content }),
    }
  );
  return parseResponse<IncidentCaseDetail>(resp);
}

export async function addIncidentEvidence(
  incidentId: string,
  payload: { label: string; value: string; source?: string }
): Promise<IncidentCaseDetail> {
  const resp = await apiFetch(
    `${API_BASE_URL}/incidents/${encodeURIComponent(incidentId)}/evidence`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }
  );
  return parseResponse<IncidentCaseDetail>(resp);
}

export async function aiSummarizeIncident(incidentId: string): Promise<IncidentCaseDetail> {
  const resp = await apiFetch(
    `${API_BASE_URL}/incidents/${encodeURIComponent(incidentId)}/ai-summarize`,
    { method: "POST" }
  );
  return parseResponse<IncidentCaseDetail>(resp);
}

export async function requestSimulatedAction(
  incidentId: string,
  payload: { action_type: SimulatedActionType; target: string; reason?: string }
): Promise<ResponseAction> {
  const resp = await apiFetch(
    `${API_BASE_URL}/incidents/${encodeURIComponent(incidentId)}/response-actions`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }
  );
  return parseResponse<ResponseAction>(resp);
}

export async function decideSimulatedAction(
  incidentId: string,
  actionId: string,
  decision: "approve" | "reject",
  note = ""
): Promise<ResponseAction> {
  const resp = await apiFetch(
    `${API_BASE_URL}/incidents/${encodeURIComponent(incidentId)}/response-actions/${encodeURIComponent(actionId)}/decision`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision, note }),
    }
  );
  return parseResponse<ResponseAction>(resp);
}

export async function downloadIncidentReport(
  incidentId: string,
  format: "json" | "csv"
): Promise<void> {
  const resp = await apiFetch(
    `${API_BASE_URL}/incidents/${encodeURIComponent(incidentId)}/export?format=${format}`
  );
  if (!resp.ok) throw new Error(`Incident export failed (HTTP ${resp.status})`);
  const blob = await resp.blob();
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = objUrl;
  a.download = `incident_${incidentId.slice(0, 8)}.${format}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(objUrl);
}

export async function fetchIntegrationsHealth(): Promise<IntegrationHealthItem[]> {
  const resp = await apiFetch(`${API_BASE_URL}/operations/integrations`);
  return parseResponse<IntegrationHealthItem[]>(resp);
}

export async function fetchPlatformSettings(): Promise<PlatformSettingsResponse> {
  const resp = await apiFetch(`${API_BASE_URL}/operations/settings`);
  return parseResponse<PlatformSettingsResponse>(resp);
}

export async function fetchSocReportSummary(): Promise<SocReportSummary> {
  const resp = await apiFetch(`${API_BASE_URL}/operations/reports/summary`);
  return parseResponse<SocReportSummary>(resp);
}

export async function downloadSocReport(format: "json" | "csv"): Promise<void> {
  const resp = await apiFetch(`${API_BASE_URL}/operations/reports/export?format=${format}`);
  if (!resp.ok) throw new Error(`SOC report export failed (HTTP ${resp.status})`);
  const blob = await resp.blob();
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = objUrl;
  a.download = `safe_with_me_soc_report.${format}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(objUrl);
}
