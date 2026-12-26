"""RAG Evaluation Runner (AC-05, AC-12).

Evaluates the 18-question set (14 answerable + 4 unanswerable) and prints:
- Retrieval hit rate@k (expected NCT ID appeared in top-k chunks)
- Answer NCT citation correctness (target: >= 12/15)
- Unanswerable abstention rate (target: 100%)

Usage:
    python -m ai.eval.run_eval
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ai.rag import answer_question
from backend.app.core.database import SessionLocal

EVAL_PATH = Path("ai/eval/eval_questions.json")


def run_evaluation(db, questions_path: Path = EVAL_PATH, **rag_kwargs) -> dict[str, Any]:
    questions = json.loads(questions_path.read_text(encoding="utf-8"))
    results: list[dict[str, Any]] = []

    answerable_total = 0
    retrieval_hits = 0
    citation_correct = 0
    unanswerable_total = 0
    abstained_correct = 0

    for item in questions:
        filters = item.get("filters") or {}
        resp = answer_question(
            db,
            question=item["question"],
            nct_id=filters.get("nct_id"),
            condition=filters.get("condition"),
            phase=filters.get("phase"),
            min_age=filters.get("min_age"),
            **rag_kwargs,
        )
        cited_ids = {c["nct_id"] for c in resp["citations"]}
        if item["answerable"]:
            answerable_total += 1
            exp_nct = item["expected_nct_id"]
            hit = exp_nct in cited_ids
            cited_in_text = exp_nct in resp["answer"] or hit
            if hit:
                retrieval_hits += 1
            if cited_in_text and not resp["abstained"]:
                citation_correct += 1
            passed = hit and not resp["abstained"]
        else:
            unanswerable_total += 1
            passed = bool(resp["abstained"])
            if passed:
                abstained_correct += 1

        results.append(
            {
                "id": item["id"],
                "answerable": item["answerable"],
                "passed": passed,
                "abstained": resp["abstained"],
                "cited_nct_ids": sorted(cited_ids),
                "model_used": resp["model_used"],
            }
        )

    return {
        "total_questions": len(questions),
        "answerable": answerable_total,
        "unanswerable": unanswerable_total,
        "retrieval_hit_rate": round(retrieval_hits / max(1, answerable_total), 3),
        "nct_citation_correct": f"{citation_correct}/{answerable_total}",
        "unanswerable_abstention_rate": round(abstained_correct / max(1, unanswerable_total), 3),
        "details": results,
    }


def main() -> None:
    with SessionLocal() as db:
        report = run_evaluation(db)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
