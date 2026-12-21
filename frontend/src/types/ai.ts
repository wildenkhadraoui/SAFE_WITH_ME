export interface AIModelInfo {
  name: string;
  size_bytes: number | null;
  parameter_size: string | null;
  quantization_level: string | null;
  family: string | null;
  context_length: number | null;
  format: string | null;
  capabilities: string[];
  modified_at: string | null;
}

export interface AIHealthResponse {
  ai_enabled: boolean;
  reachable: boolean;
  runtime: "ollama";
  base_url: string;
  configured_model: string;
  model_available: boolean;
  status: "ready" | "disabled" | "unavailable" | "timeout" | "model_missing";
  message: string;
  autonomous_actions_allowed: boolean;
  active_model_info: AIModelInfo | null;
  models: AIModelInfo[];
}

export interface StructuredAIOutput {
  summary: string;
  observed_evidence: string[];
  retrieved_knowledge?: string[];
  ai_interpretation: string;
  uncertainty: string[];
  suggested_next_steps: string[];
  confidence_note: string;
  human_review_required: boolean;
}

export interface AIAnalysisResponse {
  conversation_id: string;
  message_id: string;
  context_type: string;
  context_id: string | null;
  model_name: string;
  fallback_used: boolean;
  parsed_json: boolean;
  latency_ms: number | null;
  response: StructuredAIOutput;
  observed_evidence_raw: Record<string, unknown> | null;
  citations?: Array<Record<string, unknown>>;
  created_at: string;
}

export interface AIMessageItem {
  id: string;
  role: "user" | "assistant" | string;
  content: string;
  structured_response: StructuredAIOutput | null;
  observed_evidence: Record<string, unknown> | null;
  model_name: string | null;
  fallback_used: boolean;
  latency_ms: number | null;
  created_at: string;
}

export interface AIConversationSummary {
  id: string;
  title: string;
  context_type: string;
  context_id: string | null;
  model_name: string;
  created_at: string;
  updated_at: string;
}

export interface AIConversationDetail extends AIConversationSummary {
  messages: AIMessageItem[];
}
