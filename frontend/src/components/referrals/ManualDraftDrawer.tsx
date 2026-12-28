import React, { useEffect, useState } from "react";
import { toast } from "sonner";
import { apiRequest } from "@/api/client";
import type { Patient } from "@/types/api";
import { Button } from "@/components/ui/Button";
import { Drawer } from "@/components/ui/Drawer";
import { FieldLabel, Input, Select, Textarea } from "@/components/ui/Input";
import { StatefulButton, type StatefulButtonState } from "@/components/ui/StatefulButton";

export interface ManualDraftDrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  patients: Patient[];
  onCreated: () => void;
}

/** Creates a manual draft referral (backend ALWAYS sets status = PENDING_APPROVAL). */
export const ManualDraftDrawer: React.FC<ManualDraftDrawerProps> = ({
  open,
  onOpenChange,
  patients,
  onCreated,
}) => {
  const [patientId, setPatientId] = useState("");
  const [nctId, setNctId] = useState("");
  const [rationale, setRationale] = useState("");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [btnState, setBtnState] = useState<StatefulButtonState>("idle");

  useEffect(() => {
    if (!open) return;
    setPatientId(patients[0] ? String(patients[0].id) : "");
    setNctId("");
    setRationale("");
    setNotes("");
    setError(null);
    setBtnState("idle");
  }, [open, patients]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleanNct = nctId.trim().toUpperCase();
    if (!/^NCT\d{8}$/.test(cleanNct)) {
      setError("Enter a valid NCT ID (NCT followed by 8 digits).");
      return;
    }
    if (!patientId) {
      setError("Select a synthetic patient profile.");
      return;
    }

    setBtnState("loading");
    setError(null);
    try {
      await apiRequest("/referrals", {
        method: "POST",
        body: JSON.stringify({
          patient_id: Number(patientId),
          nct_id: cleanNct,
          rationale: rationale.trim(),
          coordinator_notes: notes.trim() || null,
        }),
      });
      toast.success(`Draft referral created for ${cleanNct} (PENDING_APPROVAL).`);
      setBtnState("success");
      onCreated();
      window.setTimeout(() => onOpenChange(false), 180);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create draft.");
      setBtnState("idle");
    }
  };

  return (
    <Drawer
      open={open}
      onOpenChange={onOpenChange}
      size="md"
      title="New Draft Referral"
      description="All manually drafted referrals enter PENDING_APPROVAL — never REFERRED directly."
      footer={
        <div className="flex justify-end gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => onOpenChange(false)}
            disabled={btnState === "loading"}
          >
            Cancel
          </Button>
          <StatefulButton
            type="submit"
            form="manual-draft-form"
            size="sm"
            state={btnState}
            loadingLabel="Creating…"
            successLabel="Queued"
          >
            Submit Pending Draft
          </StatefulButton>
        </div>
      }
    >
      <form id="manual-draft-form" onSubmit={handleSubmit} className="space-y-4">
        <div>
          <FieldLabel htmlFor="draft-patient">Synthetic patient</FieldLabel>
          <Select
            id="draft-patient"
            required
            value={patientId}
            onChange={(e) => setPatientId(e.target.value)}
          >
            <option value="">Select patient…</option>
            {patients.map((p) => (
              <option key={p.id} value={p.id}>
                {p.display_name} ({p.external_code})
              </option>
            ))}
          </Select>
        </div>

        <div>
          <FieldLabel htmlFor="draft-nct">Trial NCT ID</FieldLabel>
          <Input
            id="draft-nct"
            required
            placeholder="NCT90000001"
            value={nctId}
            onChange={(e) => setNctId(e.target.value.toUpperCase())}
            className="font-data"
          />
        </div>

        <div>
          <FieldLabel htmlFor="draft-rationale">Clinical rationale</FieldLabel>
          <Textarea
            id="draft-rationale"
            rows={4}
            maxLength={4000}
            value={rationale}
            onChange={(e) => setRationale(e.target.value)}
            placeholder="Summarize supporting inclusion matches and site suitability…"
          />
        </div>

        <div>
          <FieldLabel htmlFor="draft-notes">Coordinator notes (optional)</FieldLabel>
          <Textarea
            id="draft-notes"
            rows={2}
            maxLength={2000}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Follow-up items before approver review…"
          />
        </div>

        {error && (
          <p
            role="alert"
            className="rounded-lg border border-critical/25 bg-critical-soft px-3 py-2 text-xs text-critical"
          >
            {error}
          </p>
        )}
      </form>
    </Drawer>
  );
};
