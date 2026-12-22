import { X } from "lucide-react";
import type { SecurityEventDetail } from "../types/telemetry";
import { OriginBadge, SeverityBadge } from "./SeverityBadge";

interface EventDetailDrawerProps {
  event: SecurityEventDetail | null;
  loading: boolean;
  onClose: () => void;
}

export function EventDetailDrawer({
  event,
  loading,
  onClose,
}: EventDetailDrawerProps) {
  if (!event && !loading) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-[#1a1033]/35 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-label="Event details"
    >
      <div className="flex h-full w-full max-w-2xl flex-col border-l border-soc-border bg-soc-surface shadow-2xl">
        <div className="flex items-center justify-between border-b border-soc-border px-5 py-4">
          <div className="min-w-0">
            <h2 className="text-sm font-semibold text-soc-ink">
              Security Event Detail
            </h2>
            {event && (
              <p className="mt-0.5 truncate font-mono text-[11px] text-soc-muted">
                {event.id}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close event details"
            className="rounded-md border border-soc-border bg-soc-elevated p-1.5 text-[#453c61] transition hover:text-soc-ink"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 text-xs">
          {loading && !event && (
            <p className="text-soc-muted">Loading event evidence...</p>
          )}
          {event && (
            <div className="space-y-5">
              <div className="flex flex-wrap items-center gap-2">
                <SeverityBadge severity={event.severity} />
                <OriginBadge
                  origin={event.data_origin}
                  isSynthetic={event.is_synthetic}
                />
                <span className="rounded-full border border-soc-border bg-soc-elevated px-2 py-0.5 font-mono text-[10px] uppercase text-[#4e2db3]">
                  {event.source_system}
                </span>
                <span className="rounded-full border border-soc-border bg-soc-elevated px-2 py-0.5 font-mono text-[10px] text-[#453c61]">
                  score: {event.severity_score}/100
                </span>
              </div>

              {event.is_synthetic && (
                <div className="rounded-md border border-[#6b46d9]/35 bg-[#f2effd] px-3 py-2 text-[11px] text-[#522ebc]">
                  This record is explicitly tagged as{" "}
                  <strong>{event.data_origin.toUpperCase()}</strong> data for
                  testing/demonstration and is not real production telemetry.
                </div>
              )}

              <div>
                <h3 className="mb-1 font-semibold text-[#453c61]">Description</h3>
                <p className="rounded-md border border-soc-border bg-soc-bg/70 p-3 leading-relaxed text-[#2c224a]">
                  {event.description}
                </p>
              </div>

              <dl className="grid grid-cols-1 gap-x-6 gap-y-2.5 sm:grid-cols-2">
                {[
                  ["Timestamp (UTC)", event.timestamp],
                  ["Ingested At", event.ingested_at],
                  ["Hostname", event.hostname ?? "—"],
                  ["Category", event.event_category],
                  ["Rule ID", event.rule_id ?? "—"],
                  ["Protocol", event.protocol ?? "—"],
                  [
                    "Source",
                    event.source_ip
                      ? `${event.source_ip}${event.source_port ? `:${event.source_port}` : ""}`
                      : "—",
                  ],
                  [
                    "Destination",
                    event.destination_ip
                      ? `${event.destination_ip}${event.destination_port ? `:${event.destination_port}` : ""}`
                      : "—",
                  ],
                  ["Username", event.username ?? "—"],
                  [
                    "Process",
                    event.process_name
                      ? `${event.process_name}${event.process_id ? ` (PID ${event.process_id})` : ""}`
                      : "—",
                  ],
                ].map(([label, value]) => (
                  <div
                    key={label}
                    className="border-b border-soc-border/50 pb-1.5"
                  >
                    <dt className="text-[10px] uppercase tracking-wider text-[#6e6685]">
                      {label}
                    </dt>
                    <dd className="mt-0.5 break-all font-mono text-[11px] text-[#2c224a]">
                      {value}
                    </dd>
                  </div>
                ))}
              </dl>

              <div>
                <h3 className="mb-1 font-semibold text-[#453c61]">
                  Preserved Raw Event Evidence
                </h3>
                <pre className="max-h-72 overflow-auto rounded-md border border-soc-border bg-soc-bg p-3 font-mono text-[11px] leading-relaxed text-[#095d99]">
                  {JSON.stringify(event.raw_event, null, 2)}
                </pre>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
