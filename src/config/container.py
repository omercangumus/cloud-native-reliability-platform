"""
Dependency Injection Container.

Lightweight DI container that manages the lifecycle of application components.
Supports singleton and transient lifetimes. All abstractions (ABCs) are mapped
to their concrete implementations here, keeping the domain layer pure.
"""

from __future__ import annotations

import threading
from enum import Enum, auto
from typing import Any, Callable, TypeVar

T = TypeVar("T")


class Lifetime(Enum):
    """Component lifecycle strategy."""

    SINGLETON = auto()
    TRANSIENT = auto()


class _Registration:
    """Internal registration record."""

    __slots__ = ("factory", "lifetime", "instance", "lock")

    def __init__(self, factory: Callable[..., Any], lifetime: Lifetime) -> None:
        self.factory = factory
        self.lifetime = lifetime
        self.instance: Any | None = None
        self.lock = threading.Lock()


class DIContainer:
    """
    Dependency Injection container with singleton and transient support.

    Usage:
        container = DIContainer()
        container.register(AnomalyDetector, ZScoreDetector, Lifetime.SINGLETON)
        detector = container.resolve(AnomalyDetector)
    """

    def __init__(self) -> None:
        self._registrations: dict[type, _Registration] = {}
        self._lock = threading.Lock()

    def register(
        self,
        abstraction: type[T],
        factory: Callable[..., T],
        lifetime: Lifetime = Lifetime.SINGLETON,
    ) -> None:
        """Register a factory for a given abstraction."""
        with self._lock:
            self._registrations[abstraction] = _Registration(factory, lifetime)

    def register_instance(self, abstraction: type[T], instance: T) -> None:
        """Register an already-created instance as a singleton."""
        with self._lock:
            reg = _Registration(lambda: instance, Lifetime.SINGLETON)
            reg.instance = instance
            self._registrations[abstraction] = reg

    def resolve(self, abstraction: type[T]) -> T:
        """Resolve an abstraction to its concrete implementation."""
        reg = self._registrations.get(abstraction)
        if reg is None:
            raise KeyError(
                f"No registration found for {abstraction.__name__}. "
                f"Did you forget to call container.register(...)?"
            )

        if reg.lifetime is Lifetime.TRANSIENT:
            return reg.factory()  # type: ignore[return-value]

        # Singleton — double-checked locking
        if reg.instance is None:
            with reg.lock:
                if reg.instance is None:
                    reg.instance = reg.factory()
        return reg.instance  # type: ignore[return-value]

    def has(self, abstraction: type) -> bool:
        """Check whether an abstraction has been registered."""
        return abstraction in self._registrations

    def reset(self) -> None:
        """Clear all registrations — testing only."""
        with self._lock:
            self._registrations.clear()
