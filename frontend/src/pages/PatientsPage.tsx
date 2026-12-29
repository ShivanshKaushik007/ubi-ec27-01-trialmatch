import React, { useCallback, useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Edit2, Plus, Search, Trash2, Users } from "lucide-react";
import { apiRequest, buildQuery } from "@/api/client";
import type { PaginatedMeta, Patient } from "@/types/api";
import { computeLabReadiness, formatLabChip } from "@/lib/labs";
import { cn } from "@/lib/cn";
import { EmptyState, ErrorState, LoadingState } from "@/components/States";
import { StaggerReveal } from "@/components/motion/StaggerReveal";
import { AnimatedTabs } from "@/components/ui/AnimatedTabs";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { ConfirmModal } from "@/components/ui/ConfirmModal";
import { Input } from "@/components/ui/Input";
import { PaginationBar } from "@/components/ui/PaginationBar";
import type { StatefulButtonState } from "@/components/ui/StatefulButton";
import { PatientFormDrawer } from "@/components/patients/PatientFormDrawer";
import { PatientInspectorDrawer } from "@/components/patients/PatientInspectorDrawer";

interface PatientListResp {
  items: Patient[];
  meta: PaginatedMeta;
}

const PAGE_SIZE = 20;

const DIAGNOSIS_TABS = [
  { value: "", label: "All Conditions" },
  { value: "Asthma", label: "Asthma" },
  { value: "Type 2 Diabetes", label: "Type 2 Diabetes" },
  { value: "Breast Cancer", label: "Breast Cancer" },
  { value: "Hypertension", label: "Hypertension" },
];

