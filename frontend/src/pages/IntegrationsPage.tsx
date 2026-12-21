import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Plug, RefreshCw, XCircle } from "lucide-react";
import { fetchIntegrationsHealth } from "../services/api";
import type { IntegrationHealthItem } from "../types/operations";

export function IntegrationsPage() {
  const [items, setItems] = useState<IntegrationHealthItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setItems(await fetchIntegrationsHealth());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to verify integration health");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-100">Integrations</h1>
          <p className="mt-0.5 text-xs text-slate-400">
            Live verified health across SIEM, telemetry parsers, local AI, RAG vector store, and optional threat intelligence providers (zero secrets exposed)
          </p>
        </div>
        <button
          type="button"
          onClick={() => void load()}
          className="inline-flex items-center gap-1.5 rounded-md border border-soc-border bg-soc-elevated px-3 py-1.5 text-xs text-slate-200"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Re-verify Health
        </button>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-950/30 px-4 py-3 text-xs text-rose-200">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {items.map((item) => (
          <div
            key={item.name}
            className="space-y-2 rounded-lg border border-soc-border bg-soc-surface p-4 text-xs"
          >
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2">
                <Plug className="h-4 w-4 text-cyan-400" />
                <div>
                  <h2 className="font-semibold text-slate-100">{item.name}</h2>
                  <div className="font-mono text-[10px] text-slate-400">{item.category}</div>
                </div>
              </div>
              <span
                className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 font-mono text-[10px] uppercase ${
                  item.healthy
                    ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                    : "border-amber-500/40 bg-amber-500/10 text-amber-200"
                }`}
              >
                {item.healthy ? (
                  <CheckCircle2 className="h-3 w-3" />
                ) : (
                  <XCircle className="h-3 w-3" />
                )}
                {item.status}
              </span>
            </div>
            <div className="grid grid-cols-2 gap-2 font-mono text-[10px] text-slate-400">
              <span>
                Configured:{" "}
                <strong className="text-slate-200">{item.configured ? "Yes" : "No"}</strong>
              </span>
              {item.ingested_events !== undefined && (
                <span>
                  Ingested:{" "}
                  <strong className="text-cyan-300">{item.ingested_events} event(s)</strong>
                </span>
              )}
            </div>
            {item.endpoint && (
              <div className="truncate rounded bg-soc-bg/70 px-2 py-1 font-mono text-[10px] text-slate-400">
                {item.endpoint}
              </div>
            )}
            {item.last_error && (
              <div className="rounded border border-amber-500/20 bg-amber-950/20 px-2 py-1 text-[10px] text-amber-200">
                {item.last_error}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
