import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { ArrowRight, FileDown } from "lucide-react";
import { apiDownload, apiRequest } from "@/api/client";
import type { ScreeningRun } from "@/types/api";
import { FitScoreRing } from "@/components/motion/FitScoreRing";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Drawer } from "@/components/ui/Drawer";
import { StatefulButton, type StatefulButtonState } from "@/components/ui/StatefulButton";
import { EmptyState, ErrorState, LoadingState } from "@/components/States";

export const ScreeningRunPreviewDrawer: React.FC<{
  runId: number | null;
  onClose: () => void;
}> = ({ runId, onClose }) => {
  const navigate = useNavigate();
  const [run, setRun] = useState<ScreeningRun | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [exportState, setExportState] = useState<StatefulButtonState>("idle");

  const handleExportPdf = async () => {
    if (!run) return;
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

  useEffect(() => {
    if (!runId) return;
    setLoading(true);
    setError(null);
    apiRequest<ScreeningRun>(`/screening/${runId}`)
      .then((res) => setRun(res))
      .catch((err) => {
        setRun(null);
        setError(err instanceof Error ? err.message : "Could not load screening run.");
      })
      .finally(() => setLoading(false));
  }, [runId]);

  return (
    <Drawer
      open={Boolean(runId)}
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
      size="lg"
      title={runId ? `Screening Run #${runId}` : "Screening Run"}
      description="Linked Pre-Screening Agent evidence (read-only snapshot)."
      footer={
        run ? (
          <div className="flex flex-wrap items-center justify-between gap-2">
            <StatefulButton
              variant="outline"
              size="sm"
              state={exportState}
              loadingLabel="Exporting…"
              successLabel="Downloaded"
              onClick={() => void handleExportPdf()}
            >
              <FileDown className="h-3.5 w-3.5" />
              Export PDF
            </StatefulButton>
            <div className="flex items-center gap-2">
              <Button variant="outline" size="sm" onClick={onClose}>
                Close
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={() => {
                  onClose();
                  navigate(
                    `/eligibility?nct_id=${run.nct_id}&patient_id=${run.patient_id}`
                  );
                }}
              >
                Open Full Evaluation
                <ArrowRight className="h-3.5 w-3.5" />
              </Button>
            </div>
          </div>
        ) : undefined
      }
    >
      {loading ? (
        <LoadingState label="Loading linked agent run…" />
      ) : error ? (
        <ErrorState message={error} />
      ) : !run ? (
        <EmptyState title="Screening run unavailable" />
      ) : (
        <div className="space-y-5">
          <div className="flex items-center justify-between gap-4 rounded-xl border border-rule-soft bg-well/55 p-4">
            <div>
              <div className="flex flex-wrap items-center gap-1.5">
                <Badge variant="mono">{run.nct_id}</Badge>
                <Badge variant="clinical">{run.recommendation}</Badge>
              </div>
              <p className="font-data mt-1.5 text-[11px] text-ink-3">
                Patient #{run.patient_id} · {run.duration_ms ?? 0} ms ·{" "}
                {new Date(run.created_at).toLocaleString()}
              </p>
            </div>
            {run.fit_score !== null && run.fit_score !== undefined && (
              <FitScoreRing score={run.fit_score} size={56} strokeWidth={5} />
            )}
          </div>

          <section className="space-y-2">
            <p className="eyebrow text-[10px] text-ink-3">
              Criteria Summary ({run.criteria_evaluation.length})
            </p>
            <div className="space-y-2">
              {run.criteria_evaluation.slice(0, 10).map((c, idx) => (
                <div
                  key={`${c.criterion_index}-${idx}`}
                  className="rounded-lg border border-rule-soft bg-surface p-3 text-xs"
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className="font-medium text-ink">{c.criterion_text}</p>
                    <Badge
                      variant={
                        c.status === "met"
                          ? "positive"
                          : c.status === "not_met"
                          ? "critical"
                          : "caution"
                      }
                    >
                      {c.status.toUpperCase()}
                    </Badge>
                  </div>
                  <p className="mt-1 text-ink-2">{c.rationale}</p>
                  <p className="font-data mt-1 text-[10px] text-ink-3">{c.citation}</p>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}
    </Drawer>
  );
};
