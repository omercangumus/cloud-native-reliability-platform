"""
Telemetry Simulator — Async stream generator.

Generates 1000+ concurrent telemetry streams with configurable
frequency, noise injection, packet loss, and fault injection.
"""

from __future__ import annotations

import asyncio
import math
import random
import structlog
from typing import AsyncIterator, Awaitable, Callable

from src.domain.entities.telemetry_event import TelemetryEvent
from src.domain.value_objects.event_priority import EventPriority
from src.infrastructure.telemetry.telemetry_factory import StreamConfig, StreamType

logger = structlog.get_logger(__name__)

_EventCallback = Callable[[TelemetryEvent], Awaitable[None]]


class TelemetrySimulator:
    """
    High-performance async telemetry stream simulator.

    Generates realistic metric streams with:
      - Gaussian noise
      - Periodic sinusoidal patterns
      - Random packet loss
      - Fault injection (spikes, drops)
      - Priority-based event generation
    """

    def __init__(self, configs: list[StreamConfig], chaos_mode: bool = False) -> None:
        self._configs = configs
        self._chaos_mode = chaos_mode
        self._running = False
        self._event_count = 0

    async def generate_stream(self, config: StreamConfig) -> AsyncIterator[TelemetryEvent]:
        """Generate an infinite async stream of telemetry events."""
        tick = 0
        while self._running:
            # Simulate packet loss
            if random.random() < config.packet_loss_rate:
                await asyncio.sleep(config.frequency_ms / 1000.0)
                continue

            # Generate value with noise and periodic pattern
            value = self._compute_value(config, tick)

            # Fault injection — random spikes or drops
            priority = EventPriority.MEDIUM
            if random.random() < config.fault_injection_rate:
                value = self._inject_fault(config, value)
                priority = EventPriority.HIGH

            # Chaos mode — random CRITICAL events
            if self._chaos_mode and random.random() < 0.001:
                value = config.max_value * 0.95
                priority = EventPriority.CRITICAL

            event = TelemetryEvent(
                source=config.source_id,
                metric_name=config.metric_name,
                value=round(value, 4),
                priority=priority,
                metadata={
                    "stream_type": config.stream_type.name,
                    "tick": tick,
                },
            )
            self._event_count += 1
            tick += 1

            yield event
            await asyncio.sleep(config.frequency_ms / 1000.0)

    def _compute_value(self, config: StreamConfig, tick: int) -> float:
        """Compute a realistic metric value with noise and periodicity."""
        # Base + sinusoidal pattern (simulates daily load curves)
        period = 2 * math.pi * tick / 1000.0
        seasonal = math.sin(period) * config.noise_amplitude * 0.3

        # Gaussian noise
        noise = random.gauss(0, config.noise_amplitude * 0.5)

        value = config.base_value + seasonal + noise
        return max(config.min_value, min(config.max_value, value))

    @staticmethod
    def _inject_fault(config: StreamConfig, current: float) -> float:
        """Inject a fault — spike or drop."""
        if random.random() < 0.5:
            # Spike toward max
            return current + (config.max_value - current) * random.uniform(0.5, 0.9)
        # Drop toward min
        return current * random.uniform(0.05, 0.3)

    async def run_all(self, callback: _EventCallback) -> None:
        """
        Run all configured streams concurrently.
        Each stream feeds events to the callback.
        """
        self._running = True
        logger.info("simulator_started", stream_count=len(self._configs))

        tasks = [
            asyncio.create_task(self._run_stream(config, callback))
            for config in self._configs
        ]

        try:
            await asyncio.gather(*tasks)
        except asyncio.CancelledError:
            logger.info("simulator_cancelled")
        finally:
            self._running = False

    async def _run_stream(self, config: StreamConfig, callback: _EventCallback) -> None:
        async for event in self.generate_stream(config):
            await callback(event)

    def stop(self) -> None:
        self._running = False

    @property
    def event_count(self) -> int:
        return self._event_count

    @property
    def stream_count(self) -> int:
        return len(self._configs)

