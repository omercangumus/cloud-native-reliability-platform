"""
Ring Buffer — Fixed-size circular buffer.

O(1) append, O(1) indexed access. When full, oldest items are
overwritten. Used for recent metric history, sliding windows, etc.
"""

from __future__ import annotations

from collections import deque
from typing import Generic, Iterator, TypeVar

T = TypeVar("T")


class RingBuffer(Generic[T]):
    """
    Fixed-capacity circular buffer backed by collections.deque.

    When capacity is reached, appending a new item evicts the oldest.

    Complexity:
        append — O(1)
        access — O(1)
        iter   — O(n)
    """

    def __init__(self, capacity: int) -> None:
        if capacity <= 0:
            raise ValueError(f"Capacity must be positive, got {capacity}")
        self._buffer: deque[T] = deque(maxlen=capacity)
        self._capacity = capacity

    def append(self, item: T) -> T | None:
        """
        Add an item. Returns the evicted item if buffer was full,
        otherwise None.
        """
        evicted: T | None = None
        if len(self._buffer) == self._capacity:
            evicted = self._buffer[0]
        self._buffer.append(item)
        return evicted

    def get(self, index: int) -> T:
        """Get item at index (0 = oldest, -1 = newest)."""
        return self._buffer[index]

    @property
    def newest(self) -> T | None:
        return self._buffer[-1] if self._buffer else None

    @property
    def oldest(self) -> T | None:
        return self._buffer[0] if self._buffer else None

    def to_list(self) -> list[T]:
        """Return all items as a list (oldest first)."""
        return list(self._buffer)

    def last_n(self, n: int) -> list[T]:
        """Return the N most recent items."""
        items = list(self._buffer)
        return items[-n:] if n < len(items) else items

    @property
    def size(self) -> int:
        return len(self._buffer)

    @property
    def capacity(self) -> int:
        return self._capacity

    @property
    def is_full(self) -> bool:
        return len(self._buffer) == self._capacity

    def clear(self) -> None:
        self._buffer.clear()

    def __len__(self) -> int:
        return len(self._buffer)

    def __iter__(self) -> Iterator[T]:
        return iter(self._buffer)

    def __bool__(self) -> bool:
        return len(self._buffer) > 0
