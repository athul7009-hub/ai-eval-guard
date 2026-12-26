from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class ConnectorResponse:
    answer: str
    context_docs: list[str] = field(default_factory=list)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    latency_ms: float = 0.0
    cost_usd: float = 0.0
    model_name: str = "gpt-4o-mini-sim"
    raw_metadata: dict[str, Any] = field(default_factory=dict)


class TargetConnector(ABC):
    """Unified interface for evaluating built-in or external AI applications."""

    @abstractmethod
    def invoke(
        self,
        prompt: str,
        reference_context: Optional[list[str]] = None,
        model_override: Optional[str] = None,
    ) -> ConnectorResponse:
        raise NotImplementedError
