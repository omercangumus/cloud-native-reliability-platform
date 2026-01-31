"""
Circuit Breaker — State Pattern implementation.

Protects downstream services from cascading failures by tracking
error rates and transitioning between CLOSED → OPEN → HALF_OPEN states.
"""

from __future__ import annotations

import time
import threading
import structlog
from enum import Enum, auto

logger = structlog.get_logger(__name__)


class CircuitState(Enum):
    """Circuit breaker state machine states."""

    CLOSED = auto()      # Normal operation — requests pass through
    OPEN = auto()        # Tripped — all requests rejected immediately
    HALF_OPEN = auto()   # Testing — limited requests allowed to probe recovery


class CircuitBreakerError(Exception):
    """Raised when the circuit is open and requests are rejected."""


class CircuitBreaker:
    """
    Circuit Breaker using the State Pattern.

    State transitions:
        CLOSED  → OPEN      : failure count exceeds threshold
        OPEN    → HALF_OPEN : recovery timeout expires
        HALF_OPEN → CLOSED  : probe requests succeed
        HALF_OPEN → OPEN    : probe request fails

    Usage:
        cb = CircuitBreaker(failure_threshold=5, recovery_timeout=30.0)
        if cb.allow_request():
            try:
                result = call_service()
                cb.record_success()
            except Exception:
                cb.record_failure()
    """

    def __init__(
        self,
        name: str = "default",
        failure_threshold: int = 5,
        recovery_timeout_seconds: float = 30.0,
        half_open_max_calls: int = 3,
    ) -> None:
        self._name = name
        self._failure_threshold = failure_threshold
        self._recovery_timeout = recovery_timeout_seconds
        self._half_open_max = half_open_max_calls

        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._half_open_calls = 0
        self._last_failure_time: float = 0.0
        self._last_state_change: float = time.monotonic()
        self._lock = threading.Lock()

    @property
    def state(self) -> CircuitState:
        with self._lock:
            self._check_state_transition()
            return self._state

    @property
    def name(self) -> str:
        return self._name

    def allow_request(self) -> bool:
        """Check whether a request is allowed through the breaker."""
        with self._lock:
            self._check_state_transition()

            if self._state is CircuitState.CLOSED:
                return True

            if self._state is CircuitState.OPEN:
                return False

            # HALF_OPEN — allow limited probes
            if self._half_open_calls < self._half_open_max:
                self._half_open_calls += 1
                return True
            return False

    def record_success(self) -> None:
        """Record a successful call."""
        with self._lock:
            if self._state is CircuitState.HALF_OPEN:
                self._success_count += 1
                if self._success_count >= self._half_open_max:
                    self._transition_to(CircuitState.CLOSED)
            elif self._state is CircuitState.CLOSED:
                self._failure_count = 0  # Reset consecutive failures

    def record_failure(self) -> None:
        """Record a failed call."""
        with self._lock:
            self._last_failure_time = time.monotonic()

            if self._state is CircuitState.HALF_OPEN:
                self._transition_to(CircuitState.OPEN)
            elif self._state is CircuitState.CLOSED:
                self._failure_count += 1
                if self._failure_count >= self._failure_threshold:
                    self._transition_to(CircuitState.OPEN)

    def _check_state_transition(self) -> None:
        """Auto-transition OPEN → HALF_OPEN after recovery timeout."""
        if self._state is CircuitState.OPEN:
            elapsed = time.monotonic() - self._last_failure_time
            if elapsed >= self._recovery_timeout:
                self._transition_to(CircuitState.HALF_OPEN)

    def _transition_to(self, new_state: CircuitState) -> None:
        old_state = self._state
        self._state = new_state
        self._last_state_change = time.monotonic()

        if new_state is CircuitState.CLOSED:
            self._failure_count = 0
            self._success_count = 0
            self._half_open_calls = 0
        elif new_state is CircuitState.HALF_OPEN:
            self._half_open_calls = 0
            self._success_count = 0
        elif new_state is CircuitState.OPEN:
            self._half_open_calls = 0
            self._success_count = 0

        logger.info(
            "circuit_breaker_transition",
            name=self._name,
            from_state=old_state.name,
            to_state=new_state.name,
        )

    def force_open(self) -> None:
        """Manually trip the circuit breaker."""
        with self._lock:
            self._transition_to(CircuitState.OPEN)
            self._last_failure_time = time.monotonic()

    def force_close(self) -> None:
        """Manually reset the circuit breaker."""
        with self._lock:
            self._transition_to(CircuitState.CLOSED)

    @property
    def stats(self) -> dict[str, str | int | float]:
        with self._lock:
            return {
                "name": self._name,
                "state": self._state.name,
                "failure_count": self._failure_count,
                "success_count": self._success_count,
                "half_open_calls": self._half_open_calls,
            }
