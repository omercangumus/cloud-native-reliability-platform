"""
Evaluate SLO — Application Use Case.

Aggregates metrics over a time window, computes SLI values,
checks SLO compliance, and reports error budget status.
"""

from __future__ import annotations

import structlog
from dataclasses import dataclass

from src.domain.entities.slo import ServiceLevelObjective
from src.domain.services.error_budget_tracker import ErrorBudgetTracker, BudgetSnapshot
from src.domain.services.slo_calculator import SLIResult, SLOCalculator

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class SLOEvaluationResult:
    """Complete SLO evaluation output."""

    slo: ServiceLevelObjective
    sli: SLIResult
    budget: BudgetSnapshot
    is_compliant: bool
    error_budget_remaining_pct: float


class EvaluateSLOUseCase:
    """
    Evaluates SLO compliance using SLI data and error budget tracker.

    Orchestrates:
      1. SLI computation from raw metrics.
      2. SLO compliance check.
      3. Error budget snapshot.
    """

    def __init__(self, budget_tracker: ErrorBudgetTracker) -> None:
        self._budget_tracker = budget_tracker

    def execute(
        self,
        slo: ServiceLevelObjective,
        total_events: int,
        good_events: int,
        latencies_ms: list[float],
    ) -> SLOEvaluationResult:
        """Run a complete SLO evaluation."""
        sli = SLOCalculator.compute_sli(total_events, good_events, latencies_ms)
        is_compliant = not slo.is_breached(sli.availability)
        budget = self._budget_tracker.snapshot()

        logger.info(
            "slo_evaluated",
            slo_name=slo.name,
            availability=f"{sli.availability:.6f}",
            target=f"{slo.target:.6f}",
            compliant=is_compliant,
            budget_remaining=f"{budget.remaining_fraction:.4f}",
            p99_ms=f"{sli.latency_p99_ms:.2f}",
        )

        return SLOEvaluationResult(
            slo=slo,
            sli=sli,
            budget=budget,
            is_compliant=is_compliant,
            error_budget_remaining_pct=budget.remaining_fraction * 100,
        )
