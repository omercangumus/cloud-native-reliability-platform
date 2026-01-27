"""
Token Bucket — Rate limiter.

Classic token-bucket algorithm for controlling request throughput.
Tokens refill at a constant rate; each request consumes one token.
"""

from __future__ import annotations

import time
import threading


class TokenBucket:
    """
    Thread-safe token bucket rate limiter.

    Args:
        capacity: Maximum number of tokens the bucket can hold.
        refill_rate: Tokens added per second.

    Usage:
        limiter = TokenBucket(capacity=100, refill_rate=10)
        if limiter.consume():
            process_request()
        else:
            reject_or_queue()
    """

    def __init__(self, capacity: int, refill_rate: float) -> None:
        if capacity <= 0:
            raise ValueError(f"Capacity must be positive, got {capacity}")
        if refill_rate <= 0:
            raise ValueError(f"Refill rate must be positive, got {refill_rate}")

        self._capacity = capacity
        self._refill_rate = refill_rate
        self._tokens = float(capacity)
        self._last_refill = time.monotonic()
        self._lock = threading.Lock()

    def consume(self, tokens: int = 1) -> bool:
        """
        Attempt to consume tokens. Returns True if allowed.
        """
        with self._lock:
            self._refill()
            if self._tokens >= tokens:
                self._tokens -= tokens
                return True
            return False

    def _refill(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last_refill
        new_tokens = elapsed * self._refill_rate
        self._tokens = min(self._capacity, self._tokens + new_tokens)
        self._last_refill = now

    @property
    def available_tokens(self) -> float:
        with self._lock:
            self._refill()
            return self._tokens

    @property
    def capacity(self) -> int:
        return self._capacity

    @property
    def utilization(self) -> float:
        """How much of the bucket has been consumed (0.0–1.0)."""
        with self._lock:
            self._refill()
            return 1.0 - (self._tokens / self._capacity)

    def reset(self) -> None:
        """Reset to full capacity."""
        with self._lock:
            self._tokens = float(self._capacity)
            self._last_refill = time.monotonic()
