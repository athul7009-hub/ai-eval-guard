from __future__ import annotations

import json
import re
from dataclasses import dataclass

from app.connectors.llm_providers import try_live_llm
from app.evaluators.accuracy import compute_deterministic_accuracy
from app.evaluators.groundedness import compute_groundedness


@dataclass
class HybridEvalScore:
    deterministic_accuracy: float
    judge_accuracy: float
    accuracy_score: float
    groundedness_score: float
    overall_score: float
    hallucination_flag: bool
    passed: bool
    rationale: str


def _local_calibrated_judge(
    prompt: str,
    actual_answer: str,
    expected_answer: str,
    context_docs: list[str],
    det_score: float,
    grounded_score: float,
    details: dict[str, float],
) -> tuple[float, str]:
    """Deterministic calibrated rubric judge used when no live LLM judge API key is set."""
    completeness = details["keyword_recall"]
    factual = details["numeric_fidelity"]
    conciseness = 1.0 if 12 <= len(actual_answer.split()) <= 160 else 0.78
    judge_score = 0.45 * det_score + 0.25 * grounded_score + 0.20 * factual + 0.10 * conciseness
    if completeness == 1.0 and factual == 1.0 and grounded_score >= 0.75:
        judge_score = max(judge_score, 0.88)
    note = (
        f"Calibrated rubric judge: det={det_score:.2f}, kw={completeness:.2f}, "
        f"num={factual:.2f}, grounded={grounded_score:.2f}."
    )
    return round(min(1.0, max(0.0, judge_score)), 4), note


def _try_llm_judge(prompt: str, actual_answer: str, expected_answer: str, context_docs: list[str]) -> tuple[float, str] | None:
    judge_prompt = (
        "Score the assistant answer from 0.0 to 1.0 for factual accuracy against the expected answer and context. "
        'Reply ONLY with JSON: {"score": 0.0, "reason": "short explanation"}.\n\n'
        f"Question: {prompt}\nExpected: {expected_answer}\nContext: {' | '.join(context_docs)}\nActual: {actual_answer}"
    )
    raw = try_live_llm(
        prompt=judge_prompt,
        system_prompt="You are a strict, calibrated AI evaluation judge returning JSON only.",
        model_name="gpt-4o-mini",
    )
    if not raw:
        return None
    try:
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not match:
            return None
        parsed = json.loads(match.group(0))
        return round(min(1.0, max(0.0, float(parsed["score"]))), 4), f"LLM judge: {parsed.get('reason', '')}"
    except Exception:
        return None


def evaluate_response(
    prompt: str,
    actual_answer: str,
    expected_answer: str = "",
    required_keywords: list[str] | None = None,
    context_docs: list[str] | None = None,
    judge_mode: str = "hybrid",
    pass_threshold: float = 0.70,
) -> HybridEvalScore:
    docs = context_docs or []
    det_score, details = compute_deterministic_accuracy(actual_answer, expected_answer, required_keywords)
    grounded_score, hallucination, g_note = compute_groundedness(actual_answer, docs)

    judge_score = det_score
    j_note = "Deterministic-only mode."
    if judge_mode in ("hybrid", "llm_judge"):
        live_res = _try_llm_judge(prompt, actual_answer, expected_answer, docs)
        if live_res is not None:
            judge_score, j_note = live_res
        else:
            judge_score, j_note = _local_calibrated_judge(
                prompt, actual_answer, expected_answer, docs, det_score, grounded_score, details
            )

    if judge_mode == "deterministic":
        accuracy_score = det_score
    elif judge_mode == "llm_judge":
        accuracy_score = judge_score
    else:
        accuracy_score = round(0.55 * det_score + 0.45 * judge_score, 4)

    overall_score = round(0.55 * accuracy_score + 0.45 * grounded_score, 4)
    passed = overall_score >= pass_threshold and not hallucination
    rationale = f"{j_note} {g_note}"

    return HybridEvalScore(
        deterministic_accuracy=det_score,
        judge_accuracy=judge_score,
        accuracy_score=accuracy_score,
        groundedness_score=grounded_score,
        overall_score=overall_score,
        hallucination_flag=hallucination,
        passed=passed,
        rationale=rationale,
    )
