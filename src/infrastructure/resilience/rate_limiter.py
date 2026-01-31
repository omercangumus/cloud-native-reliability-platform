"""
Rate Limiter — Token bucket per-client and global.

Wraps the TokenBucket data structure to provide per-client
and global rate limiting with configurable thresholds.
"""

from __future__ import annotations

import threading

from src.infrastructure.data_structures.token_bucket import TokenBucket


class RateLimiter:
    """
    Multi-level rate limiter.

    Supports both global rate limiting and per-client limits.
    A request must pass both global and per-client checks.

    Usage:
        limiter = RateLimiter(global_rps=5000, per_client_rps=100)
        if limiter.allow("client-123"):
            process_request()
    """

    def __init__(
        self,
        global_rps: float = 5000.0,
        global_capacity: int = 10_000,
        per_client_rps: float = 100.0,
        per_client_capacity: int = 200,
    ) -> None:
        self._global_bucket = TokenBucket(global_capacity, global_rps)
        self._per_client_rps = per_client_rps
        self._per_client_capacity = per_client_capacity
        self._client_buckets: dict[str, TokenBucket] = {}
        self._lock = threading.Lock()

    def allow(self, client_id: str | None = None) -> bool:
        """
        Check if a request is allowed.

        Global limit is always checked. Per-client limit is checked
        only if a client_id is provided.
        """
        if not self._global_bucket.consume():
            return False

        if client_id is None:
            return True

        bucket = self._get_client_bucket(client_id)
        return bucket.consume()

    def _get_client_bucket(self, client_id: str) -> TokenBucket:
        with self._lock:
            if client_id not in self._client_buckets:
                self._client_buckets[client_id] = TokenBucket(
                    self._per_client_capacity, self._per_client_rps
                )
            return self._client_buckets[client_id]

    @property
    def global_utilization(self) -> float:
        return self._global_bucket.utilization

    @property
    def client_count(self) -> int:
        with self._lock:
            return len(self._client_buckets)

    def reset(self) -> None:
        self._global_bucket.reset()
        with self._lock:
            self._client_buckets.clear()
