import React, { useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { CheckCircle2, XCircle } from "lucide-react";
import type { PipelineRun } from "@/types/api";
import { AnimatedTabs } from "@/components/ui/AnimatedTabs";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/States";
import { DURATION, EASE_CLINICAL } from "@/lib/motion";

export const DqMatrixTable: React.FC<{ runs: PipelineRun[] }> = ({ runs }) => {
  const [selectedId, setSelectedId] = useState<string>(
    runs[0] ? String(runs[0].id) : ""
  );

  useEffect(() => {
    if (runs.length > 0 && !runs.some((r) => String(r.id) === selectedId)) {
      setSelectedId(String(runs[0].id));
    }
  }, [runs, selectedId]);

  if (runs.length === 0) {
    return (
      <EmptyState
        title="No pipeline runs recorded yet"
        subtitle="Run the Bronze → Silver → Gold pipeline to populate automated data quality checks."
      />
    );
  }

  const activeRun = runs.find((r) => String(r.id) === selectedId) ?? runs[0];
  const tabs = runs.map((r) => ({
    value: String(r.id),
    label: `Run #${r.id} · ${r.ingestion_date}`,
  }));

  return (
    <div className="space-y-4">
      {runs.length > 1 && (
        <AnimatedTabs
          tabs={tabs}
          value={String(activeRun.id)}
          onChange={setSelectedId}
          layoutId="dq-run-switcher"
          variant="underline"
        />
      )}

      <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 rounded-lg border border-rule-soft bg-well/60 px-3.5 py-2 text-xs text-ink-2">
        <Badge
          variant={
            activeRun.trigger_mode === "scheduled_weekly"
              ? "info"
              : activeRun.trigger_mode === "incremental"
              ? "clinical"
              : "neutral"
          }
          className="font-data text-[10px] uppercase"
        >
          {activeRun.trigger_mode || "manual"}
        </Badge>
        {activeRun.since_date && (
          <span className="font-data text-[11px] text-ink-3">
            since {activeRun.since_date}
          </span>
        )}
        <span>
          Studies: <strong className="font-data text-ink">{activeRun.studies_count.toLocaleString()}</strong>
        </span>
        {((activeRun.new_studies_count ?? 0) > 0 ||
          (activeRun.updated_studies_count ?? 0) > 0 ||
          (activeRun.unchanged_studies_count ?? 0) > 0) && (
          <span className="font-data text-[11px]">
            <span className="text-positive">+{activeRun.new_studies_count ?? 0} new</span>{" "}
            · <span className="text-caution">~{activeRun.updated_studies_count ?? 0} upd</span>{" "}
            · <span className="text-ink-3">{activeRun.unchanged_studies_count ?? 0} same</span>
          </span>
        )}
        <span>
          Sites: <strong className="font-data text-ink">{activeRun.sites_count.toLocaleString()}</strong>
        </span>
        <span>
          Criteria: <strong className="font-data text-ink">{activeRun.criteria_count.toLocaleString()}</strong>
        </span>
        {(activeRun.chunks_reindexed_count ?? 0) > 0 && (
          <span className="font-data text-[11px] text-clinical">
            {activeRun.chunks_reindexed_count} chunks re-indexed
          </span>
        )}
        <span className="ml-auto">
          <Badge variant={activeRun.dq_passed ? "positive" : "critical"}>
            {activeRun.dq_passed ? "ALL CHECKS PASSED" : "DQ FAILURE"}
          </Badge>
        </span>
      </div>

      <AnimatePresence mode="wait">
        <motion.div
          key={activeRun.id}
          initial={{ opacity: 0, y: 4 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -4 }}
          transition={{ duration: DURATION.micro, ease: EASE_CLINICAL }}
        >
          {activeRun.dq_checks.length === 0 ? (
            <EmptyState title="No DQ checks attached to this run" />
          ) : (
            <div className="overflow-x-auto rounded-lg border border-rule-soft">
              <table className="min-w-full divide-y divide-rule-soft text-[13px]">
                <thead>
                  <tr className="bg-well/70 text-left">
                    <th className="eyebrow px-3.5 py-2.5 text-ink-3">Check</th>
                    <th className="eyebrow px-3 py-2.5 text-ink-3">Status</th>
                    <th className="eyebrow px-3 py-2.5 text-ink-3">Severity</th>
                    <th className="eyebrow px-3 py-2.5 text-ink-3">Failed / Total</th>
                    <th className="eyebrow px-3.5 py-2.5 text-ink-3">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-rule-soft bg-surface">
                  {activeRun.dq_checks.map((dq) => {
                    const failPct =
                      dq.total_count > 0
                        ? Math.min(100, Math.round((dq.failed_count / dq.total_count) * 100))
                        : 0;
                    return (
                      <tr key={dq.id} className="transition-colors hover:bg-well/40">
                        <td className="whitespace-nowrap px-3.5 py-2.5 font-data text-xs font-medium text-ink">
                          {dq.check_name}
                        </td>
                        <td className="whitespace-nowrap px-3 py-2.5">
                          <Badge variant={dq.passed ? "positive" : "critical"}>
                            {dq.passed ? (
                              <CheckCircle2 className="h-3 w-3" />
                            ) : (
                              <XCircle className="h-3 w-3" />
                            )}
                            {dq.passed ? "PASS" : "FAIL"}
                          </Badge>
                        </td>
                        <td className="whitespace-nowrap px-3 py-2.5 font-data text-[11px] uppercase text-ink-3">
                          {dq.severity}
                        </td>
                        <td className="whitespace-nowrap px-3 py-2.5">
                          <div className="flex items-center gap-2">
                            <span className="font-data text-xs text-ink">
                              {dq.failed_count.toLocaleString()} / {dq.total_count.toLocaleString()}
                            </span>
                            <div className="hidden h-1 w-12 overflow-hidden rounded-full bg-well sm:block">
                              <div
                                className={
                                  dq.failed_count > 0
                                    ? "h-full rounded-full bg-critical"
                                    : "h-full rounded-full bg-positive"
                                }
                                style={{ width: dq.failed_count > 0 ? `${Math.max(8, failPct)}%` : "100%" }}
                              />
                            </div>
                          </div>
                        </td>
                        <td className="px-3.5 py-2.5 text-xs text-ink-2">
                          {dq.details}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </motion.div>
      </AnimatePresence>
    </div>
  );
};
