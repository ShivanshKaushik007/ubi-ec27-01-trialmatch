import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowUpRight, Edit2, MapPin, MessageSquareText, Pill, Search } from "lucide-react";
import { apiRequest } from "@/api/client";
import type { Patient, Referral, ScreeningRun } from "@/types/api";
import { formatLabChip, getLabLabel } from "@/lib/labs";
import { AnimatedTabs } from "@/components/ui/AnimatedTabs";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Drawer } from "@/components/ui/Drawer";
import { EmptyState, LoadingState } from "@/components/States";

type InspectorTab = "overview" | "runs" | "referrals";

export interface PatientInspectorDrawerProps {
  patient: Patient | null;
  onClose: () => void;
  onEdit: (patient: Patient) => void;
}

export const PatientInspectorDrawer: React.FC<PatientInspectorDrawerProps> = ({
  patient,
  onClose,
  onEdit,
}) => {
  const navigate = useNavigate();
  const [tab, setTab] = useState<InspectorTab>("overview");
  const [runs, setRuns] = useState<ScreeningRun[]>([]);
  const [referrals, setReferrals] = useState<Referral[]>([]);
  const [loadingRelated, setLoadingRelated] = useState(false);

  useEffect(() => {
    if (!patient) return;
    setTab("overview");
    setLoadingRelated(true);
    Promise.all([
      apiRequest<ScreeningRun[]>(`/screening?patient_id=${patient.id}&limit=10`).catch(
        () => [] as ScreeningRun[]
      ),
      apiRequest<{ items: Referral[] }>(
        `/referrals?patient_id=${patient.id}&page=1&page_size=20`
      )
        .then((r) => r.items)
        .catch(() => [] as Referral[]),
    ])
      .then(([runData, refData]) => {
        setRuns(runData);
        setReferrals(refData);
      })
      .finally(() => setLoadingRelated(false));
  }, [patient]);

  const labEntries = patient
    ? Object.entries(patient.lab_flags || {}).filter(
        ([, v]) => v !== null && v !== undefined && String(v).trim() !== ""
      )
    : [];

  return (
    <Drawer
      open={Boolean(patient)}
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
      size="lg"
      title={patient?.display_name ?? "Patient Profile"}
      description={
        patient
          ? `${patient.external_code} · ${patient.age} yrs · ${patient.sex} · SYNTHETIC`
          : undefined
      }
      headerExtra={
        patient ? (
          <AnimatedTabs
            layoutId="patient-inspector-tabs"
            value={tab}
            onChange={setTab}
            tabs={[
              { value: "overview", label: "Overview & Labs", count: labEntries.length },
              { value: "runs", label: "Screening Runs", count: runs.length },
              { value: "referrals", label: "Referrals", count: referrals.length },
            ]}
          />
        ) : undefined
      }
      footer={
        patient ? (
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                onClose();
                onEdit(patient);
              }}
            >
              <Edit2 className="h-3.5 w-3.5" />
              Edit Profile
            </Button>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => navigate(`/eligibility?patient_id=${patient.id}`)}
              >
                <MessageSquareText className="h-3.5 w-3.5" />
                Screen &amp; RAG
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={() => navigate(`/trials?patient_id=${patient.id}`)}
              >
                <Search className="h-3.5 w-3.5" />
                Match Trials
              </Button>
            </div>
          </div>
        ) : undefined
      }
    >
      {!patient ? null : tab === "overview" ? (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 rounded-xl border border-rule-soft bg-well/55 p-4 text-xs">
            <div>
              <p className="eyebrow text-[10px] text-ink-3">Age / Sex</p>
              <p className="font-data mt-1 text-sm font-semibold text-ink">
                {patient.age} yrs · {patient.sex}
              </p>
            </div>
            <div>
              <p className="eyebrow text-[10px] text-ink-3">Location</p>
              <p className="mt-1 inline-flex items-center gap-1 text-[13px] font-medium text-ink">
                <MapPin className="h-3.5 w-3.5 text-ink-3" />
                {patient.city ? `${patient.city}, ` : ""}
                {patient.country}
              </p>
              {patient.latitude !== null &&
                patient.latitude !== undefined &&
                patient.longitude !== null &&
                patient.longitude !== undefined && (
                  <p className="font-data mt-0.5 text-[10px] text-ink-3">
                    {patient.latitude.toFixed(4)}, {patient.longitude.toFixed(4)}
                  </p>
                )}
            </div>
          </div>

          <section className="space-y-2">
            <p className="eyebrow text-[10px] text-ink-3">Diagnoses</p>
            <div className="flex flex-wrap gap-1.5">
              {patient.diagnoses.length === 0 ? (
                <span className="text-xs text-ink-3">None recorded</span>
              ) : (
                patient.diagnoses.map((d) => (
                  <Badge key={d} variant="clinical">
                    {d}
                  </Badge>
                ))
              )}
            </div>
          </section>

          <section className="space-y-2">
            <p className="eyebrow text-[10px] text-ink-3">Current Medications</p>
            <div className="flex flex-wrap gap-1.5">
              {patient.current_medications.length === 0 ? (
                <span className="text-xs text-ink-3">None recorded</span>
              ) : (
                patient.current_medications.map((m) => (
                  <Badge key={m} variant="neutral">
                    <Pill className="h-3 w-3 text-ink-3" />
                    {m}
                  </Badge>
                ))
              )}
            </div>
          </section>

          <section className="space-y-2.5">
            <p className="eyebrow text-[10px] text-ink-3">
              Recorded Lab Flags ({labEntries.length})
            </p>
            {labEntries.length === 0 ? (
              <EmptyState
                title="No clinical labs recorded"
                subtitle="Trials requiring labs (e.g. HbA1c, eGFR, FEV1) will flag missing_lab until values are added."
              />
            ) : (
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {labEntries.map(([key, value]) => (
                  <div
                    key={key}
                    className="rounded-lg border border-rule-soft bg-surface px-3 py-2.5"
                  >
                    <p className="text-[11px] text-ink-3">{getLabLabel(key)}</p>
                    <p className="font-data mt-0.5 text-[13px] font-medium text-ink">
                      {formatLabChip(key, value).split(" ").slice(1).join(" ") || String(value)}
                    </p>
                    <p className="font-data mt-0.5 text-[10px] text-ink-3">{key}</p>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      ) : loadingRelated ? (
        <LoadingState label="Loading linked activity…" />
      ) : tab === "runs" ? (
        runs.length === 0 ? (
          <EmptyState
            title="No screening runs yet"
            subtitle="Run the Pre-Screening Agent against a trial to evaluate this profile."
          />
        ) : (
          <div className="space-y-2.5">
            {runs.map((run) => (
              <button
                key={run.id}
                type="button"
                onClick={() =>
                  navigate(`/eligibility?nct_id=${run.nct_id}&patient_id=${patient.id}`)
                }
                className="group flex w-full items-center justify-between gap-3 rounded-xl border border-rule bg-surface p-3.5 text-left transition-colors hover:border-rule-strong hover:bg-well/40"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge variant="mono">{run.nct_id}</Badge>
                    <Badge
                      variant={
                        run.recommendation === "REFER"
                          ? "positive"
                          : run.recommendation === "DO_NOT_REFER"
                          ? "critical"
                          : "caution"
                      }
                    >
                      {run.recommendation}
                    </Badge>
                  </div>
                  <p className="font-data text-[11px] text-ink-3">
                    Run #{run.id} · {run.duration_ms ?? 0} ms ·{" "}
                    {new Date(run.created_at).toLocaleString()}
                  </p>
                </div>
                <ArrowUpRight className="h-4 w-4 text-ink-3 group-hover:text-clinical" />
              </button>
            ))}
          </div>
        )
      ) : referrals.length === 0 ? (
        <EmptyState
          title="No referrals drafted yet"
          subtitle="Approved and pending referrals for this patient appear here."
        />
      ) : (
        <div className="space-y-2.5">
          {referrals.map((ref) => (
            <button
              key={ref.id}
              type="button"
              onClick={() => navigate("/referrals")}
              className="group flex w-full items-start justify-between gap-3 rounded-xl border border-rule bg-surface p-3.5 text-left transition-colors hover:border-rule-strong hover:bg-well/40"
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="font-data text-xs text-ink-3">#{ref.id}</span>
                  <Badge variant="mono">{ref.nct_id}</Badge>
                  <Badge
                    variant={
                      ref.status === "REFERRED"
                        ? "positive"
                        : ref.status === "REJECTED"
                        ? "critical"
                        : "caution"
                    }
                  >
                    {ref.status}
                  </Badge>
                </div>
                <p className="line-clamp-2 text-xs text-ink-2">
                  {ref.rationale || "No rationale provided."}
                </p>
              </div>
              <ArrowUpRight className="h-4 w-4 shrink-0 text-ink-3 group-hover:text-clinical" />
            </button>
          ))}
        </div>
      )}
    </Drawer>
  );
};
