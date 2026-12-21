export type DatasetSourceKind = "public_benchmark" | "synthetic" | "operational";
export type DatasetVerificationStatus = "VERIFIED" | "PARTIALLY_VERIFIED" | "UNVERIFIED";

export interface CatalogDatasetItem {
  name: string;
  version: string;
  source_kind: DatasetSourceKind;
  huggingface_repo_id: string | null;
  huggingface_revision: string | null;
  hf_filename: string | null;
  original_publisher: string;
  original_url: string | null;
  license_name: string;
  verification_status: DatasetVerificationStatus;
  file_format: string;
  notes: string;
}

export interface DatasetSummary {
  id: string;
  name: string;
  version: string;
  source_kind: DatasetSourceKind | string;
  huggingface_repo_id: string | null;
  huggingface_revision: string | null;
  original_publisher: string;
  original_url: string | null;
  license_name: string;
  verification_status: DatasetVerificationStatus | string;
  import_status: string;
  validation_status: string;
  file_format: string;
  filename: string | null;
  file_sha256: string | null;
  file_size_bytes: number;
  record_count: number;
  valid_record_count: number;
  rejected_record_count: number;
  duplicate_record_count: number;
  imported_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface DatasetQualityReport {
  total_stored_records: number;
  normalized_label_distribution: Record<string, number>;
  original_label_distribution: Record<string, number>;
  label_source_distribution: Record<string, number>;
  split_distribution: Record<string, number>;
  timestamp_coverage: {
    present: number;
    missing: number;
    min: string | null;
    max: string | null;
  };
  missing_core_fields: Record<string, { missing: number; pct_missing: number }>;
  duplicate_count_at_import: number;
  rejected_count_at_import: number;
  numeric_feature_summary: Record<
    string,
    { count: number; min: number; max: number; mean: number }
  >;
  warnings: string[];
}

export interface DatasetDetail extends DatasetSummary {
  feature_schema: string[];
  label_taxonomy: Record<string, string>;
  import_report: {
    total_records_seen?: number;
    truncated_to_max_records?: boolean;
    max_records_cap?: number;
    imported_records?: number;
    duplicate_records?: number;
    rejected_records?: number;
    missing_field_counts?: Record<string, number>;
    validation_errors?: string[];
    file_sha256?: string;
  };
  quality_report: DatasetQualityReport | Record<string, never>;
  split_metadata: {
    strategy?: string;
    seed?: number;
    ratios?: { train: number; validation: number; test: number };
    counts?: { train: number; validation: number; test: number };
    cross_split_duplicate_hashes?: number;
  };
  notes: string;
}

export interface PaginatedDatasetsResponse {
  items: DatasetSummary[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface PerRuleEvaluationResult {
  rule_key: string;
  name: string;
  severity: string;
  status?: "APPLICABLE" | "NOT_APPLICABLE";
  applicability_reason?: string;
  tp: number;
  fp: number;
  tn: number;
  fn: number;
  precision: number | null;
  recall: number | null;
  f1_score: number | null;
  accuracy: number | null;
  false_positive_rate: number | null;
}

export interface DatasetEvaluationResponse {
  id: string;
  dataset_id: string;
  split_evaluated: string;
  is_primary_eligible: boolean;
  records_evaluated: number;
  excluded_unknown_labels: number;
  precision: number | null;
  recall: number | null;
  f1_score: number | null;
  accuracy: number | null;
  false_positive_rate: number | null;
  confusion_matrix: { tp: number; fp: number; tn: number; fn: number };
  per_rule_results: PerRuleEvaluationResult[];
  limitations: string[];
  created_at: string;
}

export interface DatasetImportResponse {
  dataset: DatasetDetail;
  import_report: Record<string, unknown>;
}
