import React from "react";
import { EmptyState } from "@/components/States";

export interface CountryRow {
  country: string;
  sites: number;
  trials: number;
}

export const CountryDistributionList: React.FC<{ rows: CountryRow[] }> = ({
  rows,
}) => {
  if (rows.length === 0) {
    return <EmptyState title="No site distribution yet" />;
  }
  const maxSites = Math.max(...rows.map((r) => r.sites), 1);

  return (
    <div className="space-y-2.5">
      {rows.map((row) => {
        const pct = Math.max(4, Math.round((row.sites / maxSites) * 100));
        return (
          <div key={row.country} className="space-y-1">
            <div className="flex items-baseline justify-between gap-2 text-xs">
              <span className="truncate font-medium text-ink">{row.country}</span>
              <span className="font-data shrink-0 text-[11px] text-ink-3">
                {row.sites.toLocaleString()} sites · {row.trials.toLocaleString()} trials
              </span>
            </div>
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-well">
              <div
                className="h-full rounded-full bg-clinical transition-all duration-500"
                style={{ width: `${pct}%` }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
};
