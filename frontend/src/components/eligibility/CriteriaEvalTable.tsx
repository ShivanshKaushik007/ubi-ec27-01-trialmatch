import React, { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { AlertTriangle, ArrowRight, FileDown } from "lucide-react";
import { apiDownload } from "@/api/client";
import type { ScreeningRun } from "@/types/api";
import { cn } from "@/lib/cn";
import { resolveMissingLabKey } from "@/lib/labs";
import { FitScoreRing } from "@/components/motion/FitScoreRing";
import { StaggerReveal } from "@/components/motion/StaggerReveal";
import { AnimatedTabs } from "@/components/ui/AnimatedTabs";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { StatefulButton, type StatefulButtonState } from "@/components/ui/StatefulButton";
import { EmptyState } from "@/components/States";

type EvalFilter = "all" | "met" | "not_met" | "unknown" | "missing_lab";

function methodBadgeVariant(method: string) {
  const m = method.toLowerCase();
  if (m === "rule") return "clinical";
  if (m === "llm") return "info";
  return "neutral";
}

function methodLabel(method: string) {
  const m = method.toLowerCase();
  if (m === "rule+llm") return "RULE + LLM";
  return m.toUpperCase();
}

function buildPatientLabLink(
  patientId: number,
  missingLab?: string | null,
  missingLabKey?: string | null
): string {
  const params = new URLSearchParams({ edit: String(patientId) });
  const key = resolveMissingLabKey(missingLab, missingLabKey);
  if (key) {
    params.set("highlight_lab", key);
  }
  return `/patients?${params.toString()}`;
}

export const CriteriaEvalTable: React.FC<{ run: ScreeningRun }> = ({ run }) => {
  const navigate = useNavigate();
  const [filter, setFilter] = useState<EvalFilter>("all");
  const [exportState, setExportState] = useState<StatefulButtonState>("idle");

  const handleExportPdf = async () => {
    setExportState("loading");
    try {
      const { filename } = await apiDownload(
        `/screening/${run.id}/export/pdf`,
        `trialmatch-screening-${run.id}-${run.nct_id}.pdf`
      );
      setExportState("success");
      toast.success(`Downloaded ${filename}`);
      window.setTimeout(() => setExportState("idle"), 1400);
    } catch (err) {
      setExportState("idle");
      toast.error(err instanceof Error ? err.message : "PDF export failed.");
    }
  };

  const counts = useMemo(() => {
    const evals = run.criteria_evaluation || [];
    return {
      all: evals.length,
      met: evals.filter((c) => c.status === "met").length,
      not_met: evals.filter((c) => c.status === "not_met").length,
      unknown: evals.filter((c) => c.status === "unknown").length,
      missing_lab: evals.filter((c) => Boolean(c.missing_lab)).length,
    };
  }, [run]);

  const missingLabSummary = useMemo(() => {
    const map = new Map<
      string,
      { id: string; label: string; key?: string; count: number }
    >();
    for (const c of run.criteria_evaluation || []) {
      if (!c.missing_lab) continue;
      const resolvedKey = resolveMissingLabKey(c.missing_lab, c.missing_lab_key);
      const id = resolvedKey ?? c.missing_lab.trim().toLowerCase();
      const existing = map.get(id);
      if (existing) {
        existing.count += 1;
      } else {
        map.set(id, {
          id,
          label: c.missing_lab,
          key: resolvedKey,
          count: 1,
        });
      }
    }
    return Array.from(map.values());
  }, [run]);

  const filtered = useMemo(() => {
    const evals = run.criteria_evaluation || [];
    if (filter === "all") return evals;
    if (filter === "missing_lab") return evals.filter((c) => Boolean(c.missing_lab));
    return evals.filter((c) => c.status === filter);
  }, [run, filter]);

  const recUpper = run.recommendation.toUpperCase();
  const verdictTone =
    recUpper === "REFER" || recUpper === "LIKELY_ELIGIBLE"
      ? "border-positive/25 bg-positive-soft/75"
      : recUpper === "DO_NOT_REFER" || recUpper === "INELIGIBLE"
      ? "border-critical/25 bg-critical-soft/75"
      : "border-clinical/25 bg-clinical-soft/75";

  return (
    <div className="space-y-4">
      {/* Verdict banner */}
      <div
        className={cn(
          "flex flex-col justify-between gap-4 rounded-xl border p-5 sm:flex-row sm:items-center",
          verdictTone
        )}
      >
        <div className="flex items-center gap-4">
          {run.fit_score !== null && run.fit_score !== undefined && (
            <FitScoreRing score={run.fit_score} size={62} strokeWidth={5} />
          )}
          <div>
            <p className="eyebrow text-[10px] text-ink-2">Agent Recommendation</p>
            <p className="font-display mt-0.5 text-[24px] font-semibold leading-tight text-ink">
              {run.recommendation}
            </p>
            <p className="font-data mt-1 text-[11px] text-ink-2">
              Run #{run.id} · {run.duration_ms ?? 0} ms · {run.status}
              {run.error_message ? ` · ${run.error_message}` : ""}
            </p>
          </div>
        </div>

        <div className="flex flex-col items-start gap-2 sm:items-end">
          {run.draft_referral_id && (
            <Badge variant="caution">
              Draft #{run.draft_referral_id} → PENDING_APPROVAL
            </Badge>
          )}
          <div className="flex flex-wrap items-center gap-2">
            <StatefulButton
              variant="outline"
              size="sm"
              state={exportState}
              loadingLabel="Exporting…"
              successLabel="Downloaded"
              onClick={() => void handleExportPdf()}
              className="bg-surface"
            >
              <FileDown className="h-3.5 w-3.5" />
              Export PDF
            </StatefulButton>
            {run.draft_referral_id && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => navigate("/referrals")}
                className="bg-surface"
              >
                Open Referral Queue
                <ArrowRight className="h-3.5 w-3.5" />
              </Button>
            )}
          </div>
        </div>
      </div>

      {/* Consolidated FR-G02 Missing Labs Callout */}
      {missingLabSummary.length > 0 && (
        <div
          className="rounded-xl border border-caution/30 bg-caution-soft/65 p-4"
          role="region"
          aria-label="Missing profile labs"
        >
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-2.5">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-caution" />
              <div>
                <p className="text-xs font-semibold text-ink">
                  Missing profile labs ({missingLabSummary.length} unique ·{" "}
                  {counts.missing_lab}{" "}
                  {counts.missing_lab === 1 ? "criterion" : "criteria"} affected)
                </p>
                <p className="mt-0.5 text-[11px] text-ink-2">
                  Click any lab to open Patient #{run.patient_id}&apos;s profile with that field highlighted.
                </p>
              </div>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setFilter("missing_lab")}
              className="shrink-0 border-caution/30 bg-surface text-caution hover:bg-caution-soft"
            >
              Filter affected ({counts.missing_lab})
            </Button>
          </div>
          <div className="mt-3 flex flex-wrap gap-1.5">
            {missingLabSummary.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() =>
                  navigate(
                    buildPatientLabLink(run.patient_id, item.label, item.key)
                  )
                }
                className="inline-flex items-center gap-1.5 rounded-md border border-caution/30 bg-surface px-2.5 py-1 text-[11px] font-medium text-caution shadow-hairline transition-colors hover:border-caution/60 hover:bg-caution-soft"
              >
                <span className="font-data">{item.label}</span>
                {item.count > 1 && (
                  <span className="font-data rounded bg-caution-soft px-1 text-[10px]">
                    ×{item.count}
                  </span>
                )}
                <ArrowRight className="h-3 w-3 shrink-0" />
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Tally & status filter tabs (highlights FR-G02 missing_lab bonus) */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <AnimatedTabs
          layoutId="criteria-eval-filter"
          value={filter}
          onChange={setFilter}
          variant="underline"
          tabs={[
            { value: "all", label: "All", count: counts.all },
            { value: "met", label: "Met", count: counts.met },
            { value: "not_met", label: "Not Met", count: counts.not_met },
            { value: "unknown", label: "Unknown", count: counts.unknown },
            {
              value: "missing_lab",
              label: "Missing Lab",
              count: counts.missing_lab,
              tone: "caution",
            },
          ]}
        />
      </div>

      {/* Criterion-by-criterion evaluation table */}
      {filtered.length === 0 ? (
        <EmptyState
          title="No criteria match this status filter"
          subtitle="Switch back to All to inspect the complete evaluation."
        />
      ) : (
        <StaggerReveal
          triggerKey={`${run.id}-${filter}`}
          selector="[data-eval-row]"
          stepMs={24}
          maxAnimated={15}
          className="overflow-x-auto rounded-xl border border-rule bg-surface shadow-hairline"
        >
          <table className="min-w-full divide-y divide-rule-soft text-xs">
            <thead>
              <tr className="bg-well/70 text-left">
                <th className="eyebrow px-3.5 py-2.5 text-ink-3">Criterion &amp; Citation</th>
                <th className="eyebrow px-3 py-2.5 text-ink-3">Status</th>
                <th className="eyebrow px-3 py-2.5 text-ink-3">Method</th>
                <th className="eyebrow px-3.5 py-2.5 text-ink-3">Rationale</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-rule-soft">
              {filtered.map((c) => {
                const borderAccent =
                  c.status === "met"
                    ? "border-l-positive"
                    : c.status === "not_met"
                    ? "border-l-critical"
                    : "border-l-caution";

                return (
                  <tr
                    key={`${c.criterion_index}-${c.citation}`}
                    data-eval-row
                    className={cn(
                      "border-l-2 transition-colors hover:bg-well/35",
                      borderAccent
                    )}
                  >
                    <td className="px-3.5 py-3 align-top">
                      <p className="text-[13px] font-medium leading-snug text-ink">
                        {c.criterion_text}
                      </p>
                      <span className="font-data mt-1.5 inline-block rounded-md border border-rule-soft bg-well px-1.5 py-0.5 text-[10px] text-ink-2">
                        {c.citation}
                      </span>
                    </td>
                    <td className="whitespace-nowrap px-3 py-3 align-top">
                      <Badge
                        variant={
                          c.status === "met"
                            ? "positive"
                            : c.status === "not_met"
                            ? "critical"
                            : "caution"
                        }
                      >
                        {c.status.replace("_", " ").toUpperCase()}
                      </Badge>
                    </td>
                    <td className="whitespace-nowrap px-3 py-3 align-top">
                      <Badge variant={methodBadgeVariant(c.evaluation_method)} className="font-data text-[10px]">
                        {methodLabel(c.evaluation_method)}
                      </Badge>
                    </td>
                    <td className="px-3.5 py-3 align-top text-xs leading-relaxed text-ink-2">
                      <p>{c.rationale}</p>
                      {c.missing_lab && (
                        <button
                          type="button"
                          onClick={() =>
                            navigate(
                              buildPatientLabLink(
                                run.patient_id,
                                c.missing_lab,
                                c.missing_lab_key
                              )
                            )
                          }
                          className="mt-1.5 inline-flex items-center gap-1.5 rounded-md border border-caution/25 bg-caution-soft px-2 py-1 text-[11px] font-medium text-caution transition-opacity hover:opacity-85"
                        >
                          <AlertTriangle className="h-3 w-3 shrink-0" />
                          <span>
                            Missing lab: <span className="font-data">{c.missing_lab}</span>
                          </span>
                          <span className="underline">Update profile</span>
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </StaggerReveal>
      )}
    </div>
  );
};
