"""
Retry Handler — Exponential Backoff with Jitter.

Provides a decorator and callable for retrying failed operations
with configurable backoff strategy.
"""

from __future__ import annotations

import asyncio
import random
import structlog
from typing import Any, Callable, Awaitable, TypeVar

logger = structlog.get_logger(__name__)
T = TypeVar("T")


class RetryExhaustedError(Exception):
    """Raised when all retry attempts have been exhausted."""

    def __init__(self, attempts: int, last_error: Exception) -> None:
        self.attempts = attempts
        self.last_error = last_error
        super().__init__(
            f"All {attempts} retry attempts exhausted. Last error: {last_error}"
        )


class RetryHandler:
    """
    Retry with exponential backoff and optional jitter.

    Backoff formula:
        delay = min(base_delay * (2 ** attempt) + jitter, max_delay)

    Usage:
        handler = RetryHandler(max_retries=3, base_delay=1.0)
        result = await handler.execute(risky_operation, arg1, arg2)
    """

    def __init__(
        self,
        max_retries: int = 3,
        base_delay_seconds: float = 1.0,
        max_delay_seconds: float = 60.0,
        jitter: bool = True,
        retryable_exceptions: tuple[type[Exception], ...] = (Exception,),
    ) -> None:
        self._max_retries = max_retries
        self._base_delay = base_delay_seconds
        self._max_delay = max_delay_seconds
        self._jitter = jitter
        self._retryable = retryable_exceptions

    async def execute(
        self,
        operation: Callable[..., Awaitable[T]],
        *args: Any,
        **kwargs: Any,
    ) -> T:
        """Execute an async operation with retry logic."""
        last_error: Exception | None = None

        for attempt in range(self._max_retries + 1):
            try:
                return await operation(*args, **kwargs)
            except self._retryable as exc:
                last_error = exc
                if attempt == self._max_retries:
                    break

                delay = self._compute_delay(attempt)
                logger.warning(
                    "retry_attempt",
                    attempt=attempt + 1,
                    max_retries=self._max_retries,
                    delay_seconds=round(delay, 2),
                    error=str(exc),
                )
                await asyncio.sleep(delay)

        raise RetryExhaustedError(self._max_retries, last_error)  # type: ignore[arg-type]

    def _compute_delay(self, attempt: int) -> float:
        """Exponential backoff with optional jitter."""
        delay = self._base_delay * (2 ** attempt)
        if self._jitter:
            delay += random.uniform(0, delay * 0.1)
        return min(delay, self._max_delay)
