import React from "react";

interface TooltipPayloadEntry {
  name?: string;
  value?: number | string;
  color?: string;
}

interface ClinicalChartTooltipProps {
  active?: boolean;
  payload?: TooltipPayloadEntry[];
  label?: string;
}

/** Custom warm alabaster tooltip matching design system hairlines. */
export const ClinicalChartTooltip: React.FC<ClinicalChartTooltipProps> = ({
  active,
  payload,
  label,
}) => {
  if (!active || !payload || payload.length === 0) return null;
  return (
    <div className="rounded-lg border border-rule bg-surface px-3 py-2 shadow-overlay">
      {label && (
        <p className="mb-1.5 border-b border-rule-soft pb-1 text-xs font-semibold text-ink">
          {label}
        </p>
      )}
      <div className="space-y-1">
        {payload.map((entry, idx) => (
          <div key={idx} className="flex items-center justify-between gap-4 text-xs">
            <span className="flex items-center gap-1.5 text-ink-2">
              <span
                className="h-2 w-2 rounded-sm"
                style={{ backgroundColor: entry.color || "var(--accent)" }}
              />
              {entry.name}
            </span>
            <span className="font-data font-medium text-ink">
              {typeof entry.value === "number"
                ? entry.value.toLocaleString()
                : entry.value}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
};
