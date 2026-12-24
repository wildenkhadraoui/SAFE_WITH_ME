import { useCallback, useEffect, useState } from "react";
import { Plus, Radar, Search } from "lucide-react";
import { EmptyState } from "../components/EmptyState";
import { OriginBadge, SeverityBadge } from "../components/SeverityBadge";
import {
  createThreatIndicator,
  fetchThreatIndicators,
  fetchThreatIntelProviders,
} from "../services/api";
import type { PaginatedIndicatorsResponse, ThreatIntelProvider } from "../types/detection";

export function ThreatIntelPage() {
  const [providers, setProviders] = useState<ThreatIntelProvider[]>([]);
  const [data, setData] = useState<PaginatedIndicatorsResponse | null>(null);
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [error, setError] = useState<string | null>(null);

  const [iocType, setIocType] = useState<"ip" | "domain" | "url" | "hash">("ip");
  const [iocValue, setIocValue] = useState("");
  const [iocLabel, setIocLabel] = useState("");
  const [iocSeverity, setIocSeverity] = useState("high");
  const [iocSynthetic, setIocSynthetic] = useState(true);

  const load = useCallback(async () => {
    try {
      const [prov, inds] = await Promise.all([
        fetchThreatIntelProviders(),
        fetchThreatIndicators({ q: search, indicator_type: typeFilter || undefined }),
      ]);
      setProviders(prov);
      setData(inds);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load threat intelligence");
    }
  }, [search, typeFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await createThreatIndicator({
        indicator_type: iocType,
        value: iocValue,
        severity: iocSeverity,
        confidence: 0.85,
        threat_label: iocLabel,
        is_synthetic: iocSynthetic,
      });
      setIocValue("");
      setIocLabel("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add indicator");
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-soc-ink">
          Threat Intelligence
        </h1>
        <p className="mt-0.5 text-xs text-soc-muted">
          Local IOC database (IP, domain, URL, hash) with optional server-side external provider hooks
        </p>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {providers.map((p) => (
          <div key={p.provider} className="rounded-lg border border-soc-border bg-soc-surface p-3">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-[#e2e8ff]">{p.name}</span>
              <span
                className={`rounded-full border px-2 py-0.5 font-mono text-[10px] uppercase ${
                  p.configured
                    ? "border-emerald-400/35 bg-emerald-500/12 text-[#6ee7b7]"
                    : "border-soc-border bg-soc-bg text-soc-muted"
                }`}
              >
                {p.status.replace("_", " ")}
              </span>
            </div>
            <p className="mt-1.5 text-[11px] text-soc-muted">{p.notes}</p>
          </div>
        ))}
      </div>

      <form
        onSubmit={(e) => void handleAdd(e)}
        className="grid grid-cols-1 gap-2 rounded-lg border border-soc-border bg-soc-surface p-3 md:grid-cols-6"
      >
        <select
          value={iocType}
          onChange={(e) => setIocType(e.target.value as typeof iocType)}
          className="rounded border border-soc-border bg-soc-bg px-2 py-1.5 text-xs text-[#e2e8ff]"
        >
          <option value="ip">IP</option>
          <option value="domain">Domain</option>
          <option value="url">URL</option>
          <option value="hash">File Hash</option>
        </select>
        <input
          type="text"
          required
          value={iocValue}
          onChange={(e) => setIocValue(e.target.value)}
          placeholder="Indicator value (e.g. 203.0.113.77)"
          className="rounded border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-[#e2e8ff] md:col-span-2"
        />
        <input
          type="text"
          required
          value={iocLabel}
          onChange={(e) => setIocLabel(e.target.value)}
          placeholder="Label (e.g. Demo C2 IP)"
          className="rounded border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-[#e2e8ff]"
        />
        <select
          value={iocSeverity}
          onChange={(e) => setIocSeverity(e.target.value)}
          className="rounded border border-soc-border bg-soc-bg px-2 py-1.5 text-xs text-[#e2e8ff]"
        >
          <option value="low">low</option>
          <option value="medium">medium</option>
          <option value="high">high</option>
          <option value="critical">critical</option>
        </select>
        <button
          type="submit"
          className="inline-flex items-center justify-center gap-1 rounded bg-[#7c3aed] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#9333ea]"
        >
          <Plus className="h-3.5 w-3.5" />
          Add IOC
        </button>
        <label className="col-span-full flex items-center gap-2 text-[11px] text-soc-muted">
          <input
            type="checkbox"
            checked={iocSynthetic}
            onChange={(e) => setIocSynthetic(e.target.checked)}
            className="accent-fuchsia-400"
          />
          Mark indicator as synthetic/demo data
        </label>
      </form>

      <div className="flex flex-wrap gap-2">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#7882b0]" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search indicators..."
            className="w-full rounded border border-soc-border bg-soc-surface py-1.5 pl-8 pr-2.5 text-xs text-[#e2e8ff]"
          />
        </div>
        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="rounded border border-soc-border bg-soc-surface px-2.5 py-1.5 text-xs text-[#e2e8ff]"
        >
          <option value="">All types</option>
          <option value="ip">IP</option>
          <option value="domain">Domain</option>
          <option value="url">URL</option>
          <option value="hash">Hash</option>
        </select>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-[#ff2e7a]/45 bg-[#2c0a1e]/75 px-4 py-3 text-xs text-[#ff8cb8]">
          {error}
        </div>
      )}

      {data && data.items.length === 0 ? (
        <EmptyState
          icon={Radar}
          title="No threat indicators stored"
          description="Add IP addresses, domains, URLs, or file hashes above to enable offline IOC matching during detection runs."
          phaseLabel="Local IOC Store Active"
        />
      ) : (
        <div className="overflow-hidden rounded-lg border border-soc-border bg-soc-surface">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-soc-border bg-soc-elevated/50 text-[11px] uppercase tracking-wider text-soc-muted">
                <th className="px-3 py-2">Type</th>
                <th className="px-3 py-2">Value</th>
                <th className="px-3 py-2">Label</th>
                <th className="px-3 py-2">Severity</th>
                <th className="px-3 py-2">Origin</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-soc-border/60">
              {data?.items.map((ioc) => (
                <tr key={ioc.id}>
                  <td className="px-3 py-2 font-mono text-[11px] uppercase text-[#7be6ff]">
                    {ioc.indicator_type}
                  </td>
                  <td className="px-3 py-2 font-mono text-[11px] text-[#e2e8ff]">{ioc.value}</td>
                  <td className="px-3 py-2 text-[#b8c2ea]">{ioc.threat_label}</td>
                  <td className="px-3 py-2"><SeverityBadge severity={ioc.severity} /></td>
                  <td className="px-3 py-2">
                    <OriginBadge origin={ioc.is_synthetic ? "synthetic" : "real"} isSynthetic={ioc.is_synthetic} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
