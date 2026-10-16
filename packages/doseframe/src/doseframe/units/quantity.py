"""`Quantity`: a decimal value that always carries its unit."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from functools import total_ordering

from doseframe.units.catalog import Role, is_allowed, parse_unit, require_role
from doseframe.units.decimal_context import CONTEXT
from doseframe.units.errors import IncompatibleUnitError, UnitError
from doseframe.units.unit import Unit


@total_ordering
@dataclass(frozen=True, slots=True, eq=False)
class Quantity:
    """An immutable value with a unit.

    Values are `Decimal` only: a float would bring binary rounding into a dose, so it is refused.
    Two quantities are equal when they describe the same physical amount, so 1 mg equals 1000 µg.
    """

    value: Decimal
    unit: Unit

    def __post_init__(self) -> None:
        if not isinstance(self.value, Decimal):
            raise TypeError(
                f"Quantity value must be a Decimal, got {type(self.value).__name__}; "
                "use Quantity.of('0.096', 'ml/h')"
            )
        if not self.value.is_finite():
            raise UnitError(f"Quantity value must be finite, got {self.value}")
        if not isinstance(self.unit, Unit):
            raise TypeError(f"Quantity unit must be a Unit, got {type(self.unit).__name__}")

    @classmethod
    def of(cls, value: str | Decimal | int, unit: str | Unit, role: Role | None = None) -> Quantity:
        """Build a quantity from a decimal string (or Decimal or int) and a unit symbol.

        With `role`, the unit must be one of the units allowed for that role.
        """
        if isinstance(value, bool) or not isinstance(value, (str, Decimal, int)):
            raise TypeError(f"value must be a decimal string, Decimal or int, not {value!r}")
        try:
            number = Decimal(value) if not isinstance(value, Decimal) else value
        except InvalidOperation as exc:
            raise UnitError(f"not a decimal number: {value!r}") from exc
        u = parse_unit(unit, role) if isinstance(unit, str) else unit
        if role is not None:
            require_role(u, role)
        return cls(number, u)

    # --- conversion -------------------------------------------------------------------------

    def to(self, target: Unit | str) -> Quantity:
        """Convert exactly to another unit of the same dimension."""
        u = parse_unit(target) if isinstance(target, str) else target
        return Quantity(self.unit.convert(self.value, u), u)

    def has_role(self, role: Role) -> bool:
        return is_allowed(self.unit, role)

    def is_positive(self) -> bool:
        return self.value > 0

    @property
    def symbol(self) -> str:
        return self.unit.symbol

    # --- arithmetic -------------------------------------------------------------------------

    def __mul__(self, other: Quantity | Decimal | int) -> Quantity:
        if isinstance(other, Quantity):
            product_unit, num, den = self.unit.multiply(other.unit)
            top = CONTEXT.multiply(CONTEXT.multiply(self.value, other.value), num)
            return Quantity(CONTEXT.divide(top, den), product_unit)
        return Quantity(CONTEXT.multiply(self.value, _scalar(other)), self.unit)

    __rmul__ = __mul__

    def __truediv__(self, other: Quantity | Decimal | int) -> Quantity:
        if isinstance(other, Quantity):
            product_unit, num, den = self.unit.multiply(other.unit.inverse())
            top = CONTEXT.multiply(self.value, num)
            return Quantity(CONTEXT.divide(top, CONTEXT.multiply(other.value, den)), product_unit)
        return Quantity(CONTEXT.divide(self.value, _scalar(other)), self.unit)

    def __add__(self, other: Quantity) -> Quantity:
        return Quantity(CONTEXT.add(self.value, self._aligned(other)), self.unit)

    def __sub__(self, other: Quantity) -> Quantity:
        return Quantity(CONTEXT.subtract(self.value, self._aligned(other)), self.unit)

    # --- comparison -------------------------------------------------------------------------

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Quantity):
            return NotImplemented
        if not self.unit.is_compatible(other.unit):
            return False
        return self.value == self._aligned(other)

    def __lt__(self, other: Quantity) -> bool:
        return self.value < self._aligned(other)

    def __hash__(self) -> int:
        num, den = self.unit.scale
        base = CONTEXT.divide(CONTEXT.multiply(self.value, num), den).normalize(CONTEXT)
        return hash((base, tuple(sorted(self.unit.dimensions.items()))))

    def _aligned(self, other: Quantity) -> Decimal:
        if not isinstance(other, Quantity):
            raise TypeError(f"expected a Quantity, got {type(other).__name__}")
        if not self.unit.is_compatible(other.unit):
            raise IncompatibleUnitError(
                f"cannot compare or combine {self.unit.symbol} with {other.unit.symbol}"
            )
        return other.unit.convert(other.value, self.unit)

    # --- presentation -----------------------------------------------------------------------

    def plain(self) -> str:
        """The value as a plain decimal string without exponent and trailing zeros."""
        return format_decimal(self.value)

    def __str__(self) -> str:
        return f"{self.plain()} {self.unit.symbol}"

    def __repr__(self) -> str:
        return f"Quantity.of({self.plain()!r}, {self.unit.symbol!r})"


def format_decimal(value: Decimal) -> str:
    """A plain decimal string: no exponent, no trailing zeros, always a leading zero."""
    text = format(value.normalize(CONTEXT), "f")
    return "0" if text in {"-0", ""} else text


def _scalar(value: Decimal | int) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
        raise TypeError(f"a Quantity can only be scaled by a Decimal or int, not {value!r}")
    return Decimal(value)
