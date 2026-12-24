import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  ChevronLeft,
  ChevronRight,
  RefreshCw,
  Search,
  Upload,
} from "lucide-react";
import { EmptyState } from "../components/EmptyState";
import { EventDetailDrawer } from "../components/EventDetailDrawer";
import { OriginBadge, SeverityBadge } from "../components/SeverityBadge";
import {
  fetchEventDetail,
  fetchEvents,
  fetchEventStats,
  ingestRawPayload,
  type ParserSource,
} from "../services/api";
import type {
  DataOrigin,
  EventStatsResponse,
  IngestionResult,
  PaginatedEventsResponse,
  SecurityEventDetail,
} from "../types/telemetry";

const SOURCES = ["", "wazuh", "suricata", "sysmon", "windows_security", "linux_auth", "linux_syslog"];
const SEVERITIES = ["", "critical", "high", "medium", "low", "info"];

export function EventsExplorerPage() {
  const [data, setData] = useState<PaginatedEventsResponse | null>(null);
  const [stats, setStats] = useState<EventStatsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [sourceFilter, setSourceFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [originFilter, setOriginFilter] = useState("");
  const [sortOrder, setSortOrder] = useState<"desc" | "asc">("desc");
  const [page, setPage] = useState(1);
  const pageSize = 15;

  const [selectedEvent, setSelectedEvent] = useState<SecurityEventDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const [showIngest, setShowIngest] = useState(false);
  const [ingestSource, setIngestSource] = useState<ParserSource>("suricata");
  const [ingestOrigin, setIngestOrigin] = useState<DataOrigin>("synthetic");
  const [ingestHostname, setIngestHostname] = useState("");
  const [ingestPayload, setIngestPayload] = useState("");
  const [ingesting, setIngesting] = useState(false);
  const [ingestResult, setIngestResult] = useState<IngestionResult | null>(null);
  const [ingestError, setIngestError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [eventsRes, statsRes] = await Promise.all([
        fetchEvents({
          q: appliedSearch,
          source_system: sourceFilter || undefined,
          severity: severityFilter || undefined,
          data_origin: originFilter || undefined,
          sort_by: "timestamp",
          sort_order: sortOrder,
          page,
          page_size: pageSize,
        }),
        fetchEventStats(),
      ]);
      setData(eventsRes);
      setStats(statsRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch security events");
    } finally {
      setLoading(false);
    }
  }, [appliedSearch, sourceFilter, severityFilter, originFilter, sortOrder, page]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    setAppliedSearch(search);
  };

  const handleOpenDetail = async (id: string) => {
    setDetailLoading(true);
    setSelectedEvent(null);
    try {
      const detail = await fetchEventDetail(id);
      setSelectedEvent(detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load event detail");
    } finally {
      setDetailLoading(false);
    }
  };

  const handleIngest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ingestPayload.trim()) return;
    setIngesting(true);
    setIngestError(null);
    setIngestResult(null);
    try {
      const res = await ingestRawPayload(
        ingestSource,
        ingestPayload,
        ingestOrigin,
        ingestHostname
      );
      setIngestResult(res);
      setPage(1);
      await loadData();
    } catch (err) {
      setIngestError(err instanceof Error ? err.message : "Ingestion failed");
    } finally {
      setIngesting(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-soc-ink">
            Events Explorer
          </h1>
          <p className="mt-0.5 text-xs text-soc-muted">
            Normalized security telemetry across Wazuh, Suricata, Sysmon, Windows Security, and Linux logs
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowIngest((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#2f80ff]/45 bg-[#2f80ff]/14 px-3 py-1.5 text-xs font-medium text-[#93c5fd] transition hover:bg-[#2f80ff]/25"
          >
            <Upload className="h-3.5 w-3.5" />
            {showIngest ? "Hide Ingest" : "Ingest Events"}
          </button>
          <button
            type="button"
            onClick={() => void loadData()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-md border border-soc-border bg-soc-elevated px-3 py-1.5 text-xs font-medium text-[#e2e8ff] transition hover:border-[#00d4ff]/40 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {stats && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-lg border border-soc-border bg-soc-surface px-4 py-3">
            <div className="text-[11px] text-soc-muted">Total Events</div>
            <div className="mt-1 font-mono text-xl font-semibold text-soc-ink">
              {stats.total_events}
            </div>
          </div>
          <div className="rounded-lg border border-soc-border bg-soc-surface px-4 py-3">
            <div className="text-[11px] text-[#34d399]">Real Collected</div>
            <div className="mt-1 font-mono text-xl font-semibold text-[#6ee7b7]">
              {stats.real_events}
            </div>
          </div>
          <div className="rounded-lg border border-soc-border bg-soc-surface px-4 py-3">
            <div className="text-[11px] text-soc-accent">Synthetic Demo</div>
            <div className="mt-1 font-mono text-xl font-semibold text-[#ff93ca]">
              {stats.synthetic_events}
            </div>
          </div>
          <div className="rounded-lg border border-soc-border bg-soc-surface px-4 py-3">
            <div className="text-[11px] text-orange-400">High / Critical</div>
            <div className="mt-1 font-mono text-xl font-semibold text-[#ffb085]">
              {(stats.by_severity.high ?? 0) + (stats.by_severity.critical ?? 0)}
            </div>
          </div>
        </div>
      )}

      {showIngest && (
        <form
          onSubmit={(e) => void handleIngest(e)}
          className="space-y-3 rounded-lg border border-[#2f80ff]/45 bg-soc-surface p-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-[#93c5fd]">
              Parse & Ingest Telemetry Payload
            </h2>
            <span className="text-[11px] text-soc-muted">
              Always label test payloads as <strong className="text-[#ff93ca]">synthetic</strong>
            </span>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <label className="text-[11px] text-soc-muted">
              Parser Source
              <select
                value={ingestSource}
                onChange={(e) => setIngestSource(e.target.value as ParserSource)}
                className="mt-1 block w-full rounded-md border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-[#e2e8ff]"
              >
                <option value="suricata">Suricata EVE JSON / NDJSON</option>
                <option value="windows">Windows Sysmon / Security JSON</option>
                <option value="linux">Linux auth.log / Syslog lines</option>
                <option value="wazuh">Wazuh Alert JSON</option>
              </select>
            </label>
            <label className="text-[11px] text-soc-muted">
              Data Origin
              <select
                value={ingestOrigin}
                onChange={(e) => setIngestOrigin(e.target.value as DataOrigin)}
                className="mt-1 block w-full rounded-md border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-[#e2e8ff]"
              >
                <option value="synthetic">Synthetic (Demo / Test)</option>
                <option value="lab_demo">Lab Demo</option>
                <option value="real">Real Collected Telemetry</option>
              </select>
            </label>
            <label className="text-[11px] text-soc-muted">
              Default Hostname (optional)
              <input
                type="text"
                value={ingestHostname}
                onChange={(e) => setIngestHostname(e.target.value)}
                placeholder="e.g. sensor-01"
                className="mt-1 block w-full rounded-md border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-[#e2e8ff] placeholder:text-[#5d6694]"
              />
            </label>
          </div>
          <label className="block text-[11px] text-soc-muted">
            Raw Payload
            <textarea
              rows={5}
              value={ingestPayload}
              onChange={(e) => setIngestPayload(e.target.value)}
              placeholder="Paste JSON, NDJSON, or syslog lines here..."
              className="mt-1 block w-full rounded-md border border-soc-border bg-soc-bg p-2.5 font-mono text-[11px] text-[#e2e8ff] placeholder:text-[#5d6694]"
            />
          </label>
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="submit"
              disabled={ingesting || !ingestPayload.trim()}
              className="rounded-md bg-[#7c3aed] px-3 py-1.5 text-xs font-medium text-white transition hover:bg-[#9333ea] disabled:opacity-50"
            >
              {ingesting ? "Ingesting..." : "Parse & Ingest"}
            </button>
            {ingestResult && (
              <span className="font-mono text-[11px] text-[#6ee7b7]">
                Ingested: {ingestResult.ingested} · Duplicates skipped:{" "}
                {ingestResult.duplicates_skipped} · Rejected: {ingestResult.rejected}
              </span>
            )}
            {ingestError && (
              <span className="text-[11px] text-[#ff8cb8]">{ingestError}</span>
            )}
          </div>
        </form>
      )}

      <form
        onSubmit={handleSearchSubmit}
        className="grid grid-cols-1 gap-2 rounded-lg border border-soc-border bg-soc-surface p-3 md:grid-cols-6"
      >
        <div className="relative md:col-span-2">
          <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#7882b0]" />
          <input
            type="text"
            aria-label="Search events"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search description, host, IP, user, rule..."
            className="w-full rounded-md border border-soc-border bg-soc-bg py-1.5 pl-8 pr-2.5 text-xs text-[#e2e8ff] placeholder:text-[#7882b0]"
          />
        </div>
        <select
          aria-label="Filter by source"
          value={sourceFilter}
          onChange={(e) => {
            setPage(1);
            setSourceFilter(e.target.value);
          }}
          className="rounded-md border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-[#e2e8ff]"
        >
          {SOURCES.map((s) => (
            <option key={s || "all"} value={s}>
              {s ? s : "All sources"}
            </option>
          ))}
        </select>
        <select
          aria-label="Filter by severity"
          value={severityFilter}
          onChange={(e) => {
            setPage(1);
            setSeverityFilter(e.target.value);
          }}
          className="rounded-md border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-[#e2e8ff]"
        >
          {SEVERITIES.map((s) => (
            <option key={s || "all"} value={s}>
              {s ? s.toUpperCase() : "All severities"}
            </option>
          ))}
        </select>
        <select
          aria-label="Filter by data origin"
          value={originFilter}
          onChange={(e) => {
            setPage(1);
            setOriginFilter(e.target.value);
          }}
          className="rounded-md border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-[#e2e8ff]"
        >
          <option value="">All origins</option>
          <option value="real">Real only</option>
          <option value="synthetic">Synthetic only</option>
          <option value="lab_demo">Lab demo only</option>
        </select>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setSortOrder((o) => (o === "desc" ? "asc" : "desc"))}
            className="flex-1 rounded-md border border-soc-border bg-soc-elevated px-2 py-1.5 font-mono text-[11px] text-[#b8c2ea]"
          >
            {sortOrder === "desc" ? "Newest" : "Oldest"}
          </button>
          <button
            type="submit"
            className="rounded-md bg-[#0099d6] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#00b4f5]"
          >
            Apply
          </button>
        </div>
      </form>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-[#ff2e7a]/45 bg-[#2c0a1e]/75 px-4 py-3 text-xs text-[#ff8cb8]"
        >
          {error}
        </div>
      )}

      {!loading && !error && data && data.items.length === 0 && (
        <EmptyState
          icon={Activity}
          title="No matching security events"
          description="No events matched your current filters. Ingest Suricata EVE, Windows Sysmon/Security, Linux syslog, or Wazuh JSON payloads — or load the labeled synthetic sample file via scripts/load_synthetic_samples.py."
          phaseLabel="Phase 2 Ingestion Ready"
        />
      )}

      {data && data.items.length > 0 && (
        <div className="overflow-hidden rounded-lg border border-soc-border bg-soc-surface">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-soc-border bg-soc-elevated/50 text-[11px] uppercase tracking-wider text-soc-muted">
                  <th className="px-3 py-2.5 font-medium">Timestamp</th>
                  <th className="px-3 py-2.5 font-medium">Severity</th>
                  <th className="px-3 py-2.5 font-medium">Origin</th>
                  <th className="px-3 py-2.5 font-medium">Source</th>
                  <th className="px-3 py-2.5 font-medium">Host / IP</th>
                  <th className="px-3 py-2.5 font-medium">Description</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-soc-border/60">
                {data.items.map((ev) => (
                  <tr
                    key={ev.id}
                    onClick={() => void handleOpenDetail(ev.id)}
                    className="cursor-pointer transition hover:bg-soc-elevated/60"
                  >
                    <td className="whitespace-nowrap px-3 py-2.5 font-mono text-[11px] text-soc-muted">
                      {ev.timestamp.replace("T", " ").slice(0, 19)}
                    </td>
                    <td className="px-3 py-2.5">
                      <SeverityBadge severity={ev.severity} />
                    </td>
                    <td className="px-3 py-2.5">
                      <OriginBadge
                        origin={ev.data_origin}
                        isSynthetic={ev.is_synthetic}
                      />
                    </td>
                    <td className="px-3 py-2.5 font-mono text-[11px] text-[#7be6ff]">
                      {ev.source_system}
                    </td>
                    <td className="px-3 py-2.5 font-mono text-[11px] text-[#b8c2ea]">
                      <div>{ev.hostname ?? "—"}</div>
                      {ev.source_ip && (
                        <div className="text-[10px] text-[#7882b0]">
                          {ev.source_ip}
                        </div>
                      )}
                    </td>
                    <td className="max-w-md truncate px-3 py-2.5 text-[#e2e8ff]">
                      {ev.description}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between border-t border-soc-border px-4 py-2.5 text-[11px] text-soc-muted">
            <span>
              Page <strong className="text-[#e2e8ff]">{data.page}</strong> of{" "}
              <strong className="text-[#e2e8ff]">{data.total_pages || 1}</strong> ·{" "}
              {data.total} events
            </span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                disabled={data.page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                aria-label="Previous page"
                className="inline-flex items-center gap-1 rounded border border-soc-border bg-soc-elevated px-2 py-1 text-[#b8c2ea] disabled:opacity-40"
              >
                <ChevronLeft className="h-3.5 w-3.5" />
                Prev
              </button>
              <button
                type="button"
                disabled={data.page >= data.total_pages}
                onClick={() => setPage((p) => p + 1)}
                aria-label="Next page"
                className="inline-flex items-center gap-1 rounded border border-soc-border bg-soc-elevated px-2 py-1 text-[#b8c2ea] disabled:opacity-40"
              >
                Next
                <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </div>
      )}

      <EventDetailDrawer
        event={selectedEvent}
        loading={detailLoading}
        onClose={() => {
          setSelectedEvent(null);
          setDetailLoading(false);
        }}
      />
    </div>
  );
}
