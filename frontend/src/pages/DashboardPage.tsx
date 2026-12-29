import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowRight,
  CheckCircle2,
  ClipboardList,
  Database,
  FileCheck2,
  MessageSquareText,
  Plus,
  Search,
  Users,
  XCircle,
} from "lucide-react";
import { apiRequest } from "@/api/client";
import type { DashboardSummary, PipelineRun, ScreeningRun } from "@/types/api";
import { EmptyState, ErrorState, LoadingState } from "@/components/States";
import { AnimatedNumber } from "@/components/motion/AnimatedNumber";
import { StaggerReveal } from "@/components/motion/StaggerReveal";
import { AnimatedTabs } from "@/components/ui/AnimatedTabs";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { SpotlightCard } from "@/components/ui/SpotlightCard";
import { ClinicalChartTooltip } from "@/components/dashboard/ClinicalChartTooltip";
import { CountryDistributionList } from "@/components/dashboard/CountryDistributionList";
import { DqMatrixTable } from "@/components/dashboard/DqMatrixTable";
import { RecentRunsFeed } from "@/components/dashboard/RecentRunsFeed";
import { DURATION, EASE_CLINICAL } from "@/lib/motion";

type MetricMode = "counts" | "enrollment";

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [runs, setRuns] = useState<PipelineRun[]>([]);
  const [recentScreenings, setRecentScreenings] = useState<ScreeningRun[]>([]);
  const [metricMode, setMetricMode] = useState<MetricMode>("counts");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [sumResp, runResp, screenResp] = await Promise.all([
        apiRequest<DashboardSummary>("/dashboard/summary"),
        apiRequest<PipelineRun[]>("/pipeline/status?limit=5"),
        apiRequest<ScreeningRun[]>("/screening?limit=5").catch(() => [] as ScreeningRun[]),
      ]);
      setSummary(sumResp);
      setRuns(runResp);
      setRecentScreenings(screenResp);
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
    const map = new Map<
      string,
      { condition: string; trials: number; sites: number; enrollment: number }
    >();
    summary.condition_breakdown.forEach((row) => {
      const curr = map.get(row.primary_condition) || {
        condition: row.primary_condition,
        trials: 0,
        sites: 0,
        enrollment: 0,
      };
      curr.trials += row.trial_count;
      curr.sites += row.site_count;
      curr.enrollment += row.total_enrollment || 0;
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

  const byCountry = useMemo(() => {
    if (!summary) return [];
    const map = new Map<string, { country: string; sites: number; trials: number }>();
    summary.condition_breakdown.forEach((row) => {
      if (!row.country) return;
      const curr = map.get(row.country) || { country: row.country, sites: 0, trials: 0 };
      curr.sites += row.site_count;
      curr.trials += row.trial_count;
      map.set(row.country, curr);
    });
    return Array.from(map.values())
      .sort((a, b) => b.sites - a.sites)
      .slice(0, 6);
  }, [summary]);

  if (loading) {
    return <LoadingState variant="dashboard" label="Loading pipeline and recruitment dashboard…" />;
  }
  if (error) return <ErrorState message={error} onRetry={loadData} />;
  if (!summary) return <EmptyState title="No dashboard data yet" />;

  const latestRun = runs[0];
  const passedChecks = latestRun
    ? latestRun.dq_checks.filter((c) => c.passed).length
    : 0;
  const totalChecks = latestRun ? latestRun.dq_checks.length : 0;
  const recruitingPct =
    summary.total_trials > 0
      ? Math.round((summary.recruiting_trials / summary.total_trials) * 100)
      : 0;

  return (
    <StaggerReveal className="space-y-7" stepMs={30}>
      {/* Editorial header + quiet quick-action strip */}
      <div
        data-stagger-item
        className="flex flex-col justify-between gap-4 border-b border-rule-soft pb-5 md:flex-row md:items-end"
      >
        <div>
          <p className="eyebrow text-[10px] text-ink-3">Gold Layer · Operations</p>
          <h1 className="mt-1 font-display text-[26px] font-semibold leading-tight tracking-[-0.02em] text-ink">
            Pipeline &amp; Data-Quality Dashboard
          </h1>
          <p className="mt-1 text-[13px] text-ink-2">
            Live recruitment metrics across four therapeutic conditions with automated integrity checks.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => navigate("/patients")}>
            <Plus className="h-3.5 w-3.5" />
            Patients
          </Button>
          <Button variant="outline" size="sm" onClick={() => navigate("/trials")}>
            <Search className="h-3.5 w-3.5" />
            Rank Trials
          </Button>
          <Button variant="outline" size="sm" onClick={() => navigate("/eligibility")}>
            <MessageSquareText className="h-3.5 w-3.5" />
            Screen &amp; RAG
          </Button>
          <Button variant="primary" size="sm" onClick={() => navigate("/referrals")}>
            <ClipboardList className="h-3.5 w-3.5" />
            Review Queue
          </Button>
        </div>
      </div>

      {/* Asymmetric Bento KPI Row (12-column grid) */}
      <div
        data-stagger-item
        className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-12"
      >
        <SpotlightCard
          className="cursor-pointer p-5 lg:col-span-4"
          onClick={() => navigate("/trials")}
        >
          <div className="flex items-center justify-between text-ink-3">
            <span className="eyebrow text-[10px]">Recruiting Trials</span>
            <Database className="h-4 w-4 text-clinical" />
          </div>
          <div className="mt-3 flex items-baseline gap-2.5">
            <p className="text-[32px] font-semibold leading-none tracking-[-0.02em] text-ink">
              <AnimatedNumber value={summary.recruiting_trials} />
            </p>
            <span className="font-data text-xs text-ink-3">
              / {summary.total_trials.toLocaleString()} total
            </span>
          </div>
          <div className="mt-3 space-y-1.5">
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-well">
              <div
                className="h-full rounded-full bg-clinical transition-all duration-500"
                style={{ width: `${Math.max(4, recruitingPct)}%` }}
              />
            </div>
            <div className="flex items-center justify-between text-xs text-ink-2">
              <span className="font-data">{summary.total_sites.toLocaleString()} mapped sites</span>
              <span className="inline-flex items-center gap-1 font-medium text-clinical">
                Explore <ArrowRight className="h-3 w-3" />
              </span>
            </div>
          </div>
        </SpotlightCard>

        <SpotlightCard
          className="cursor-pointer p-5 lg:col-span-3"
          onClick={() => navigate("/patients")}
        >
          <div className="flex items-center justify-between text-ink-3">
            <span className="eyebrow text-[10px]">Synthetic Patients</span>
            <Users className="h-4 w-4 text-clinical" />
          </div>
          <p className="mt-3 text-[32px] font-semibold leading-none tracking-[-0.02em] text-ink">
            <AnimatedNumber value={summary.total_patients} />
          </p>
          <p className="mt-3 text-xs text-ink-2">
            <span className="font-data font-medium text-ink">
              {summary.total_screening_runs.toLocaleString()}
            </span>{" "}
            agent screening runs logged
          </p>
        </SpotlightCard>

        <SpotlightCard
          className="cursor-pointer p-5 lg:col-span-3"
          onClick={() => navigate("/referrals")}
        >
          <div className="flex items-center justify-between text-ink-3">
            <span className="eyebrow text-[10px]">Pending Approvals</span>
            <FileCheck2 className="h-4 w-4 text-caution" />
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <p className="text-[32px] font-semibold leading-none tracking-[-0.02em] text-ink">
              <AnimatedNumber value={summary.pending_referrals} />
            </p>
            {summary.pending_referrals > 0 && (
              <Badge variant="caution">Needs review</Badge>
            )}
          </div>
          <p className="mt-3 text-xs text-ink-2">
            <span className="font-data font-medium text-positive">
              {summary.approved_referrals}
            </span>{" "}
            referred · <span className="font-data">{summary.total_referrals}</span> total
          </p>
        </SpotlightCard>

        <SpotlightCard className="p-5 lg:col-span-2">
          <div className="flex items-center justify-between text-ink-3">
            <span className="eyebrow text-[10px]">DQ Gate</span>
            {summary.latest_dq_passed ? (
              <CheckCircle2 className="h-4 w-4 text-positive" />
            ) : (
              <XCircle className="h-4 w-4 text-critical" />
            )}
          </div>
          <p className="mt-3 font-display text-[26px] font-semibold leading-none text-ink">
            {summary.latest_dq_passed === null || summary.latest_dq_passed === undefined
              ? "No Run"
              : summary.latest_dq_passed
              ? "PASS"
              : "FAIL"}
          </p>
          <p className="mt-3 font-data text-[11px] text-ink-3">
            {latestRun
              ? `${passedChecks}/${totalChecks} · ${latestRun.ingestion_date}`
              : "Run pipeline"}
          </p>
        </SpotlightCard>
      </div>

      {/* Asymmetric Charts Row (7 / 5 split) */}
      <div
        data-stagger-item
        className="grid grid-cols-1 gap-4 lg:grid-cols-12"
      >
        <Card className="lg:col-span-7">
          <CardHeader className="flex-col gap-2 sm:flex-row sm:items-center">
            <div>
              <p className="eyebrow text-[10px] text-ink-3">Therapeutic Coverage</p>
              <h2 className="mt-0.5 text-[15px] font-semibold text-ink">
                {metricMode === "counts"
                  ? "Recruiting Trials & Sites by Condition"
                  : "Target Enrollment by Condition"}
              </h2>
            </div>
            <AnimatedTabs
              layoutId="dashboard-chart-metric"
              value={metricMode}
              onChange={setMetricMode}
              tabs={[
                { value: "counts", label: "Trials & Sites" },
                { value: "enrollment", label: "Enrollment" },
              ]}
            />
          </CardHeader>
          <CardContent>
            {byCondition.length === 0 ? (
              <EmptyState
                title="No Gold summary rows yet"
                subtitle="Run the ingestion pipeline to load ClinicalTrials.gov data."
              />
            ) : (
              <AnimatePresence mode="wait">
                <motion.div
                  key={metricMode}
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: DURATION.micro, ease: EASE_CLINICAL }}
                  className="h-72 w-full"
                >
                  <ResponsiveContainer width="100%" height="100%">
                    {metricMode === "counts" ? (
                      <BarChart data={byCondition} barGap={6}>
                        <CartesianGrid
                          vertical={false}
                          stroke="#e6e3db"
                          strokeDasharray="3 3"
                        />
                        <XAxis
                          dataKey="condition"
                          tick={{ fontSize: 11, fill: "#4a5552" }}
                          axisLine={{ stroke: "#d7d3c8" }}
                          tickLine={false}
                        />
                        <YAxis
                          tick={{ fontSize: 11, fill: "#5d6865" }}
                          axisLine={false}
                          tickLine={false}
                        />
                        <Tooltip
                          cursor={{ fill: "rgba(228, 225, 215, 0.45)" }}
                          content={<ClinicalChartTooltip />}
                        />
                        <Bar
                          dataKey="trials"
                          name="Recruiting Trials"
                          fill="#0f5c52"
                          radius={[5, 5, 0, 0]}
                        />
                        <Bar
                          dataKey="sites"
                          name="Trial Sites"
                          fill="#244f6e"
                          radius={[5, 5, 0, 0]}
                        />
                      </BarChart>
                    ) : (
                      <BarChart data={byCondition}>
                        <CartesianGrid
                          vertical={false}
                          stroke="#e6e3db"
                          strokeDasharray="3 3"
                        />
                        <XAxis
                          dataKey="condition"
                          tick={{ fontSize: 11, fill: "#4a5552" }}
                          axisLine={{ stroke: "#d7d3c8" }}
                          tickLine={false}
                        />
                        <YAxis
                          tick={{ fontSize: 11, fill: "#5d6865" }}
                          axisLine={false}
                          tickLine={false}
                        />
                        <Tooltip
                          cursor={{ fill: "rgba(228, 225, 215, 0.45)" }}
                          content={<ClinicalChartTooltip />}
                        />
                        <Bar
                          dataKey="enrollment"
                          name="Target Enrollment"
                          fill="#0f5c52"
                          radius={[5, 5, 0, 0]}
                        />
                      </BarChart>
                    )}
                  </ResponsiveContainer>
                </motion.div>
              </AnimatePresence>
            )}
          </CardContent>
        </Card>

        <div className="flex flex-col gap-4 lg:col-span-5">
          <Card className="flex-1">
            <CardHeader>
              <div>
                <p className="eyebrow text-[10px] text-ink-3">Clinical Maturity</p>
                <h2 className="mt-0.5 text-[15px] font-semibold text-ink">
                  Trials by Phase
                </h2>
              </div>
            </CardHeader>
            <CardContent>
              {byPhase.length === 0 ? (
                <EmptyState title="No phase breakdown available" />
              ) : (
                <div className="h-44 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={byPhase}
                      layout="vertical"
                      margin={{ left: 10, right: 12 }}
                    >
                      <CartesianGrid
                        horizontal={false}
                        stroke="#e6e3db"
                        strokeDasharray="3 3"
                      />
                      <XAxis
                        type="number"
                        tick={{ fontSize: 11, fill: "#5d6865" }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <YAxis
                        type="category"
                        dataKey="phase"
                        width={88}
                        tick={{ fontSize: 11, fill: "#4a5552" }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <Tooltip
                        cursor={{ fill: "rgba(228, 225, 215, 0.45)" }}
                        content={<ClinicalChartTooltip />}
                      />
                      <Bar
                        dataKey="trials"
                        name="Trials"
                        fill="#244f6e"
                        radius={[0, 5, 5, 0]}
                        barSize={16}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div>
                <p className="eyebrow text-[10px] text-ink-3">Geographic Reach</p>
                <h2 className="mt-0.5 text-[15px] font-semibold text-ink">
                  Top Countries by Sites
                </h2>
              </div>
            </CardHeader>
            <CardContent>
              <CountryDistributionList rows={byCountry} />
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Operational Row (8 / 4 split): Pipeline DQ History + Recent Agent Activity */}
      <div
        data-stagger-item
        className="grid grid-cols-1 gap-4 lg:grid-cols-12"
      >
        <Card className="lg:col-span-8">
          <CardHeader className="flex-col items-start gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="eyebrow text-[10px] text-ink-3">Integrity Audit</p>
              <h2 className="mt-0.5 text-[15px] font-semibold text-ink">
                Automated Data-Quality Checks
              </h2>
            </div>
            <span className="font-data rounded-md border border-rule-soft bg-well px-2 py-1 text-[10px] text-ink-3">
              weekly refresh: --incremental --updated-since auto
            </span>
          </CardHeader>
          <CardContent>
            <DqMatrixTable runs={runs} />
          </CardContent>
        </Card>

        <Card className="lg:col-span-4">
          <CardHeader>
            <div>
              <p className="eyebrow text-[10px] text-ink-3">Agent Activity</p>
              <h2 className="mt-0.5 text-[15px] font-semibold text-ink">
                Recent Screening Runs
              </h2>
            </div>
          </CardHeader>
          <CardContent>
            <RecentRunsFeed runs={recentScreenings} />
          </CardContent>
        </Card>
      </div>
    </StaggerReveal>
  );
};
