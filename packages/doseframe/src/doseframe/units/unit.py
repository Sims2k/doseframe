"""Units as products of atoms, each atom belonging to one base dimension.

Five base dimensions keep apart what must never be mixed: the drug's mass, the drug's activity
(insulin units, IU), volume, the patient's body mass, and time. Because body mass and drug mass are
different dimensions, mg/kg never cancels to a plain number, and because activity is its own
dimension, IU can never be converted to milligrams.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from types import MappingProxyType

from doseframe.units.decimal_context import CONTEXT
from doseframe.units.errors import IncompatibleUnitError


class Dimension(StrEnum):
    DRUG_MASS = "drug_mass"
    DRUG_ACTIVITY = "drug_activity"
    VOLUME = "volume"
    BODY_MASS = "body_mass"
    TIME = "time"


@dataclass(frozen=True, slots=True)
class Atom:
    """One unit symbol of a single dimension, with its exact size relative to the base unit."""

    symbol: str
    dimension: Dimension
    scale: Decimal


@dataclass(frozen=True, slots=True)
class Unit:
    """An immutable product of atoms with integer exponents, such as µg·kg⁻¹·min⁻¹.

    Terms keep their order of appearance (numerator first), which gives a stable, readable symbol.
    Each dimension appears in at most one term.
    """

    terms: tuple[tuple[Atom, int], ...]

    @property
    def symbol(self) -> str:
        numerator = [_term_symbol(atom, exp) for atom, exp in self.terms if exp > 0]
        denominator = [_term_symbol(atom, -exp) for atom, exp in self.terms if exp < 0]
        head = "·".join(numerator) if numerator else "1"
        return "/".join([head, *denominator])

    @property
    def dimensions(self) -> Mapping[Dimension, int]:
        return MappingProxyType({atom.dimension: exp for atom, exp in self.terms})

    @property
    def scale(self) -> tuple[Decimal, Decimal]:
        """The size of this unit relative to the base units, as an exact fraction.

        Kept as numerator and denominator because sizes such as 1/1440 (per day in minutes) have
        no exact decimal; dividing only once, at the end of a conversion, keeps results exact.
        """
        numerator, denominator = Decimal(1), Decimal(1)
        for atom, exp in self.terms:
            power = CONTEXT.power(atom.scale, abs(exp))
            if exp > 0:
                numerator = CONTEXT.multiply(numerator, power)
            else:
                denominator = CONTEXT.multiply(denominator, power)
        return numerator, denominator

    def is_compatible(self, other: Unit) -> bool:
        return dict(self.dimensions) == dict(other.dimensions)

    def convert(self, value: Decimal, target: Unit) -> Decimal:
        """Convert a value to `target`; exact wherever the result has a finite decimal."""
        if not self.is_compatible(target):
            raise IncompatibleUnitError(f"cannot convert {self.symbol} to {target.symbol}")
        source_num, source_den = self.scale
        target_num, target_den = target.scale
        top = CONTEXT.multiply(CONTEXT.multiply(value, source_num), target_den)
        return CONTEXT.divide(top, CONTEXT.multiply(source_den, target_num))

    def multiply(self, other: Unit) -> tuple[Unit, Decimal, Decimal]:
        """Multiply two units.

        Returns the product unit and a factor for the value as numerator and denominator. Where
        both units hold an atom of the same dimension, the second atom is expressed in the first
        one's size, so µg/h divided by mg/ml gives ml/h with a factor of 1/1000 rather than a
        mixed µg/mg.
        """
        terms: dict[Dimension, tuple[Atom, int]] = {
            atom.dimension: (atom, exp) for atom, exp in self.terms
        }
        order = [atom.dimension for atom, _ in self.terms]
        numerator, denominator = Decimal(1), Decimal(1)
        for atom, exp in other.terms:
            if atom.dimension in terms:
                kept, kept_exp = terms[atom.dimension]
                up, down = (atom.scale, kept.scale) if exp > 0 else (kept.scale, atom.scale)
                numerator = CONTEXT.multiply(numerator, CONTEXT.power(up, abs(exp)))
                denominator = CONTEXT.multiply(denominator, CONTEXT.power(down, abs(exp)))
                terms[atom.dimension] = (kept, kept_exp + exp)
            else:
                terms[atom.dimension] = (atom, exp)
                order.append(atom.dimension)
        combined = [terms[d] for d in order if terms[d][1] != 0]
        positives = [t for t in combined if t[1] > 0]
        negatives = sorted(
            (t for t in combined if t[1] < 0), key=lambda t: _DENOMINATOR_ORDER[t[0].dimension]
        )
        return Unit(tuple(positives + negatives)), numerator, denominator

    def inverse(self) -> Unit:
        return Unit(tuple((atom, -exp) for atom, exp in reversed(self.terms)))

    def __str__(self) -> str:
        return self.symbol


DIMENSIONLESS = Unit(())

# Clinical reading order of a denominator: per kg, per ml, per time (µg/kg/min, not µg/min/kg).
_DENOMINATOR_ORDER = {
    Dimension.BODY_MASS: 0,
    Dimension.VOLUME: 1,
    Dimension.DRUG_MASS: 2,
    Dimension.DRUG_ACTIVITY: 3,
    Dimension.TIME: 4,
}


def _term_symbol(atom: Atom, exp: int) -> str:
    return atom.symbol if exp == 1 else f"{atom.symbol}^{exp}"
