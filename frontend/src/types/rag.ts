export interface EmbeddingHealth {
  model_name: string;
  device: string;
  loaded: boolean;
  available: boolean;
  dimension: number | null;
  status: string;
  message: string;
}

export interface VectorStoreHealth {
  persist_dir: string;
  collection_name: string;
  available: boolean;
  status: string;
  chunk_count: number;
  message: string;
}

export interface RAGHealthResponse {
  rag_enabled: boolean;
  status: "ready" | "disabled" | "degraded";
  embedding: EmbeddingHealth;
  vector_store: VectorStoreHealth;
  database_documents: number;
  database_chunks: number;
  config: Record<string, number>;
}

export interface KnowledgeDocumentSummary {
  id: string;
  filename: string;
  title: string;
  source_type: string;
  source_reference: string | null;
  file_format: string;
  file_size_bytes: number;
  content_hash: string;
  status: string;
  chunk_count: number;
  error_message: string | null;
  doc_metadata: Record<string, unknown>;
  ingested_at: string;
}

export interface RAGUploadResponse {
  status: "indexed" | "duplicate" | "failed";
  duplicate: boolean;
  message: string;
  document: KnowledgeDocumentSummary;
}

export interface RetrievedChunk {
  chunk_id: string;
  document_id: string;
  filename: string;
  title: string;
  source_type: string;
  source_reference: string | null;
  page_number: number | null;
  section: string | null;
  chunk_index: number;
  content: string;
  score: number;
  vector_score: number | null;
  keyword_score: number | null;
  retrieval_mode: string;
}

export interface RAGSearchResponse {
  query: string;
  mode: string;
  total: number;
  results: RetrievedChunk[];
}

export interface RAGStatsResponse {
  total_documents: number;
  total_chunks: number;
  by_status: Record<string, number>;
  by_source_type: Record<string, number>;
  recent_documents: Array<{
    id: string;
    filename: string;
    title: string;
    source_type: string;
    status: string;
    chunk_count: number;
    ingested_at: string;
  }>;
}
