import React from "react";
import { ArrowRight, Eye, MapPin, Network, ShieldAlert, ShieldCheck } from "lucide-react";
import type { TrialMapSitePoint } from "@/types/api";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";

export interface TrialMapPopupProps {
  sites: TrialMapSitePoint[];
  onPeek: (nctId: string) => void;
  onScreen: (nctId: string) => void;
}

/**
 * Warm alabaster popup card for single or co-located multi-trial site pins (FR-S02).
 * Keeps non-demographic fit score visually distinct from age/sex protocol gate status.
 */
export const TrialMapPopup: React.FC<TrialMapPopupProps> = ({
  sites,
  onPeek,
  onScreen,
}) => {
  if (!sites.length) return null;
  const primary = sites[0];

  return (
    <div className="max-h-80 overflow-y-auto p-3 text-left">
      <div className="mb-2.5 border-b border-rule-soft pb-2 pr-5">
        <p className="flex items-start gap-1.5 text-[12px] font-semibold leading-snug text-ink">
          <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-clinical" />
          <span>{primary.facility}</span>
        </p>
        <p className="mt-0.5 pl-5 text-[11px] text-ink-3">
          {[primary.city, primary.country].filter(Boolean).join(", ")}
          {primary.distance_km !== null && primary.distance_km !== undefined
            ? ` · ${primary.distance_km} km`
            : ""}
          {sites.length > 1 ? ` · ${sites.length} trials at this location` : ""}
        </p>
      </div>

      <div className="space-y-3 divide-y divide-rule-soft">
        {sites.map((site, idx) => (
          <div
            key={`${site.site_id}-${site.nct_id}-${idx}`}
            className={idx > 0 ? "space-y-2 pt-3" : "space-y-2"}
          >
            <div className="flex flex-wrap items-center justify-between gap-1.5">
              <span className="font-data rounded bg-ink px-1.5 py-0.5 text-[10px] font-medium text-surface">
                {site.nct_id}
              </span>
              <span className="font-data text-[11px] font-semibold text-clinical">
                Fit {Math.round(site.fit_score)}/100
              </span>
            </div>

            <p className="text-[12px] font-medium leading-snug text-ink">
              {site.brief_title}
            </p>

            <div className="flex flex-wrap gap-1">
              <Badge variant="clinical">{site.primary_condition}</Badge>
              <Badge variant="info">{site.phases}</Badge>
              {(site.match_type === "mesh_synonym" ||
                site.match_type === "mesh_hierarchy") && (
                <Badge variant="neutral">
                  <Network className="h-2.5 w-2.5 text-clinical" />
                  {site.match_type === "mesh_synonym" ? "MeSH syn." : "MeSH broad"}
                </Badge>
              )}
            </div>

            {site.protocol_eligible !== null && site.protocol_eligible !== undefined && (
              <div
                className={
                  site.protocol_eligible
                    ? "flex items-start gap-1.5 rounded-md border border-positive/20 bg-positive-soft px-2 py-1 text-[10px] leading-tight text-positive"
                    : "flex items-start gap-1.5 rounded-md border border-caution/25 bg-caution-soft px-2 py-1 text-[10px] leading-tight text-caution"
                }
              >
                {site.protocol_eligible ? (
                  <ShieldCheck className="mt-0.5 h-3 w-3 shrink-0" />
                ) : (
                  <ShieldAlert className="mt-0.5 h-3 w-3 shrink-0" />
                )}
                <span>
                  {site.protocol_eligible
                    ? "Meets age/sex protocol gates."
                    : site.protocol_notes.join(" ") || "Protocol gate alert."}
                </span>
              </div>
            )}

            <div className="grid grid-cols-2 gap-1.5 pt-0.5">
              <Button
                variant="outline"
                size="sm"
                className="h-7 px-2 text-[11px]"
                onClick={() => onPeek(site.nct_id)}
              >
                <Eye className="h-3 w-3" />
                Quick Peek
              </Button>
              <Button
                variant="primary"
                size="sm"
                className="h-7 px-2 text-[11px]"
                onClick={() => onScreen(site.nct_id)}
              >
                Screen
                <ArrowRight className="h-3 w-3" />
              </Button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
