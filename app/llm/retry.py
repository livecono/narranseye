"""Exponential backoff retry and circuit breaker for LLM calls."""

import asyncio
import time
from collections.abc import Callable
from functools import wraps
from typing import Any

from app.utils.logging import get_logger

logger = get_logger("llm.retry")


class CircuitBreakerOpen(Exception):
    """Raised when the circuit breaker is open (too many failures)."""


class CircuitBreaker:
    """Simple circuit breaker: trips after N consecutive failures, resets after cooldown."""

    def __init__(self, failure_threshold: int = 5, cooldown_seconds: float = 60.0):
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self._consecutive_failures = 0
        self._last_failure_time: float = 0.0
        self._is_open = False

    def record_success(self) -> None:
        self._consecutive_failures = 0
        self._is_open = False

    def record_failure(self) -> None:
        self._consecutive_failures += 1
        self._last_failure_time = time.monotonic()
        if self._consecutive_failures >= self.failure_threshold:
            self._is_open = True
            logger.warning(
                "Circuit breaker opened after %d consecutive failures",
                self._consecutive_failures,
            )

    def check(self) -> None:
        if not self._is_open:
            return
        elapsed = time.monotonic() - self._last_failure_time
        if elapsed >= self.cooldown_seconds:
            logger.info("Circuit breaker half-open (cooldown elapsed)")
            self._is_open = False
            self._consecutive_failures = 0
        else:
            raise CircuitBreakerOpen(
                f"Circuit breaker is open, retry in {self.cooldown_seconds - elapsed:.1f}s"
            )


def with_retry(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
    retryable_exceptions: tuple[type[Exception], ...] = (Exception,),
) -> Callable:
    """Decorator for async functions: exponential backoff retry."""

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            last_exception: Exception | None = None
            for attempt in range(max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except retryable_exceptions as exc:
                    last_exception = exc
                    if attempt == max_retries:
                        break
                    delay = min(base_delay * (2**attempt), max_delay)
                    logger.warning(
                        "Attempt %d/%d failed for %s: %s. Retrying in %.1fs",
                        attempt + 1,
                        max_retries + 1,
                        func.__name__,
                        exc,
                        delay,
                    )
                    await asyncio.sleep(delay)
            raise last_exception  # type: ignore[misc]

        return wrapper

    return decorator
