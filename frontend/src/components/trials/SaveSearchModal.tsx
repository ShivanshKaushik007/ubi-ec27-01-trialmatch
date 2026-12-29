import React, { useEffect, useState } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { BookmarkPlus, X } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/api/client";
import type { Patient, SavedSearch, SavedSearchFilters } from "@/types/api";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { FieldLabel, Input } from "@/components/ui/Input";
import { StatefulButton, type StatefulButtonState } from "@/components/ui/StatefulButton";

export interface SaveSearchModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  filters: SavedSearchFilters;
  activePatient: Patient | null;
  onSaved: (saved: SavedSearch) => void;
}

export const SaveSearchModal: React.FC<SaveSearchModalProps> = ({
  open,
  onOpenChange,
  filters,
  activePatient,
  onSaved,
}) => {
  const [name, setName] = useState("");
  const [notifyOnChange, setNotifyOnChange] = useState(true);
  const [btnState, setBtnState] = useState<StatefulButtonState>("idle");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    const parts = [
      filters.phase,
      filters.condition,
      filters.country,
      filters.distance_band,
    ].filter(Boolean);
    setName(parts.length > 0 ? parts.join(" · ") : "Recruiting Trials Watch");
    setNotifyOnChange(true);
    setBtnState("idle");
    setError(null);
  }, [open, filters]);

  const filterChips = Object.entries(filters).filter(
    ([, v]) => typeof v === "string" && v.trim() !== ""
  );

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (name.trim().length < 2) {
      setError("Enter a descriptive name (at least 2 characters).");
      return;
    }
    setBtnState("loading");
    setError(null);
    try {
      const saved = await apiRequest<SavedSearch>("/saved-searches", {
        method: "POST",
        body: JSON.stringify({
          name: name.trim(),
          patient_id: activePatient?.id ?? null,
          filters,
          notify_on_change: notifyOnChange,
        }),
      });
      setBtnState("success");
      toast.success(`Saved search "${saved.name}"`);
      onSaved(saved);
      window.setTimeout(() => onOpenChange(false), 180);
    } catch (err) {
      setBtnState("idle");
      setError(err instanceof Error ? err.message : "Could not save search.");
    }
  };

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-ink/25 backdrop-blur-[2px]" />
        <Dialog.Content className="fixed left-1/2 top-1/2 z-50 w-[calc(100%-2rem)] max-w-md -translate-x-1/2 -translate-y-1/2 rounded-2xl border border-rule bg-surface p-5 shadow-overlay focus:outline-none">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-2">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-clinical/20 bg-clinical-soft text-clinical">
                <BookmarkPlus className="h-4 w-4" />
              </span>
              <div>
                <Dialog.Title className="font-display text-[17px] font-semibold text-ink">
                  Save Trial Search
                </Dialog.Title>
                <Dialog.Description className="text-xs text-ink-3">
                  Re-run anytime to spot newly updated studies.
                </Dialog.Description>
              </div>
            </div>
            <Dialog.Close asChild>
              <button
                type="button"
                aria-label="Close"
                className="rounded-md p-1 text-ink-3 hover:bg-well hover:text-ink"
              >
                <X className="h-4 w-4" />
              </button>
            </Dialog.Close>
          </div>

          <form onSubmit={handleSubmit} className="mt-4 space-y-4">
            <div>
              <FieldLabel htmlFor="saved-search-name">Search name</FieldLabel>
              <Input
                id="saved-search-name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                maxLength={120}
                placeholder="e.g. Phase 3 Asthma India"
                required
              />
            </div>

            <div className="space-y-1.5 rounded-lg border border-rule-soft bg-well/55 p-3">
              <p className="eyebrow text-[10px] text-ink-3">Included filters</p>
              <div className="flex flex-wrap gap-1.5">
                {activePatient && (
                  <Badge variant="clinical">
                    Patient: {activePatient.display_name}
                  </Badge>
                )}
                {filterChips.length === 0 && !activePatient && !filters.expand_mesh ? (
                  <span className="text-xs text-ink-3">All recruiting trials</span>
                ) : (
                  <>
                    {filterChips.map(([k, v]) => (
                      <Badge key={k} variant="neutral">
                        {k}: {String(v)}
                      </Badge>
                    ))}
                    {filters.expand_mesh && (
                      <Badge variant="clinical">MeSH expansion: ON</Badge>
                    )}
                  </>
                )}
              </div>
            </div>

            <label className="flex cursor-pointer items-center gap-2 text-xs text-ink-2">
              <input
                type="checkbox"
                checked={notifyOnChange}
                onChange={(e) => setNotifyOnChange(e.target.checked)}
                className="h-4 w-4 rounded border-rule accent-clinical"
              />
              Track changed/new matches after weekly refreshes
            </label>

            {error && (
              <p className="rounded-lg border border-critical/25 bg-critical-soft px-3 py-2 text-xs text-critical">
                {error}
              </p>
            )}

            <div className="flex justify-end gap-2 pt-1">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => onOpenChange(false)}
                disabled={btnState === "loading"}
              >
                Cancel
              </Button>
              <StatefulButton
                type="submit"
                size="sm"
                state={btnState}
                loadingLabel="Saving…"
                successLabel="Saved"
              >
                Save Search
              </StatefulButton>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
};
