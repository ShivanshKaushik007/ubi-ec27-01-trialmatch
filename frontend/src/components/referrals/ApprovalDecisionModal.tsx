import React, { useEffect, useState } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { AnimatePresence, motion } from "framer-motion";
import { CheckCircle2, X, XCircle } from "lucide-react";
import type { Referral } from "@/types/api";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { FieldLabel, Textarea } from "@/components/ui/Input";
import { StatefulButton, type StatefulButtonState } from "@/components/ui/StatefulButton";
import { DURATION, EASE_CLINICAL } from "@/lib/motion";

export interface ApprovalDecisionModalProps {
  referral: Referral | null;
  action: "approve" | "reject";
  patientLabel?: string;
  onClose: () => void;
  onConfirm: (referralId: number, action: "approve" | "reject", notes: string) => Promise<void>;
}

/** Accessible decision dialog replacing hardcoded approval notes. */
export const ApprovalDecisionModal: React.FC<ApprovalDecisionModalProps> = ({
  referral,
  action,
  patientLabel,
  onClose,
  onConfirm,
}) => {
  const [notes, setNotes] = useState("");
  const [btnState, setBtnState] = useState<StatefulButtonState>("idle");
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (!referral) return;
    setNotes(
      action === "approve"
        ? "Approved after verifying criterion citations and synthetic profile readiness."
        : "Rejected after coordinator review."
    );
    setBtnState("idle");
    setErr(null);
  }, [referral, action]);

  const isApprove = action === "approve";

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!referral) return;
    setBtnState("loading");
    setErr(null);
    try {
      await onConfirm(referral.id, action, notes.trim());
      setBtnState("success");
      window.setTimeout(() => onClose(), 200);
    } catch (error) {
      setErr(error instanceof Error ? error.message : "Decision failed.");
      setBtnState("idle");
    }
  };

  return (
    <Dialog.Root
      open={Boolean(referral)}
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
    >
      <AnimatePresence>
        {referral && (
          <Dialog.Portal forceMount>
            <Dialog.Overlay asChild forceMount>
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                transition={{ duration: DURATION.micro, ease: EASE_CLINICAL }}
                className="fixed inset-0 z-40 bg-ink/25 backdrop-blur-[2px]"
              />
            </Dialog.Overlay>
            <Dialog.Content asChild forceMount>
              <motion.div
                initial={{ opacity: 0, scale: 0.97, y: 6 }}
                animate={{ opacity: 1, scale: 1, y: 0 }}
                exit={{ opacity: 0, scale: 0.97, y: 4 }}
                transition={{ duration: DURATION.control, ease: EASE_CLINICAL }}
                className="fixed left-1/2 top-1/2 z-50 w-[calc(100%-2rem)] max-w-lg -translate-x-1/2 -translate-y-1/2 rounded-2xl border border-rule bg-surface p-5 shadow-overlay focus:outline-none"
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <Dialog.Title className="font-display flex items-center gap-2 text-xl font-semibold text-ink">
                      {isApprove ? (
                        <CheckCircle2 className="h-5 w-5 text-positive" />
                      ) : (
                        <XCircle className="h-5 w-5 text-critical" />
                      )}
                      {isApprove ? "Approve Referral" : "Reject Referral"}
                    </Dialog.Title>
                    <Dialog.Description className="mt-1 text-xs text-ink-3">
                      This transition is recorded atomically in <span className="font-data">audit_log</span> with your approver account.
                    </Dialog.Description>
                  </div>
                  <Dialog.Close asChild>
                    <button
                      type="button"
                      aria-label="Close modal"
                      className="rounded-lg p-1 text-ink-3 hover:bg-well hover:text-ink"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  </Dialog.Close>
                </div>

                <div className="mt-4 flex flex-wrap items-center gap-2 rounded-lg border border-rule-soft bg-well/60 px-3 py-2 text-xs">
                  <span className="font-data text-ink-3">#{referral.id}</span>
                  <Badge variant="mono">{referral.nct_id}</Badge>
                  <span className="font-medium text-ink">
                    {patientLabel ?? `Patient #${referral.patient_id}`}
                  </span>
                  <Badge variant="caution">{referral.status}</Badge>
                </div>

                <form onSubmit={handleSubmit} className="mt-4 space-y-3">
                  <div>
                    <FieldLabel htmlFor="decision-notes">
                      Reviewer notes (recorded in audit trail)
                    </FieldLabel>
                    <Textarea
                      id="decision-notes"
                      rows={3}
                      maxLength={2000}
                      value={notes}
                      onChange={(e) => setNotes(e.target.value)}
                      placeholder="Document rationale for this decision…"
                    />
                  </div>
                  {err && <p className="text-xs text-critical">{err}</p>}
                  <div className="flex items-center justify-end gap-2 pt-1">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={onClose}
                      disabled={btnState === "loading"}
                    >
                      Cancel
                    </Button>
                    <StatefulButton
                      type="submit"
                      size="sm"
                      variant={isApprove ? "positive" : "danger"}
                      state={btnState}
                      loadingLabel={isApprove ? "Approving…" : "Rejecting…"}
                      successLabel={isApprove ? "Referred" : "Rejected"}
                    >
                      {isApprove ? "Confirm REFERRED" : "Confirm REJECTED"}
                    </StatefulButton>
                  </div>
                </form>
              </motion.div>
            </Dialog.Content>
          </Dialog.Portal>
        )}
      </AnimatePresence>
    </Dialog.Root>
  );
};
