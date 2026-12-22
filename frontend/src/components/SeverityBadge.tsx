export function SeverityBadge({ severity }: { severity: string }) {
  const key = severity.toLowerCase();
  const styles: Record<string, string> = {
    critical: "border-[#d03460]/50 bg-[#fdecef] text-[#b4234c]",
    high: "border-orange-500/45 bg-orange-50 text-orange-700",
    medium: "border-amber-500/50 bg-amber-50 text-amber-800",
    low: "border-[#0d74bd]/45 bg-[#eaf4fc] text-[#095d99]",
    info: "border-soc-border bg-soc-elevated text-soc-muted",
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
      <span className="inline-flex rounded-full border border-[#6b46d9]/40 bg-[#efeafd] px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wide text-[#5532bf]">
        {origin.replace("_", " ")}
      </span>
    );
  }
  return (
    <span className="inline-flex rounded-full border border-emerald-600/35 bg-emerald-50 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wide text-emerald-700">
      real
    </span>
  );
}
