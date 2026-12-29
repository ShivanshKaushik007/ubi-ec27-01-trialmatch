import React, { useState } from "react";
import { toast } from "sonner";
import {
  ArrowRight,
  Calendar,
  Check,
  Copy,
  Eye,
  MapPin,
  Network,
  ShieldAlert,
  ShieldCheck,
  Users,
} from "lucide-react";
import type { TrialSearchHit } from "@/types/api";
import { FitScoreRing } from "@/components/motion/FitScoreRing";
import { FitScoreBreakdown } from "@/components/domain/FitScoreBreakdown";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { SpotlightCard } from "@/components/ui/SpotlightCard";

export interface TrialMatchCardProps {
  hit: TrialSearchHit;
  onPeek: (nctId: string) => void;
  onScreen: (nctId: string) => void;
}

export const TrialMatchCard: React.FC<TrialMatchCardProps> = ({
  hit,
  onPeek,
  onScreen,
}) => {
  const [copied, setCopied] = useState(false);

  const handleCopyNct = () => {
    void navigator.clipboard?.writeText(hit.nct_id).then(() => {
      setCopied(true);
      toast.success(`Copied ${hit.nct_id}`);
      window.setTimeout(() => setCopied(false), 1600);
    });
  };

  return (
    <SpotlightCard data-trial-card className="p-0">
      <div className="flex flex-col lg:flex-row">
        {/* Main clinical content (~75%) */}
        <div className="min-w-0 flex-1 space-y-3 p-5">
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={handleCopyNct}
              title="Copy NCT ID"
              className="font-data inline-flex items-center gap-1 rounded-md border border-ink bg-ink px-2 py-0.5 text-[11px] font-medium text-surface transition-opacity hover:opacity-90"
            >
              {hit.nct_id}
              {copied ? (
                <Check className="h-3 w-3 text-positive-soft" />
              ) : (
                <Copy className="h-2.5 w-2.5 opacity-70" />
              )}
            </button>
            <Badge variant="clinical">{hit.primary_condition}</Badge>
            {(hit.match_type === "mesh_synonym" ||
              hit.match_type === "mesh_hierarchy") && (
              <Badge
                variant="neutral"
                title={
                  hit.matched_mesh_terms?.length
                    ? `Matched via MeSH: ${hit.matched_mesh_terms.join(", ")}`
                    : "Matched via MeSH taxonomy"
                }
              >
                <Network className="h-3 w-3 text-clinical" />
                {hit.match_type === "mesh_synonym"
                  ? "MeSH synonym"
                  : "MeSH broader"}
                {hit.matched_mesh_terms?.[0]
                  ? `: ${hit.matched_mesh_terms[0]}`
                  : ""}
              </Badge>
            )}
            <Badge variant="info">{hit.phases}</Badge>
            <Badge variant="positive">
              <span className="animate-health-pulse h-1.5 w-1.5 rounded-full bg-positive" />
              {hit.overall_status}
            </Badge>
          </div>

          <h3 className="text-[15px] font-semibold leading-snug text-ink">
            {hit.brief_title}
          </h3>

          <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-ink-2">
            <span className="inline-flex items-center gap-1">
              <MapPin className="h-3.5 w-3.5 shrink-0 text-ink-3" />
              <span className="font-medium text-ink">{hit.facility}</span> ·{" "}
              {hit.city ? `${hit.city}, ` : ""}
              {hit.country}
            </span>
            {hit.distance_km !== null && hit.distance_km !== undefined && (
              <span className="font-data rounded-md border border-rule-soft bg-well px-1.5 py-0.5 text-[11px] text-ink">
                {hit.distance_km} km ({hit.distance_band})
              </span>
            )}
            <span className="font-data text-[11px] text-ink-3">
              Age {hit.min_age_years ?? "Any"}–{hit.max_age_years ?? "Any"} · Sex {hit.sex}
            </span>
            {hit.enrollment_count !== null && hit.enrollment_count !== undefined && (
              <span className="font-data inline-flex items-center gap-1 text-[11px] text-ink-3">
                <Users className="h-3 w-3" />
                {hit.enrollment_count.toLocaleString()} target
              </span>
            )}
            {hit.last_update_post_date && (
              <span className="font-data inline-flex items-center gap-1 text-[11px] text-ink-3">
                <Calendar className="h-3 w-3" />
                {hit.last_update_post_date}
              </span>
            )}
          </div>

          {/* Separate Protocol Gate check (never hidden inside fit score) */}
          {hit.protocol_eligible !== null && hit.protocol_eligible !== undefined && (
            <div
              className={
                hit.protocol_eligible
                  ? "inline-flex flex-wrap items-center gap-1.5 rounded-lg border border-positive/20 bg-positive-soft px-2.5 py-1.5 text-xs text-positive"
                  : "inline-flex flex-wrap items-center gap-1.5 rounded-lg border border-caution/25 bg-caution-soft px-2.5 py-1.5 text-xs text-caution"
              }
            >
              {hit.protocol_eligible ? (
                <ShieldCheck className="h-3.5 w-3.5 shrink-0" />
              ) : (
                <ShieldAlert className="h-3.5 w-3.5 shrink-0" />
              )}
              <span className="font-medium">Protocol gate:</span>
              <span>{hit.protocol_notes.join(" ")}</span>
            </div>
          )}
        </div>

        {/* Right score & action column (~25%) */}
        <div className="flex shrink-0 flex-row items-center justify-between gap-4 border-t border-rule-soft bg-well/40 px-5 py-4 lg:w-52 lg:flex-col lg:items-end lg:justify-between lg:border-l lg:border-t-0">
          <div className="flex items-center gap-3 lg:flex-col lg:items-end lg:gap-1.5">
            <FitScoreRing score={hit.fit_score} size={58} strokeWidth={5} />
            <div className="space-y-1 lg:text-right">
              <p className="eyebrow text-[9px] text-ink-3">Non-Demo Fit</p>
              <FitScoreBreakdown
                fitScore={hit.fit_score}
                breakdown={hit.score_breakdown || {}}
              />
            </div>
          </div>

          <div className="flex items-center gap-1.5 lg:w-full lg:flex-col">
            <Button
              variant="primary"
              size="sm"
              className="lg:w-full"
              onClick={() => onScreen(hit.nct_id)}
            >
              Screen &amp; Explain
              <ArrowRight className="h-3.5 w-3.5" />
            </Button>
            <Button
              variant="outline"
              size="sm"
              className="lg:w-full"
              onClick={() => onPeek(hit.nct_id)}
            >
              <Eye className="h-3.5 w-3.5" />
              Quick Peek
            </Button>
          </div>
        </div>
      </div>
    </SpotlightCard>
  );
};
