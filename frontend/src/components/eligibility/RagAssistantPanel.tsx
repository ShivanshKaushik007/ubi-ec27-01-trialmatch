import React, { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  ChevronDown,
  ChevronUp,
  Eye,
  MessageSquareQuote,
  Send,
  ShieldAlert,
  SlidersHorizontal,
  Trash2,
} from "lucide-react";
import { apiRequest } from "@/api/client";
import type { ChatResponse } from "@/types/api";
import { cn } from "@/lib/cn";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input, Select } from "@/components/ui/Input";
import { DURATION, EASE_CLINICAL } from "@/lib/motion";

const STARTER_PROMPTS = [
  "Does this trial exclude prior biologic therapy or smoking?",
  "Summarize the treatment arms and interventions.",
  "What HbA1c, eGFR, or FEV1 thresholds are required?",
];

export interface RagAssistantPanelProps {
  nctId?: string;
  onPeekTrial?: (nctId: string) => void;
}

export const RagAssistantPanel: React.FC<RagAssistantPanelProps> = ({
  nctId,
  onPeekTrial,
}) => {
  const [question, setQuestion] = useState("");
  const [history, setHistory] = useState<ChatResponse[]>([]);
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [condition, setCondition] = useState("");
  const [phase, setPhase] = useState("");
  const [minAge, setMinAge] = useState("");
  const [topK, setTopK] = useState("");
  const [expandedCit, setExpandedCit] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (history.length > 0) {
      endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
    }
  }, [history.length]);

  const askQuestion = async (raw: string) => {
    const clean = raw.trim();
    if (clean.length < 3) {
      setError("Enter at least 3 characters to query the corpus.");
      return;
    }
    setAsking(true);
    setError(null);
    try {
      const resp = await apiRequest<ChatResponse>("/chat", {
        method: "POST",
        body: JSON.stringify({
          question: clean,
          nct_id: nctId || undefined,
          condition: condition.trim() || undefined,
          phase: phase || undefined,
          min_age: minAge ? Number(minAge) : undefined,
          top_k: topK ? Number(topK) : undefined,
        }),
      });
      // Chronological conversation order (oldest -> newest)
      setHistory((prev) => [...prev, resp]);
      setQuestion("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "RAG query failed.");
    } finally {
      setAsking(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void askQuestion(question);
  };

  return (
    <div className="flex h-full max-h-[760px] flex-col rounded-xl border border-rule bg-surface shadow-hairline lg:sticky lg:top-[76px]">
      {/* Header */}
      <div className="flex items-start justify-between gap-2 border-b border-rule-soft px-4 py-3.5">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <MessageSquareQuote className="h-4 w-4 text-clinical" />
            <h2 className="text-[14px] font-semibold text-ink">
              Cited RAG Assistant
            </h2>
          </div>
          <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
            <Badge variant={nctId ? "clinical" : "neutral"} className="font-data text-[10px]">
              {nctId ? `Scoped: ${nctId}` : "All Indexed Trials"}
            </Badge>
          </div>
        </div>
        <div className="flex items-center gap-1">
          <Button
            variant={filtersOpen ? "secondary" : "ghost"}
            size="icon"
            onClick={() => setFiltersOpen((v) => !v)}
            title="Retrieval filters"
            aria-label="Toggle retrieval filters"
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
          </Button>
          {history.length > 0 && (
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setHistory([])}
              title="Clear conversation"
              aria-label="Clear conversation"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </Button>
          )}
        </div>
      </div>

      {/* Collapsible ChatRequest retrieval filters */}
      <AnimatePresence initial={false}>
        {filtersOpen && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: DURATION.micro, ease: EASE_CLINICAL }}
            className="overflow-hidden border-b border-rule-soft bg-well/50"
          >
            <div className="grid grid-cols-2 gap-2 p-3">
              <Input
                value={condition}
                onChange={(e) => setCondition(e.target.value)}
                placeholder="Condition filter"
                className="h-8 text-xs"
                aria-label="RAG condition filter"
              />
              <Select
                value={phase}
                onChange={(e) => setPhase(e.target.value)}
                className="h-8 text-xs"
                aria-label="RAG phase filter"
              >
                <option value="">Any Phase</option>
                <option value="PHASE1">PHASE1</option>
                <option value="PHASE2">PHASE2</option>
                <option value="PHASE3">PHASE3</option>
                <option value="PHASE4">PHASE4</option>
              </Select>
              <Input
                type="number"
                min={0}
                max={120}
                value={minAge}
                onChange={(e) => setMinAge(e.target.value)}
                placeholder="Min age"
                className="h-8 font-data text-xs"
                aria-label="RAG minimum age"
              />
              <Input
                type="number"
                min={1}
                max={15}
                value={topK}
                onChange={(e) => setTopK(e.target.value)}
                placeholder="top_k (1–15)"
                className="h-8 font-data text-xs"
                aria-label="RAG top_k chunks"
              />
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Thread */}
      <div className="flex-1 space-y-4 overflow-y-auto px-4 py-4">
        {history.length === 0 ? (
          <div className="space-y-4">
            <div className="rounded-lg border border-rule-soft bg-well/50 p-3.5 text-xs leading-relaxed text-ink-2">
              Answers strictly from retrieved ClinicalTrials.gov eligibility, summary, and arm chunks with <span className="font-data">[NCT | section]</span> citations and a double abstention guard.
            </div>
            <div className="space-y-1.5">
              <p className="eyebrow text-[10px] text-ink-3">Starter Prompts</p>
              <div className="flex flex-col gap-1.5">
                {STARTER_PROMPTS.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    disabled={asking}
                    onClick={() => void askQuestion(prompt)}
                    className="rounded-lg border border-rule bg-canvas/70 px-3 py-2 text-left text-xs text-ink-2 transition-colors hover:border-clinical/30 hover:bg-clinical-soft/70 hover:text-ink"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          </div>
        ) : (
          history.map((item, idx) => (
            <motion.div
              key={`${idx}-${item.question}`}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: DURATION.control, ease: EASE_CLINICAL }}
              className="space-y-2.5"
            >
              {/* User question bubble */}
              <div className="ml-8 rounded-xl rounded-tr-sm border border-clinical/15 bg-clinical-soft px-3.5 py-2 text-xs font-medium text-ink">
                {item.question}
              </div>

              {/* Grounded assistant response or Abstention Guard */}
              <div
                className={cn(
                  "space-y-2.5 rounded-xl rounded-tl-sm border p-3.5",
                  item.abstained
                    ? "border-caution/30 bg-caution-soft/70"
                    : "border-rule-soft bg-canvas/65"
                )}
              >
                {item.abstained && (
                  <div className="flex items-center gap-1.5 text-[11px] font-semibold text-caution">
                    <ShieldAlert className="h-3.5 w-3.5 shrink-0" />
                    Grounded abstention guard triggered
                  </div>
                )}

                <p className="text-[13px] leading-relaxed text-ink">
                  {item.answer}
                </p>

                <div className="flex flex-wrap items-center justify-between gap-2 font-data text-[10px] text-ink-3">
                  <span>
                    {item.model_used} · {item.retrieval_time_ms} ms
                  </span>
                  {item.abstained && <Badge variant="caution">ABSTAINED</Badge>}
                </div>

                {item.citations.length > 0 && (
                  <div className="space-y-1.5 border-t border-rule-soft pt-2.5">
                    <p className="eyebrow text-[9px] text-ink-3">
                      Citations ({item.citations.length})
                    </p>
                    {item.citations.map((cit, cIdx) => {
                      const citKey = `${idx}-${cIdx}`;
                      const isOpen = expandedCit === citKey;
                      const simPct = Math.max(
                        0,
                        Math.min(100, Math.round(cit.score * 100))
                      );

                      return (
                        <div
                          key={citKey}
                          className="rounded-lg border border-rule-soft bg-surface"
                        >
                          <button
                            type="button"
                            onClick={() =>
                              setExpandedCit(isOpen ? null : citKey)
                            }
                            className="flex w-full items-center justify-between gap-2 px-2.5 py-2 text-left"
                          >
                            <span className="font-data truncate text-[10px] font-semibold text-clinical">
                              {cit.nct_id} | {cit.section} #{cit.chunk_index}
                            </span>
                            <span className="flex shrink-0 items-center gap-1.5">
                              <span className="font-data text-[10px] text-ink-3">
                                {cit.score.toFixed(2)}
                              </span>
                              {isOpen ? (
                                <ChevronUp className="h-3 w-3 text-ink-3" />
                              ) : (
                                <ChevronDown className="h-3 w-3 text-ink-3" />
                              )}
                            </span>
                          </button>
                          <div className="mx-2.5 mb-2 h-1 overflow-hidden rounded-full bg-well">
                            <div
                              className="h-full rounded-full bg-clinical/75"
                              style={{ width: `${simPct}%` }}
                            />
                          </div>
                          {isOpen && (
                            <div className="space-y-2 border-t border-rule-soft px-2.5 py-2 text-[11px] leading-relaxed text-ink-2">
                              <p>{cit.snippet}</p>
                              {onPeekTrial && (
                                <button
                                  type="button"
                                  onClick={() => onPeekTrial(cit.nct_id)}
                                  className="inline-flex items-center gap-1 font-medium text-clinical hover:underline"
                                >
                                  <Eye className="h-3 w-3" />
                                  Inspect {cit.nct_id}
                                </button>
                              )}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </motion.div>
          ))
        )}
        <div ref={endRef} />
      </div>

      {/* Input footer */}
      <form
        onSubmit={handleSubmit}
        className="space-y-2 border-t border-rule-soft bg-canvas/55 p-3"
      >
        {error && <p className="text-[11px] text-critical">{error}</p>}
        <div className="flex gap-2">
          <Input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask about criteria, washout, arms…"
            disabled={asking}
            aria-label="Ask the RAG assistant"
            className="text-xs"
          />
          <Button
            type="submit"
            variant="primary"
            size="icon"
            disabled={asking}
            aria-label="Send question"
            className="h-9 w-9 shrink-0"
          >
            <Send className="h-3.5 w-3.5" />
          </Button>
        </div>
      </form>
    </div>
  );
};
