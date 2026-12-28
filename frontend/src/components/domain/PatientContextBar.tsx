import React from "react";
import { Scale, X } from "lucide-react";
import type { Patient } from "@/types/api";
import { Badge } from "@/components/ui/Badge";

export interface PatientContextBarProps {
  patient: Patient;
  onClear?: () => void;
}

/** Active patient context strip explaining non-demographic ranking fairness. */
export const PatientContextBar: React.FC<PatientContextBarProps> = ({
  patient,
  onClear,
}) => {
  const labCount = Object.values(patient.lab_flags || {}).filter(
    (v) => v !== null && v !== undefined && String(v).trim() !== ""
  ).length;

  return (
    <div className="flex flex-col justify-between gap-3 rounded-xl border border-clinical/20 bg-clinical-soft/75 px-4 py-3 sm:flex-row sm:items-center">
      <div className="min-w-0 space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="eyebrow text-[10px] text-clinical">Ranking For</span>
          <span className="text-[13px] font-semibold text-ink">
            {patient.display_name}
          </span>
          <span className="font-data text-[11px] text-ink-2">
            {patient.external_code} · {patient.age}y {patient.sex} ·{" "}
            {patient.city ? `${patient.city}, ` : ""}
            {patient.country} · {labCount} labs
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-ink-2">
          <Scale className="h-3.5 w-3.5 shrink-0 text-clinical" />
          <span>
            Fit score uses <strong className="text-ink">non-demographic factors only</strong>{" "}
            (condition, phase, site proximity, lab readiness). Published age/sex protocol gates are displayed separately.
          </span>
        </div>
      </div>

      <div className="flex shrink-0 flex-wrap items-center gap-1.5">
        {patient.diagnoses.slice(0, 2).map((d) => (
          <Badge key={d} variant="neutral">
            {d}
          </Badge>
        ))}
        {onClear && (
          <button
            type="button"
            onClick={onClear}
            aria-label="Clear selected patient"
            className="ml-1 inline-flex items-center gap-1 rounded-md border border-rule bg-surface px-2 py-1 text-[11px] font-medium text-ink-2 hover:bg-well hover:text-ink"
          >
            <X className="h-3 w-3" />
            Clear
          </button>
        )}
      </div>
    </div>
  );
};
