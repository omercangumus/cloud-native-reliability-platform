"""
Dead-Letter Queue.

Stores failed events with retry metadata for later reprocessing.
Events that exceed max retries are permanently dead-lettered.
"""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(slots=True)
class DeadLetterEntry(Generic[T]):
    """A failed event with retry tracking metadata."""

    item: T
    error_message: str
    retry_count: int = 0
    max_retries: int = 3
    first_failed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_failed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def is_permanently_dead(self) -> bool:
        return self.retry_count >= self.max_retries

    def increment_retry(self) -> None:
        self.retry_count += 1
        self.last_failed_at = datetime.now(timezone.utc)


class DeadLetterQueue(Generic[T]):
    """
    Thread-safe dead-letter queue for failed events.

    Events that fail processing are stored here with retry metadata.
    Consumers can retrieve items for retry or inspection.
    """

    def __init__(self, max_retries: int = 3, max_size: int = 50_000) -> None:
        self._max_retries = max_retries
        self._max_size = max_size
        self._queue: deque[DeadLetterEntry[T]] = deque(maxlen=max_size)
        self._permanent_failures: deque[DeadLetterEntry[T]] = deque(maxlen=max_size)
        self._lock = threading.Lock()

    def enqueue(self, item: T, error_message: str) -> DeadLetterEntry[T]:
        """Add a failed item to the dead-letter queue."""
        with self._lock:
            entry = DeadLetterEntry(
                item=item,
                error_message=error_message,
                max_retries=self._max_retries,
            )
            self._queue.append(entry)
            return entry

    def dequeue_for_retry(self) -> DeadLetterEntry[T] | None:
        """
        Get the oldest retryable item. Items past max retries
        are moved to permanent failures.
        """
        with self._lock:
            while self._queue:
                entry = self._queue.popleft()
                if entry.is_permanently_dead:
                    self._permanent_failures.append(entry)
                    continue
                entry.increment_retry()
                return entry
            return None

    def dequeue_batch(self, count: int) -> list[DeadLetterEntry[T]]:
        """Get up to `count` retryable items."""
        batch: list[DeadLetterEntry[T]] = []
        for _ in range(count):
            entry = self.dequeue_for_retry()
            if entry is None:
                break
            batch.append(entry)
        return batch

    @property
    def size(self) -> int:
        with self._lock:
            return len(self._queue)

    @property
    def permanent_failure_count(self) -> int:
        with self._lock:
            return len(self._permanent_failures)

    @property
    def stats(self) -> dict[str, int]:
        with self._lock:
            return {
                "pending_retry": len(self._queue),
                "permanent_failures": len(self._permanent_failures),
            }

    def clear(self) -> None:
        with self._lock:
            self._queue.clear()
            self._permanent_failures.clear()
