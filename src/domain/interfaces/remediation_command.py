"""
Remediation Command interface — Command Pattern.

Each self-healing action (restart, scale, circuit break, etc.) is
encapsulated as a command object with execute/undo semantics.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum, auto


class CommandStatus(Enum):
    """Execution status of a remediation command."""

    PENDING = auto()
    EXECUTING = auto()
    COMPLETED = auto()
    FAILED = auto()
    ROLLED_BACK = auto()


@dataclass(slots=True)
class CommandResult:
    """Outcome of a remediation command execution."""

    status: CommandStatus
    message: str
    executed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: dict[str, str] = field(default_factory=dict)


class RemediationCommand(ABC):
    """Abstract command for self-healing actions."""

    @property
    @abstractmethod
    def command_name(self) -> str:
        """Human-readable name of the remediation action."""

    @property
    @abstractmethod
    def description(self) -> str:
        """What this command does and when it should be applied."""

    @abstractmethod
    async def execute(self) -> CommandResult:
        """Execute the remediation action."""

    @abstractmethod
    async def undo(self) -> CommandResult:
        """Roll back the remediation action if possible."""

    @abstractmethod
    def can_execute(self) -> bool:
        """Pre-flight check — whether conditions allow execution."""
