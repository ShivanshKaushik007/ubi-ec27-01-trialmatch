import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  Bot,
  ChevronDown,
  ChevronUp,
  Play,
  Send,
  Sparkles,
} from "lucide-react";
import { apiRequest } from "../api/client";
import type { ChatResponse, Patient, ScreeningRun, TrialDetail } from "../types/api";
import { EmptyState, ErrorState, LoadingState } from "../components/States";

export const EligibilityPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const [nctInput, setNctInput] = useState(searchParams.get("nct_id") || "");
  const [patientId, setPatientId] = useState(searchParams.get("patient_id") || "");
  const [patients, setPatients] = useState<Patient[]>([]);
  const [trial, setTrial] = useState<TrialDetail | null>(null);
  const [trialLoading, setTrialLoading] = useState(false);
  const [trialError, setTrialError] = useState<string | null>(null);

  const [run, setRun] = useState<ScreeningRun | null>(null);
  const [runningAgent, setRunningAgent] = useState(false);
  const [agentError, setAgentError] = useState<string | null>(null);
  const [traceOpen, setTraceOpen] = useState(true);

  const [question, setQuestion] = useState("");
  const [chatHistory, setChatHistory] = useState<ChatResponse[]>([]);
  const [asking, setAsking] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);

  useEffect(() => {
    apiRequest<{ items: Patient[] }>("/patients?page=1&page_size=100")
      .then((res) => setPatients(res.items))
      .catch(() => undefined);
  }, []);

  const loadTrial = async (id: string) => {
    const clean = id.trim().toUpperCase();
    if (!clean) return;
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

  const handleRunAgent = async () => {
    if (!trial || !patientId) {
      setAgentError("Select both a trial and a synthetic patient first.");
      return;
    }
    setRunningAgent(true);
    setAgentError(null);
    try {
      const res = await apiRequest<ScreeningRun>(`/screening/${patientId}/run`, {
        method: "POST",
        body: JSON.stringify({ nct_id: trial.nct_id, create_draft_referral: true }),
      });
      setRun(res);
      setTraceOpen(true);
    } catch (err) {
      setAgentError(err instanceof Error ? err.message : "Agent run failed.");
    } finally {
      setRunningAgent(false);
    }
  };

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim()) return;
    setAsking(true);
    setChatError(null);
    try {
      const resp = await apiRequest<ChatResponse>("/chat", {
        method: "POST",
        body: JSON.stringify({
          question: question.trim(),
          nct_id: trial?.nct_id || undefined,
        }),
      });
      setChatHistory((prev) => [resp, ...prev]);
      setQuestion("");
    } catch (err) {
      setChatError(err instanceof Error ? err.message : "RAG query failed.");
    } finally {
      setAsking(false);
    }
  };

  const statusBadge = (st: string) => {
    if (st === "met") return "bg-emerald-100 text-emerald-800";
    if (st === "not_met") return "bg-rose-100 text-rose-800";
    return "bg-amber-100 text-amber-800";
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Eligibility Explanation &amp; RAG Assistant</h1>
        <p className="text-sm text-slate-500">
          Run the Pre-Screening Agent for a criterion-by-criterion evaluation with citations, or ask grounded RAG questions.
        </p>
      </div>

      {/* Selector Bar */}
      <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-3">
        <div className="flex gap-2">
          <input
            value={nctInput}
            onChange={(e) => setNctInput(e.target.value)}
            placeholder="Enter NCT ID (e.g. NCT90000001)"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
          />
          <button
            onClick={() => loadTrial(nctInput)}
            className="shrink-0 rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            Load
          </button>
        </div>
        <select
          value={patientId}
          onChange={(e) => setPatientId(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        >
          <option value="">Select synthetic patient...</option>
          {patients.map((p) => (
            <option key={p.id} value={p.id}>
              {p.display_name} ({p.age}y {p.sex})
            </option>
          ))}
        </select>
        <button
          onClick={handleRunAgent}
          disabled={runningAgent || !trial || !patientId}
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-teal-600 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-700 disabled:opacity-50"
        >
          <Play className="h-4 w-4" />
          {runningAgent ? "Running Agent..." : "Run Pre-Screening Agent"}
        </button>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        {/* Left: Eligibility & Agent Table (2/3 width on desktop) */}
        <div className="space-y-4 lg:col-span-2">
          {trialLoading && <LoadingState label="Loading trial details..." />}
          {trialError && <ErrorState message={trialError} />}
          {agentError && <ErrorState message={agentError} />}

          {!trial && !trialLoading && (
            <EmptyState
              title="No trial loaded"
              subtitle="Pick a trial from Trial Match or enter an NCT ID above."
            />
          )}

          {trial && (
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="mb-2 flex flex-wrap items-center gap-2">
                <span className="rounded bg-slate-900 px-2 py-0.5 font-mono text-xs text-white">
                  {trial.nct_id}
                </span>
                <span className="rounded-full bg-teal-50 px-2 py-0.5 text-xs font-medium text-teal-800">
                  {trial.primary_condition}
                </span>
                <span className="rounded-full bg-sky-50 px-2 py-0.5 text-xs font-medium text-sky-800">
                  {trial.phases}
                </span>
              </div>
              <h2 className="text-base font-bold text-slate-900">{trial.brief_title}</h2>
              {trial.brief_summary && (
                <p className="mt-2 text-sm text-slate-600">{trial.brief_summary}</p>
              )}
            </div>
          )}

          {run && (
            <div className="space-y-4">
              {/* Recommendation banner */}
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-teal-200 bg-teal-50 p-4">
                <div>
                  <p className="text-xs font-semibold uppercase text-teal-700">Agent Recommendation</p>
                  <p className="text-lg font-bold text-slate-900">{run.recommendation}</p>
                  <p className="text-xs text-slate-600">
                    Run #{run.id} · {run.duration_ms} ms · Status: {run.status}
                  </p>
                </div>
                {run.draft_referral_id && (
                  <span className="rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-800">
                    Draft Referral #{run.draft_referral_id} → PENDING_APPROVAL
                  </span>
                )}
              </div>

              {/* Criterion-by-criterion table */}
              <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
                <table className="min-w-full divide-y divide-slate-200 text-xs sm:text-sm">
                  <thead>
                    <tr className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-500">
                      <th className="px-3 py-2">Criterion &amp; Citation</th>
                      <th className="px-3 py-2">Status</th>
                      <th className="px-3 py-2">Method</th>
                      <th className="px-3 py-2">Rationale</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {run.criteria_evaluation.map((c) => (
                      <tr key={`${c.criterion_index}-${c.citation}`}>
                        <td className="px-3 py-2.5">
                          <p className="font-medium text-slate-800">{c.criterion_text}</p>
                          <span className="mt-1 inline-block rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-600">
                            {c.citation}
                          </span>
                        </td>
                        <td className="whitespace-nowrap px-3 py-2.5">
                          <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${statusBadge(c.status)}`}>
                            {c.status.replace("_", " ").toUpperCase()}
                          </span>
                        </td>
                        <td className="whitespace-nowrap px-3 py-2.5 font-mono text-xs text-slate-500">
                          {c.evaluation_method}
                        </td>
                        <td className="px-3 py-2.5 text-xs text-slate-600">
                          {c.rationale}
                          {c.missing_lab && (
                            <div className="mt-1 inline-flex items-center gap-1 rounded bg-amber-50 px-1.5 py-0.5 text-[11px] font-medium text-amber-800">
                              <AlertTriangle className="h-3 w-3" />
                              Missing lab: {c.missing_lab}
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Agent Step Trace (AC-13) */}
              <div className="rounded-xl border border-slate-200 bg-white">
                <button
                  onClick={() => setTraceOpen((v) => !v)}
                  className="flex w-full items-center justify-between px-4 py-3 text-left text-sm font-semibold text-slate-800"
                >
                  <span className="inline-flex items-center gap-2">
                    <Bot className="h-4 w-4 text-teal-600" />
                    Agent Tool-Call Trace ({run.tool_trace.length} steps)
                  </span>
                  {traceOpen ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                </button>
                {traceOpen && (
                  <div className="divide-y divide-slate-100 border-t border-slate-100 px-4 py-2">
                    {run.tool_trace.map((step) => (
                      <div key={step.step} className="py-2.5 text-xs">
                        <div className="flex items-center justify-between">
                          <span className="font-mono font-semibold text-teal-700">
                            Step {step.step}: {step.tool_name}()
                          </span>
                          <span className="text-slate-400">{step.duration_ms} ms</span>
                        </div>
                        <p className="mt-1 text-slate-700">{step.output_summary}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Right: Conversational RAG Panel (1/3 width on desktop) */}
        <div className="flex flex-col rounded-xl border border-slate-200 bg-white p-4">
          <div className="mb-3 flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-teal-600" />
            <h2 className="text-sm font-bold text-slate-900">Cited RAG Assistant</h2>
          </div>
          <form onSubmit={handleAsk} className="mb-3 flex gap-2">
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask about criteria, washout, arms..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-teal-600 focus:outline-none"
            />
            <button
              type="submit"
              disabled={asking}
              className="rounded-lg bg-teal-600 px-3 py-2 text-white hover:bg-teal-700 disabled:opacity-50"
              aria-label="Send question"
            >
              <Send className="h-4 w-4" />
            </button>
          </form>

          {chatError && <div className="mb-2 text-xs text-rose-600">{chatError}</div>}

          <div className="flex-1 space-y-3 overflow-y-auto">
            {chatHistory.length === 0 ? (
              <p className="rounded-lg bg-slate-50 p-3 text-xs text-slate-500">
                Try: <em>&ldquo;Does this trial exclude prior biologic therapy or smoking?&rdquo;</em>
              </p>
            ) : (
              chatHistory.map((item, idx) => (
                <div key={idx} className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <p className="text-xs font-semibold text-slate-800">{item.question}</p>
                  <p className="text-xs leading-relaxed text-slate-700">{item.answer}</p>
                  <div className="flex flex-wrap items-center justify-between gap-1 text-[10px] text-slate-500">
                    <span>{item.model_used} · {item.retrieval_time_ms} ms</span>
                    {item.abstained && (
                      <span className="rounded bg-amber-100 px-1.5 py-0.5 font-semibold text-amber-800">
                        Abstained
                      </span>
                    )}
                  </div>
                  {item.citations.length > 0 && (
                    <div className="space-y-1 border-t border-slate-200 pt-2">
                      <p className="text-[10px] font-semibold uppercase text-slate-500">Citations</p>
                      {item.citations.map((cit, cIdx) => (
                        <div
                          key={cIdx}
                          className="rounded border border-slate-200 bg-white px-2 py-1 text-[10px] text-slate-600"
                        >
                          <span className="font-mono font-semibold text-teal-700">
                            {cit.nct_id} | {cit.section} #{cit.chunk_index}
                          </span>{" "}
                          <span className="text-slate-400">(sim {cit.score})</span>
                          <p className="mt-0.5 line-clamp-2">{cit.snippet}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
