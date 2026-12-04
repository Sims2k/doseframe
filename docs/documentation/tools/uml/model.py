"""The class model as data: every class and every relation once (UML 2.5 vocabulary)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Kind = Literal["interface", "abstract", "class", "enumeration"]
Role = Literal["hot", "frozen", "plugin", "instance"]
"""hot spot, frozen spot, default plug-in of a hot spot (framework), or hospital instance."""
Ring = Literal["E", "U", "A", "F"]
"""Clean Architecture ring: entities, use cases, interface adapters, frameworks and drivers."""
Version = Literal["V1", "V2", "V3"]
RelationKind = Literal[
    "generalization", "realization", "composition", "aggregation", "association", "dependency"
]


@dataclass(frozen=True)
class UmlClass:
    name: str
    kind: Kind
    role: Role
    ring: Ring
    version: Version
    package: str
    source: str
    """Dotted Python path (doseframe.rounding.policy.RoundingPolicy) or web:<file under web/>."""
    attributes: tuple[str, ...] = ()
    operations: tuple[str, ...] = ()
    changed_in: Version | None = None


@dataclass(frozen=True)
class Relation:
    kind: RelationKind
    source: str
    target: str
    source_mult: str | None = None
    target_mult: str | None = None
    label: str | None = None
    stereotype: Literal["use", "create"] | None = None

    @property
    def id(self) -> str:
        return f"{self.source}-{self.kind}-{self.target}"


@dataclass(frozen=True)
class Pattern:
    name: str
    participants: tuple[str, ...]
    roles: tuple[str, ...] = ()
    """The GoF role of each participant, in the same order (Creator, ConcreteStrategy, ...)."""
