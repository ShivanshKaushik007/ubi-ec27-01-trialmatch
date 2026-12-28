import React from "react";
import { AlertCircle, Inbox } from "lucide-react";
import { cn } from "@/lib/cn";
import { Button } from "@/components/ui/Button";

export type LoadingVariant = "default" | "dashboard" | "table" | "cards";

export const LoadingState: React.FC<{
  label?: string;
  variant?: LoadingVariant;
  className?: string;
}> = ({ label = "Loading data…", variant = "default", className }) => {
  if (variant === "dashboard") {
    return (
      <div className={cn("space-y-6", className)} role="status" aria-label={label}>
        <div className="space-y-2">
          <div className="skeleton-shimmer h-7 w-72 rounded-lg" />
          <div className="skeleton-shimmer h-4 w-96 max-w-full rounded-md" />
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-12">
          <div className="skeleton-shimmer h-28 rounded-xl lg:col-span-4" />
          <div className="skeleton-shimmer h-28 rounded-xl lg:col-span-3" />
          <div className="skeleton-shimmer h-28 rounded-xl lg:col-span-3" />
          <div className="skeleton-shimmer h-28 rounded-xl lg:col-span-2" />
        </div>
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="skeleton-shimmer h-72 rounded-xl lg:col-span-7" />
          <div className="skeleton-shimmer h-72 rounded-xl lg:col-span-5" />
        </div>
        <div className="skeleton-shimmer h-56 rounded-xl" />
        <span className="sr-only">{label}</span>
      </div>
    );
  }

  if (variant === "table") {
    return (
      <div
        className={cn("overflow-hidden rounded-xl border border-rule bg-surface", className)}
        role="status"
        aria-label={label}
      >
        <div className="skeleton-shimmer h-10 w-full" />
        <div className="divide-y divide-rule-soft p-4">
          {Array.from({ length: 6 }).map((_, idx) => (
            <div key={idx} className="flex items-center gap-4 py-3">
              <div className="skeleton-shimmer h-4 w-36 rounded" />
              <div className="skeleton-shimmer h-4 w-20 rounded" />
              <div className="skeleton-shimmer h-4 w-32 rounded" />
              <div className="skeleton-shimmer ml-auto h-4 w-24 rounded" />
            </div>
          ))}
        </div>
        <span className="sr-only">{label}</span>
      </div>
    );
  }

  if (variant === "cards") {
    return (
      <div className={cn("space-y-3", className)} role="status" aria-label={label}>
        {Array.from({ length: 4 }).map((_, idx) => (
          <div
            key={idx}
            className="flex flex-col justify-between gap-4 rounded-xl border border-rule bg-surface p-5 sm:flex-row"
          >
            <div className="flex-1 space-y-2.5">
              <div className="flex gap-2">
                <div className="skeleton-shimmer h-5 w-24 rounded-md" />
                <div className="skeleton-shimmer h-5 w-20 rounded-md" />
                <div className="skeleton-shimmer h-5 w-16 rounded-md" />
              </div>
              <div className="skeleton-shimmer h-5 w-4/5 rounded" />
              <div className="skeleton-shimmer h-4 w-3/5 rounded" />
            </div>
            <div className="skeleton-shimmer h-16 w-24 rounded-lg" />
          </div>
        ))}
        <span className="sr-only">{label}</span>
      </div>
    );
  }

  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-xl border border-rule bg-surface px-6 py-12 text-ink-3",
        className
      )}
      role="status"
      aria-label={label}
    >
      <div className="mb-3 flex items-center gap-1.5">
        <span className="skeleton-shimmer h-2 w-2 rounded-full" />
        <span className="skeleton-shimmer h-2 w-2 rounded-full" />
        <span className="skeleton-shimmer h-2 w-2 rounded-full" />
      </div>
      <p className="text-[13px]">{label}</p>
    </div>
  );
};

export const EmptyState: React.FC<{
  title: string;
  subtitle?: string;
  icon?: React.ReactNode;
  action?: React.ReactNode;
  className?: string;
}> = ({ title, subtitle, icon, action, className }) => (
  <div
    className={cn(
      "flex flex-col items-center justify-center rounded-xl border border-dashed border-rule-strong bg-surface/60 px-6 py-12 text-center",
      className
    )}
  >
    <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-lg border border-rule bg-well text-ink-3">
      {icon ?? <Inbox className="h-5 w-5" />}
    </div>
    <p className="text-sm font-semibold text-ink">{title}</p>
    {subtitle && (
      <p className="mt-1 max-w-md text-[13px] leading-relaxed text-ink-3">{subtitle}</p>
    )}
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const ErrorState: React.FC<{
  message: string;
  onRetry?: () => void;
  className?: string;
}> = ({ message, onRetry, className }) => (
  <div
    role="alert"
    className={cn(
      "flex items-start justify-between gap-4 rounded-xl border border-critical/25 bg-critical-soft p-4 text-critical",
      className
    )}
  >
    <div className="flex items-start gap-2.5">
      <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
      <p className="text-[13px] leading-relaxed">{message}</p>
    </div>
    {onRetry && (
      <Button
        variant="outline"
        size="sm"
        onClick={onRetry}
        className="border-critical/25 text-critical hover:bg-surface"
      >
        Retry
      </Button>
    )}
  </div>
);
