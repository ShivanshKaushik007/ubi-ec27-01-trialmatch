import React from "react";
import { motion } from "framer-motion";
import { BarChart3 } from "lucide-react";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/Popover";
import { DURATION, EASE_CLINICAL } from "@/lib/motion";

const FACTOR_META: Array<{ key: string; label: string; max: number }> = [
  { key: "condition_match", label: "Condition match", max: 50 },
  { key: "site_proximity", label: "Site proximity", max: 20 },
  { key: "phase_readiness", label: "Phase readiness", max: 15 },
  { key: "lab_readiness", label: "Lab readiness", max: 15 },
];

export interface FitScoreBreakdownProps {
  fitScore: number;
  breakdown: Record<string, number>;
}

/**
 * Surfaces `score_breakdown` from trial_search.py in an accessible popover
 * so coordinators can inspect why a study ranked where it did.
 */
export const FitScoreBreakdown: React.FC<FitScoreBreakdownProps> = ({
  fitScore,
  breakdown,
}) => (
  <Popover>
    <PopoverTrigger asChild>
      <button
        type="button"
        className="inline-flex items-center gap-1 rounded-md border border-rule-soft bg-well/70 px-2 py-0.5 text-[11px] font-medium text-ink-2 transition-colors hover:border-clinical/25 hover:bg-clinical-soft hover:text-clinical"
      >
        <BarChart3 className="h-3 w-3" />
        Breakdown
      </button>
    </PopoverTrigger>
    <PopoverContent className="w-72">
      <div className="mb-3 flex items-baseline justify-between border-b border-rule-soft pb-2">
        <div>
          <p className="eyebrow text-[10px] text-ink-3">Non-Demographic Score</p>
          <p className="text-xs text-ink-2">Transparent clinical fit weights</p>
        </div>
        <span className="font-data text-lg font-semibold text-clinical">
          {Math.round(fitScore)}/100
        </span>
      </div>
      <div className="space-y-2.5">
        {FACTOR_META.map(({ key, label, max }) => {
          const val = Number(breakdown[key] ?? 0);
          const pct = Math.max(0, Math.min(100, (val / max) * 100));
          return (
            <div key={key} className="space-y-1">
              <div className="flex items-center justify-between text-xs">
                <span className="text-ink-2">{label}</span>
                <span className="font-data font-medium text-ink">
                  {val.toFixed(1).replace(/\.0$/, "")} / {max}
                </span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-well">
                <motion.div
                  initial={{ width: 0 }}
                  animate={{ width: `${pct}%` }}
                  transition={{ duration: DURATION.sweep * 0.65, ease: EASE_CLINICAL }}
                  className="h-full rounded-full bg-clinical"
                />
              </div>
            </div>
          );
        })}
      </div>
      <p className="mt-3 border-t border-rule-soft pt-2 text-[11px] leading-snug text-ink-3">
        Age and sex protocol bounds are evaluated separately and never hidden in this score.
      </p>
    </PopoverContent>
  </Popover>
);
