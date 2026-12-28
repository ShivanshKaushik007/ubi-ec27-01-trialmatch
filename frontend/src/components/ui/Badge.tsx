import React from "react";
import { cn } from "@/lib/cn";

export type BadgeVariant =
  | "neutral"
  | "clinical"
  | "positive"
  | "caution"
  | "critical"
  | "info"
  | "mono";

const variantClasses: Record<BadgeVariant, string> = {
  neutral: "bg-well text-ink-2 border-rule-soft",
  clinical: "bg-clinical-soft text-clinical border-clinical/15",
  positive: "bg-positive-soft text-positive border-positive/20",
  caution: "bg-caution-soft text-caution border-caution/20",
  critical: "bg-critical-soft text-critical border-critical/20",
  info: "bg-slate-blue-soft text-slate-blue border-slate-blue/20",
  mono: "bg-ink text-surface border-ink font-data",
};

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
}

export const Badge: React.FC<BadgeProps> = ({
  variant = "neutral",
  className,
  ...props
}) => (
  <span
    className={cn(
      "inline-flex items-center gap-1 whitespace-nowrap rounded-md border px-2 py-0.5 text-[11px] font-medium leading-4",
      variantClasses[variant],
      className
    )}
    {...props}
  />
);