export const PatientsPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [patients, setPatients] = useState<Patient[]>([]);
  const [meta, setMeta] = useState<PaginatedMeta | null>(null);
  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [diagnosis, setDiagnosis] = useState("");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [formOpen, setFormOpen] = useState(false);
  const [editingPatient, setEditingPatient] = useState<Patient | null>(null);
  const [highlightLabKey, setHighlightLabKey] = useState<string | null>(null);
  const [inspectingPatient, setInspectingPatient] = useState<Patient | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Patient | null>(null);
  const [deleteState, setDeleteState] = useState<StatefulButtonState>("idle");

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(1);
    }, 250);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const loadPatients = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = buildQuery({
        search: debouncedSearch || undefined,
        diagnosis: diagnosis || undefined,
        page,
        page_size: PAGE_SIZE,
      });
      const resp = await apiRequest<PatientListResp>(`/patients${qs}`);
      setPatients(resp.items);
      setMeta(resp.meta);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load patients.");
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch, diagnosis, page]);

  useEffect(() => {
    void loadPatients();
  }, [loadPatients]);

  const clearEditParams = useCallback(() => {
    if (!searchParams.has("edit") && !searchParams.has("highlight_lab")) {
      return;
    }
    const next = new URLSearchParams(searchParams);
    next.delete("edit");
    next.delete("highlight_lab");
    setSearchParams(next, { replace: true });
  }, [searchParams, setSearchParams]);

  // Deep-link from CriteriaEvalTable: /patients?edit=<id>&highlight_lab=<key>
  useEffect(() => {
    const editParam = searchParams.get("edit");
    if (!editParam) return;
    const editId = Number(editParam);
    if (!Number.isInteger(editId) || editId <= 0) {
      clearEditParams();
      return;
    }
    let cancelled = false;
    const labParam = searchParams.get("highlight_lab")?.trim() || null;
    apiRequest<Patient>(`/patients/${editId}`)
      .then((target) => {
        if (cancelled) return;
        setEditingPatient(target);
        setHighlightLabKey(labParam);
        setFormOpen(true);
      })
      .catch(() => {
        if (cancelled) return;
        toast.error("Could not load requested patient profile.");
        clearEditParams();
      });
    return () => {
      cancelled = true;
    };
  }, [searchParams, clearEditParams]);

  const openCreate = () => {
    setEditingPatient(null);
    setHighlightLabKey(null);
    clearEditParams();
    setFormOpen(true);
  };

  const openEdit = (p: Patient) => {
    setEditingPatient(p);
    setHighlightLabKey(null);
    clearEditParams();
    setFormOpen(true);
  };

  const handleFormOpenChange = (open: boolean) => {
    setFormOpen(open);
    if (!open) {
      setHighlightLabKey(null);
      clearEditParams();
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleteState("loading");
    try {
      await apiRequest(`/patients/${deleteTarget.id}`, { method: "DELETE" });
      toast.success(`Deleted synthetic profile "${deleteTarget.display_name}".`);
      setDeleteTarget(null);
      setDeleteState("idle");
      await loadPatients();
    } catch (err) {
      setDeleteState("idle");
      setError(err instanceof Error ? err.message : "Delete failed.");
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 border-b border-rule-soft pb-5 sm:flex-row sm:items-end">
        <div>
          <p className="eyebrow text-[10px] text-ink-3">Synthetic Profiles Only</p>
          <h1 className="mt-1 font-display text-[26px] font-semibold leading-tight tracking-[-0.02em] text-ink">
            Patient Workspace
          </h1>
          <p className="mt-1 text-[13px] text-ink-2">
            Manage de-identified synthetic profiles and lab flags (
            <span className="font-data font-medium text-ink">
              {meta?.total ?? 0}
            </span>{" "}
            matching). Click any row to inspect medications, runs, and referrals.
          </p>
        </div>
        <Button variant="primary" onClick={openCreate}>
          <Plus className="h-4 w-4" />
          New Synthetic Patient
        </Button>
      </div>

      {/* Search + Diagnosis filter chips */}
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div className="relative w-full lg:max-w-sm">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-3" />
          <Input
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            placeholder="Search name, SYN-PT code, or country…"
            className="pl-9"
            aria-label="Search synthetic patients"
          />
        </div>
        <AnimatedTabs
          layoutId="patients-diagnosis-filter"
          value={diagnosis}
          onChange={(next) => {
            setDiagnosis(next);
            setPage(1);
          }}
          tabs={DIAGNOSIS_TABS}
          className="overflow-x-auto"
        />
      </div>

      {/* Table */}
      {loading ? (
        <LoadingState variant="table" label="Loading synthetic patient profiles…" />
      ) : error ? (
        <ErrorState message={error} onRetry={loadPatients} />
      ) : patients.length === 0 ? (
        <EmptyState
          icon={<Users className="h-5 w-5" />}
          title="No synthetic patients found"
          subtitle="Try clearing your search or condition filter, or create a new synthetic profile."
          action={
            <Button variant="primary" size="sm" onClick={openCreate}>
              <Plus className="h-3.5 w-3.5" />
              Create Synthetic Patient
            </Button>
          }
        />
      ) : (
        <div className="space-y-3">
          <StaggerReveal
            triggerKey={`${page}-${diagnosis}-${debouncedSearch}`}
            selector="[data-patient-row]"
            stepMs={18}
            maxAnimated={12}
            className="overflow-x-auto rounded-xl border border-rule bg-surface shadow-hairline"
          >
            <table className="min-w-full divide-y divide-rule-soft text-[13px]">
              <thead>
                <tr className="bg-well/70 text-left">
                  <th className="eyebrow px-4 py-3 text-ink-3">Profile</th>
                  <th className="eyebrow px-3 py-3 text-ink-3">Age / Sex</th>
                  <th className="eyebrow px-3 py-3 text-ink-3">Diagnoses</th>
                  <th className="eyebrow px-3 py-3 text-ink-3">Key Labs</th>
                  <th className="eyebrow px-3 py-3 text-ink-3">Readiness</th>
                  <th className="eyebrow px-3 py-3 text-ink-3">Location</th>
                  <th className="eyebrow px-4 py-3 text-right text-ink-3">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-rule-soft">
                {patients.map((p) => {
                  const labEntries = Object.entries(p.lab_flags || {}).filter(
                    ([, v]) => v !== null && v !== undefined && String(v).trim() !== ""
                  );
                  const previewLabs = labEntries.slice(0, 2);
                  const extraLabs = Math.max(0, labEntries.length - previewLabs.length);
                  const readiness = computeLabReadiness(p.lab_flags);

                  return (
                    <tr
                      key={p.id}
                      data-patient-row
                      onClick={() => setInspectingPatient(p)}
                      className="cursor-pointer transition-colors hover:bg-well/45"
                    >
                      <td className="px-4 py-3">
                        <p className="font-semibold text-ink">{p.display_name}</p>
                        <span className="font-data mt-0.5 inline-flex items-center gap-1 rounded border border-clinical/15 bg-clinical-soft px-1.5 py-0.5 text-[10px] text-clinical">
                          {p.external_code} · SYNTHETIC
                        </span>
                      </td>
                      <td className="whitespace-nowrap px-3 py-3 font-data text-xs text-ink-2">
                        {p.age}y · {p.sex}
                      </td>
                      <td className="px-3 py-3">
                        <div className="flex flex-wrap gap-1">
                          {p.diagnoses.map((d) => (
                            <Badge key={d} variant="neutral">
                              {d}
                            </Badge>
                          ))}
                        </div>
                      </td>
                      <td className="px-3 py-3">
                        {previewLabs.length === 0 ? (
                          <span className="text-xs text-caution">No labs recorded</span>
                        ) : (
                          <div className="flex flex-wrap items-center gap-1">
                            {previewLabs.map(([k, v]) => (
                              <span
                                key={k}
                                className="font-data rounded border border-rule-soft bg-well/70 px-1.5 py-0.5 text-[10px] text-ink-2"
                              >
                                {formatLabChip(k, v)}
                              </span>
                            ))}
                            {extraLabs > 0 && (
                              <span className="font-data text-[10px] text-ink-3">
                                +{extraLabs}
                              </span>
                            )}
                          </div>
                        )}
                      </td>
                      <td className="whitespace-nowrap px-3 py-3">
                        <div className="flex items-center gap-2">
                          <div className="flex gap-0.5" aria-hidden="true">
                            {[1, 2, 3, 4].map((seg) => (
                              <span
                                key={seg}
                                className={cn(
                                  "h-1.5 w-3 rounded-sm",
                                  seg <= readiness.level
                                    ? readiness.level >= 3
                                      ? "bg-clinical"
                                      : "bg-caution"
                                    : "bg-well"
                                )}
                              />
                            ))}
                          </div>
                          <span className="font-data text-[10px] text-ink-3">
                            {readiness.label}
                          </span>
                        </div>
                      </td>
                      <td className="whitespace-nowrap px-3 py-3 text-xs text-ink-2">
                        {p.city ? `${p.city}, ` : ""}
                        {p.country}
                      </td>
                      <td
                        className="whitespace-nowrap px-4 py-3 text-right"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <div className="inline-flex items-center gap-1.5">
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => navigate(`/trials?patient_id=${p.id}`)}
                            className="border-clinical/20 bg-clinical-soft/70 text-clinical hover:bg-clinical-soft"
                          >
                            Match Trials
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={() => openEdit(p)}
                            title="Edit profile"
                            aria-label={`Edit ${p.display_name}`}
                          >
                            <Edit2 className="h-3.5 w-3.5" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={() => {
                              setDeleteState("idle");
                              setDeleteTarget(p);
                            }}
                            title="Delete profile"
                            aria-label={`Delete ${p.display_name}`}
                            className="text-critical hover:bg-critical-soft hover:text-critical"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </StaggerReveal>

          {meta && (
            <PaginationBar
              page={meta.page}
              totalPages={meta.total_pages}
              totalItems={meta.total}
              pageSize={meta.page_size}
              onPageChange={setPage}
              itemLabel="synthetic profiles"
            />
          )}
        </div>
      )}

      <PatientFormDrawer
        open={formOpen}
        onOpenChange={handleFormOpenChange}
        patient={editingPatient}
        highlightLabKey={highlightLabKey}
        onSaved={() => void loadPatients()}
      />

      <PatientInspectorDrawer
        patient={inspectingPatient}
        onClose={() => setInspectingPatient(null)}
        onEdit={openEdit}
      />

      <ConfirmModal
        open={Boolean(deleteTarget)}
        onOpenChange={(open) => {
          if (!open) setDeleteTarget(null);
        }}
        title="Delete synthetic profile?"
        description={
          deleteTarget ? (
            <>
              Permanently remove <strong>{deleteTarget.display_name}</strong> (
              <span className="font-data">{deleteTarget.external_code}</span>) from
              the synthetic workspace. This action cannot be undone.
            </>
          ) : null
        }
        confirmLabel="Delete Profile"
        state={deleteState}
        onConfirm={confirmDelete}
      />
    </div>
  );
};
