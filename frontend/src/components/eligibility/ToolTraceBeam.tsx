import React, { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { AlertCircle, Bot, ChevronDown, ChevronUp } from "lucide-react";
import type { ToolTraceEntry } from "@/types/api";
import { TracingBeam } from "@/components/ui/TracingBeam";
import { DURATION, EASE_CLINICAL } from "@/lib/motion";

export const ToolTraceBeam: React.FC<{
  runId: number;
  trace: ToolTraceEntry[];
}> = ({ runId, trace }) => {
  const [open, setOpen] = useState(true);
  const [rawOpenStep, setRawOpenStep] = useState<number | null>(null);

  return (
    <div className="rounded-xl border border-rule bg-surface shadow-hairline">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between px-5 py-3.5 text-left"
      >
        <span className="inline-flex items-center gap-2">
          <Bot className="h-4 w-4 text-clinical" />
          <span className="text-[13px] font-semibold text-ink">
            LangGraph Tool-Call Trace
          </span>
          <span className="font-data rounded-md bg-well px-1.5 py-0.5 text-[10px] text-ink-3">
            {trace.length} steps
          </span>
        </span>
        {open ? (
          <ChevronUp className="h-4 w-4 text-ink-3" />
        ) : (
          <ChevronDown className="h-4 w-4 text-ink-3" />
        )}
      </button>

      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: DURATION.control, ease: EASE_CLINICAL }}
            className="overflow-hidden border-t border-rule-soft"
          >
            <div className="p-5">
              <TracingBeam triggerKey={`${runId}-${open}`}>
                {trace.map((step) => {
                  const showInputs = rawOpenStep === step.step;
                  return (
                    <div
                      key={step.step}
                      className="relative rounded-lg border border-rule-soft bg-canvas/55 p-3.5"
                    >
                      <span
                        aria-hidden="true"
                        className="font-data absolute -left-[26px] top-3.5 flex h-5 w-5 items-center justify-center rounded-full border border-clinical/30 bg-surface text-[9px] font-semibold text-clinical"
                      >
                        {step.step}
                      </span>

                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-data text-xs font-semibold text-clinical">
                          {step.tool_name}()
                        </span>
                        <div className="flex items-center gap-2">
                          <span className="font-data rounded bg-well px-1.5 py-0.5 text-[10px] text-ink-3">
                            {step.duration_ms} ms
                          </span>
                          <button
                            type="button"
                            onClick={() =>
                              setRawOpenStep(showInputs ? null : step.step)
                            }
                            className="text-[11px] font-medium text-ink-3 hover:text-ink"
                          >
                            {showInputs ? "Hide inputs" : "Inputs"}
                          </button>
                        </div>
                      </div>

                      <p className="mt-1.5 text-xs leading-relaxed text-ink-2">
                        {step.output_summary}
                      </p>

                      {step.error && (
                        <p className="mt-2 inline-flex items-center gap-1 rounded bg-critical-soft px-2 py-1 text-[11px] text-critical">
                          <AlertCircle className="h-3 w-3" />
                          {step.error}
                        </p>
                      )}

                      {showInputs && (
                        <pre className="font-data mt-2 overflow-x-auto rounded-md border border-rule-soft bg-well/70 p-2.5 text-[10px] text-ink-2">
                          {JSON.stringify(step.inputs, null, 2)}
                        </pre>
                      )}
                    </div>
                  );
                })}
              </TracingBeam>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};
