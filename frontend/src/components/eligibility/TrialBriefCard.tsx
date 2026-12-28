import React, { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { ChevronDown, ChevronUp } from "lucide-react";
import type { TrialDetail } from "@/types/api";
import { Badge } from "@/components/ui/Badge";
import { DURATION, EASE_CLINICAL } from "@/lib/motion";

export const TrialBriefCard: React.FC<{ trial: TrialDetail }> = ({ trial }) => {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="rounded-xl border border-rule bg-surface p-5 shadow-hairline">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge variant="mono">{trial.nct_id}</Badge>
          <Badge variant="clinical">{trial.primary_condition}</Badge>
          <Badge variant="info">{trial.phases}</Badge>
          <Badge variant="positive">{trial.overall_status}</Badge>
          {trial.healthy_volunteers && (
            <Badge variant="neutral">Healthy volunteers</Badge>
          )}
        </div>
        <span className="font-data text-[11px] text-ink-3">
          Age {trial.minimum_age_raw || trial.min_age_years || "Any"}–
          {trial.maximum_age_raw || trial.max_age_years || "Any"} · Sex {trial.sex}
        </span>
      </div>

      <h2 className="mt-2.5 text-[16px] font-semibold leading-snug text-ink">
        {trial.brief_title}
      </h2>

      {trial.brief_summary && (
        <p className="mt-2 line-clamp-3 text-[13px] leading-relaxed text-ink-2">
          {trial.brief_summary}
        </p>
      )}

      {(trial.arms_interventions_text || trial.criteria.length > 0) && (
        <div className="mt-3 border-t border-rule-soft pt-3">
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-clinical hover:underline"
          >
            {expanded ? (
              <ChevronUp className="h-3.5 w-3.5" />
            ) : (
              <ChevronDown className="h-3.5 w-3.5" />
            )}
            {expanded
              ? "Hide protocol preview"
              : `Preview arms & ${trial.criteria.length} parsed criteria`}
          </button>

          <AnimatePresence initial={false}>
            {expanded && (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: "auto" }}
                exit={{ opacity: 0, height: 0 }}
                transition={{ duration: DURATION.control, ease: EASE_CLINICAL }}
                className="overflow-hidden"
              >
                <div className="mt-3 space-y-3">
                  {trial.arms_interventions_text && (
                    <div>
                      <p className="eyebrow mb-1 text-[10px] text-ink-3">
                        Arms &amp; Interventions
                      </p>
                      <p className="whitespace-pre-line rounded-lg border border-rule-soft bg-well/50 p-3 text-xs leading-relaxed text-ink-2">
                        {trial.arms_interventions_text}
                      </p>
                    </div>
                  )}
                  {trial.criteria.length > 0 && (
                    <div>
                      <p className="eyebrow mb-1.5 text-[10px] text-ink-3">
                        Parsed Criteria Preview (first 8)
                      </p>
                      <ul className="space-y-1 text-xs">
                        {trial.criteria.slice(0, 8).map((c) => (
                          <li
                            key={c.id}
                            className="flex items-start gap-2 rounded-md border border-rule-soft bg-canvas/60 px-2.5 py-1.5 text-ink-2"
                          >
                            <span className="font-data shrink-0 text-[10px] uppercase text-ink-3">
                              {c.criterion_type.slice(0, 4)} #{c.criterion_index}
                            </span>
                            <span>{c.criterion_text}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      )}
    </div>
  );
};
