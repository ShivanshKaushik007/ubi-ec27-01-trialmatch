import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { CheckCircle2, Database, FileCheck2, Users, XCircle } from "lucide-react";
import { apiRequest } from "../api/client";
import type { DashboardSummary, PipelineRun } from "../types/api";
import { EmptyState, ErrorState, LoadingState } from "../components/States";

export const DashboardPage: React.FC = () => {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [runs, setRuns] = useState<PipelineRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [sumResp, runResp] = await Promise.all([
        apiRequest<DashboardSummary>("/dashboard/summary"),
        apiRequest<PipelineRun[]>("/pipeline/status?limit=5"),
      ]);
      setSummary(sumResp);
      setRuns(runResp);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const byCondition = useMemo(() => {
    if (!summary) return [];
    const map = new Map<string, { condition: string; trials: number; sites: number }>();
    summary.condition_breakdown.forEach((row) => {
      const curr = map.get(row.primary_condition) || {
        condition: row.primary_condition,
        trials: 0,
        sites: 0,
      };
      curr.trials += row.trial_count;
      curr.sites += row.site_count;
      map.set(row.primary_condition, curr);
    });
    return Array.from(map.values()).sort((a, b) => b.trials - a.trials);
  }, [summary]);

  const byPhase = useMemo(() => {
    if (!summary) return [];
    const map = new Map<string, { phase: string; trials: number }>();
    summary.condition_breakdown.forEach((row) => {
      const curr = map.get(row.primary_phase) || { phase: row.primary_phase, trials: 0 };
      curr.trials += row.trial_count;
      map.set(row.primary_phase, curr);
    });
    return Array.from(map.values()).sort((a, b) => b.trials - a.trials);
  }, [summary]);

  if (loading) return <LoadingState label="Loading pipeline and recruitment dashboard..." />;
  if (error) return <ErrorState message={error} onRetry={loadData} />;
  if (!summary) return <EmptyState title="No dashboard data yet" />;

  const latestRun = runs[0];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Pipeline &amp; Data-Quality Dashboard</h1>
        <p className="text-sm text-slate-500">
          Live Gold-layer metrics, recruitment breakdown, and automated data quality check results.
        </p>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-medium">Recruiting Trials</span>
            <Database className="h-4 w-4 text-teal-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900">{summary.recruiting_trials}</p>
          <p className="text-xs text-slate-500">{summary.total_sites} total trial sites</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-medium">Synthetic Patients</span>
            <Users className="h-4 w-4 text-teal-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900">{summary.total_patients}</p>
          <p className="text-xs text-slate-500">{summary.total_screening_runs} agent runs logged</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-medium">Pending Approvals</span>
            <FileCheck2 className="h-4 w-4 text-amber-500" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900">{summary.pending_referrals}</p>
          <p className="text-xs text-slate-500">{summary.approved_referrals} approved as Referred</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-medium">Latest DQ Status</span>
            {summary.latest_dq_passed ? (
              <CheckCircle2 className="h-4 w-4 text-emerald-600" />
            ) : (
              <XCircle className="h-4 w-4 text-rose-500" />
            )}
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900">
            {summary.latest_dq_passed === null || summary.latest_dq_passed === undefined
              ? "No Run"
              : summary.latest_dq_passed
              ? "PASS"
              : "FAIL"}
          </p>
          <p className="text-xs text-slate-500">
            {latestRun ? `Last run: ${latestRun.ingestion_date}` : "Run pipeline to populate"}
          </p>
        </div>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <h2 className="mb-3 text-sm font-semibold text-slate-800">
            Recruiting Trials &amp; Sites by Condition
          </h2>
          {byCondition.length === 0 ? (
            <EmptyState
              title="No Gold summary rows yet"
              subtitle="Run `python -m pipelines.run_pipeline --all` to load ClinicalTrials.gov data."
            />
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={byCondition}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="condition" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="trials" name="Trials" fill="#0d9488" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="sites" name="Sites" fill="#0f172a" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <h2 className="mb-3 text-sm font-semibold text-slate-800">Trials by Phase</h2>
          {byPhase.length === 0 ? (
            <EmptyState title="No phase breakdown available" />
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={byPhase}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="phase" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="trials" name="Trials" fill="#0284c7" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Persisted Data Quality Checks Table */}
      <div className="rounded-xl border border-slate-200 bg-white p-4">
        <h2 className="mb-3 text-sm font-semibold text-slate-800">
          Automated Data Quality Checks (Latest Pipeline Run)
        </h2>
        {!latestRun || latestRun.dq_checks.length === 0 ? (
          <EmptyState
            title="No pipeline runs recorded yet"
            subtitle="Run the data pipeline to populate Bronze -> Silver -> Gold tables and DQ check results."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead>
                <tr className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-500">
                  <th className="px-3 py-2">Check</th>
                  <th className="px-3 py-2">Status</th>
                  <th className="px-3 py-2">Severity</th>
                  <th className="px-3 py-2">Failed / Total</th>
                  <th className="px-3 py-2">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {latestRun.dq_checks.map((dq) => (
                  <tr key={dq.id}>
                    <td className="whitespace-nowrap px-3 py-2 font-mono text-xs text-slate-800">
                      {dq.check_name}
                    </td>
                    <td className="px-3 py-2">
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ${
                          dq.passed
                            ? "bg-emerald-100 text-emerald-800"
                            : "bg-rose-100 text-rose-800"
                        }`}
                      >
                        {dq.passed ? "PASS" : "FAIL"}
                      </span>
                    </td>
                    <td className="px-3 py-2 text-xs uppercase text-slate-600">{dq.severity}</td>
                    <td className="px-3 py-2 text-xs text-slate-700">
                      {dq.failed_count} / {dq.total_count}
                    </td>
                    <td className="px-3 py-2 text-xs text-slate-600">{dq.details}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
