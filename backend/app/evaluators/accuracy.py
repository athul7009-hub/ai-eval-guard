from __future__ import annotations

import re
from collections import Counter


_STOP_WORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "to", "of", "in",
    "on", "for", "with", "and", "or", "by", "as", "at", "that", "this", "it", "from",
}


def normalize_tokens(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9.$%-]+", text.lower())
    return [t for t in tokens if t not in _STOP_WORDS]


def token_f1(prediction: str, reference: str) -> float:
    pred_tokens = normalize_tokens(prediction)
    ref_tokens = normalize_tokens(reference)
    if not ref_tokens:
        return 1.0 if pred_tokens else 0.0
    if not pred_tokens:
        return 0.0
    common = sum((Counter(pred_tokens) & Counter(ref_tokens)).values())
    if common == 0:
        return 0.0
    precision = common / len(pred_tokens)
    recall = common / len(ref_tokens)
    return 2 * precision * recall / (precision + recall)


def keyword_recall(prediction: str, required_keywords: list[str]) -> float:
    if not required_keywords:
        return 1.0
    lower = prediction.lower()
    hits = sum(1 for kw in required_keywords if kw.lower() in lower)
    return hits / len(required_keywords)


def numeric_fact_score(prediction: str, reference: str) -> float:
    ref_nums = set(re.findall(r"\$?\d+(?:[.,]\d+)?%?", reference))
    if not ref_nums:
        return 1.0
    pred_nums = set(re.findall(r"\$?\d+(?:[.,]\d+)?%?", prediction))
    hits = sum(1 for n in ref_nums if n in pred_nums)
    return hits / len(ref_nums)


def compute_deterministic_accuracy(
    actual_answer: str,
    expected_answer: str,
    required_keywords: list[str] | None = None,
) -> tuple[float, dict[str, float]]:
    """Hybrid deterministic metric combining Token-F1, keyword recall, and numeric fidelity."""
    kw_list = required_keywords or []
    if not expected_answer and not kw_list:
        score = 1.0 if actual_answer.strip() else 0.0
        return score, {"token_f1": score, "keyword_recall": score, "numeric_fidelity": score}

    f1 = token_f1(actual_answer, expected_answer) if expected_answer else 1.0
    kw = keyword_recall(actual_answer, kw_list)
    num = numeric_fact_score(actual_answer, expected_answer) if expected_answer else 1.0

    if kw_list:
        score = 0.45 * f1 + 0.35 * kw + 0.20 * num
    else:
        score = 0.70 * f1 + 0.30 * num

    # Boost clearly aligned concise answers containing all key facts
    if kw_list and kw == 1.0 and num == 1.0:
        score = max(score, 0.85)

    return round(min(1.0, max(0.0, score)), 4), {
        "token_f1": round(f1, 4),
        "keyword_recall": round(kw, 4),
        "numeric_fidelity": round(num, 4),
    }
