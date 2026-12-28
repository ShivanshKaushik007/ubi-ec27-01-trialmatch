import React from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Check, Loader2 } from "lucide-react";
import { cn } from "@/lib/cn";
import { DURATION, EASE_CLINICAL } from "@/lib/motion";

export type StatefulButtonState = "idle" | "loading" | "success";

export interface StatefulButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  state?: StatefulButtonState;
  loadingLabel?: string;
  successLabel?: string;
  variant?: "primary" | "positive" | "danger" | "outline";
  size?: "sm" | "md" | "lg";
}

const variantClasses = {
  primary: "bg-clinical text-surface border-clinical hover:bg-clinical-hover",
  positive: "bg-positive text-surface border-positive hover:bg-positive/90",
  danger: "bg-critical text-surface border-critical hover:bg-critical/90",
  outline: "bg-surface text-ink border-rule hover:bg-well",
};

const sizeClasses = {
  sm: "h-8 px-3 text-xs rounded-lg",
  md: "h-9 px-4 text-[13px] rounded-lg",
  lg: "h-10 px-4 text-sm rounded-lg",
};

/**
 * Adapted from Aceternity UI StatefulButton, stripped of neon glow and
 * re-themed to warm clinical surfaces with crisp state confirmation.
 */
export const StatefulButton: React.FC<StatefulButtonProps> = ({
  state = "idle",
  loadingLabel = "Processing…",
  successLabel = "Done",
  variant = "primary",
  size = "md",
  disabled,
  className,
  children,
  type = "button",
  ...props
}) => {
  const isBusy = state === "loading";
  return (
    <button
      type={type}
      disabled={disabled || isBusy}
      className={cn(
        "relative inline-flex shrink-0 items-center justify-center overflow-hidden border font-medium shadow-hairline transition-colors duration-150 disabled:pointer-events-none disabled:opacity-60",
        variantClasses[variant],
        sizeClasses[size],
        className
      )}
      {...props}
    >
      <AnimatePresence mode="wait" initial={false}>
        {state === "loading" ? (
          <motion.span
            key="loading"
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: DURATION.micro, ease: EASE_CLINICAL }}
            className="inline-flex items-center gap-1.5"
          >
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
            {loadingLabel}
          </motion.span>
        ) : state === "success" ? (
          <motion.span
            key="success"
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: DURATION.micro, ease: EASE_CLINICAL }}
            className="inline-flex items-center gap-1.5"
          >
            <Check className="h-3.5 w-3.5" />
            {successLabel}
          </motion.span>
        ) : (
          <motion.span
            key="idle"
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: DURATION.micro, ease: EASE_CLINICAL }}
            className="inline-flex items-center gap-1.5"
          >
            {children}
          </motion.span>
        )}
      </AnimatePresence>
    </button>
  );
};
