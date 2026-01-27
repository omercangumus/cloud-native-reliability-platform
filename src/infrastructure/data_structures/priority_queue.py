"""
Priority Queue — Min-Heap wrapper.

Thread-safe priority queue backed by Python's heapq for O(log n)
push / pop operations. Used by the processing engine to ensure
CRITICAL events are handled before LOW priority events.
"""

from __future__ import annotations

import heapq
import threading
from typing import Generic, TypeVar

T = TypeVar("T")


class PriorityQueue(Generic[T]):
    """
    Thread-safe min-heap priority queue.

    Items must be comparable via __lt__. In this system,
    TelemetryEvent implements __lt__ by (priority, timestamp).

    Complexity:
        push  — O(log n)
        pop   — O(log n)
        peek  — O(1)
    """

    def __init__(self, max_size: int = 100_000) -> None:
        self._heap: list[T] = []
        self._max_size = max_size
        self._lock = threading.Lock()

    def push(self, item: T) -> bool:
        """
        Add an item. Returns False if the queue is at capacity
        (backpressure signal).
        """
        with self._lock:
            if len(self._heap) >= self._max_size:
                return False
            heapq.heappush(self._heap, item)
            return True

    def pop(self) -> T | None:
        """Remove and return the highest-priority item, or None if empty."""
        with self._lock:
            if not self._heap:
                return None
            return heapq.heappop(self._heap)

    def peek(self) -> T | None:
        """Return the highest-priority item without removing it."""
        with self._lock:
            return self._heap[0] if self._heap else None

    def pop_batch(self, count: int) -> list[T]:
        """Pop up to `count` items in priority order."""
        with self._lock:
            batch: list[T] = []
            for _ in range(min(count, len(self._heap))):
                batch.append(heapq.heappop(self._heap))
            return batch

    @property
    def size(self) -> int:
        with self._lock:
            return len(self._heap)

    @property
    def is_empty(self) -> bool:
        with self._lock:
            return len(self._heap) == 0

    @property
    def is_full(self) -> bool:
        with self._lock:
            return len(self._heap) >= self._max_size

    @property
    def utilization(self) -> float:
        """Queue utilization as a fraction (0.0 – 1.0)."""
        with self._lock:
            return len(self._heap) / self._max_size if self._max_size > 0 else 0.0

    def clear(self) -> None:
        with self._lock:
            self._heap.clear()
