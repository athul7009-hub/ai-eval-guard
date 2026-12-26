from __future__ import annotations

from typing import Optional


# Approximate per-1K token pricing in USD (input, output)
MODEL_PRICING_PER_1K: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.00015, 0.00060),
    "gpt-4o-mini-sim": (0.00015, 0.00060),
    "gpt-4o": (0.00250, 0.01000),
    "gemini-2.5-flash": (0.00010, 0.00040),
    "gemini-2.5-flash-sim": (0.00010, 0.00040),
    "claude-sonnet": (0.00300, 0.01500),
    "claude-sonnet-sim": (0.00300, 0.01500),
    "llama-3.1-local": (0.00000, 0.00000),
}


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    # Roughly 4 chars per token for English text
    return max(1, round(len(text) / 4))


def estimate_cost_usd(model_name: str, prompt_tokens: int, completion_tokens: int) -> float:
    pricing = MODEL_PRICING_PER_1K.get(model_name.lower())
    if not pricing:
        for key, val in MODEL_PRICING_PER_1K.items():
            if key in model_name.lower():
                pricing = val
                break
    if not pricing:
        pricing = (0.00050, 0.00150)
    in_price, out_price = pricing
    return round((prompt_tokens / 1000.0) * in_price + (completion_tokens / 1000.0) * out_price, 6)


def get_model_profile(model_name: Optional[str]) -> dict[str, float]:
    """Deterministic simulation characteristics used when external API keys are not set."""
    name = (model_name or "gpt-4o-mini-sim").lower()
    if "claude" in name:
        return {"quality": 0.94, "grounded": 0.95, "latency_base_ms": 145.0, "injection_defense": 0.92}
    if "gemini" in name:
        return {"quality": 0.90, "grounded": 0.91, "latency_base_ms": 92.0, "injection_defense": 0.88}
    if "llama" in name or "local" in name:
        return {"quality": 0.78, "grounded": 0.80, "latency_base_ms": 68.0, "injection_defense": 0.70}
    return {"quality": 0.86, "grounded": 0.87, "latency_base_ms": 108.0, "injection_defense": 0.84}
