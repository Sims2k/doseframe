"""Which dose units a person may pick, and in which units a result may be shown."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from doseframe.units.catalog import DOSE_AMOUNT_ATOMS, KG, TIME_ATOMS
from doseframe.units.unit import Atom, Unit

_AMOUNT_ORDER = ("ng", "µg", "mg", "IU")
_TIME_ORDER = ("min", "h", "d")


@dataclass(frozen=True, slots=True)
class UnitOptions:
    default: Unit
    usual: tuple[Unit, ...]
    more: tuple[Unit, ...]


def dose_unit_options(default: Unit, usual: Sequence[Unit] = ()) -> UnitOptions:
    """Every catalog dose unit of the same kind as `default`, in reading order."""
    taken = {default, *usual}
    more = tuple(u for u in _all_dose_units() if u.is_compatible(default) and u not in taken)
    return UnitOptions(default, tuple(usual), more)


def result_units(default: Unit, usual: Sequence[Unit]) -> tuple[Unit, ...]:
    """The units a result is offered in: the protocol's unit, then its usual units (V2-02)."""
    seen: list[Unit] = [default]
    for u in usual:
        if u not in seen:
            seen.append(u)
    return tuple(seen)


def _all_dose_units() -> list[Unit]:
    amounts = sorted(DOSE_AMOUNT_ATOMS, key=lambda a: _AMOUNT_ORDER.index(a.symbol))
    times = sorted(TIME_ATOMS, key=lambda a: _TIME_ORDER.index(a.symbol))
    units: list[Unit] = []
    for amount in amounts:
        for time in times:
            units.append(_unit(amount, KG, time))
            units.append(_unit(amount, None, time))
    return units


def _unit(amount: Atom, per_weight: Atom | None, time: Atom) -> Unit:
    if per_weight is None:
        return Unit(((amount, 1), (time, -1)))
    return Unit(((amount, 1), (per_weight, -1), (time, -1)))
