"""Field-by-field comparison of two versions' content, for the review screen."""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from datetime import date
from enum import Enum

from doseframe.protocols.schemes import PreparationScheme
from doseframe.protocols.version import VersionContent
from doseframe.units import Quantity, Unit


@dataclass(frozen=True, slots=True)
class FieldChange:
    path: str
    before: str | None
    after: str | None


def diff_contents(before: VersionContent | None, after: VersionContent) -> list[FieldChange]:
    """Every field whose value differs; a field present on one side only has None on the other."""
    old = flatten(before) if before is not None else {}
    new = flatten(after)
    paths = list(dict.fromkeys([*old, *new]))
    return [
        FieldChange(path, old.get(path), new.get(path))
        for path in paths
        if old.get(path) != new.get(path)
    ]


def flatten(value: object, prefix: str = "") -> dict[str, str]:  # noqa: PLR0911
    """A flat mapping from field paths such as ``scheme.final_volume`` to display strings."""
    match value:
        case None:
            return {prefix: "—"} if prefix else {}
        case Quantity() | Unit() | Enum():
            return {prefix: _text(value)}
        case date():
            return {prefix: value.isoformat()}
        case bool() | int() | str():
            return {prefix: str(value)}
        case tuple() | list():
            result: dict[str, str] = {}
            for index, item in enumerate(value, start=1):
                result |= flatten(item, f"{prefix}[{index}]")
            return result or {prefix: "—"}
        case _ if dataclasses.is_dataclass(value) and not isinstance(value, type):
            result = {}
            if isinstance(value, PreparationScheme):
                result[_join(prefix, "kind")] = value.key
            for f in dataclasses.fields(value):
                result |= flatten(getattr(value, f.name), _join(prefix, f.name))
            return result
        case _:
            return {prefix: str(value)}


def _text(value: Quantity | Unit | Enum) -> str:
    if isinstance(value, Unit):
        return value.symbol
    if isinstance(value, Enum):
        return str(value.value)
    return str(value)


def _join(prefix: str, name: str) -> str:
    return f"{prefix}.{name}" if prefix else name
