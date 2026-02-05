"""
FastAPI Application Factory.

Creates and configures the FastAPI application with all routers,
middleware, DI wiring, and lifespan management.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncIterator

import structlog
from fastapi import FastAPI
from prometheus_client import make_asgi_app

from src.config.container import DIContainer, Lifetime
from src.config.settings import ConfigurationManager
from src.domain.entities.slo import SLIType, ServiceLevelObjective
from src.domain.interfaces.anomaly_detector import AnomalyDetector
from src.domain.interfaces.metric_subscriber import MetricPublisher
from src.domain.interfaces.model_registry import ModelRegistry
from src.domain.interfaces.telemetry_repository import TelemetryRepository
from src.domain.services.error_budget_tracker import ErrorBudgetTracker
from src.infrastructure.aiops.detectors import (
    MovingAverageDetector,
    SlidingWindowVarianceDetector,
    ZScoreDetector,
)
from src.infrastructure.mlops.mlops_engine import InMemoryModelRegistry
from src.infrastructure.observability.metrics_collector import (
    MetricEventBus,
    PrometheusMetricsCollector,
)
from src.infrastructure.observability.structured_logger import configure_logging
from src.infrastructure.persistence.in_memory_repository import (
    InMemoryTelemetryRepository,
)
from src.infrastructure.telemetry.processing_engine import ProcessingEngine
from src.infrastructure.telemetry.telemetry_factory import TelemetryStreamFactory
from src.infrastructure.telemetry.telemetry_simulator import TelemetrySimulator
from src.presentation.api.health_router import router as health_router
from src.presentation.api.slo_router import router as slo_router
from src.presentation.api.telemetry_router import router as telemetry_router
from src.presentation.api.websocket_router import router as ws_router

logger = structlog.get_logger(__name__)


def _wire_container() -> DIContainer:
    """Wire all dependencies into the DI container."""
    container = DIContainer()
    settings = ConfigurationManager.get_settings()

    # Observability
    metrics_collector = PrometheusMetricsCollector()
    event_bus = MetricEventBus()
    event_bus.subscribe(metrics_collector)
    container.register_instance(PrometheusMetricsCollector, metrics_collector)
    container.register_instance(MetricPublisher, event_bus)

    # Persistence
    container.register(
        TelemetryRepository,
        InMemoryTelemetryRepository,
        Lifetime.SINGLETON,
    )

    # Processing engine
    engine = ProcessingEngine(
        publisher=event_bus,
        rate_limit_rps=settings.rate_limit_tokens_per_second,
        rate_limit_capacity=settings.rate_limit_bucket_capacity,
        backpressure_threshold=settings.backpressure_threshold / 100_000,
    )
    container.register_instance(ProcessingEngine, engine)

    # AIOps — anomaly detectors
    detectors: list[AnomalyDetector] = [
        ZScoreDetector(threshold=settings.anomaly_zscore_threshold),
        MovingAverageDetector(window=settings.anomaly_moving_avg_window),
        SlidingWindowVarianceDetector(window=settings.anomaly_variance_window),
    ]
    container.register_instance(list, detectors)  # type: ignore[arg-type]

    # MLOps
    container.register(ModelRegistry, InMemoryModelRegistry, Lifetime.SINGLETON)

    # SRE
    slo = ServiceLevelObjective(
        name="Platform Availability",
        sli_type=SLIType.AVAILABILITY,
        target=settings.slo_availability_target,
        window_hours=settings.slo_window_hours,
        description="Primary platform availability SLO",
    )
    budget_tracker = ErrorBudgetTracker(
        slo_target=settings.slo_availability_target,
        window_minutes=settings.slo_window_hours * 60,
    )
    container.register_instance(ServiceLevelObjective, slo)
    container.register_instance(ErrorBudgetTracker, budget_tracker)

    # Telemetry simulator
    configs = TelemetryStreamFactory.create_mixed_fleet(
        nodes=settings.telemetry_stream_count // 4,
        frequency_ms=settings.telemetry_frequency_ms,
    )
    simulator = TelemetrySimulator(configs, chaos_mode=settings.chaos_enabled)
    container.register_instance(TelemetrySimulator, simulator)

    return container


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application lifespan: start/stop background tasks."""
    settings = ConfigurationManager.get_settings()
    container: DIContainer = app.state.container

    engine = container.resolve(ProcessingEngine)
    simulator = container.resolve(TelemetrySimulator)

    # Start processing engine
    engine_task = asyncio.create_task(engine.process_loop())

    # Start simulator (feeds events to processing engine)
    simulator_task = asyncio.create_task(
        simulator.run_all(engine.enqueue)
    )

    logger.info(
        "platform_started",
        streams=simulator.stream_count,
        app=settings.app_name,
    )

    yield

    # Graceful shutdown
    simulator.stop()
    engine.stop()
    simulator_task.cancel()
    engine_task.cancel()
    logger.info("platform_stopped")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = ConfigurationManager.get_settings()
    configure_logging(log_level=settings.log_level, json_format=not settings.debug)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Enterprise-grade Cloud-Native Intelligent Reliability Platform",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=_lifespan,
    )

    # Wire DI container
    container = _wire_container()
    app.state.container = container

    # Mount routers
    app.include_router(health_router, prefix="/health", tags=["Health"])
    app.include_router(telemetry_router, prefix="/telemetry", tags=["Telemetry"])
    app.include_router(slo_router, prefix="/slo", tags=["SRE"])
    app.include_router(ws_router, tags=["WebSocket"])

    # Mount Prometheus metrics endpoint
    metrics_app = make_asgi_app()
    app.mount("/metrics", metrics_app)

    return app
