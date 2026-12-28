import React, { useCallback, useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { toast } from "sonner";
import {
  Bot,
  CheckCircle2,
  ClipboardList,
  History,
  Plus,
  XCircle,
} from "lucide-react";
import { apiRequest, buildQuery } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import type {
  AuditLogEntry,
  PaginatedMeta,
  Patient,
  Referral,
} from "@/types/api";
import { cn } from "@/lib/cn";
import { EmptyState, ErrorState, LoadingState } from "@/components/States";
import { StaggerReveal } from "@/components/motion/StaggerReveal";
import { TrialPeekDrawer } from "@/components/domain/TrialPeekDrawer";
import { SafetyGateBanner } from "@/components/referrals/SafetyGateBanner";
import { AuditTrailTimeline } from "@/components/referrals/AuditTrailTimeline";
import { ApprovalDecisionModal } from "@/components/referrals/ApprovalDecisionModal";
import { ScreeningRunPreviewDrawer } from "@/components/referrals/ScreeningRunPreviewDrawer";
import { ManualDraftDrawer } from "@/components/referrals/ManualDraftDrawer";
import { AnimatedTabs } from "@/components/ui/AnimatedTabs";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { PaginationBar } from "@/components/ui/PaginationBar";
import { DURATION, EASE_CLINICAL } from "@/lib/motion";

const PAGE_SIZE = 20;

const STATUS_TABS = [
  { value: "", label: "All" },
  { value: "PENDING_APPROVAL", label: "Pending" },
  { value: "REFERRED", label: "Referred" },
  { value: "REJECTED", label: "Rejected" },
];

export const ReferralsPage: React.FC = () => {
  const { user } = useAuth();
  const isApprover = user?.role === "approver";

  const [referrals, setReferrals] = useState<Referral[]>([]);
  const [meta, setMeta] = useState<PaginatedMeta | null>(null);
  const [patients, setPatients] = useState<Patient[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [auditMap, setAuditMap] = useState<Record<number, AuditLogEntry[]>>({});
  const [decisionTarget, setDecisionTarget] = useState<{
    referral: Referral;
    action: "approve" | "reject";
  } | null>(null);
  const [peekNct, setPeekNct] = useState<string | null>(null);
  const [previewRunId, setPreviewRunId] = useState<number | null>(null);
  const [draftOpen, setDraftOpen] = useState(false);

  useEffect(() => {
    apiRequest<{ items: Patient[] }>("/patients?page=1&page_size=100")
      .then((res) => setPatients(res.items))
      .catch(() => undefined);
  }, []);

  const patientMap = useMemo(() => {
    const map = new Map<number, Patient>();
    patients.forEach((p) => map.set(p.id, p));
    return map;
  }, [patients]);

  const loadReferrals = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = buildQuery({
        status: statusFilter || undefined,
        page,
        page_size: PAGE_SIZE,
      });
      const resp = await apiRequest<{ items: Referral[]; meta: PaginatedMeta }>(
        `/referrals${qs}`
      );
      setReferrals(resp.items);
      setMeta(resp.meta);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load referrals.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, page]);

  useEffect(() => {
    void loadReferrals();
  }, [loadReferrals]);

  const handleConfirmDecision = async (
    id: number,
    action: "approve" | "reject",
    notes: string
  ) => {
    await apiRequest(`/referrals/${id}/${action}`, {
      method: "PATCH",
      body: JSON.stringify({ notes }),
    });
    toast.success(
      action === "approve"
        ? `Referral #${id} approved as REFERRED.`
        : `Referral #${id} marked REJECTED.`
    );
    await loadReferrals();
    if (auditMap[id]) {
      const logs = await apiRequest<AuditLogEntry[]>(`/referrals/${id}/audit`);
      setAuditMap((prev) => ({ ...prev, [id]: logs }));
    }
  };

  const toggleAudit = async (id: number) => {
    if (auditMap[id]) {
      setAuditMap((prev) => {
        const copy = { ...prev };
        delete copy[id];
        return copy;
      });
      return;
    }
    try {
      const logs = await apiRequest<AuditLogEntry[]>(`/referrals/${id}/audit`);
      setAuditMap((prev) => ({ ...prev, [id]: logs }));
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to load audit log.");
    }
  };

  const resolvePatientLabel = (pid: number) => {
    const pt = patientMap.get(pid);
    return pt ? `${pt.display_name} (${pt.external_code})` : `Patient #${pid}`;
  };

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 border-b border-rule-soft pb-5 sm:flex-row sm:items-end">
        <div>
          <p className="eyebrow text-[10px] text-ink-3">Governance &amp; Audit</p>
          <h1 className="mt-1 font-display text-[26px] font-semibold leading-tight tracking-[-0.02em] text-ink">
            Referral Queue &amp; Approval
          </h1>
          <p className="mt-1 text-[13px] text-ink-2">
            Every agent-drafted and manual referral waits here until an{" "}
            <strong className="text-ink">approver</strong> confirms transition to{" "}
            <span className="font-data text-xs text-ink">REFERRED</span>.
          </p>
        </div>
        <Button variant="primary" onClick={() => setDraftOpen(true)}>
          <Plus className="h-4 w-4" />
          New Manual Draft
        </Button>
      </div>

      {/* 3-Layer Safety Gate Banner */}
      <SafetyGateBanner isApprover={isApprover} role={user?.role} />

      {/* Status Filter Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <AnimatedTabs
          layoutId="referrals-status-tabs"
          value={statusFilter}
          onChange={(next) => {
            setStatusFilter(next);
            setPage(1);
          }}
          tabs={STATUS_TABS}
        />
        {meta && (
          <p className="font-data text-[11px] text-ink-3">
            {meta.total.toLocaleString()} referral{meta.total === 1 ? "" : "s"}
          </p>
        )}
      </div>

      {/* Queue list */}
      {loading ? (
        <LoadingState variant="cards" label="Loading referral queue…" />
      ) : error ? (
        <ErrorState message={error} onRetry={loadReferrals} />
      ) : referrals.length === 0 ? (
        <EmptyState
          icon={<ClipboardList className="h-5 w-5" />}
          title="No referrals in this view"
          subtitle="Run the Pre-Screening Agent from Eligibility & RAG or create a manual pending draft."
          action={
            <Button variant="outline" size="sm" onClick={() => setDraftOpen(true)}>
              <Plus className="h-3.5 w-3.5" />
              New Manual Draft
            </Button>
          }
        />
      ) : (
        <div className="space-y-4">
          <StaggerReveal
            triggerKey={`${page}-${statusFilter}`}
            selector="[data-referral-card]"
            stepMs={22}
            maxAnimated={12}
            className="space-y-3"
          >
            {referrals.map((ref) => {
              const stripe =
                ref.status === "REFERRED"
                  ? "border-l-positive"
                  : ref.status === "REJECTED"
                  ? "border-l-critical"
                  : "border-l-caution";

              const statusVariant =
                ref.status === "REFERRED"
                  ? "positive"
                  : ref.status === "REJECTED"
                  ? "critical"
                  : "caution";

              return (
                <div
                  key={ref.id}
                  data-referral-card
                  className={cn(
                    "rounded-xl border border-rule border-l-[3px] bg-surface p-5 shadow-hairline",
                    stripe
                  )}
                >
                  <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-start">
                    <div className="min-w-0 flex-1 space-y-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-data text-xs font-semibold text-ink-3">
                          #{ref.id}
                        </span>
                        <button
                          type="button"
                          onClick={() => setPeekNct(ref.nct_id)}
                          className="font-data rounded-md bg-ink px-2 py-0.5 text-[11px] font-medium text-surface transition-opacity hover:opacity-85"
                        >
                          {ref.nct_id}
                        </button>
                        <span className="text-[13px] font-semibold text-ink">
                          {resolvePatientLabel(ref.patient_id)}
                        </span>
                        <Badge variant={statusVariant}>{ref.status}</Badge>
                      </div>

                      <p className="text-[13px] leading-relaxed text-ink-2">
                        {ref.rationale || "No rationale provided."}
                      </p>

                      {ref.coordinator_notes && (
                        <p className="rounded-lg border border-rule-soft bg-well/50 px-3 py-1.5 text-xs text-ink-2">
                          <strong className="text-ink">Reviewer notes:</strong>{" "}
                          {ref.coordinator_notes}
                        </p>
                      )}

                      <div className="flex flex-wrap items-center gap-3 font-data text-[10px] text-ink-3">
                        <span>Created {new Date(ref.created_at).toLocaleString()}</span>
                        {ref.approved_at && (
                          <span>
                            Decided {new Date(ref.approved_at).toLocaleString()}
                          </span>
                        )}
                        {ref.screening_run_id && (
                          <button
                            type="button"
                            onClick={() => setPreviewRunId(ref.screening_run_id!)}
                            className="inline-flex items-center gap-1 font-sans text-[11px] font-medium text-clinical hover:underline"
                          >
                            <Bot className="h-3 w-3" />
                            View Screening Run #{ref.screening_run_id}
                          </button>
                        )}
                      </div>
                    </div>

                    <div className="flex shrink-0 flex-wrap items-center gap-2">
                      {isApprover && ref.status !== "REFERRED" && (
                        <>
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() =>
                              setDecisionTarget({ referral: ref, action: "approve" })
                            }
                            className="border-positive/30 bg-positive-soft text-positive hover:bg-positive hover:text-surface"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Approve
                          </Button>
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() =>
                              setDecisionTarget({ referral: ref, action: "reject" })
                            }
                            className="border-critical/30 bg-critical-soft text-critical hover:bg-critical hover:text-surface"
                          >
                            <XCircle className="h-3.5 w-3.5" />
                            Reject
                          </Button>
                        </>
                      )}
                      <Button
                        variant={auditMap[ref.id] ? "secondary" : "outline"}
                        size="sm"
                        onClick={() => void toggleAudit(ref.id)}
                      >
                        <History className="h-3.5 w-3.5" />
                        Audit Trail
                      </Button>
                    </div>
                  </div>

                  <AnimatePresence initial={false}>
                    {auditMap[ref.id] && (
                      <motion.div
                        initial={{ opacity: 0, height: 0 }}
                        animate={{ opacity: 1, height: "auto" }}
                        exit={{ opacity: 0, height: 0 }}
                        transition={{ duration: DURATION.control, ease: EASE_CLINICAL }}
                        className="overflow-hidden"
                      >
                        <AuditTrailTimeline
                          referralId={ref.id}
                          entries={auditMap[ref.id]}
                        />
                      </motion.div>
                    )}
                  </AnimatePresence>
                </div>
              );
            })}
          </StaggerReveal>

          {meta && (
            <PaginationBar
              page={meta.page}
              totalPages={meta.total_pages}
              totalItems={meta.total}
              pageSize={meta.page_size}
              onPageChange={setPage}
              itemLabel="referrals"
            />
          )}
        </div>
      )}

      <ApprovalDecisionModal
        referral={decisionTarget?.referral ?? null}
        action={decisionTarget?.action ?? "approve"}
        patientLabel={
          decisionTarget
            ? resolvePatientLabel(decisionTarget.referral.patient_id)
            : undefined
        }
        onClose={() => setDecisionTarget(null)}
        onConfirm={handleConfirmDecision}
      />

      <ScreeningRunPreviewDrawer
        runId={previewRunId}
        onClose={() => setPreviewRunId(null)}
      />

      <ManualDraftDrawer
        open={draftOpen}
        onOpenChange={setDraftOpen}
        patients={patients}
        onCreated={() => void loadReferrals()}
      />

      <TrialPeekDrawer nctId={peekNct} onClose={() => setPeekNct(null)} />
    </div>
  );
};
