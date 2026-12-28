import React from "react";
import { History } from "lucide-react";
import type { AuditLogEntry } from "@/types/api";
import { TracingBeam } from "@/components/ui/TracingBeam";
import { Badge } from "@/components/ui/Badge";

export const AuditTrailTimeline: React.FC<{
  referralId: number;
  entries: AuditLogEntry[];
}> = ({ referralId, entries }) => (
  <div className="mt-3 rounded-lg border border-rule-soft bg-well/45 p-4">
    <div className="mb-3 flex items-center gap-1.5">
      <History className="h-3.5 w-3.5 text-clinical" />
      <p className="eyebrow text-[10px] text-ink-2">
        Immutable Audit Trail ({entries.length})
      </p>
    </div>

    {entries.length === 0 ? (
      <p className="text-xs text-ink-3">No audit entries recorded yet.</p>
    ) : (
      <TracingBeam triggerKey={`${referralId}-${entries.length}`}>
        {entries.map((entry) => {
          const isApproved = entry.new_status === "REFERRED";
          const isRejected = entry.new_status === "REJECTED";
          return (
            <div
              key={entry.id}
              className="relative rounded-lg border border-rule-soft bg-surface p-3 text-xs"
            >
              <span
                aria-hidden="true"
                className={
                  isApproved
                    ? "absolute -left-[22px] top-3.5 h-3 w-3 rounded-full border-2 border-surface bg-positive"
                    : isRejected
                    ? "absolute -left-[22px] top-3.5 h-3 w-3 rounded-full border-2 border-surface bg-critical"
                    : "absolute -left-[22px] top-3.5 h-3 w-3 rounded-full border-2 border-surface bg-clinical"
                }
              />

              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="font-data font-semibold text-ink">
                    {entry.action}
                  </span>
                  <Badge
                    variant={
                      isApproved ? "positive" : isRejected ? "critical" : "caution"
                    }
                    className="font-data text-[10px]"
                  >
                    {entry.old_status ?? "NEW"} → {entry.new_status ?? "—"}
                  </Badge>
                </div>
                <span className="font-data text-[10px] text-ink-3">
                  {new Date(entry.created_at).toLocaleString()}
                </span>
              </div>

              <p className="mt-1 text-ink-2">
                Actor:{" "}
                <span className="font-data text-[11px] text-ink">
                  {entry.actor_email}
                </span>
              </p>
              {entry.notes && (
                <p className="mt-1 rounded bg-well/60 px-2 py-1 text-[11px] text-ink-2">
                  {entry.notes}
                </p>
              )}
            </div>
          );
        })}
      </TracingBeam>
    )}
  </div>
);
