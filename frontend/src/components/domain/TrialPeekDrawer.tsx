import React, { Suspense, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, MapPin, Network } from "lucide-react";
import { apiRequest } from "@/api/client";
import type { TrialDetail } from "@/types/api";
import { AnimatedTabs } from "@/components/ui/AnimatedTabs";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Drawer } from "@/components/ui/Drawer";
import { EmptyState, ErrorState, LoadingState } from "@/components/States";

const SiteMiniMap = React.lazy(() => import("@/components/trials/SiteMiniMap"));

type PeekTab = "overview" | "criteria" | "sites";

export interface TrialPeekDrawerProps {
  nctId: string | null;
  patientId?: string;
  onClose: () => void;
}

/** Shared slide-over trial preview fetching GET /trials/{nct_id}. */
export const TrialPeekDrawer: React.FC<TrialPeekDrawerProps> = ({
  nctId,
  patientId,
  onClose,
}) => {
  const navigate = useNavigate();
  const [trial, setTrial] = useState<TrialDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<PeekTab>("overview");

  useEffect(() => {
    if (!nctId) return;
    setTab("overview");
    setLoading(true);
    setError(null);
    apiRequest<TrialDetail>(`/trials/${nctId}`)
      .then((res) => setTrial(res))
      .catch((err) => {
        setTrial(null);
        setError(err instanceof Error ? err.message : "Failed to load trial details.");
      })
      .finally(() => setLoading(false));
  }, [nctId]);

  const inclusion =
    trial?.criteria.filter((c) => c.criterion_type.toUpperCase().includes("INCL")) ?? [];
  const exclusion =
    trial?.criteria.filter((c) => c.criterion_type.toUpperCase().includes("EXCL")) ?? [];

  return (
    <Drawer
      open={Boolean(nctId)}
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
      size="xl"
      title={trial?.nct_id ?? nctId ?? "Trial Detail"}
      description={trial?.brief_title}
      headerExtra={
        trial ? (
          <AnimatedTabs
            layoutId="trial-peek-tabs"
            value={tab}
            onChange={setTab}
            tabs={[
              { value: "overview", label: "Overview & Arms" },
              { value: "criteria", label: "Criteria", count: trial.criteria.length },
              { value: "sites", label: "Sites", count: trial.sites.length },
            ]}
          />
        ) : undefined
      }
      footer={
        nctId ? (
          <div className="flex items-center justify-end gap-2">
            <Button variant="outline" size="sm" onClick={onClose}>
              Close
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => {
                onClose();
                navigate(
                  `/eligibility?nct_id=${nctId}${patientId ? `&patient_id=${patientId}` : ""}`
                );
              }}
            >
              Screen &amp; Explain
              <ArrowRight className="h-3.5 w-3.5" />
            </Button>
          </div>
        ) : undefined
      }
    >
      {loading ? (
        <LoadingState label="Loading ClinicalTrials.gov protocol details…" />
      ) : error ? (
        <ErrorState message={error} />
      ) : !trial ? (
        <EmptyState title="Trial not found" />
      ) : tab === "overview" ? (
        <div className="space-y-5">
          <div className="flex flex-wrap gap-1.5">
            <Badge variant="clinical">{trial.primary_condition}</Badge>
            <Badge variant="info">{trial.phases}</Badge>
            <Badge variant="positive">{trial.overall_status}</Badge>
            {trial.healthy_volunteers && (
              <Badge variant="neutral">Accepts healthy volunteers</Badge>
            )}
          </div>

          <div className="grid grid-cols-2 gap-3 rounded-xl border border-rule-soft bg-well/55 p-4 text-xs sm:grid-cols-3">
            <div>
              <p className="eyebrow text-[10px] text-ink-3">Age Range</p>
              <p className="font-data mt-1 font-medium text-ink">
                {trial.minimum_age_raw || trial.min_age_years || "Any"} –{" "}
                {trial.maximum_age_raw || trial.max_age_years || "Any"}
              </p>
            </div>
            <div>
              <p className="eyebrow text-[10px] text-ink-3">Sex</p>
              <p className="font-data mt-1 font-medium text-ink">{trial.sex}</p>
            </div>
            <div>
              <p className="eyebrow text-[10px] text-ink-3">Target Enrollment</p>
              <p className="font-data mt-1 font-medium text-ink">
                {trial.enrollment_count?.toLocaleString() ?? "N/A"}
              </p>
            </div>
          </div>

          {((trial.mesh_terms && trial.mesh_terms.length > 0) ||
            (trial.mesh_ancestors && trial.mesh_ancestors.length > 0)) && (
            <section className="space-y-2 rounded-xl border border-rule-soft bg-well/40 p-3.5">
              <p className="eyebrow inline-flex items-center gap-1.5 text-[10px] text-ink-3">
                <Network className="h-3 w-3 text-clinical" />
                MeSH Conditions &amp; Hierarchy
              </p>
              {trial.mesh_terms && trial.mesh_terms.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {trial.mesh_terms.map((mt) => (
                    <span
                      key={mt.id}
                      title={
                        mt.source === "ctgov"
                          ? "From ClinicalTrials.gov API v2 derivedSection"
                          : "Mapped via TrialMatch offline MeSH taxonomy"
                      }
                      className="inline-flex items-center gap-1 rounded-md border border-clinical/20 bg-clinical-soft px-2 py-0.5 text-[11px] font-medium text-ink"
                    >
                      <span className="font-data text-[10px] text-clinical">
                        {mt.id}
                      </span>
                      <span>{mt.term}</span>
                      {mt.source && (
                        <span className="text-[9px] uppercase tracking-wider text-ink-3">
                          {mt.source === "ctgov" ? "CT.gov" : "Tax"}
                        </span>
                      )}
                    </span>
                  ))}
                </div>
              )}
              {trial.mesh_ancestors && trial.mesh_ancestors.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                  <span className="text-[10px] font-medium text-ink-3">
                    Broader:
                  </span>
                  {trial.mesh_ancestors.map((anc) => (
                    <span
                      key={anc.id}
                      className="inline-flex items-center gap-1 rounded-md border border-rule-soft bg-surface px-1.5 py-0.5 text-[10px] text-ink-2"
                    >
                      <span className="font-data text-ink-3">{anc.id}</span>
                      <span>{anc.term}</span>
                    </span>
                  ))}
                </div>
              )}
            </section>
          )}

          {trial.official_title && (
            <section className="space-y-1">
              <p className="eyebrow text-[10px] text-ink-3">Official Title</p>
              <p className="text-[13px] leading-relaxed text-ink">{trial.official_title}</p>
            </section>
          )}

          {trial.brief_summary && (
            <section className="space-y-1">
              <p className="eyebrow text-[10px] text-ink-3">Brief Summary</p>
              <p className="whitespace-pre-line text-[13px] leading-relaxed text-ink-2">
                {trial.brief_summary}
              </p>
            </section>
          )}

          {trial.arms_interventions_text && (
            <section className="space-y-1.5">
              <p className="eyebrow text-[10px] text-ink-3">Arms &amp; Interventions</p>
              <div className="rounded-lg border border-rule-soft bg-well/50 p-3.5 text-xs leading-relaxed text-ink-2 whitespace-pre-line">
                {trial.arms_interventions_text}
              </div>
            </section>
          )}

          <p className="font-data text-[10px] text-ink-3">
            Last updated: {trial.last_update_post_date ?? "N/A"}
            {trial.ingestion_date ? ` · Ingested: ${trial.ingestion_date}` : ""}
          </p>
        </div>
      ) : tab === "criteria" ? (
        trial.criteria.length === 0 ? (
          <div className="rounded-lg border border-rule-soft bg-well/50 p-4 text-xs leading-relaxed text-ink-2 whitespace-pre-line">
            {trial.eligibility_criteria || "No structured criteria available."}
          </div>
        ) : (
          <div className="space-y-6">
            <section className="space-y-2">
              <p className="eyebrow text-[10px] text-positive">
                Inclusion Criteria ({inclusion.length})
              </p>
              <ul className="space-y-1.5">
                {inclusion.map((c) => (
                  <li
                    key={c.id}
                    className="rounded-lg border border-rule-soft border-l-2 border-l-positive bg-surface px-3 py-2 text-xs leading-relaxed text-ink"
                  >
                    <span className="font-data mr-2 text-[10px] text-ink-3">
                      #{c.criterion_index}
                    </span>
                    {c.criterion_text}
                  </li>
                ))}
              </ul>
            </section>
            <section className="space-y-2">
              <p className="eyebrow text-[10px] text-critical">
                Exclusion Criteria ({exclusion.length})
              </p>
              <ul className="space-y-1.5">
                {exclusion.map((c) => (
                  <li
                    key={c.id}
                    className="rounded-lg border border-rule-soft border-l-2 border-l-critical bg-surface px-3 py-2 text-xs leading-relaxed text-ink"
                  >
                    <span className="font-data mr-2 text-[10px] text-ink-3">
                      #{c.criterion_index}
                    </span>
                    {c.criterion_text}
                  </li>
                ))}
              </ul>
            </section>
          </div>
        )
      ) : (
        <div className="space-y-4">
          <Suspense fallback={null}>
            <SiteMiniMap sites={trial.sites} />
          </Suspense>
          <div className="overflow-x-auto rounded-lg border border-rule-soft">
            <table className="min-w-full divide-y divide-rule-soft text-xs">
            <thead>
              <tr className="bg-well/70 text-left">
                <th className="eyebrow px-3 py-2.5 text-ink-3">Facility</th>
                <th className="eyebrow px-3 py-2.5 text-ink-3">Location</th>
                <th className="eyebrow px-3 py-2.5 text-ink-3">Status</th>
                <th className="eyebrow px-3 py-2.5 text-ink-3">Coords</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-rule-soft bg-surface">
              {trial.sites.map((site) => (
                <tr key={site.id}>
                  <td className="px-3 py-2 font-medium text-ink">{site.facility}</td>
                  <td className="px-3 py-2 text-ink-2">
                    <span className="inline-flex items-center gap-1">
                      <MapPin className="h-3 w-3 shrink-0 text-ink-3" />
                      {[site.city, site.state, site.country].filter(Boolean).join(", ")}
                    </span>
                  </td>
                  <td className="px-3 py-2 font-data text-[10px] text-ink-3">
                    {site.site_status ?? "—"}
                  </td>
                  <td className="whitespace-nowrap px-3 py-2 font-data text-[10px] text-ink-3">
                    {site.latitude !== null &&
                    site.latitude !== undefined &&
                    site.longitude !== null &&
                    site.longitude !== undefined
                      ? `${site.latitude.toFixed(2)}, ${site.longitude.toFixed(2)}`
                      : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
        </div>
      )}
    </Drawer>
  );
};
