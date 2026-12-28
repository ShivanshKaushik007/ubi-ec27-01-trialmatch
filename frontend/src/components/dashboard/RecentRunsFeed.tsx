import React from "react";
import { useNavigate } from "react-router-dom";
import { ArrowUpRight, Bot } from "lucide-react";
import type { ScreeningRun } from "@/types/api";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/States";

function recVariant(rec: string) {
  const up = rec.toUpperCase();
  if (up === "REFER" || up === "LIKELY_ELIGIBLE") return "positive";
  if (up === "DO_NOT_REFER" || up === "INELIGIBLE") return "critical";
  return "caution";
}

export const RecentRunsFeed: React.FC<{ runs: ScreeningRun[] }> = ({ runs }) => {
  const navigate = useNavigate();

  if (runs.length === 0) {
    return (
      <EmptyState
        icon={<Bot className="h-5 w-5" />}
        title="No screening runs yet"
        subtitle="Launch the Pre-Screening Agent from Eligibility & RAG to see trace activity here."
      />
    );
  }

  return (
    <div className="divide-y divide-rule-soft">
      {runs.map((run) => (
        <button
          key={run.id}
          type="button"
          onClick={() =>
            navigate(`/eligibility?nct_id=${run.nct_id}&patient_id=${run.patient_id}`)
          }
          className="group flex w-full items-start justify-between gap-3 py-3 text-left transition-colors hover:bg-well/40 first:pt-1 last:pb-1 rounded-lg px-2 -mx-2"
        >
          <div className="min-w-0 space-y-1">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="font-data rounded-md bg-ink px-1.5 py-0.5 text-[10px] font-medium text-surface">
                {run.nct_id}
              </span>
              <Badge variant={recVariant(run.recommendation)}>{run.recommendation}</Badge>
            </div>
            <p className="text-xs text-ink-2">
              Run <span className="font-data">#{run.id}</span> · Patient{" "}
              <span className="font-data">#{run.patient_id}</span>
              {run.duration_ms ? (
                <>
                  {" "}
                  · <span className="font-data">{run.duration_ms} ms</span>
                </>
              ) : null}
            </p>
            <p className="font-data text-[10px] text-ink-3">
              {new Date(run.created_at).toLocaleString()}
            </p>
          </div>
          <ArrowUpRight className="mt-1 h-3.5 w-3.5 shrink-0 text-ink-3 transition-transform duration-150 group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-clinical" />
        </button>
      ))}
    </div>
  );
};
