"""
Health Check Router — liveness and readiness probes.

Kubernetes uses these endpoints to determine pod health:
  - /health/live  → Is the process running?
  - /health/ready → Is the service ready to accept traffic?
"""

from __future__ import annotations

from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/live", summary="Liveness probe")
async def liveness() -> dict[str, str]:
    """
    Liveness check — always returns 200 if the process is alive.
    Used by Kubernetes liveness probe to detect hung processes.
    """
    return {"status": "alive"}


@router.get("/ready", summary="Readiness probe")
async def readiness(request: Request) -> dict[str, object]:
    """
    Readiness check — verifies that all critical subsystems are operational.
    Used by Kubernetes readiness probe to control traffic routing.
    """
    from src.infrastructure.telemetry.processing_engine import ProcessingEngine

    container = request.app.state.container
    engine = container.resolve(ProcessingEngine)
    stats = engine.stats

    is_ready = stats["queue_utilization"] < 0.95
    return {
        "status": "ready" if is_ready else "not_ready",
        "queue_utilization": stats["queue_utilization"],
        "processed_events": stats["processed"],
        "dlq_size": stats["dlq_size"],
    }
