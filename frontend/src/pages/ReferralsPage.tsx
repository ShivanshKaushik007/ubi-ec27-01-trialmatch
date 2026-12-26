import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, History, Lock, XCircle } from "lucide-react";
import { apiRequest, buildQuery } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import type { AuditLogEntry, Referral } from "../types/api";
import { EmptyState, ErrorState, LoadingState } from "../components/States";

export const ReferralsPage: React.FC = () => {
  const { user } = useAuth();
  const isApprover = user?.role === "approver";

  const [referrals, setReferrals] = useState<Referral[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [auditMap, setAuditMap] = useState<Record<number, AuditLogEntry[]>>({});

  const loadReferrals = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = buildQuery({ status: statusFilter, page: 1, page_size: 50 });
      const resp = await apiRequest<{ items: Referral[] }>(`/referrals${qs}`);
      setReferrals(resp.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load referrals.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    void loadReferrals();
  }, [loadReferrals]);

  const handleAction = async (id: number, action: "approve" | "reject") => {
    try {
      await apiRequest(`/referrals/${id}/${action}`, {
        method: "PATCH",
        body: JSON.stringify({
          notes: action === "approve" ? "Approved after coordinator review." : "Rejected after review.",
        }),
      });
      await loadReferrals();
      if (auditMap[id]) {
        const logs = await apiRequest<AuditLogEntry[]>(`/referrals/${id}/audit`);
        setAuditMap((prev) => ({ ...prev, [id]: logs }));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : `Failed to ${action} referral.`);
    }
  };

  const toggleAudit = async (id: number) => {
    if (auditMap[id]) {
      setAuditMap((prev) => {
        const copy = { ...prev };
        delete copy[id];
        return copy;
      });
      return;
    }
    const logs = await apiRequest<AuditLogEntry[]>(`/referrals/${id}/audit`);
    setAuditMap((prev) => ({ ...prev, [id]: logs }));
  };

  const pill = (st: string) => {
    if (st === "REFERRED") return "bg-emerald-100 text-emerald-800";
    if (st === "REJECTED") return "bg-rose-100 text-rose-800";
    return "bg-amber-100 text-amber-800";
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Referral Queue &amp; Approval</h1>
          <p className="text-sm text-slate-500">
            Human-in-the-loop gate: only the <strong>approver</strong> role can mark a referral as <code>REFERRED</code>.
          </p>
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="PENDING_APPROVAL">PENDING_APPROVAL</option>
          <option value="REFERRED">REFERRED</option>
          <option value="REJECTED">REJECTED</option>
        </select>
      </div>

      {!isApprover && (
        <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-100 px-4 py-2.5 text-xs text-slate-700">
          <Lock className="h-4 w-4 shrink-0 text-slate-500" />
          Signed in as <strong>{user?.role}</strong>. Approval actions are hidden in the UI and also blocked server-side (HTTP 403).
        </div>
      )}

      {loading ? (
        <LoadingState label="Loading referral queue..." />
      ) : error ? (
        <ErrorState message={error} onRetry={loadReferrals} />
      ) : referrals.length === 0 ? (
        <EmptyState
          title="No referrals in queue"
          subtitle="Run the Pre-Screening Agent from Eligibility & RAG to draft a pending referral."
        />
      ) : (
        <div className="space-y-3">
          {referrals.map((ref) => (
            <div key={ref.id} className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-slate-500">#{ref.id}</span>
                    <span className="rounded bg-slate-900 px-2 py-0.5 font-mono text-xs text-white">
                      {ref.nct_id}
                    </span>
                    <span className="text-xs text-slate-600">Patient ID #{ref.patient_id}</span>
                    <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${pill(ref.status)}`}>
                      {ref.status}
                    </span>
                  </div>
                  <p className="text-sm text-slate-700">{ref.rationale || "No rationale provided."}</p>
                  {ref.coordinator_notes && (
                    <p className="text-xs text-slate-500">Notes: {ref.coordinator_notes}</p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {/* Role-aware controls: visible ONLY to approver role */}
                  {isApprover && ref.status !== "REFERRED" && (
                    <>
                      <button
                        onClick={() => handleAction(ref.id, "approve")}
                        className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Approve
                      </button>
                      <button
                        onClick={() => handleAction(ref.id, "reject")}
                        className="inline-flex items-center gap-1 rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-50"
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        Reject
                      </button>
                    </>
                  )}
                  <button
                    onClick={() => toggleAudit(ref.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <History className="h-3.5 w-3.5" />
                    Audit Log
                  </button>
                </div>
              </div>

              {auditMap[ref.id] && (
                <div className="mt-3 rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <p className="mb-1.5 text-[11px] font-semibold uppercase text-slate-500">
                    Audit Trail
                  </p>
                  {auditMap[ref.id].length === 0 ? (
                    <p className="text-xs text-slate-500">No audit entries yet.</p>
                  ) : (
                    <ul className="space-y-1 text-xs text-slate-700">
                      {auditMap[ref.id].map((a) => (
                        <li key={a.id} className="flex flex-wrap items-center justify-between gap-2">
                          <span>
                            <strong>{a.action}</strong> ({a.old_status ?? "—"} → {a.new_status ?? "—"}) by{" "}
                            <span className="font-mono">{a.actor_email}</span>
                          </span>
                          <span className="text-[10px] text-slate-400">
                            {new Date(a.created_at).toLocaleString()}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
