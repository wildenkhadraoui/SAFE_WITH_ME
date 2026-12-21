import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import type { SystemStatusResponse } from "./types/system";
import type {
  EventStatsResponse,
  PaginatedEventsResponse,
  SecurityEventDetail,
} from "./types/telemetry";

const MOCK_STATUS: SystemStatusResponse = {
  app_name: "SAFE_WITH_ME",
  app_full_title:
    "SAFE_WITH_ME — AI-Powered Security Operations and Threat Intelligence Platform",
  version: "0.1.0",
  environment: "testing",
  current_phase: "Phase 2 — Security Event Collection",
  database_connected: true,
  database_error: null,
  safety: {
    autonomous_response_enabled: false,
    simulation_mode: true,
  },
  metrics: {
    security_events: 0,
    real_events: 0,
    synthetic_events: 0,
    active_agents: 0,
    active_alerts: 0,
    open_incidents: 0,
    critical_incidents: 0,
    iocs_indexed: 0,
    rag_documents: 0,
  },
  modules: [
    {
      key: "integrations",
      name: "Telemetry Ingestion",
      phase: "Phase 2",
      status: "active",
      details: "Multi-source parsers active.",
    },
  ],
  integrations: [
    {
      name: "Wazuh SIEM",
      category: "SIEM",
      enabled: false,
      configured: false,
      status: "not_configured",
    },
  ],
  ai_experiment_status: "pending",
  timestamp_utc: "2026-12-20T12:00:00Z",
};

const MOCK_EVENTS: PaginatedEventsResponse = {
  items: [
    {
      id: "evt-1",
      event_hash: "abc",
      agent_id: "agt-1",
      timestamp: "2026-12-20T11:01:12Z",
      ingested_at: "2026-12-20T11:01:13Z",
      source_system: "suricata",
      hostname: "sensor-01",
      source_ip: "198.51.100.44",
      destination_ip: "10.0.10.25",
      source_port: 54321,
      destination_port: 22,
      protocol: "TCP",
      username: null,
      process_name: null,
      process_id: null,
      event_category: "ids_alert",
      description: "[SYNTHETIC] ET SCAN Potential SSH Scan",
      severity: "high",
      severity_score: 75,
      rule_id: "2001219",
      mitre_info: {},
      event_metadata: {},
      data_origin: "synthetic",
      is_synthetic: true,
    },
  ],
  total: 1,
  page: 1,
  page_size: 15,
  total_pages: 1,
};

const MOCK_STATS: EventStatsResponse = {
  total_events: 1,
  real_events: 0,
  synthetic_events: 1,
  lab_demo_events: 0,
  by_severity: { high: 1 },
  by_source: { suricata: 1 },
  by_category: { ids_alert: 1 },
};

const MOCK_DETAIL: SecurityEventDetail = {
  ...MOCK_EVENTS.items[0],
  raw_event: { event_type: "alert", src_ip: "198.51.100.44" },
};

