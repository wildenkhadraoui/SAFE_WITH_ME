export interface DetectionRule {
  id: string;
  rule_key: string;
  name: string;
  description: string;
  enabled: boolean;
  severity: string;
  category: string;
  required_fields: string[];
  conditions: Record<string, unknown>;
  mitre_technique_ids: string[];
  false_positive_notes: string;
  confidence: number;
  created_at: string;
  updated_at: string;
}

export interface RunDetectionResponse {
  rules_evaluated: number;
  events_scanned: number;
  alerts_created: number;
  duplicates_skipped: number;
  alert_ids: string[];
}

export interface RiskBreakdown {
  formula: string;
  weights: Record<string, number>;
  factors: Record<string, number>;
  contributions: Record<string, number>;
  repetition_bonus: number;
  asset_criticality_defaulted: boolean;
  threat_intel_hits: number;
  final_score: number;
  risk_tier: string;
  experimental_notice: string;
}

export interface MitreMappingRef {
  technique_id: string;
  name: string;
  tactic: string;
  url: string;
  evidence: string;
  mapping_source: string;
}

export interface AlertItem {
  id: string;
  alert_hash: string;
  rule_id: string | null;
  rule_key: string;
  title: string;
  description: string;
  explanation: string;
  severity: string;
  severity_score: number;
  confidence: number;
  status: string;
  hostname: string | null;
  source_ip: string | null;
  destination_ip: string | null;
  username: string | null;
  event_count: number;
  first_seen_at: string;
  last_seen_at: string;
  mitre_mappings: MitreMappingRef[];
  evidence: Record<string, unknown>;
  event_ids: string[];
  risk_score: number;
  risk_breakdown: RiskBreakdown;
  data_origin: string;
  is_synthetic: boolean;
}

export interface PaginatedAlertsResponse {
  items: AlertItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface CorrelatedIncident {
  id: string;
  correlation_hash: string;
  title: string;
  severity: string;
  risk_score: number;
  risk_breakdown: RiskBreakdown;
  confidence: number;
  status: string;
  affected_hosts: string[];
  related_ips: string[];
  related_users: string[];
  alert_ids: string[];
  event_ids: string[];
  timeline: Array<Record<string, unknown>>;
  shared_indicators: string[];
  correlation_reason: string;
  window_minutes: number;
  first_seen_at: string;
  last_seen_at: string;
  data_origin: string;
  is_synthetic: boolean;
}

export interface PaginatedCorrelatedResponse {
  items: CorrelatedIncident[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface RunCorrelationResponse {
  alerts_analyzed: number;
  incidents_created: number;
  duplicates_skipped: number;
  window_minutes: number;
}

export interface RiskSummaryResponse {
  formula: string;
  weights: Record<string, number>;
  experimental_notice: string;
  total_alerts_scored: number;
  total_correlated_scored: number;
  avg_alert_risk: number;
  max_alert_risk: number;
  avg_incident_risk: number;
  distribution: Record<string, number>;
  top_risk_alerts: Array<{
    id: string;
    title: string;
    severity: string;
    risk_score: number;
    risk_breakdown: RiskBreakdown;
    is_synthetic: boolean;
  }>;
}

export interface MitreTechniqueSummary {
  technique_id: string;
  name: string;
  tactic: string;
  description: string;
  url: string;
  data_source: string;
  mapped_rules: string[];
  alert_count: number;
  sample_evidence: string[];
}

export interface ThreatIndicator {
  id: string;
  indicator_type: "ip" | "domain" | "url" | "hash";
  value: string;
  severity: string;
  confidence: number;
  threat_label: string;
  source: string;
  description: string;
  tags: string[];
  is_synthetic: boolean;
  enrichment_cache: Record<string, unknown>;
  first_seen_at: string;
  last_seen_at: string;
}

export interface PaginatedIndicatorsResponse {
  items: ThreatIndicator[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ThreatIntelProvider {
  provider: string;
  name: string;
  configured: boolean;
  optional: boolean;
  status: string;
  notes: string;
}
