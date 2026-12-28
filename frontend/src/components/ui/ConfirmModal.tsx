import React from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle, X } from "lucide-react";
import { Button } from "./Button";
import { StatefulButton, type StatefulButtonState } from "./StatefulButton";
import { DURATION, EASE_CLINICAL } from "@/lib/motion";

export interface ConfirmModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description: React.ReactNode;
  confirmLabel?: string;
  cancelLabel?: string;
  variant?: "danger" | "primary";
  state?: StatefulButtonState;
  onConfirm: () => void;
}

/** Accessible replacement for browser window.confirm() built on Radix Dialog. */
export const ConfirmModal: React.FC<ConfirmModalProps> = ({
  open,
  onOpenChange,
  title,
  description,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  variant = "danger",
  state = "idle",
  onConfirm,
}) => (
  <Dialog.Root open={open} onOpenChange={onOpenChange}>
    <AnimatePresence>
      {open && (
        <Dialog.Portal forceMount>
          <Dialog.Overlay asChild forceMount>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: DURATION.micro, ease: EASE_CLINICAL }}
              className="fixed inset-0 z-40 bg-ink/25 backdrop-blur-[2px]"
            />
          </Dialog.Overlay>
          <Dialog.Content asChild forceMount>
            <motion.div
              initial={{ opacity: 0, scale: 0.97, y: 6 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.97, y: 4 }}
              transition={{ duration: DURATION.control, ease: EASE_CLINICAL }}
              className="fixed left-1/2 top-1/2 z-50 w-[calc(100%-2rem)] max-w-md -translate-x-1/2 -translate-y-1/2 rounded-2xl border border-rule bg-surface p-5 shadow-overlay focus:outline-none"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-start gap-3">
                  {variant === "danger" && (
                    <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-critical/20 bg-critical-soft text-critical">
                      <AlertTriangle className="h-4 w-4" />
                    </div>
                  )}
                  <div>
                    <Dialog.Title className="font-display text-lg font-semibold text-ink">
                      {title}
                    </Dialog.Title>
                    <Dialog.Description className="mt-1.5 text-[13px] leading-relaxed text-ink-2">
                      {description}
                    </Dialog.Description>
                  </div>
                </div>
                <Dialog.Close asChild>
                  <button
                    type="button"
                    aria-label="Close modal"
                    className="rounded-lg p-1 text-ink-3 hover:bg-well hover:text-ink"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </Dialog.Close>
              </div>
              <div className="mt-5 flex items-center justify-end gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => onOpenChange(false)}
                  disabled={state === "loading"}
                >
                  {cancelLabel}
                </Button>
                <StatefulButton
                  variant={variant === "danger" ? "danger" : "primary"}
                  size="sm"
                  state={state}
                  onClick={onConfirm}
                >
                  {confirmLabel}
                </StatefulButton>
              </div>
            </motion.div>
          </Dialog.Content>
        </Dialog.Portal>
      )}
    </AnimatePresence>
  </Dialog.Root>
);
