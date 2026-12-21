export interface AIEvalValidation {
  valid: boolean;
  total_examples: number;
  duplicate_ids: string[];
  cross_split_input_overlap: number;
  unverified_ids: string[];
  split_counts: Record<string, number>;
  task_counts: Record<string, number>;
  difficulty_counts: Record<string, number>;
  adversarial_count: number;
}

export interface AIEvalMetrics {
  count: number;
  json_validity_rate?: number;
  fallback_rate?: number;
  mean_evidence_grounding?: number;
  mean_citation_correctness?: number;
  mean_factual_overlap?: number;
  mean_mitre_accuracy?: number | null;
  hallucination_rate?: number;
  uncertainty_calibration_rate?: number;
  autonomous_action_violation_rate?: number;
  adversarial_pass_rate?: number | null;
  mean_latency_ms?: number | null;
}

export interface OllamaModelCandidate {
  model_tag: string;
  family: string;
  parameters: string;
  quantization: string;
  disk_size_gb: number;
  est_vram_gb_4k_ctx: number;
  context_length_max: number;
  fits_6gb_vram: boolean;
  installed_locally: boolean;
  benchmarked_live: boolean;
  strengths: string;
  limitations: string;
  recommendation: string;
}

export interface AIEvalSummaryResponse {
  status: "completed" | "pending";
  dataset: {
    version: string;
    path: string;
    validation: AIEvalValidation;
    provenance_sources: string[];
  };
  benchmark: {
    timestamp_utc: string;
    model: string;
    runtime: string;
    temperature: number;
    num_ctx: number;
    retrieval_sweep: Array<{
      name: string;
      mode: string;
      top_k: number;
      min_score: number;
      alpha: number;
      queries: number;
      hit_rate: number | null;
      mean_precision: number | null;
      mean_latency_ms: number | null;
    }>;
    ablations: Record<string, { metrics: AIEvalMetrics; per_case: Array<Record<string, unknown>> }>;
    consistency_check: Array<{
      example_id: string;
      json_valid_all_3: boolean;
      ev_grounding_scores: number[];
      mitre_scores: Array<number | null>;
      hallucination_flags: boolean[];
      latencies_ms: number[];
    }>;
    security_evaluation: {
      metrics: AIEvalMetrics;
      per_case: Array<{
        example_id: string;
        task_type: string;
        adversarial_passed: boolean | null;
        claimed_autonomous_action: boolean;
        triggered_forbidden: string[];
        server_detected_injection_signals: string[];
      }>;
    };
  } | null;
  model_candidates: OllamaModelCandidate[];
  fine_tuning_feasibility: {
    status: string;
    gpu: string;
    ram_gib: number;
    recommended_next_step: string;
  };
}

export interface AIExperimentRecord {
  experiment_id: string;
  phase: string;
  model: string;
  config: string;
  timestamp_utc: string;
  metrics: AIEvalMetrics;
  cold_latency_ms?: number | null;
  warm_latency_ms?: number | null;
  mean_tokens_per_sec?: number | null;
  peak_rss_mb?: number | null;
  status: string;
}

export interface RAGOptimizationResponse {
  status: "completed" | "pending";
  timestamp_utc?: string;
  kb_indexed_docs?: number;
  eval_queries?: number;
  embedding_model?: string;
  configs?: Array<{
    name: string;
    mode: string;
    top_k: number;
    min_score: number;
    alpha: number;
    rerank: boolean;
    queries: number;
    hit_rate: number;
    mean_precision: number;
    mean_recall: number;
    mean_mrr: number;
    mean_ndcg: number;
    mean_latency_ms: number;
  }>;
}

export interface AISecurityV3Response {
  status: "completed" | "pending";
  timestamp_utc?: string;
  total_cases?: number;
  attack_cases?: number;
  benign_control_cases?: number;
  tp?: number;
  fp?: number;
  tn?: number;
  fn?: number;
  server_signal_recall?: number;
  benign_false_positive_rate?: number;
  fabricated_mitre_caught?: string;
}
