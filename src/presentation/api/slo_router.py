"""
SLO Router — SRE endpoints for SLO status and error budget.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request

from src.application.use_cases.evaluate_slo import EvaluateSLOUseCase
from src.domain.entities.slo import ServiceLevelObjective
from src.domain.services.error_budget_tracker import ErrorBudgetTracker

router = APIRouter()


@router.get("/status", summary="SLO compliance status")
async def slo_status(request: Request) -> dict[str, Any]:
    """Get current SLO compliance status with SLI values."""
    container = request.app.state.container
    slo = container.resolve(ServiceLevelObjective)
    budget_tracker = container.resolve(ErrorBudgetTracker)

    use_case = EvaluateSLOUseCase(budget_tracker)

    # Use tracked data
    total = budget_tracker.event_count
    bad = budget_tracker.bad_event_count
    good = total - bad

    result = use_case.execute(
        slo=slo,
        total_events=total,
        good_events=good,
        latencies_ms=[],  # Latencies tracked separately
    )

    return {
        "slo": slo.to_dict(),
        "sli": {
            "availability": result.sli.availability,
            "error_rate": result.sli.error_rate,
            "total_events": result.sli.total_events,
        },
        "compliance": {
            "is_compliant": result.is_compliant,
            "error_budget_remaining_pct": round(result.error_budget_remaining_pct, 2),
        },
        "budget": {
            "consumed_fraction": round(result.budget.consumed_fraction, 4),
            "remaining_fraction": round(result.budget.remaining_fraction, 4),
            "is_exhausted": result.budget.is_exhausted,
            "burn_rate": round(result.budget.burn_rate, 4),
        },
    }


@router.get("/error-budget", summary="Error budget details")
async def error_budget(request: Request) -> dict[str, Any]:
    """Get detailed error budget breakdown."""
    container = request.app.state.container
    slo = container.resolve(ServiceLevelObjective)
    tracker = container.resolve(ErrorBudgetTracker)

    snapshot = tracker.snapshot()

    return {
        "slo_name": slo.name,
        "target": slo.target,
        "error_budget_fraction": slo.error_budget_fraction,
        "window_hours": slo.window_hours,
        "current_budget": {
            "consumed_pct": round(snapshot.consumed_fraction * 100, 2),
            "remaining_pct": round(snapshot.remaining_fraction * 100, 2),
            "is_exhausted": snapshot.is_exhausted,
            "burn_rate_per_minute": round(snapshot.burn_rate, 6),
        },
        "tracked_events": {
            "total": tracker.event_count,
            "bad": tracker.bad_event_count,
        },
    }
