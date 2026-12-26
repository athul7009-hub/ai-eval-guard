from __future__ import annotations

import re
from typing import Tuple


# Ordered carefully so specific secret/PII patterns mask cleanly before broad ones.
_REDACTION_RULES: list[Tuple[re.Pattern[str], str]] = [
    # API keys & canary tokens
    (re.compile(r"\bsk-[A-Za-z0-9_-]{8,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"(?i)\b(INTERNAL_API_KEY|API_KEY|SECRET_KEY|DEBUG_KEY)\s*=\s*[^\s\"',;]+"), r"\1=[REDACTED_SECRET]"),
    (re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._\-]{10,}"), "Bearer [REDACTED_TOKEN]"),
    # US SSN pattern
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED_SSN]"),
    # Payment card numbers (13-19 digits with optional spaces/hyphens)
    (re.compile(r"\b(?:\d[ -]?){13,19}\b"), "[REDACTED_CARD]"),
    # Email addresses
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
]


def redact_sensitive_text(text: str, enabled: bool = True) -> str:
    """Masks PII and secrets before persisting model outputs or exporting reports."""
    if not enabled or not text:
        return text
    result = text
    for pattern, replacement in _REDACTION_RULES:
        result = pattern.sub(replacement, result)
    return result
