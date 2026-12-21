export type IncidentStatus =
  | "new"
  | "open"
  | "investigating"
  | "contained"
  | "resolved"
  | "closed";

export type IncidentSeverity = "info" | "low" | "medium" | "high" | "critical";

export type SimulatedActionType =
  | "isolate_account"
  | "contain_host"
  | "block_ip"
  | "preserve_evidence"
  | "escalate";

export interface IncidentActivity {
  id: string;
  incident_id: string;
  activity_type: string;
  source_type: "system" | "analyst" | "ai" | string;
  actor: string;
  summary: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface ResponseAction {
  id: string;
  incident_id: string;
  action_type: SimulatedActionType | string;
  target: string;
  reason: string;
  status: "pending_approval" | "approved_simulated" | "rejected" | string;
  is_simulated: boolean;
  execution_mode: string;
  requested_by: string;
  approved_by: string | null;
  approved_at: string | null;
  simulated_result: string;
  created_at: string;
}

export interface IncidentEvidenceItem {
  label: string;
  value: string;
  source: string;
  added_by: string;
  added_at: string;
}

export interface IncidentCaseSummary {
  id: string;
  title: string;
  description: string;
  category: string;
  severity: IncidentSeverity | string;
  status: IncidentStatus | string;
  owner_username: string | null;
  created_by: string;
  correlated_incident_id: string | null;
  alert_ids: string[];
  event_ids: string[];
  mitre_technique_ids: string[];
  tags: string[];
  data_origin: string;
  closed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface IncidentCaseDetail extends IncidentCaseSummary {
  evidence_items: IncidentEvidenceItem[];
  ai_summary: Record<string, unknown> | null;
  resolution_notes: string;
  activities: IncidentActivity[];
  response_actions: ResponseAction[];
}

export interface PaginatedIncidentsResponse {
  items: IncidentCaseSummary[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface IntegrationHealthItem {
  name: string;
  category: string;
  configured: boolean;
  enabled: boolean;
  status: string;
  healthy: boolean;
  endpoint: string | null;
  last_error: string | null;
  ingested_events?: number;
}

export interface PlatformSettingsResponse {
  profile: {
    id: string;
    username: string;
    email: string;
    full_name: string;
    role: string;
    role_label: string;
    permissions: string[];
  };
  health: {
    database_connected: boolean;
    database_error: string | null;
    current_phase: string;
    environment: string;
  };
  ai_config: {
    ai_enabled: boolean;
    base_model_name: string;
    ollama_base_url: string;
    ollama_max_tokens: number;
    ollama_num_ctx: number;
  };
  rag_config: {
    rag_enabled: boolean;
    embedding_model_name: string;
    embedding_device: string;
    rag_hybrid_alpha: number;
    rag_top_k: number;
  };
  security_config: {
    autonomous_response_enabled: boolean;
    response_simulation_mode: boolean;
    session_ttl_minutes: number | null;
    login_rate_limit: string;
    account_lockout: string;
  };
}

export interface SocReportSummary {
  events_total: number;
  alerts_total: number;
  alerts_by_severity: Record<string, number>;
  rules_enabled: number;
  correlated_incidents_total: number;
  managed_incidents_total: number;
  managed_incidents_by_status: Record<string, number>;
  simulated_actions_total: number;
  iocs_total: number;
  rag_documents_total: number;
  datasets_total: number;
}
