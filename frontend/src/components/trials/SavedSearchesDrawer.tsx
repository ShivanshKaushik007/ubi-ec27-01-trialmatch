import React, { useState } from "react";
import { Bookmark, Play, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/api/client";
import type { SavedSearch, SavedSearchRunResponse } from "@/types/api";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { ConfirmModal } from "@/components/ui/ConfirmModal";
import { Drawer } from "@/components/ui/Drawer";
import { StatefulButton, type StatefulButtonState } from "@/components/ui/StatefulButton";
import { EmptyState } from "@/components/States";

export interface SavedSearchesDrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  items: SavedSearch[];
  onApply: (item: SavedSearch) => void;
  onRunComplete: (result: SavedSearchRunResponse) => void;
  onDeleted: (id: number) => void;
}

export const SavedSearchesDrawer: React.FC<SavedSearchesDrawerProps> = ({
  open,
  onOpenChange,
  items,
  onApply,
  onRunComplete,
  onDeleted,
}) => {
  const [runningId, setRunningId] = useState<number | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<SavedSearch | null>(null);
  const [deleteState, setDeleteState] = useState<StatefulButtonState>("idle");

  const handleRun = async (item: SavedSearch) => {
    setRunningId(item.id);
    try {
      const res = await apiRequest<SavedSearchRunResponse>(
        `/saved-searches/${item.id}/run?page=1&page_size=20`,
        { method: "POST" }
      );
      onRunComplete(res);
      toast.success(
        `${item.name}: ${res.meta.total} hits (${res.new_match_count} new/updated)`
      );
      onOpenChange(false);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to run saved search.");
    } finally {
      setRunningId(null);
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleteState("loading");
    try {
      await apiRequest(`/saved-searches/${deleteTarget.id}`, {
        method: "DELETE",
      });
      onDeleted(deleteTarget.id);
      toast.success(`Deleted "${deleteTarget.name}"`);
      setDeleteTarget(null);
      setDeleteState("idle");
    } catch (err) {
      setDeleteState("idle");
      toast.error(err instanceof Error ? err.message : "Delete failed.");
    }
  };

  return (
    <>
      <Drawer
        open={open}
        onOpenChange={onOpenChange}
        size="lg"
        title="Saved Searches"
        description="Reusable trial queries with weekly changed-study tracking (FR-G01)."
      >
        {items.length === 0 ? (
          <EmptyState
            icon={<Bookmark className="h-5 w-5" />}
            title="No saved searches yet"
            subtitle="Set filters on Trial Match and click Save Search to track new or updated recruiting studies."
          />
        ) : (
          <div className="space-y-3">
            {items.map((item) => {
              const filterEntries = Object.entries(item.filters || {}).filter(
                ([, v]) => typeof v === "string" && v.trim() !== ""
              );
              const isRunning = runningId === item.id;
              return (
                <div
                  key={item.id}
                  className="space-y-3 rounded-xl border border-rule bg-surface p-4 shadow-hairline"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-[14px] font-semibold text-ink">
                        {item.name}
                      </p>
                      <p className="font-data mt-0.5 text-[11px] text-ink-3">
                        {item.last_run_at
                          ? `Last run ${new Date(item.last_run_at).toLocaleString()} · ${item.last_result_count ?? 0} hits`
                          : "Never executed yet"}
                      </p>
                    </div>
                    {item.last_run_at && (
                      <Badge
                        variant={
                          item.last_new_match_count > 0 ? "caution" : "positive"
                        }
                      >
                        {item.last_new_match_count > 0
                          ? `+${item.last_new_match_count} changed`
                          : "Up to date"}
                      </Badge>
                    )}
                  </div>

                  <div className="flex flex-wrap gap-1.5">
                    {item.patient_id && (
                      <Badge variant="clinical">Patient #{item.patient_id}</Badge>
                    )}
                    {filterEntries.length === 0 && !item.filters?.expand_mesh ? (
                      <Badge variant="neutral">All recruiting trials</Badge>
                    ) : (
                      <>
                        {filterEntries.map(([k, v]) => (
                          <Badge key={k} variant="neutral">
                            {k}: {String(v)}
                          </Badge>
                        ))}
                        {item.filters?.expand_mesh && (
                          <Badge variant="clinical">MeSH expansion: ON</Badge>
                        )}
                      </>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 border-t border-rule-soft pt-3">
                    <div className="flex items-center gap-2">
                      <StatefulButton
                        variant="primary"
                        size="sm"
                        state={isRunning ? "loading" : "idle"}
                        loadingLabel="Running…"
                        onClick={() => void handleRun(item)}
                      >
                        <Play className="h-3.5 w-3.5" />
                        Run &amp; Check Delta
                      </StatefulButton>
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => {
                          onApply(item);
                          onOpenChange(false);
                        }}
                      >
                        Load Filters
                      </Button>
                    </div>
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={() => {
                        setDeleteState("idle");
                        setDeleteTarget(item);
                      }}
                      title="Delete saved search"
                      aria-label={`Delete ${item.name}`}
                      className="text-critical hover:bg-critical-soft hover:text-critical"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </Drawer>

      <ConfirmModal
        open={Boolean(deleteTarget)}
        onOpenChange={(isOpen) => {
          if (!isOpen) setDeleteTarget(null);
        }}
        title="Delete saved search?"
        description={
          deleteTarget ? (
            <>
              Remove <strong>{deleteTarget.name}</strong> from your saved searches?
            </>
          ) : null
        }
        confirmLabel="Delete"
        state={deleteState}
        onConfirm={confirmDelete}
      />
    </>
  );
};
