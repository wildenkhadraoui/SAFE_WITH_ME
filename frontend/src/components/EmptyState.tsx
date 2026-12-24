import type { LucideIcon } from "lucide-react";

interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  description: string;
  phaseLabel?: string;
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  phaseLabel,
}: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-soc-border bg-soc-surface/60 px-6 py-12 text-center">
      <div className="mb-3 rounded-full border border-soc-border bg-soc-elevated p-3 text-soc-muted">
        <Icon className="h-6 w-6" />
      </div>
      <h3 className="text-sm font-semibold text-[#e2e8ff]">{title}</h3>
      <p className="mt-1.5 max-w-md text-xs leading-relaxed text-soc-muted">
        {description}
      </p>
      {phaseLabel && (
        <span className="mt-3 rounded-full border border-[#00d4ff]/40 bg-[#00d4ff]/12 px-2.5 py-0.5 font-mono text-[11px] text-[#7be6ff]">
          {phaseLabel}
        </span>
      )}
    </div>
  );
}
