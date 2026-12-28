import React from "react";
import { motion } from "framer-motion";
import { cn } from "@/lib/cn";
import { SPRING_INDICATOR } from "@/lib/motion";

export interface TabOption<T extends string = string> {
  value: T;
  label: string;
  count?: number;
  tone?: "default" | "caution" | "positive" | "critical";
}

export interface AnimatedTabsProps<T extends string> {
  tabs: TabOption<T>[];
  value: T;
  onChange: (next: T) => void;
  layoutId: string;
  variant?: "segmented" | "underline";
  className?: string;
}

/**
 * Adapted from Aceternity UI AnimatedTabs using Framer Motion v11 layoutId.
 * Re-themed onto warm alabaster wells and hairline clinical spruce underlines.
 */
export function AnimatedTabs<T extends string>({
  tabs,
  value,
  onChange,
  layoutId,
  variant = "segmented",
  className,
}: AnimatedTabsProps<T>) {
  if (variant === "underline") {
    return (
      <div
        role="tablist"
        className={cn(
          "flex items-center gap-1 overflow-x-auto border-b border-rule-soft",
          className
        )}
      >
        {tabs.map((tab) => {
          const active = tab.value === value;
          return (
            <button
              key={tab.value}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => onChange(tab.value)}
              className={cn(
                "relative inline-flex shrink-0 items-center gap-1.5 px-3 py-2 text-[13px] font-medium transition-colors",
                active ? "text-ink" : "text-ink-3 hover:text-ink-2"
              )}
            >
              <span>{tab.label}</span>
              {tab.count !== undefined && (
                <span
                  className={cn(
                    "font-data rounded px-1.5 py-0.5 text-[10px]",
                    tab.tone === "caution" && tab.count > 0
                      ? "bg-caution-soft text-caution"
                      : active
                      ? "bg-clinical-soft text-clinical"
                      : "bg-well text-ink-3"
                  )}
                >
                  {tab.count}
                </span>
              )}
              {active && (
                <motion.span
                  layoutId={layoutId}
                  transition={SPRING_INDICATOR}
                  className="absolute inset-x-0 -bottom-px h-[2px] rounded-full bg-clinical"
                />
              )}
            </button>
          );
        })}
      </div>
    );
  }

  return (
    <div
      role="tablist"
      className={cn(
        "inline-flex flex-wrap items-center gap-0.5 rounded-lg border border-rule-soft bg-well p-1",
        className
      )}
    >
      {tabs.map((tab) => {
        const active = tab.value === value;
        return (
          <button
            key={tab.value}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onChange(tab.value)}
            className={cn(
              "relative inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors",
              active ? "text-ink" : "text-ink-3 hover:text-ink-2"
            )}
          >
            {active && (
              <motion.span
                layoutId={layoutId}
                transition={SPRING_INDICATOR}
                className="absolute inset-0 rounded-md border border-rule bg-surface shadow-hairline"
              />
            )}
            <span className="relative z-10">{tab.label}</span>
            {tab.count !== undefined && (
              <span
                className={cn(
                  "relative z-10 font-data rounded px-1 text-[10px]",
                  tab.tone === "caution" && tab.count > 0
                    ? "bg-caution-soft text-caution"
                    : active
                    ? "text-clinical"
                    : "text-ink-3"
                )}
              >
                {tab.count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
