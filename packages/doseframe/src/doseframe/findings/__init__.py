"""Findings: what a check or a validation reports, with a severity.

A finding names its cause by a stable `code`. The interface translates the code into a sentence
that says what happened and what to check, so the library never holds display text. `params`
holds the values the sentence needs, already formatted with their units.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import IntEnum
from types import MappingProxyType


class Severity(IntEnum):
    """INFO is shown, WARN is shown next to the numbers, BLOCK suppresses all numbers."""

    INFO = 1
    WARN = 2
    BLOCK = 3


@dataclass(frozen=True, slots=True)
class Finding:
    code: str
    severity: Severity
    message: str
    params: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))

    def __post_init__(self) -> None:
        object.__setattr__(self, "params", MappingProxyType(dict(self.params)))

    @property
    def blocks(self) -> bool:
        return self.severity is Severity.BLOCK


def blocking(findings: list[Finding] | tuple[Finding, ...]) -> bool:
    return any(f.blocks for f in findings)


__all__ = ["Finding", "Severity", "blocking"]
