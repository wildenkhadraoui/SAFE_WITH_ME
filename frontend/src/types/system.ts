export interface SafetyGuardrails {
  autonomous_response_enabled: boolean;
  simulation_mode: boolean;
}

export interface ModuleStatus {
  key: string;
  name: string;
  phase: string;
  status: "active" | "configured" | "not_configured" | "planned";
  details: string;
}

export interface IntegrationSummary {
  name: string;
  category: string;
  enabled: boolean;
  configured: boolean;
  status: "active" | "not_configured" | "disabled" | "planned";
}

export interface PlatformMetrics {
  security_events: number;
  real_events?: number;
  synthetic_events?: number;
  active_agents?: number;
  active_alerts: number;
  alerts_critical?: number;
  alerts_high?: number;
  alerts_medium?: number;
  alerts_low?: number;
  open_incidents: number;
  critical_incidents: number;
  iocs_indexed: number;
  rag_documents: number;
}

export interface SystemStatusResponse {
  app_name: string;
  app_full_title: string;
  version: string;
  environment: string;
  current_phase: string;
  database_connected: boolean;
  database_error: string | null;
  safety: SafetyGuardrails;
  metrics: PlatformMetrics;
  modules: ModuleStatus[];
  integrations: IntegrationSummary[];
  ai_experiment_status: "pending" | "running" | "completed" | "no_active_comparison";
  timestamp_utc: string;
}
