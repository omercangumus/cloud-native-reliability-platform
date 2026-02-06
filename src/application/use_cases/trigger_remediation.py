"""
Trigger Remediation — Application Use Case.

Selects and executes appropriate self-healing commands based
on the detected anomaly type and severity.
"""

from __future__ import annotations

import structlog

from src.domain.entities.alert import Alert
from src.domain.interfaces.remediation_command import (
    CommandResult,
    CommandStatus,
    RemediationCommand,
)
from src.domain.value_objects.severity_level import SeverityLevel

logger = structlog.get_logger(__name__)


class TriggerRemediationUseCase:
    """
    Maps alerts to remediation commands and executes them.

    Commands are registered by severity level. When an alert arrives,
    all matching commands are executed in sequence. Failed commands
    are logged but do not block subsequent commands.
    """

    def __init__(self) -> None:
        self._commands: dict[SeverityLevel, list[RemediationCommand]] = {
            level: [] for level in SeverityLevel
        }

    def register_command(
        self, severity: SeverityLevel, command: RemediationCommand
    ) -> None:
        """Register a remediation command for a specific severity level."""
        self._commands[severity].append(command)

    async def execute(self, alert: Alert) -> list[CommandResult]:
        """Execute all remediation commands matching the alert severity."""
        if not alert.is_actionable:
            logger.info(
                "alert_not_actionable",
                alert_id=alert.id,
                severity=alert.severity.name,
            )
            return []

        commands = self._commands.get(alert.severity, [])
        if not commands:
            logger.warning(
                "no_remediation_commands",
                severity=alert.severity.name,
                alert_id=alert.id,
            )
            return []

        results: list[CommandResult] = []
        for cmd in commands:
            if not cmd.can_execute():
                logger.info(
                    "command_skipped",
                    command=cmd.command_name,
                    reason="pre-flight check failed",
                )
                continue

            try:
                result = await cmd.execute()
                results.append(result)
                logger.info(
                    "remediation_executed",
                    command=cmd.command_name,
                    status=result.status.name,
                    message=result.message,
                )
            except Exception as exc:
                failed = CommandResult(
                    status=CommandStatus.FAILED,
                    message=str(exc),
                )
                results.append(failed)
                logger.error(
                    "remediation_failed",
                    command=cmd.command_name,
                    error=str(exc),
                )

        return results
