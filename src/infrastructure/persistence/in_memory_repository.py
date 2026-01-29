"""
In-Memory Repository — Repository Pattern implementation.

Dict-backed store for telemetry events, indexed by ID, source,
and timestamp for fast lookups.
"""

from __future__ import annotations

import threading
from collections import defaultdict
from datetime import datetime

from src.domain.entities.telemetry_event import TelemetryEvent
from src.domain.interfaces.telemetry_repository import TelemetryRepository


class InMemoryTelemetryRepository(TelemetryRepository):
    """
    Thread-safe in-memory repository for telemetry events.

    Uses hash maps for O(1) ID lookup and sorted lists per source
    for range-efficient queries.
    """

    def __init__(self, max_events: int = 1_000_000) -> None:
        self._store: dict[str, TelemetryEvent] = {}
        self._by_source: dict[str, list[TelemetryEvent]] = defaultdict(list)
        self._chronological: list[TelemetryEvent] = []
        self._max_events = max_events
        self._lock = threading.Lock()

    async def save(self, event: TelemetryEvent) -> None:
        with self._lock:
            self._store[event.id] = event
            self._by_source[event.source].append(event)
            self._chronological.append(event)
            self._maybe_evict()

    async def save_batch(self, events: list[TelemetryEvent]) -> None:
        with self._lock:
            for event in events:
                self._store[event.id] = event
                self._by_source[event.source].append(event)
                self._chronological.append(event)
            self._maybe_evict()

    async def find_by_id(self, event_id: str) -> TelemetryEvent | None:
        with self._lock:
            return self._store.get(event_id)

    async def find_by_source(
        self, source: str, limit: int = 100
    ) -> list[TelemetryEvent]:
        with self._lock:
            events = self._by_source.get(source, [])
            return events[-limit:]

    async def find_by_time_range(
        self, start: datetime, end: datetime, limit: int = 1000
    ) -> list[TelemetryEvent]:
        with self._lock:
            results = [
                e for e in self._chronological
                if start <= e.timestamp <= end
            ]
            return results[-limit:]

    async def count(self) -> int:
        with self._lock:
            return len(self._store)

    async def delete_before(self, cutoff: datetime) -> int:
        with self._lock:
            to_delete = [eid for eid, e in self._store.items() if e.timestamp < cutoff]
            for eid in to_delete:
                event = self._store.pop(eid)
                src_list = self._by_source.get(event.source, [])
                self._by_source[event.source] = [e for e in src_list if e.id != eid]
            self._chronological = [e for e in self._chronological if e.timestamp >= cutoff]
            return len(to_delete)

    def _maybe_evict(self) -> None:
        """Evict oldest events if we exceed capacity."""
        while len(self._store) > self._max_events and self._chronological:
            oldest = self._chronological.pop(0)
            self._store.pop(oldest.id, None)
            src_list = self._by_source.get(oldest.source, [])
            if src_list:
                self._by_source[oldest.source] = src_list[1:]
