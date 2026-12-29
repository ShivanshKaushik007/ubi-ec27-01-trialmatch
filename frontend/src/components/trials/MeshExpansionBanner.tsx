import React from "react";
import { Network } from "lucide-react";
import type { MeshExpansionInfo } from "@/types/api";

export interface MeshExpansionBannerProps {
  expansion: MeshExpansionInfo;
  onSelectCategory?: (term: string) => void;
}

const RELATION_LABEL: Record<string, string> = {
  descriptor: "exact MeSH",
  category: "category",
  descendant: "includes",
  ancestor: "broader",
};

/**
 * Displays how a condition, diagnosis, or MeSH ID was expanded into descriptors,
 * narrower descendants, and parent hierarchy categories (FR-S01).
 */
export const MeshExpansionBanner: React.FC<MeshExpansionBannerProps> = ({
  expansion,
  onSelectCategory,
}) => {
  if (!expansion.matched_terms.length) return null;

  return (
    <div
      className="flex flex-col gap-2 rounded-xl border border-clinical/20 bg-clinical-soft/55 px-4 py-2.5 text-xs sm:flex-row sm:items-center sm:justify-between"
      data-testid="mesh-expansion-banner"
    >
      <div className="flex min-w-0 flex-wrap items-center gap-1.5">
        <span className="inline-flex shrink-0 items-center gap-1.5 font-medium text-clinical">
          <Network className="h-3.5 w-3.5 shrink-0" />
          MeSH expanded
        </span>
        <span className="font-data rounded border border-rule bg-surface px-1.5 py-0.5 text-[10px] text-ink">
          &ldquo;{expansion.query}&rdquo;
        </span>
        <span className="text-ink-3" aria-hidden="true">
          &rarr;
        </span>
        {expansion.matched_terms.map((item) => {
          const isBroaderClickable =
            onSelectCategory && item.relation === "ancestor";
          const relLabel = RELATION_LABEL[item.relation] ?? item.relation;

          const chipContent = (
            <>
              <span className="font-data text-[10px] text-clinical">
                {item.id}
              </span>
              <span className="text-ink">{item.term}</span>
              <span className="text-[10px] text-ink-3">({relLabel})</span>
            </>
          );

          if (isBroaderClickable) {
            return (
              <button
                key={`${item.id}-${item.relation}`}
                type="button"
                onClick={() => onSelectCategory(item.term)}
                title={`Broaden condition filter to ${item.term} (${item.id})`}
                className="inline-flex items-center gap-1 rounded-md border border-dashed border-clinical/35 bg-surface px-2 py-0.5 text-[11px] transition-colors hover:border-clinical hover:bg-well"
              >
                {chipContent}
              </button>
            );
          }

          return (
            <span
              key={`${item.id}-${item.relation}`}
              className="inline-flex items-center gap-1 rounded-md border border-rule-soft bg-surface px-2 py-0.5 text-[11px]"
            >
              {chipContent}
            </span>
          );
        })}
      </div>
    </div>
  );
};
