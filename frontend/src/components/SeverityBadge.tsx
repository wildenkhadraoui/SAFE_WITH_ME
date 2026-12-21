export function SeverityBadge({ severity }: { severity: string }) {
  const key = severity.toLowerCase();
  const styles: Record<string, string> = {
    critical: "border-rose-500/40 bg-rose-500/15 text-rose-300",
    high: "border-orange-500/40 bg-orange-500/15 text-orange-300",
    medium: "border-amber-500/40 bg-amber-500/15 text-amber-300",
    low: "border-sky-500/40 bg-sky-500/15 text-sky-300",
    info: "border-slate-600/60 bg-slate-800/80 text-slate-300",
  };
  return (
    <span
      className={`inline-flex rounded-full border px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wide ${
        styles[key] ?? styles.info
      }`}
    >
      {key}
    </span>
  );
}

export function OriginBadge({
  origin,
  isSynthetic,
}: {
  origin: string;
  isSynthetic: boolean;
}) {
  if (isSynthetic || origin !== "real") {
    return (
      <span className="inline-flex rounded-full border border-fuchsia-500/40 bg-fuchsia-500/10 px-2 py-0.5 font-mono text-[10px] uppercase tracking-wide text-fuchsia-300">
        {origin.replace("_", " ")}
      </span>
    );
  }
  return (
    <span className="inline-flex rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 font-mono text-[10px] uppercase tracking-wide text-emerald-300">
      real
    </span>
  );
}
