import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { History, Play } from "lucide-react";
import { apiRequest, buildQuery } from "@/api/client";
import type { Patient, ScreeningRun, TrialDetail } from "@/types/api";
import { EmptyState, ErrorState, LoadingState } from "@/components/States";
import { TrialPeekDrawer } from "@/components/domain/TrialPeekDrawer";
import { TrialBriefCard } from "@/components/eligibility/TrialBriefCard";
import { CriteriaEvalTable } from "@/components/eligibility/CriteriaEvalTable";
import { ToolTraceBeam } from "@/components/eligibility/ToolTraceBeam";
import { RagAssistantPanel } from "@/components/eligibility/RagAssistantPanel";
import { AnimatedTabs } from "@/components/ui/AnimatedTabs";
import { Button } from "@/components/ui/Button";
import { Input, Select } from "@/components/ui/Input";
import { StatefulButton, type StatefulButtonState } from "@/components/ui/StatefulButton";

type MobilePane = "agent" | "rag";

export const EligibilityPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const [nctInput, setNctInput] = useState(searchParams.get("nct_id") || "");
  const [patientId, setPatientId] = useState(searchParams.get("patient_id") || "");
  const [patients, setPatients] = useState<Patient[]>([]);
  const [trial, setTrial] = useState<TrialDetail | null>(null);
  const [trialLoading, setTrialLoading] = useState(false);
  const [trialError, setTrialError] = useState<string | null>(null);

  const [pastRuns, setPastRuns] = useState<ScreeningRun[]>([]);
  const [run, setRun] = useState<ScreeningRun | null>(null);
  const [agentBtnState, setAgentBtnState] = useState<StatefulButtonState>("idle");
  const [agentError, setAgentError] = useState<string | null>(null);
  const [mobilePane, setMobilePane] = useState<MobilePane>("agent");
  const [peekNct, setPeekNct] = useState<string | null>(null);

  useEffect(() => {
    apiRequest<{ items: Patient[] }>("/patients?page=1&page_size=100")
      .then((res) => setPatients(res.items))
      .catch(() => undefined);
  }, []);

  const loadTrial = async (id: string) => {
    const clean = id.trim().toUpperCase();
    if (!clean) return;
    if (!/^NCT\d{8}$/.test(clean)) {
      setTrialError("Enter a valid NCT identifier (format: NCT followed by 8 digits).");
      return;
    }
    setTrialLoading(true);
    setTrialError(null);
    setRun(null);
    try {
      const detail = await apiRequest<TrialDetail>(`/trials/${clean}`);
      setTrial(detail);
    } catch (err) {
      setTrial(null);
      setTrialError(err instanceof Error ? err.message : "Could not load trial.");
    } finally {
      setTrialLoading(false);
    }
  };

  useEffect(() => {
    const initialNct = searchParams.get("nct_id");
    if (initialNct) {
      setNctInput(initialNct);
      void loadTrial(initialNct);
    }
  }, [searchParams]);

  // Fetch past screening runs so reloading preserves prior agent evaluations
  useEffect(() => {
    if (!trial) {
      setPastRuns([]);
      return;
    }
    const qs = buildQuery({
      nct_id: trial.nct_id,
      patient_id: patientId || undefined,
      limit: 10,
    });
    apiRequest<ScreeningRun[]>(`/screening${qs}`)
      .then((list) => {
        setPastRuns(list);
        if (list.length > 0 && !run) {
          setRun(list[0]);
        }
      })
      .catch(() => setPastRuns([]));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [trial?.nct_id, patientId]);

  const handleRunAgent = async () => {
    if (!trial || !patientId) {
      setAgentError("Select both a loaded trial and a synthetic patient first.");
      return;
    }
    setAgentBtnState("loading");
    setAgentError(null);
    try {
      const res = await apiRequest<ScreeningRun>(`/screening/${patientId}/run`, {
        method: "POST",
        body: JSON.stringify({
          nct_id: trial.nct_id,
          create_draft_referral: true,
        }),
      });
      setRun(res);
      setPastRuns((prev) => [res, ...prev.filter((r) => r.id !== res.id)]);
      setAgentBtnState("success");
      toast.success(`Screening Run #${res.id} complete: ${res.recommendation}`);
      window.setTimeout(() => setAgentBtnState("idle"), 1400);
    } catch (err) {
      setAgentError(err instanceof Error ? err.message : "Agent run failed.");
      setAgentBtnState("idle");
    }
  };

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="border-b border-rule-soft pb-5">
        <p className="eyebrow text-[10px] text-ink-3">
          Hybrid Rule + LLM Agent · pgvector RAG
        </p>
        <h1 className="mt-1 font-display text-[26px] font-semibold leading-tight tracking-[-0.02em] text-ink">
          Eligibility Explanation &amp; Cited RAG
        </h1>
        <p className="mt-1 text-[13px] text-ink-2">
          Evaluate every criterion deterministically where possible, flag missing labs, inspect the 4-tool LangGraph trace, or query sources with strict abstention.
        </p>
      </div>

      {/* Top Control Dock */}
      <div className="grid grid-cols-1 gap-3 rounded-xl border border-rule bg-surface p-4 shadow-hairline md:grid-cols-12 md:items-end">
        <div className="flex gap-2 md:col-span-4">
          <div className="flex-1">
            <label
              htmlFor="elig-nct"
              className="eyebrow mb-1 block text-[10px] text-ink-3"
            >
              Trial NCT ID
            </label>
            <Input
              id="elig-nct"
              value={nctInput}
              onChange={(e) => setNctInput(e.target.value.toUpperCase())}
              onKeyDown={(e) => {
                if (e.key === "Enter") void loadTrial(nctInput);
              }}
              placeholder="NCT90000001"
              className="font-data"
            />
          </div>
          <Button
            variant="outline"
            className="mt-auto h-9"
            onClick={() => void loadTrial(nctInput)}
          >
            Load
          </Button>
        </div>

        <div className="md:col-span-4">
          <label
            htmlFor="elig-patient"
            className="eyebrow mb-1 block text-[10px] text-ink-3"
          >
            Synthetic Patient
          </label>
          <Select
            id="elig-patient"
            value={patientId}
            onChange={(e) => {
              setPatientId(e.target.value);
              setRun(null);
            }}
          >
            <option value="">Select synthetic patient…</option>
            {patients.map((p) => (
              <option key={p.id} value={p.id}>
                {p.display_name} ({p.age}y {p.sex})
              </option>
            ))}
          </Select>
        </div>

        <div className="flex flex-wrap items-end gap-2 md:col-span-4 md:justify-end">
          {pastRuns.length > 0 && (
            <div className="min-w-[140px] flex-1 md:max-w-[170px]">
              <label
                htmlFor="elig-history"
                className="eyebrow mb-1 flex items-center gap-1 text-[10px] text-ink-3"
              >
                <History className="h-3 w-3" />
                Past Runs
              </label>
              <Select
                id="elig-history"
                value={run ? String(run.id) : ""}
                onChange={(e) => {
                  const found = pastRuns.find(
                    (r) => String(r.id) === e.target.value
                  );
                  if (found) setRun(found);
                }}
                className="font-data text-xs"
              >
                {pastRuns.map((r) => (
                  <option key={r.id} value={r.id}>
                    #{r.id} · {r.recommendation}
                  </option>
                ))}
              </Select>
            </div>
          )}

          <StatefulButton
            state={agentBtnState}
            loadingLabel="Running agent…"
            successLabel="Complete"
            disabled={!trial || !patientId}
            onClick={() => void handleRunAgent()}
            className="w-full sm:w-auto"
          >
            <Play className="h-3.5 w-3.5" />
            Run Pre-Screening Agent
          </StatefulButton>
        </div>
      </div>

      {/* Mobile pane switcher */}
      <div className="xl:hidden">
        <AnimatedTabs
          layoutId="eligibility-mobile-pane"
          value={mobilePane}
          onChange={setMobilePane}
          tabs={[
            { value: "agent", label: "Pre-Screening Agent" },
            { value: "rag", label: "Cited RAG Assistant" },
          ]}
        />
      </div>

      {/* Asymmetric Split Workspace (7 / 5 on xl+) */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div
          className={
            mobilePane === "rag"
              ? "hidden space-y-4 xl:col-span-7 xl:block"
              : "space-y-4 xl:col-span-7"
          }
        >
          {trialLoading && (
            <LoadingState variant="cards" label="Loading trial details…" />
          )}
          {trialError && <ErrorState message={trialError} />}
          {agentError && <ErrorState message={agentError} />}

          {!trial && !trialLoading && !trialError && (
            <EmptyState
              title="No trial loaded"
              subtitle="Pick a recruiting study from Trial Match or enter an 8-digit NCT ID in the dock above."
            />
          )}

          {trial && <TrialBriefCard trial={trial} />}

          {run && (
            <div className="space-y-4">
              <CriteriaEvalTable run={run} />
              <ToolTraceBeam runId={run.id} trace={run.tool_trace || []} />
            </div>
          )}
        </div>

        <div
          className={
            mobilePane === "agent"
              ? "hidden xl:col-span-5 xl:block"
              : "xl:col-span-5"
          }
        >
          <RagAssistantPanel
            nctId={trial?.nct_id}
            onPeekTrial={(nct) => setPeekNct(nct)}
          />
        </div>
      </div>

      <TrialPeekDrawer
        nctId={peekNct}
        patientId={patientId || undefined}
        onClose={() => setPeekNct(null)}
      />
    </div>
  );
};
