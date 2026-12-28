import React from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { AnimatePresence, motion } from "framer-motion";
import { X } from "lucide-react";
import { cn } from "@/lib/cn";
import { DURATION, EASE_CLINICAL, EASE_EXIT } from "@/lib/motion";

export interface DrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: React.ReactNode;
  description?: React.ReactNode;
  headerExtra?: React.ReactNode;
  footer?: React.ReactNode;
  size?: "md" | "lg" | "xl";
  side?: "right" | "left";
  children: React.ReactNode;
}

const sizeClasses = {
  md: "max-w-md",
  lg: "max-w-xl",
  xl: "max-w-2xl",
};

/**
 * 21st.dev-style accessible slide-over Sheet built on Radix Dialog.
 * Includes focus trap, Escape dismissal, backdrop click, and warm hairline chrome.
 */
export const Drawer: React.FC<DrawerProps> = ({
  open,
  onOpenChange,
  title,
  description,
  headerExtra,
  footer,
  size = "lg",
  side = "right",
  children,
}) => {
  const fromX = side === "right" ? "100%" : "-100%";

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <AnimatePresence>
        {open && (
          <Dialog.Portal forceMount>
            <Dialog.Overlay asChild forceMount>
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                transition={{ duration: DURATION.control, ease: EASE_CLINICAL }}
                className="fixed inset-0 z-40 bg-ink/25 backdrop-blur-[2px]"
              />
            </Dialog.Overlay>
            <Dialog.Content asChild forceMount>
              <motion.aside
                initial={{ x: fromX }}
                animate={{ x: 0 }}
                exit={{ x: fromX }}
                transition={{ duration: DURATION.overlay, ease: EASE_CLINICAL }}
                className={cn(
                  "fixed inset-y-0 z-50 flex w-full flex-col bg-surface shadow-overlay focus:outline-none",
                  side === "right"
                    ? "right-0 border-l border-rule"
                    : "left-0 border-r border-rule",
                  sizeClasses[size]
                )}
              >
                <div className="flex items-start justify-between gap-4 border-b border-rule-soft bg-canvas/60 px-5 py-4">
                  <div className="min-w-0 flex-1">
                    <Dialog.Title className="font-display text-xl font-semibold leading-tight text-ink">
                      {title}
                    </Dialog.Title>
                    {description && (
                      <Dialog.Description className="mt-1 text-xs text-ink-3">
                        {description}
                      </Dialog.Description>
                    )}
                    {headerExtra && <div className="mt-2.5">{headerExtra}</div>}
                  </div>
                  <Dialog.Close asChild>
                    <button
                      type="button"
                      aria-label="Close panel"
                      className="rounded-lg border border-rule bg-surface p-1.5 text-ink-2 transition-colors hover:bg-well hover:text-ink"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  </Dialog.Close>
                </div>

                <div className="flex-1 overflow-y-auto px-5 py-4">{children}</div>

                {footer && (
                  <motion.div
                    exit={{ opacity: 0, transition: { duration: DURATION.micro, ease: EASE_EXIT } }}
                    className="border-t border-rule-soft bg-canvas/60 px-5 py-3.5"
                  >
                    {footer}
                  </motion.div>
                )}
              </motion.aside>
            </Dialog.Content>
          </Dialog.Portal>
        )}
      </AnimatePresence>
    </Dialog.Root>
  );
};
