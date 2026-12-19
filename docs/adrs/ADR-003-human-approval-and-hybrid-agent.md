# ADR-003: Hybrid Rule+LLM Pre-Screening Agent with Server-Enforced Human Approval

- **Status:** Accepted
- **Date:** 2026-12-19
- **Context:** Clinical trial pre-screening is a consequential healthcare-adjacent workflow. A single LLM prompt can hallucinate age/sex eligibility or fabricate citations, and small local models can struggle with strict rule logic. Furthermore, `FR-M07` and `AC-06` require that no referral can become `'Referred'` without explicit human approver confirmation.

## Options Considered
1. **Single LLM call over full eligibility text** — Fails `FR-M06` (not an agentic workflow), high hallucination risk, no tool-call audit trace.
2. **Fully autonomous agent allowed to mark referrals `'Referred'`** — Violates responsible AI guidelines, `FR-M07`, and `AC-06`.
3. **LangGraph multi-tool agent with hybrid deterministic+LLM `compare_profile` tool and backend-enforced approval gate** — Agent chooses among 4 tools (`search_trials`, `retrieve_criteria`, `compare_profile`, `draft_referral`) under a `max_steps=8` and `90s` timeout. Deterministic Python rules evaluate structured criteria (`age`, `sex`, exact condition/lab flags) while the LLM evaluates free-text criteria with retrieved citations. `draft_referral` can only persist `status='PENDING_APPROVAL'`.

## Decision
Choose **Option 3**: implement a bounded LangGraph agent with hybrid rule+LLM evaluation, full `tool_trace` persistence, and strict server-side RBAC (`approver` role required on `PATCH /referrals/{id}/approve`) writing atomically to `audit_log`. Also keep structured age/sex protocol gates separate from the non-demographic fit score to align with `Student_Guidelines.pdf` fairness rules.

## Trade-offs & Consequences
- **Pros:** High accuracy on numeric/structured criteria even with compact local models (`qwen2.5:7b` / `qwen2.5:3b`), full auditability (`AC-13`), impossible for the AI agent to bypass human approval (`AC-06`).
- **Cons:** More orchestration code and latency (multiple tool calls per run) compared to a single prompt; mitigated by step limits, timeouts, and clear UI progress states.
