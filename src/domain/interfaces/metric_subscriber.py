"""
Metric Subscriber interface — Observer Pattern.

Components that want to receive metric events implement this interface
and register with the metric publisher. Decouples producers from consumers.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from src.domain.entities.metric_point import MetricPoint


class MetricSubscriber(ABC):
    """Observer that reacts to incoming metric data."""

    @property
    @abstractmethod
    def subscriber_name(self) -> str:
        """Unique name identifying this subscriber."""

    @abstractmethod
    async def on_metric(self, metric: MetricPoint) -> None:
        """Handle an incoming metric data point."""

    @abstractmethod
    async def on_error(self, error: Exception) -> None:
        """Handle an error during metric processing."""


class MetricPublisher(ABC):
    """Subject that broadcasts metrics to subscribers."""

    @abstractmethod
    def subscribe(self, subscriber: MetricSubscriber) -> None:
        """Add a subscriber to the notification list."""

    @abstractmethod
    def unsubscribe(self, subscriber: MetricSubscriber) -> None:
        """Remove a subscriber from the notification list."""

    @abstractmethod
    async def publish(self, metric: MetricPoint) -> None:
        """Notify all subscribers of a new metric."""
