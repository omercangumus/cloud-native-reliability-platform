"""
Telemetry Router — REST endpoints for telemetry ingestion and querying.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from src.domain.entities.telemetry_event import TelemetryEvent
from src.domain.interfaces.telemetry_repository import TelemetryRepository
from src.domain.value_objects.event_priority import EventPriority
from src.infrastructure.telemetry.processing_engine import ProcessingEngine

router = APIRouter()


class TelemetryEventRequest(BaseModel):
    """Request body for telemetry event ingestion."""

    source: str = Field(..., min_length=1, description="Event source identifier")
    metric_name: str = Field(..., min_length=1, description="Metric name")
    value: float = Field(..., description="Metric value")
    priority: str = Field(default="MEDIUM", description="Event priority")
    metadata: dict[str, Any] = Field(default_factory=dict)


class TelemetryEventResponse(BaseModel):
    """Response body for telemetry event."""

    id: str
    source: str
    metric_name: str
    value: float
    priority: str
    correlation_id: str
    timestamp: str


@router.post("/", response_model=TelemetryEventResponse, status_code=201)
async def ingest_telemetry(
    request: Request,
    body: TelemetryEventRequest,
) -> dict[str, Any]:
    """Ingest a single telemetry event into the processing pipeline."""
    container = request.app.state.container

    try:
        priority = EventPriority[body.priority.upper()]
    except KeyError:
        raise HTTPException(400, f"Invalid priority: {body.priority}")

    event = TelemetryEvent(
        source=body.source,
        metric_name=body.metric_name,
        value=body.value,
        priority=priority,
        metadata=body.metadata,
    )

    engine = container.resolve(ProcessingEngine)
    accepted = await engine.enqueue(event)
    if not accepted:
        raise HTTPException(503, "Backpressure: queue is near capacity")

    repo = container.resolve(TelemetryRepository)
    await repo.save(event)

    return event.to_dict()


@router.get("/{event_id}")
async def get_telemetry_event(
    request: Request,
    event_id: str,
) -> dict[str, Any]:
    """Retrieve a telemetry event by ID."""
    container = request.app.state.container
    repo = container.resolve(TelemetryRepository)

    event = await repo.find_by_id(event_id)
    if event is None:
        raise HTTPException(404, f"Event {event_id} not found")

    return event.to_dict()


@router.get("/source/{source}")
async def get_events_by_source(
    request: Request,
    source: str,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """Retrieve recent telemetry events from a specific source."""
    container = request.app.state.container
    repo = container.resolve(TelemetryRepository)

    events = await repo.find_by_source(source, limit)
    return [e.to_dict() for e in events]


@router.get("/stats/engine")
async def get_engine_stats(request: Request) -> dict[str, Any]:
    """Get processing engine statistics."""
    container = request.app.state.container
    engine = container.resolve(ProcessingEngine)
    return engine.stats
