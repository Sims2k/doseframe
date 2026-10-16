"""Values with explicit units: `Quantity`, `Unit`, the unit catalog, and unit errors."""

from __future__ import annotations

from doseframe.units.catalog import (
    Role,
    is_absolute_dose,
    is_allowed,
    is_weight_based_dose,
    parse_unit,
    require_role,
    unit,
)
from doseframe.units.decimal_context import CONTEXT
from doseframe.units.errors import (
    DoseframeError,
    IncompatibleUnitError,
    UnitError,
    UnitRoleError,
    UnknownUnitError,
)
from doseframe.units.options import UnitOptions, dose_unit_options, result_units
from doseframe.units.quantity import Quantity, format_decimal
from doseframe.units.unit import DIMENSIONLESS, Atom, Dimension, Unit

__all__ = [
    "CONTEXT",
    "DIMENSIONLESS",
    "Atom",
    "Dimension",
    "DoseframeError",
    "IncompatibleUnitError",
    "Quantity",
    "Role",
    "Unit",
    "UnitError",
    "UnitOptions",
    "UnitRoleError",
    "UnknownUnitError",
    "dose_unit_options",
    "format_decimal",
    "is_absolute_dose",
    "is_allowed",
    "is_weight_based_dose",
    "parse_unit",
    "require_role",
    "result_units",
    "unit",
]
