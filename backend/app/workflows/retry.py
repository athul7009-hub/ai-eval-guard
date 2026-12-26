from __future__ import annotations

import random
import time
from typing import Callable, TypeVar

T = TypeVar("T")


class RetryExhaustedError(RuntimeError):
    pass


class CircuitBreakerOpenError(RuntimeError):
    pass


class SimpleCircuitBreaker:
    """Lightweight circuit breaker preventing cascading failures on unstable endpoints."""

    def __init__(self, failure_threshold: int = 5, reset_seconds: float = 30.0) -> None:
        self.failure_threshold = failure_threshold
        self.reset_seconds = reset_seconds
        self.consecutive_failures = 0
        self.opened_at: float | None = None

    def allow(self) -> bool:
        if self.opened_at is None:
            return True
        if (time.monotonic() - self.opened_at) >= self.reset_seconds:
            self.opened_at = None
            self.consecutive_failures = 0
            return True
        return False

    def record_success(self) -> None:
        self.consecutive_failures = 0
        self.opened_at = None

    def record_failure(self) -> None:
        self.consecutive_failures += 1
        if self.consecutive_failures >= self.failure_threshold:
            self.opened_at = time.monotonic()


def execute_with_retry(
    fn: Callable[[], T],
    max_attempts: int = 3,
    base_delay_s: float = 0.05,
    backoff_factor: float = 2.0,
    circuit_breaker: SimpleCircuitBreaker | None = None,
) -> tuple[T, int]:
    """Executes callable with exponential backoff + jitter. Returns (result, attempts_used)."""
    if circuit_breaker and not circuit_breaker.allow():
        raise CircuitBreakerOpenError("Circuit breaker open; skipping remote invocation.")

    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            result = fn()
            if circuit_breaker:
                circuit_breaker.record_success()
            return result, attempt
        except Exception as exc:  # pragma: no cover - exercised in retry unit test
            last_exc = exc
            if circuit_breaker:
                circuit_breaker.record_failure()
            if attempt < max_attempts:
                delay = base_delay_s * (backoff_factor ** (attempt - 1))
                jitter = random.uniform(0.0, delay * 0.25)
                time.sleep(delay + jitter)

    raise RetryExhaustedError(f"Operation failed after {max_attempts} attempts: {last_exc}") from last_exc
