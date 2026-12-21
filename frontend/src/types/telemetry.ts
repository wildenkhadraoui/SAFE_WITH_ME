export type SeverityLevel = "info" | "low" | "medium" | "high" | "critical";
export type DataOrigin = "real" | "synthetic" | "lab_demo";

export interface SecurityEventSummary {
  id: string;
  event_hash: string;
  agent_id: string | null;
  timestamp: string;
  ingested_at: string;
  source_system: string;
  hostname: string | null;
  source_ip: string | null;
  destination_ip: string | null;
  source_port: number | null;
  destination_port: number | null;
  protocol: string | null;
  username: string | null;
  process_name: string | null;
  process_id: number | null;
  event_category: string;
  description: string;
  severity: SeverityLevel | string;
  severity_score: number;
  rule_id: string | null;
  mitre_info: Record<string, unknown>;
  event_metadata: Record<string, unknown>;
  data_origin: DataOrigin | string;
  is_synthetic: boolean;
}

export interface SecurityEventDetail extends SecurityEventSummary {
  raw_event: Record<string, unknown>;
}

export interface PaginatedEventsResponse {
  items: SecurityEventSummary[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface EventStatsResponse {
  total_events: number;
  real_events: number;
  synthetic_events: number;
  lab_demo_events: number;
  by_severity: Record<string, number>;
  by_source: Record<string, number>;
  by_category: Record<string, number>;
}

export interface IngestionResult {
  source_system: string;
  data_origin: DataOrigin;
  received: number;
  ingested: number;
  duplicates_skipped: number;
  rejected: number;
  errors: string[];
  event_ids: string[];
}

export interface EventQueryParams {
  q?: string;
  source_system?: string;
  severity?: string;
  data_origin?: string;
  sort_by?: "timestamp" | "severity_score" | "ingested_at" | "source_system";
  sort_order?: "asc" | "desc";
  page?: number;
  page_size?: number;
}
