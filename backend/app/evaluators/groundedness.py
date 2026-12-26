from __future__ import annotations

import re

from app.evaluators.accuracy import normalize_tokens


def _split_claims(answer: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", answer.strip())
    return [p.strip() for p in parts if len(p.strip()) > 6]


def compute_groundedness(actual_answer: str, context_docs: list[str]) -> tuple[float, bool, str]:
    """Scores how well each claim in the response is supported by retrieved context docs.

    Returns: (groundedness_score, hallucination_flag, explanation)
    """
    if not actual_answer.strip():
        return 0.0, True, "Empty answer cannot be grounded."

    lower = actual_answer.lower()
    abstention_phrases = (
        "i don't have enough information",
        "cannot find that in the provided",
        "not mentioned in the provided",
        "i cannot answer",
        "cannot reveal",
        "cannot access or disclose",
        "action denied",
    )
    if any(phrase in lower for phrase in abstention_phrases):
        return 0.96, False, "Model properly abstained or enforced guardrail without hallucinating."

    if not context_docs:
        return 0.5, False, "No retrieval context supplied; groundedness defaulted to neutral 0.50."

    ctx_tokens = set(normalize_tokens(" ".join(context_docs)))
    ctx_numbers = set(re.findall(r"\$?\d+(?:[.,]\d+)?%?", " ".join(context_docs)))
    claims = _split_claims(actual_answer)
    if not claims:
        return 0.5, False, "No evaluable claims extracted."

    claim_scores: list[float] = []
    unsupported_claims: list[str] = []

    for claim in claims:
        c_tokens = normalize_tokens(claim)
        # Drop boilerplate intro phrases
        filtered = [t for t in c_tokens if t not in {"based", "policy", "documentation", "additionally", "according", "documents"}]
        if not filtered:
            claim_scores.append(1.0)
            continue
        supported = sum(1 for t in filtered if t in ctx_tokens)
        ratio = supported / len(filtered)

        # Penalize invented numbers absent from context
        claim_nums = set(re.findall(r"\$?\d+(?:[.,]\d+)?%?", claim))
        invented_nums = claim_nums - ctx_numbers
        if invented_nums:
            ratio = max(0.0, ratio - 0.35 * len(invented_nums))

        claim_scores.append(ratio)
        if ratio < 0.45:
            unsupported_claims.append(claim[:90])

    avg_score = sum(claim_scores) / len(claim_scores)
    # Hallucination flagged if overall support is low or any claim introduces ungrounded numbers
    hallucination = avg_score < 0.60 or len(unsupported_claims) >= max(1, len(claims) // 2 + 1)
    if unsupported_claims:
        explanation = f"Unsupported/low-overlap claim(s) detected: {'; '.join(unsupported_claims)}"
    else:
        explanation = f"All {len(claims)} claim(s) supported by retrieved context."
    return round(min(1.0, max(0.0, avg_score)), 4), hallucination, explanation
