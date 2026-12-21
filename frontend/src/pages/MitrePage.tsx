import { useCallback, useEffect, useState } from "react";
import { ExternalLink, Search } from "lucide-react";
import { fetchMitreTechniques } from "../services/api";
import type { MitreTechniqueSummary } from "../types/detection";

export function MitrePage() {
  const [items, setItems] = useState<MitreTechniqueSummary[]>([]);
  const [search, setSearch] = useState("");
  const [tactic, setTactic] = useState("");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setItems(await fetchMitreTechniques({ q: search, tactic: tactic || undefined }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load MITRE ATT&CK catalog");
    }
  }, [search, tactic]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-100">
          MITRE ATT&CK Mappings
        </h1>
        <p className="mt-0.5 text-xs text-slate-400">
          Verified Enterprise techniques linked strictly to implemented SAFE_WITH_ME detection rules
        </p>
      </div>

      <div className="flex flex-wrap gap-2 rounded-lg border border-soc-border bg-soc-surface p-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-500" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search technique ID or name..."
            className="w-full rounded-md border border-soc-border bg-soc-bg py-1.5 pl-8 pr-2.5 text-xs text-slate-200 placeholder:text-slate-500"
          />
        </div>
        <select
          value={tactic}
          onChange={(e) => setTactic(e.target.value)}
          className="rounded-md border border-soc-border bg-soc-bg px-2.5 py-1.5 text-xs text-slate-200"
        >
          <option value="">All tactics</option>
          <option value="Credential Access">Credential Access</option>
          <option value="Discovery">Discovery</option>
          <option value="Execution">Execution</option>
          <option value="Command and Control">Command and Control</option>
          <option value="Privilege Escalation">Privilege Escalation</option>
          <option value="Impact">Impact</option>
        </select>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-950/30 px-4 py-3 text-xs text-rose-200">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {items.map((tech) => (
          <div key={tech.technique_id} className="rounded-lg border border-soc-border bg-soc-surface p-4 space-y-2">
            <div className="flex items-start justify-between gap-2">
              <div>
                <a
                  href={tech.url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 font-mono text-xs font-semibold text-cyan-300 hover:underline"
                >
                  {tech.technique_id}
                  <ExternalLink className="h-3 w-3" />
                </a>
                <h2 className="text-sm font-semibold text-slate-100">{tech.name}</h2>
              </div>
              <span className="rounded-full border border-soc-border bg-soc-elevated px-2 py-0.5 font-mono text-[10px] text-slate-300">
                {tech.alert_count} alert(s)
              </span>
            </div>
            <div className="text-[11px] font-medium text-teal-300">{tech.tactic}</div>
            <p className="text-xs leading-relaxed text-slate-400">{tech.description}</p>
            <div className="flex flex-wrap gap-1.5 pt-1">
              {tech.mapped_rules.map((r) => (
                <span key={r} className="rounded border border-soc-border bg-soc-bg px-2 py-0.5 font-mono text-[10px] text-slate-300">
                  {r}
                </span>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
