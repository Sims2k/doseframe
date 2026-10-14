"""Errors of the protocol lifecycle."""

from __future__ import annotations

from doseframe.findings import Finding
from doseframe.units import DoseframeError


class GovernanceError(DoseframeError):
    """A protocol office action was refused."""


class IllegalTransitionError(GovernanceError):
    """The operation is not allowed in the version's current state."""


class PermissionDeniedError(GovernanceError):
    """The person lacks the role, or is the author where the four-eyes rule needs someone else."""


class GuardFailedError(GovernanceError):
    """A guard of the lifecycle failed; `findings` say why."""

    def __init__(self, message: str, findings: list[Finding] | None = None) -> None:
        super().__init__(message)
        self.findings = list(findings or [])