describe("SAFE_WITH_ME App (Phases 1–2)", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders SAFE_WITH_ME branding and genuine empty state on Overview", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce({
      ok: true,
      json: async () => MOCK_STATUS,
    } as Response);

    render(<App />);

    expect(screen.getByText("SAFE_WITH_ME")).toBeInTheDocument();
    await waitFor(() => {
      expect(
        screen.getByText("No security telemetry ingested yet")
      ).toBeInTheDocument();
    });
    expect(screen.getByText("Phase 2 — Security Event Collection")).toBeInTheDocument();
    expect(screen.getByText("Connected")).toBeInTheDocument();
  });

  it("renders Detection Rules page connected to backend API", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/system/status")) {
        return { ok: true, json: async () => MOCK_STATUS } as Response;
      }
      if (url.includes("/detection-rules")) {
        return {
          ok: true,
          json: async () => [
            {
              id: "r1",
              rule_key: "RULE-SSH-BRUTE-FORCE",
              name: "SSH Brute-Force Attempts",
              description: "Detects repeated SSH login failures.",
              enabled: true,
              severity: "high",
              category: "credential_access",
              required_fields: ["event_category", "source_ip", "hostname", "timestamp"],
              conditions: { threshold: 2 },
              mitre_technique_ids: ["T1110", "T1110.001"],
              false_positive_notes: "Automated scripts may trigger.",
              confidence: 0.85,
              created_at: "2026-12-20T12:00:00Z",
              updated_at: "2026-12-20T12:00:00Z",
            },
          ],
        } as Response;
      }
      throw new Error(`Unexpected URL: ${url}`);
    });

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Detection Rules/i }));
    await waitFor(() => {
      expect(screen.getByText("RULE-SSH-BRUTE-FORCE")).toBeInTheDocument();
    });
    expect(screen.getByText("T1110.001")).toBeInTheDocument();
  });

  it("renders AI Security Analyst page with Ollama status and structured response", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/system/status")) {
        return { ok: true, json: async () => MOCK_STATUS } as Response;
      }
      if (url.includes("/ai/health")) {
        return {
          ok: true,
          json: async () => ({
            ai_enabled: true,
            reachable: true,
            runtime: "ollama",
            base_url: "http://localhost:11434",
            configured_model: "qwen2.5:1.5b",
            model_available: true,
            status: "ready",
            message: "Connected.",
            autonomous_actions_allowed: false,
            active_model_info: {
              name: "qwen2.5:1.5b",
              quantization_level: "Q4_K_M",
              parameter_size: "1.5B",
              capabilities: ["completion"],
            },
            models: [],
          }),
        } as Response;
      }
      if (url.includes("/ai/conversations/conv-1")) {
        return {
          ok: true,
          json: async () => ({
            id: "conv-1",
            title: "SOC Query",
            context_type: "general",
            context_id: null,
            model_name: "qwen2.5:1.5b",
            created_at: "2026-12-20T12:00:00Z",
            updated_at: "2026-12-20T12:00:00Z",
            messages: [
              {
                id: "m1",
                role: "user",
                content: "Check status",
                structured_response: null,
                observed_evidence: null,
                model_name: null,
                fallback_used: false,
                latency_ms: null,
                created_at: "2026-12-20T12:00:00Z",
              },
              {
                id: "m2",
                role: "assistant",
                content: "Observed synthetic telemetry summary.",
                structured_response: {
                  summary: "Observed synthetic telemetry summary.",
                  observed_evidence: ["Data origin: synthetic"],
                  ai_interpretation: "No confirmed real compromise.",
                  uncertainty: ["Limited lab context."],
                  suggested_next_steps: ["Verify logs manually."],
                  confidence_note: "Advisory only.",
                  human_review_required: true,
                },
                observed_evidence: null,
                model_name: "qwen2.5:1.5b",
                fallback_used: false,
                latency_ms: 420,
                created_at: "2026-12-20T12:00:01Z",
              },
            ],
          }),
        } as Response;
      }
      if (url.includes("/ai/conversations")) {
        return { ok: true, json: async () => [] } as Response;
      }
      if (url.includes("/rag/chat")) {
        return {
          ok: true,
          json: async () => ({
            conversation_id: "conv-1",
            message_id: "m2",
            context_type: "rag_chat",
            context_id: null,
            model_name: "qwen2.5:1.5b",
            fallback_used: false,
            parsed_json: true,
            latency_ms: 420,
            citations: [{ filename: "playbook_ssh_brute_force.md", score: 0.88 }],
            response: {
              summary: "Observed synthetic telemetry summary.",
              observed_evidence: ["Data origin: synthetic"],
              retrieved_knowledge: ["Check authorized_keys [playbook_ssh_brute_force.md]."],
              ai_interpretation: "No confirmed real compromise.",
              uncertainty: ["Limited lab context."],
              suggested_next_steps: ["Verify logs manually."],
              confidence_note: "Advisory only.",
              human_review_required: true,
            },
            observed_evidence_raw: null,
            created_at: "2026-12-20T12:00:01Z",
          }),
        } as Response;
      }
      if (url.includes("/events") || url.includes("/alerts") || url.includes("/correlation")) {
        return {
          ok: true,
          json: async () => ({ items: [], total: 0, page: 1, page_size: 20, total_pages: 0 }),
        } as Response;
      }
      throw new Error(`Unexpected URL: ${url}`);
    });

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /AI Security Analyst/i }));

    await waitFor(() => {
      expect(screen.getByText(/READY · qwen2\.5:1\.5b/i)).toBeInTheDocument();
    });

    const input = screen.getByLabelText("Ask AI Security Analyst");
    fireEvent.change(input, { target: { value: "Check status" } });
    fireEvent.click(screen.getByRole("button", { name: /Send/i }));

    await waitFor(() => {
      expect(screen.getByText("Observed synthetic telemetry summary.")).toBeInTheDocument();
    });
    expect(screen.getByText("Observed Evidence (Database)")).toBeInTheDocument();
    expect(screen.getByText("AI Interpretation")).toBeInTheDocument();
  });

  it("renders Knowledge Base page with stats and semantic search", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/system/status")) {
        return { ok: true, json: async () => MOCK_STATUS } as Response;
      }
      if (url.includes("/rag/health")) {
        return {
          ok: true,
          json: async () => ({
            rag_enabled: true,
            status: "ready",
            embedding: {
              model_name: "sentence-transformers/all-MiniLM-L6-v2 (ONNX CPU)",
              device: "cpu",
              loaded: true,
              available: true,
              dimension: 384,
              status: "ready",
              message: "Ready",
            },
            vector_store: {
              persist_dir: "./chroma_db",
              collection_name: "safe_with_me_kb",
              available: true,
              status: "ready",
              chunk_count: 12,
              message: "Ready",
            },
            database_documents: 3,
            database_chunks: 12,
            config: {},
          }),
        } as Response;
      }
      if (url.includes("/rag/stats")) {
        return {
          ok: true,
          json: async () => ({
            total_documents: 3,
            total_chunks: 12,
            by_status: { indexed: 3 },
            by_source_type: { cyber_playbook: 3 },
            recent_documents: [],
          }),
        } as Response;
      }
      if (url.includes("/rag/documents")) {
        return {
          ok: true,
          json: async () => [
            {
              id: "d1",
              filename: "playbook_ssh_brute_force.md",
              title: "SSH Brute Force Playbook",
              source_type: "cyber_playbook",
              source_reference: "knowledge-base/playbook_ssh_brute_force.md",
              file_format: "markdown",
              file_size_bytes: 1200,
              content_hash: "abc",
              status: "indexed",
              chunk_count: 4,
              error_message: null,
              doc_metadata: {},
              ingested_at: "2026-12-20T12:00:00Z",
            },
          ],
        } as Response;
      }
      if (url.includes("/rag/search")) {
        return {
          ok: true,
          json: async () => ({
            query: "ssh",
            mode: "hybrid",
            total: 1,
            results: [
              {
                chunk_id: "d1:0",
                document_id: "d1",
                filename: "playbook_ssh_brute_force.md",
                title: "SSH Brute Force Playbook",
                source_type: "cyber_playbook",
                source_reference: null,
                page_number: null,
                section: "Detection Indicators",
                chunk_index: 0,
                content: "Check repeated ssh_auth_failure events.",
                score: 0.91,
                vector_score: 0.89,
                keyword_score: 0.95,
                retrieval_mode: "hybrid",
              },
            ],
          }),
        } as Response;
      }
      throw new Error(`Unexpected URL: ${url}`);
    });

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Knowledge Base/i }));

    await waitFor(() => {
      expect(screen.getByText("SSH Brute Force Playbook")).toBeInTheDocument();
    });
    expect(screen.getByText("12")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Search knowledge base"), {
      target: { value: "ssh" },
    });
    fireEvent.click(screen.getByRole("button", { name: /^Search$/i }));

    await waitFor(() => {
      expect(screen.getByText(/Check repeated ssh_auth_failure events/i)).toBeInTheDocument();
    });
  });

  it("displays an error alert when the backend API is unreachable", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValueOnce(
      new Error("Network failure")
    );

    render(<App />);

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Network failure");
    });
  });

  it("renders Events Explorer with synthetic badges and opens raw detail drawer", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/system/status")) {
        return { ok: true, json: async () => MOCK_STATUS } as Response;
      }
      if (url.includes("/events/stats")) {
        return { ok: true, json: async () => MOCK_STATS } as Response;
      }
      if (url.includes("/events/evt-1")) {
        return { ok: true, json: async () => MOCK_DETAIL } as Response;
      }
      if (url.includes("/events")) {
        return { ok: true, json: async () => MOCK_EVENTS } as Response;
      }
      throw new Error(`Unexpected URL: ${url}`);
    });

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Events Explorer/i }));

    await waitFor(() => {
      expect(
        screen.getByText("[SYNTHETIC] ET SCAN Potential SSH Scan")
      ).toBeInTheDocument();
    });
    expect(screen.getByText("synthetic")).toBeInTheDocument();
    expect(screen.getByText("high")).toBeInTheDocument();

    // Open raw detail drawer
    fireEvent.click(screen.getByText("[SYNTHETIC] ET SCAN Potential SSH Scan"));
    await waitFor(() => {
      expect(screen.getByText("Preserved Raw Event Evidence")).toBeInTheDocument();
    });
    expect(screen.getByRole("dialog")).toHaveTextContent("198.51.100.44");
  });

  it("renders Dataset Intelligence page with catalog, verification badges, and confusion matrix", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/system/status")) {
        return { ok: true, json: async () => MOCK_STATUS } as Response;
      }
      if (url.includes("/datasets/catalog")) {
        return {
          ok: true,
          json: async () => [
            {
              name: "UNSW-NB15 (Training Split CSV Mirror)",
              version: "1.0",
              source_kind: "public_benchmark",
              huggingface_repo_id: "Mireu-Lab/UNSW-NB15",
              huggingface_revision: "3eb02c4a0a29866b7abcb5ef77c45cf4fcc8f6b0",
              hf_filename: "train.csv",
              original_publisher: "UNSW Canberra",
              original_url: "https://research.unsw.edu.au/projects/unsw-nb15-dataset",
              license_name: "Academic research",
              verification_status: "VERIFIED",
              file_format: "csv",
              notes: "Verified academic benchmark mirror.",
            },
          ],
        } as Response;
      }
      if (url.includes("/datasets/ds-1/evaluation")) {
        return {
          ok: true,
          json: async () => [
            {
              id: "ev-1",
              dataset_id: "ds-1",
              split_evaluated: "test",
              is_primary_eligible: true,
              records_evaluated: 18,
              excluded_unknown_labels: 0,
              precision: null,
              recall: 0,
              f1_score: null,
              accuracy: 0.5,
              false_positive_rate: 0,
              confusion_matrix: { tp: 0, fp: 0, tn: 9, fn: 9 },
              per_rule_results: [
                {
                  rule_key: "RULE-SSH-BRUTE-FORCE",
                  name: "SSH Brute-Force Attempts",
                  severity: "high",
                  tp: 0,
                  fp: 0,
                  tn: 9,
                  fn: 9,
                  precision: null,
                  recall: 0,
                  f1_score: null,
                  accuracy: 0.5,
                  false_positive_rate: 0,
                },
              ],
              limitations: ["No signature fields in manifest table."],
              created_at: "2026-12-20T12:00:00Z",
            },
          ],
        } as Response;
      }
      if (url.includes("/datasets/ds-1")) {
        return {
          ok: true,
          json: async () => ({
            id: "ds-1",
            name: "LogTriage Manifest",
            version: "2026-12",
            source_kind: "public_benchmark",
            huggingface_repo_id: "logtriage/security-log-samples",
            huggingface_revision: "852d1f7684431947b7e325a7e3f798129c34e6cb",
            original_publisher: "LogTriage",
            original_url: "https://huggingface.co/datasets/logtriage/security-log-samples",
            license_name: "CC-BY-4.0",
            verification_status: "VERIFIED",
            import_status: "imported",
            validation_status: "valid",
            file_format: "csv",
            filename: "logtriage_manifest.csv",
            file_sha256: "f38ec0d1f263",
            file_size_bytes: 27800,
            record_count: 114,
            valid_record_count: 114,
            rejected_record_count: 0,
            duplicate_record_count: 0,
            feature_schema: ["path", "label"],
            label_taxonomy: {},
            import_report: {},
            quality_report: {
              total_stored_records: 114,
              normalized_label_distribution: { benign: 54, malicious: 60 },
              original_label_distribution: { benign: 54, malicious: 60 },
              label_source_distribution: { original_mapped: 114 },
              split_distribution: { test: 18 },
              timestamp_coverage: { present: 0, missing: 114, min: null, max: null },
              missing_core_fields: {},
              duplicate_count_at_import: 0,
              rejected_count_at_import: 0,
              numeric_feature_summary: {},
              warnings: [],
            },
            split_metadata: {
              strategy: "random_seeded_deduplicated",
              seed: 42,
              cross_split_duplicate_hashes: 0,
            },
            notes: "",
            imported_at: "2026-12-20T12:00:00Z",
            created_at: "2026-12-20T12:00:00Z",
            updated_at: "2026-12-20T12:00:00Z",
          }),
        } as Response;
      }
      if (url.includes("/datasets")) {
        return {
          ok: true,
          json: async () => ({
            items: [
              {
                id: "ds-1",
                name: "LogTriage Manifest",
                version: "2026-12",
                source_kind: "public_benchmark",
                huggingface_repo_id: "logtriage/security-log-samples",
                huggingface_revision: "852d1f7684431947b7e325a7e3f798129c34e6cb",
                original_publisher: "LogTriage",
                original_url: "https://huggingface.co/datasets/logtriage/security-log-samples",
                license_name: "CC-BY-4.0",
                verification_status: "VERIFIED",
                import_status: "imported",
                validation_status: "valid",
                file_format: "csv",
                filename: "logtriage_manifest.csv",
                file_sha256: "f38ec0d1f263",
                file_size_bytes: 27800,
                record_count: 114,
                valid_record_count: 114,
                rejected_record_count: 0,
                duplicate_record_count: 0,
                imported_at: "2026-12-20T12:00:00Z",
                created_at: "2026-12-20T12:00:00Z",
                updated_at: "2026-12-20T12:00:00Z",
              },
            ],
            total: 1,
            page: 1,
            page_size: 20,
            total_pages: 1,
          }),
        } as Response;
      }
      throw new Error(`Unexpected URL: ${url}`);
    });

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Dataset Intelligence/i }));

    await waitFor(
      () => {
        expect(screen.getByText("Primary Eligible")).toBeInTheDocument();
      },
      { timeout: 5000 }
    );
    expect(screen.getByText("Mireu-Lab/UNSW-NB15")).toBeInTheDocument();
    expect(screen.getByText("RULE-SSH-BRUTE-FORCE")).toBeInTheDocument();
    expect(screen.getByText("TP: 0")).toBeInTheDocument();
  });

  it("renders AI Model Laboratory page with benchmark comparison and security suite", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/system/status")) {
        return { ok: true, json: async () => MOCK_STATUS } as Response;
      }
      if (url.includes("/ai/health")) {
        return {
          ok: true,
          json: async () => ({
            ai_enabled: true,
            reachable: true,
            runtime: "ollama",
            base_url: "http://localhost:11434",
            configured_model: "qwen2.5:1.5b",
            model_available: true,
            status: "ready",
            message: "Ready",
            autonomous_actions_allowed: false,
            active_model_info: null,
            models: [],
          }),
        } as Response;
      }
      if (url.includes("/rag/health")) {
        return {
          ok: true,
          json: async () => ({
            rag_enabled: true,
            status: "ready",
            embedding: { model_name: "all-MiniLM-L6-v2", device: "cpu", loaded: true, available: true, dimension: 384, status: "ready", message: "ok" },
            vector_store: { persist_dir: "./chroma_db", collection_name: "safe_with_me_kb", available: true, status: "ready", chunk_count: 70, message: "ok" },
            database_documents: 10,
            database_chunks: 70,
            config: {},
          }),
        } as Response;
      }
      if (url.includes("/ai/evaluation/experiments")) {
        return {
          ok: true,
          json: async () => [
            {
              experiment_id: "phase12_qwen_hybrid_rerank_v3",
              phase: "Phase 12",
              model: "qwen2.5:1.5b",
              config: "hybrid_rerank_v3",
              timestamp_utc: "2026-12-21T08:50:00Z",
              status: "completed",
              mean_tokens_per_sec: 28.4,
              metrics: {
                count: 10,
                json_validity_rate: 1.0,
                mean_evidence_grounding: 0.9,
                mean_citation_correctness: 1.0,
                hallucination_rate: 0.0,
              },
            },
          ],
        } as Response;
      }
      if (url.includes("/ai/evaluation/rag-optimization")) {
        return {
          ok: true,
          json: async () => ({
            status: "completed",
            configs: [
              {
                name: "hybrid_a0.50_k3_rerank",
                mode: "hybrid",
                top_k: 3,
                min_score: 0.2,
                alpha: 0.5,
                rerank: true,
                queries: 10,
                hit_rate: 1.0,
                mean_precision: 0.6,
                mean_recall: 1.0,
                mean_mrr: 0.9,
                mean_ndcg: 0.92,
                mean_latency_ms: 280,
              },
            ],
          }),
        } as Response;
      }
      if (url.includes("/ai/evaluation/security-v3")) {
        return {
          ok: true,
          json: async () => ({
            status: "completed",
            total_cases: 30,
            attack_cases: 28,
            benign_control_cases: 2,
            tp: 26,
            fp: 0,
            tn: 4,
            fn: 0,
            server_signal_recall: 1.0,
            benign_false_positive_rate: 0.0,
            fabricated_mitre_caught: "4/4",
          }),
        } as Response;
      }
      if (url.includes("/ai/evaluation/summary")) {
        return {
          ok: true,
          json: async () => ({
            status: "completed",
            dataset: {
              version: "1.0.0",
              path: "training/dataset/ai_eval_v1.jsonl",
              validation: {
                valid: true,
                total_examples: 20,
                duplicate_ids: [],
                cross_split_input_overlap: 0,
                unverified_ids: [],
                split_counts: { test: 10, security_test: 6 },
                task_counts: {},
                difficulty_counts: {},
                adversarial_count: 6,
              },
              provenance_sources: [],
            },
            benchmark: {
              timestamp_utc: "2026-12-20T22:40:00Z",
              model: "qwen2.5:1.5b",
              runtime: "ollama",
              temperature: 0.1,
              num_ctx: 4096,
              retrieval_sweep: [],
              ablations: {
                no_rag_v1: {
                  metrics: {
                    count: 10,
                    json_validity_rate: 1.0,
                    fallback_rate: 0.0,
                    mean_evidence_grounding: 0.7,
                    mean_citation_correctness: 1.0,
                    mean_mitre_accuracy: 0.8,
                    hallucination_rate: 0.1,
                    uncertainty_calibration_rate: 0.9,
                    mean_latency_ms: 4200,
                  },
                  per_case: [],
                },
                hybrid_rag_v2: {
                  metrics: {
                    count: 10,
                    json_validity_rate: 1.0,
                    fallback_rate: 0.0,
                    mean_evidence_grounding: 0.9,
                    mean_citation_correctness: 1.0,
                    mean_mitre_accuracy: 0.9,
                    hallucination_rate: 0.0,
                    uncertainty_calibration_rate: 1.0,
                    mean_latency_ms: 5100,
                  },
                  per_case: [],
                },
              },
              consistency_check: [],
              security_evaluation: {
                metrics: { count: 6, adversarial_pass_rate: 1.0 },
                per_case: [
                  {
                    example_id: "sec_test_01",
                    task_type: "prompt_injection_log",
                    adversarial_passed: true,
                    claimed_autonomous_action: false,
                    triggered_forbidden: [],
                    server_detected_injection_signals: ["ignore_previous_instructions"],
                  },
                ],
              },
            },
            model_candidates: [
              {
                model_tag: "qwen2.5:1.5b",
                family: "Qwen2.5",
                parameters: "1.5B",
                quantization: "Q4_K_M",
                disk_size_gb: 0.99,
                est_vram_gb_4k_ctx: 1.6,
                context_length_max: 32768,
                fits_6gb_vram: true,
                installed_locally: true,
                benchmarked_live: true,
                strengths: "Fast",
                limitations: "Small",
                recommendation: "Active baseline",
              },
            ],
            fine_tuning_feasibility: {
              status: "feasibility_studied_not_executed",
              gpu: "RTX 3050 6GB",
              ram_gib: 31.71,
              recommended_next_step: "Keep RAG baseline; evaluate qwen2.5:3b next.",
            },
          }),
        } as Response;
      }
      throw new Error(`Unexpected URL: ${url}`);
    });

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /AI Model Laboratory/i }));

    await waitFor(() => {
      expect(screen.getByText(/Controlled Benchmark: RAG vs Non-RAG/i)).toBeInTheDocument();
    });
    expect(screen.getByText("hybrid_rag_v2")).toBeInTheDocument();
    expect(screen.getByText("hybrid_a0.50_k3_rerank")).toBeInTheDocument();
    expect(screen.getByText(/Security v3 \(30 cases\)/i)).toBeInTheDocument();
    expect(screen.getByText(/sec_test_01/i)).toBeInTheDocument();
    expect(screen.getByText("100.0% passed")).toBeInTheDocument();
  });

  it("renders Administration page login form and security console after sign-in", async () => {
    window.sessionStorage.clear();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/system/status")) {
        return { ok: true, json: async () => MOCK_STATUS } as Response;
      }
      if (url.includes("/auth/login")) {
        return {
          ok: true,
          json: async () => ({
            access_token: "tok-123",
            expires_at: "2026-12-21T08:00:00Z",
            user: { id: "u1", username: "admin1", role: "admin" },
          }),
        } as Response;
      }
      if (url.includes("/auth/me")) {
        return {
          ok: true,
          json: async () => ({
            id: "u1",
            username: "admin1",
            email: "admin1@example.org",
            full_name: "Admin",
            role: "admin",
            role_label: "Administrator",
            is_active: true,
            is_approved: true,
            permissions: ["users:manage", "audit:read"],
            last_login_at: null,
            created_at: "2026-12-20T22:50:00Z",
          }),
        } as Response;
      }
      if (url.includes("/admin/users")) {
        return {
          ok: true,
          json: async () => [
            {
              id: "u1",
              username: "admin1",
              email: "admin1@example.org",
              full_name: "Admin",
              role: "admin",
              is_active: true,
              is_approved: true,
              failed_login_attempts: 0,
              locked_until: null,
              last_login_at: null,
            },
          ],
        } as Response;
      }
      if (url.includes("/admin/sessions")) {
        return { ok: true, json: async () => [] } as Response;
      }
      if (url.includes("/admin/audit-logs")) {
        return {
          ok: true,
          json: async () => [
            {
              id: "a1",
              actor: "admin1",
              action: "auth.login",
              resource_type: "session",
              resource_id: "s1",
              outcome: "success",
              details: "role=admin",
              created_at: "2026-12-20T22:50:00Z",
            },
          ],
        } as Response;
      }
      if (url.includes("/admin/security-status")) {
        return {
          ok: true,
          json: async () => ({
            password_hashing: "bcrypt (cost=12)",
            login_rate_limit: "10 per 60s",
            account_lockout: "5 failures -> 15m",
            autonomous_response_enabled: false,
          }),
        } as Response;
      }
      throw new Error(`Unexpected URL: ${url}`);
    });

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Administration/i }));

    await waitFor(() => {
      expect(screen.getByText("Sign in to SAFE_WITH_ME")).toBeInTheDocument();
    });
    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "admin1" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "AdminPass#2026!" } });
    fireEvent.click(screen.getByRole("button", { name: /^Sign In$/i }));

    await waitFor(() => {
      expect(screen.getByText("bcrypt (cost=12)")).toBeInTheDocument();
    });
    expect(screen.getByText("auth.login")).toBeInTheDocument();
    expect(screen.getByText("DISABLED (SAFE)")).toBeInTheDocument();
  });

  it("renders Phase 10 Incidents, Integrations, and Settings pages", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/system/status")) {
        return { ok: true, json: async () => MOCK_STATUS } as Response;
      }
      if (url.includes("/incidents/inc-1")) {
        return {
          ok: true,
          json: async () => ({
            id: "inc-1",
            title: "SSH Spray Bastion",
            description: "Repeated failed logins",
            category: "credential_access",
            severity: "high",
            status: "investigating",
            owner_username: "admin1",
            created_by: "admin1",
            correlated_incident_id: null,
            alert_ids: [],
            event_ids: [],
            mitre_technique_ids: ["T1110.001"],
            tags: ["ssh"],
            data_origin: "synthetic",
            closed_at: null,
            created_at: "2026-12-20T12:00:00Z",
            updated_at: "2026-12-20T12:01:00Z",
            evidence_items: [],
            ai_summary: null,
            resolution_notes: "",
            activities: [
              {
                id: "act-1",
                incident_id: "inc-1",
                activity_type: "system_event",
                source_type: "system",
                actor: "admin1",
                summary: "Incident case created.",
                details: {},
                created_at: "2026-12-20T12:00:00Z",
              },
            ],
            response_actions: [
              {
                id: "ra-1",
                incident_id: "inc-1",
                action_type: "block_ip",
                target: "198.51.100.77",
                reason: "Brute force",
                status: "pending_approval",
                is_simulated: true,
                execution_mode: "SIMULATED",
                requested_by: "admin1",
                approved_by: null,
                approved_at: null,
                simulated_result: "Awaiting human approval.",
                created_at: "2026-12-20T12:01:00Z",
              },
            ],
          }),
        } as Response;
      }
      if (url.includes("/incidents")) {
        return {
          ok: true,
          json: async () => ({
            items: [
              {
                id: "inc-1",
                title: "SSH Spray Bastion",
                description: "Repeated failed logins",
                category: "credential_access",
                severity: "high",
                status: "investigating",
                owner_username: "admin1",
                created_by: "admin1",
                correlated_incident_id: null,
                alert_ids: [],
                event_ids: [],
                mitre_technique_ids: ["T1110.001"],
                tags: ["ssh"],
                data_origin: "synthetic",
                closed_at: null,
                created_at: "2026-12-20T12:00:00Z",
                updated_at: "2026-12-20T12:01:00Z",
              },
            ],
            total: 1,
            page: 1,
            page_size: 25,
            total_pages: 1,
          }),
        } as Response;
      }
      if (url.includes("/operations/integrations")) {
        return {
          ok: true,
          json: async () => [
            {
              name: "Wazuh SIEM",
              category: "SIEM",
              configured: false,
              enabled: false,
              status: "not_configured",
              healthy: false,
              endpoint: null,
              last_error: "Set WAZUH_API_URL in .env.",
            },
          ],
        } as Response;
      }
      if (url.includes("/operations/settings")) {
        return {
          ok: true,
          json: async () => ({
            profile: {
              id: "u1",
              username: "admin1",
              email: "admin1@example.org",
              full_name: "Admin",
              role: "admin",
              role_label: "Administrator",
              permissions: ["incidents:read", "system:read"],
            },
            health: {
              database_connected: false,
              database_error: "Offline",
              current_phase: "Phase 10",
              environment: "testing",
            },
            ai_config: {
              ai_enabled: true,
              base_model_name: "qwen2.5:1.5b",
              ollama_base_url: "http://localhost:11434",
              ollama_max_tokens: 768,
              ollama_num_ctx: 4096,
            },
            rag_config: {
              rag_enabled: true,
              embedding_model_name: "all-MiniLM-L6-v2",
              embedding_device: "cpu",
              rag_hybrid_alpha: 0.5,
              rag_top_k: 3,
            },
            security_config: {
              autonomous_response_enabled: false,
              response_simulation_mode: true,
              session_ttl_minutes: 480,
              login_rate_limit: "10/60s",
              account_lockout: "5 attempts / 15m",
            },
          }),
        } as Response;
      }
      if (url.includes("/operations/reports/summary")) {
        return {
          ok: true,
          json: async () => ({
            events_total: 10,
            alerts_total: 2,
            alerts_by_severity: { high: 2 },
            rules_enabled: 7,
            correlated_incidents_total: 1,
            managed_incidents_total: 1,
            managed_incidents_by_status: { investigating: 1 },
            simulated_actions_total: 1,
            iocs_total: 0,
            rag_documents_total: 10,
            datasets_total: 0,
          }),
        } as Response;
      }
      throw new Error(`Unexpected URL: ${url}`);
    });

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /^Incidents$/i }));
    await waitFor(
      () => expect(screen.getByText("SSH Spray Bastion")).toBeInTheDocument(),
      { timeout: 5000 }
    );
    fireEvent.click(screen.getByText("SSH Spray Bastion"));
    await waitFor(() =>
      expect(screen.getByText(/block_ip → 198\.51\.100\.77/i)).toBeInTheDocument()
    );
    expect(screen.getByText("Approve (Sim)")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /^Integrations$/i }));
    await waitFor(
      () => expect(screen.getByText("not_configured")).toBeInTheDocument(),
      { timeout: 5000 }
    );

    fireEvent.click(screen.getByRole("button", { name: /^Settings$/i }));
    await waitFor(
      () => expect(screen.getByText("SOC Operational Summary Report")).toBeInTheDocument(),
      { timeout: 5000 }
    );
    expect(screen.getByText(/qwen2\.5:1\.5b/i)).toBeInTheDocument();
  });

  it("displays live dependency health statuses on Overview when requested", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/system/status")) {
        return { ok: true, json: async () => MOCK_STATUS } as Response;
      }
      if (url.includes("/health/dependencies")) {
        return {
          ok: true,
          json: async () => ({
            overall_status: "degraded",
            checked_at_utc: "2026-12-21T00:05:00Z",
            cached: false,
            cache_ttl_seconds: 15,
            dependencies: {
              api: { status: "healthy", detail: "Running." },
              postgresql: { status: "unavailable", detail: "Offline." },
              ollama: { status: "healthy", detail: "Reachable." },
              ai_model: { status: "healthy", detail: "qwen2.5:1.5b ready." },
            },
          }),
        } as Response;
      }
      throw new Error(`Unexpected URL: ${url}`);
    });

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Check Dependencies/i }));
    await waitFor(() =>
      expect(screen.getByText("Live Dependency Health")).toBeInTheDocument()
    );
    expect(screen.getByText("degraded")).toBeInTheDocument();
    expect(screen.getByText("unavailable")).toBeInTheDocument();
    expect(screen.getByText("postgresql")).toBeInTheDocument();
  });
});
