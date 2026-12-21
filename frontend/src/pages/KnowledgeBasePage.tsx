import { useCallback, useEffect, useState } from "react";
import {
  BookOpen,
  Database,
  FileText,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import { EmptyState } from "../components/EmptyState";
import {
  deleteKnowledgeDocument,
  fetchKnowledgeDocuments,
  fetchRAGHealth,
  fetchRAGStats,
  searchKnowledgeBase,
  seedKnowledgeBase,
  uploadKnowledgeDocument,
} from "../services/api";
import type {
  KnowledgeDocumentSummary,
  RAGHealthResponse,
  RAGSearchResponse,
  RAGStatsResponse,
} from "../types/rag";

export function KnowledgeBasePage() {
  const [health, setHealth] = useState<RAGHealthResponse | null>(null);
  const [stats, setStats] = useState<RAGStatsResponse | null>(null);
  const [docs, setDocs] = useState<KnowledgeDocumentSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [docSearch, setDocSearch] = useState("");
  const [sourceFilter, setSourceFilter] = useState("");

  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadTitle, setUploadTitle] = useState("");
  const [uploadSourceType, setUploadSourceType] = useState("cyber_playbook");
  const [uploading, setUploading] = useState(false);
  const [seeding, setSeeding] = useState(false);

  const [query, setQuery] = useState("");
  const [searchMode, setSearchMode] = useState<"hybrid" | "semantic" | "keyword">("hybrid");
  const [searching, setSearching] = useState(false);
  const [searchResults, setSearchResults] = useState<RAGSearchResponse | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [h, s, d] = await Promise.all([
        fetchRAGHealth(),
        fetchRAGStats(),
        fetchKnowledgeDocuments({ q: docSearch, source_type: sourceFilter || undefined }),
      ]);
      setHealth(h);
      setStats(s);
      setDocs(d);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load Knowledge Base status");
    } finally {
      setLoading(false);
    }
  }, [docSearch, sourceFilter]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadFile) return;
    setUploading(true);
    setError(null);
    setNotice(null);
    try {
      const res = await uploadKnowledgeDocument(uploadFile, {
        title: uploadTitle || undefined,
        source_type: uploadSourceType,
      });
      setNotice(res.message);
      setUploadFile(null);
      setUploadTitle("");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Document upload failed");
    } finally {
      setUploading(false);
    }
  };

  const handleSeed = async () => {
    setSeeding(true);
    setError(null);
    setNotice(null);
    try {
      const res = await seedKnowledgeBase();
      setNotice(
        `Seeded ${res.indexed} document(s), skipped ${res.duplicates_skipped} duplicate(s).` +
          (res.errors.length > 0 ? ` Errors: ${res.errors.join("; ")}` : "")
      );
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Seeding failed");
    } finally {
      setSeeding(false);
    }
  };

  const handleDelete = async (id: string) => {
    setError(null);
    try {
      await deleteKnowledgeDocument(id);
      setNotice("Document and associated vectors deleted.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete document");
    }
  };

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    setSearching(true);
    setError(null);
    try {
      const res = await searchKnowledgeBase({
        query: query.trim(),
        mode: searchMode,
        top_k: 5,
        min_score: 0.1,
      });
      setSearchResults(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed");
    } finally {
      setSearching(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-semibold tracking-tight text-slate-100">
            <BookOpen className="h-5 w-5 text-teal-400" />
            Knowledge Intelligence (RAG)
          </h1>
          <p className="mt-0.5 text-xs text-slate-400">
            Persistent local ChromaDB vector store, CPU embeddings, document ingestion, and hybrid retrieval
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={seeding}
            onClick={() => void handleSeed()}
            className="inline-flex items-center gap-1.5 rounded-md bg-teal-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-teal-500 disabled:opacity-50"
          >
            <Sparkles className="h-3.5 w-3.5" />
            {seeding ? "Indexing..." : "Seed Defensive KB"}
          </button>
          <button
            type="button"
            onClick={() => void loadAll()}
            className="inline-flex items-center gap-1.5 rounded-md border border-soc-border bg-soc-elevated px-3 py-1.5 text-xs text-slate-200"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {notice && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-950/30 px-4 py-2.5 text-xs text-emerald-200">
          {notice}
        </div>
      )}
      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-950/30 px-4 py-3 text-xs text-rose-200">
          {error}
        </div>
      )}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <div className="rounded-lg border border-soc-border bg-soc-surface p-3">
          <div className="text-[11px] text-slate-400">Indexed Documents</div>
          <div className="mt-1 font-mono text-xl font-semibold text-slate-100">
            {stats?.total_documents ?? 0}
          </div>
        </div>
        <div className="rounded-lg border border-soc-border bg-soc-surface p-3">
          <div className="text-[11px] text-slate-400">Knowledge Chunks</div>
          <div className="mt-1 font-mono text-xl font-semibold text-cyan-300">
            {stats?.total_chunks ?? 0}
          </div>
        </div>
        <div className="rounded-lg border border-soc-border bg-soc-surface p-3">
          <div className="text-[11px] text-slate-400">Embedding Model</div>
          <div className="mt-1 truncate font-mono text-xs font-semibold text-teal-300">
            {health?.embedding.status.toUpperCase() ?? "—"} ({health?.embedding.device ?? "cpu"})
          </div>
          <div className="truncate font-mono text-[10px] text-slate-500">
            {health?.embedding.model_name}
          </div>
        </div>
        <div className="rounded-lg border border-soc-border bg-soc-surface p-3">
          <div className="text-[11px] text-slate-400">ChromaDB Vector Store</div>
          <div className="mt-1 flex items-center gap-1.5 font-mono text-xs font-semibold text-emerald-300">
            <Database className="h-3.5 w-3.5" />
            {health?.vector_store.status.toUpperCase() ?? "—"} ({health?.vector_store.chunk_count ?? 0})
          </div>
          <div className="truncate font-mono text-[10px] text-slate-500">
            {health?.vector_store.collection_name}
          </div>
        </div>
      </div>

      {/* Semantic / Hybrid Search Panel */}
      <form
        onSubmit={(e) => void handleSearch(e)}
        className="space-y-3 rounded-lg border border-soc-border bg-soc-surface p-4"
      >
        <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
          Semantic & Hybrid Knowledge Search
        </h2>
        <div className="flex flex-wrap gap-2">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-500" />
            <input
              type="text"
              aria-label="Search knowledge base"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="e.g. How should I investigate SSH brute force with accepted login?"
              className="w-full rounded-md border border-soc-border bg-soc-bg py-1.5 pl-8 pr-3 text-xs text-slate-100 placeholder:text-slate-500"
            />
          </div>
          <select
            aria-label="Search mode"
            value={searchMode}
            onChange={(e) => setSearchMode(e.target.value as typeof searchMode)}
            className="rounded-md border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-slate-200"
          >
            <option value="hybrid">Hybrid (Vector + Keyword)</option>
            <option value="semantic">Semantic (Vector Only)</option>
            <option value="keyword">Keyword (BM25 Only)</option>
          </select>
          <button
            type="submit"
            disabled={searching || !query.trim()}
            className="rounded-md bg-cyan-600 px-4 py-1.5 text-xs font-medium text-white hover:bg-cyan-500 disabled:opacity-50"
          >
            {searching ? "Searching..." : "Search"}
          </button>
        </div>

        {searchResults && (
          <div className="space-y-2 pt-2">
            <div className="text-[11px] text-slate-400">
              {searchResults.total} relevant chunk(s) returned ({searchResults.mode})
            </div>
            {searchResults.results.length === 0 ? (
              <p className="text-xs text-slate-500">No chunks met the relevance threshold.</p>
            ) : (
              searchResults.results.map((hit) => (
                <div
                  key={hit.chunk_id}
                  className="rounded-md border border-soc-border bg-soc-bg/70 p-3 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2 font-mono text-[11px]">
                      <span className="font-semibold text-cyan-300">{hit.filename}</span>
                      {hit.section && <span className="text-slate-400">· {hit.section}</span>}
                      {hit.page_number !== null && (
                        <span className="text-slate-500">p.{hit.page_number}</span>
                      )}
                    </div>
                    <span className="rounded border border-teal-500/30 bg-teal-500/10 px-2 py-0.5 font-mono text-[10px] text-teal-300">
                      score: {hit.score.toFixed(3)} ({hit.retrieval_mode})
                    </span>
                  </div>
                  <p className="mt-1.5 whitespace-pre-wrap text-[11px] leading-relaxed text-slate-300">
                    {hit.content}
                  </p>
                </div>
              ))
            )}
          </div>
        )}
      </form>

      {/* Document Upload Panel */}
      <form
        onSubmit={(e) => void handleUpload(e)}
        className="grid grid-cols-1 gap-3 rounded-lg border border-soc-border bg-soc-surface p-4 md:grid-cols-5"
      >
        <div className="md:col-span-5 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
          <Upload className="h-3.5 w-3.5 text-teal-400" />
          Upload Knowledge Document (PDF, TXT, MD, DOCX, JSON, CSV)
        </div>
        <input
          type="file"
          aria-label="Upload document"
          accept=".pdf,.txt,.md,.markdown,.docx,.json,.csv"
          onChange={(e) => setUploadFile(e.target.files?.[0] ?? null)}
          className="text-xs text-slate-300 file:mr-2 file:rounded file:border-0 file:bg-soc-elevated file:px-2.5 file:py-1 file:text-xs file:text-cyan-300 md:col-span-2"
        />
        <input
          type="text"
          value={uploadTitle}
          onChange={(e) => setUploadTitle(e.target.value)}
          placeholder="Optional display title"
          className="rounded border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-slate-200"
        />
        <select
          value={uploadSourceType}
          onChange={(e) => setUploadSourceType(e.target.value)}
          className="rounded border border-soc-border bg-soc-bg px-2 py-1.5 text-xs text-slate-200"
        >
          <option value="cyber_playbook">Playbook</option>
          <option value="mitre_attack">MITRE ATT&CK</option>
          <option value="standard_guideline">NIST / OWASP</option>
          <option value="project_docs">Project Docs</option>
          <option value="uploaded_document">General Reference</option>
        </select>
        <button
          type="submit"
          disabled={!uploadFile || uploading}
          className="rounded-md bg-teal-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-teal-500 disabled:opacity-50"
        >
          {uploading ? "Indexing..." : "Upload & Index"}
        </button>
      </form>

      {/* Indexed Document Table */}
      <div className="space-y-3 rounded-lg border border-soc-border bg-soc-surface p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Indexed Documents
          </h2>
          <div className="flex gap-2">
            <input
              type="text"
              value={docSearch}
              onChange={(e) => setDocSearch(e.target.value)}
              placeholder="Filter documents..."
              className="rounded border border-soc-border bg-soc-bg px-2.5 py-1 text-xs text-slate-200"
            />
            <select
              value={sourceFilter}
              onChange={(e) => setSourceFilter(e.target.value)}
              className="rounded border border-soc-border bg-soc-bg px-2 py-1 text-xs text-slate-200"
            >
              <option value="">All types</option>
              <option value="cyber_playbook">Playbook</option>
              <option value="mitre_attack">MITRE</option>
              <option value="detection_rule">Detection Rules</option>
              <option value="project_docs">Project Docs</option>
            </select>
          </div>
        </div>

        {docs.length === 0 ? (
          <EmptyState
            icon={FileText}
            title="No knowledge documents indexed yet"
            description="Click Seed Defensive KB above to index bundled playbooks, project documentation, detection rules, and MITRE mappings — or upload your own document."
            phaseLabel="Phase 5 RAG Ready"
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-soc-border text-[11px] uppercase tracking-wider text-slate-400">
                  <th className="pb-2">Title / File</th>
                  <th className="pb-2">Source Type</th>
                  <th className="pb-2">Format</th>
                  <th className="pb-2">Chunks</th>
                  <th className="pb-2">Status</th>
                  <th className="pb-2 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-soc-border/60">
                {docs.map((doc) => (
                  <tr key={doc.id}>
                    <td className="py-2 pr-3">
                      <div className="font-medium text-slate-200">{doc.title}</div>
                      <div className="font-mono text-[10px] text-slate-500">{doc.filename}</div>
                    </td>
                    <td className="py-2 font-mono text-[11px] text-cyan-300">{doc.source_type}</td>
                    <td className="py-2 font-mono text-[11px] uppercase text-slate-400">
                      {doc.file_format}
                    </td>
                    <td className="py-2 font-mono text-slate-200">{doc.chunk_count}</td>
                    <td className="py-2">
                      <span
                        className={`rounded-full border px-2 py-0.5 font-mono text-[10px] uppercase ${
                          doc.status === "indexed"
                            ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                            : "border-rose-500/30 bg-rose-500/10 text-rose-300"
                        }`}
                      >
                        {doc.status}
                      </span>
                    </td>
                    <td className="py-2 text-right">
                      <button
                        type="button"
                        aria-label={`Delete ${doc.filename}`}
                        onClick={() => void handleDelete(doc.id)}
                        className="rounded p-1 text-slate-400 hover:bg-rose-950/40 hover:text-rose-300"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
