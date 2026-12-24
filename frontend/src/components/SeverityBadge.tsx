export function SeverityBadge({ severity }: { severity: string }) {
  const key = severity.toLowerCase();
  const styles: Record<string, string> = {
    critical: "border-[#ff2e7a]/55 bg-[#ff2e7a]/15 text-[#ff8ab4]",
    high: "border-[#ff7a33]/55 bg-[#ff7a33]/15 text-[#ffb085]",
    medium: "border-amber-400/50 bg-amber-400/15 text-amber-200",
    low: "border-[#00e0c6]/45 bg-[#00e0c6]/12 text-[#7ef7e8]",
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
      <span className="inline-flex rounded-full border border-[#ff2e97]/45 bg-[#ff2e97]/12 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wide text-[#ff93ca]">
        {origin.replace("_", " ")}
      </span>
    );
  }
  return (
    <span className="inline-flex rounded-full border border-[#00e0c6]/45 bg-[#00e0c6]/12 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wide text-[#7ef7e8]">
      real
    </span>
  );
}
