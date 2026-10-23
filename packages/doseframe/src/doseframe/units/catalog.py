"""The closed catalog of unit symbols, the parser, and the units allowed for each role.

Units are only ever parsed from this catalog, never from free text. `kg` always means the
patient's body mass; drug amounts are never written in kilograms.
"""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal
from enum import StrEnum
from types import MappingProxyType

from doseframe.units.errors import UnitRoleError, UnknownUnitError
from doseframe.units.unit import Atom, Dimension, Unit

NG = Atom("ng", Dimension.DRUG_MASS, Decimal("1E-9"))
UG = Atom("µg", Dimension.DRUG_MASS, Decimal("1E-6"))
MG = Atom("mg", Dimension.DRUG_MASS, Decimal("1E-3"))
G = Atom("g", Dimension.DRUG_MASS, Decimal(1))
IU = Atom("IU", Dimension.DRUG_ACTIVITY, Decimal(1))
ML = Atom("ml", Dimension.VOLUME, Decimal(1))
KG = Atom("kg", Dimension.BODY_MASS, Decimal(1))
G_BODY = Atom("g", Dimension.BODY_MASS, Decimal("1E-3"))
"""Body mass in grams, for the weight field only (760 g). Drug grams stay `G`."""
MIN = Atom("min", Dimension.TIME, Decimal(1))
H = Atom("h", Dimension.TIME, Decimal(60))
D = Atom("d", Dimension.TIME, Decimal(1440))

_ATOMS: MappingProxyType[str, Atom] = MappingProxyType(
    {
        "ng": NG,
        "µg": UG,
        "μg": UG,  # Greek small letter mu, which keyboards produce as often as the micro sign
        "ug": UG,
        "mcg": UG,
        "mg": MG,
        "g": G,
        "IU": IU,
        "IE": IU,
        "I.E.": IU,
        "ml": ML,
        "mL": ML,
        "kg": KG,
        "min": MIN,
        "h": H,
        "d": D,
        "Tag": D,
    }
)

DRUG_AMOUNT_ATOMS = frozenset({NG, UG, MG, G, IU})
DOSE_AMOUNT_ATOMS = frozenset({NG, UG, MG, IU})
FACTOR_AMOUNT_ATOMS = frozenset({UG, MG, IU})
TIME_ATOMS = frozenset({MIN, H, D})

_WEIGHT_ATOMS: MappingProxyType[str, Atom] = MappingProxyType({"kg": KG, "g": G_BODY})


def parse_unit(text: str, role: Role | None = None) -> Unit:
    """Parse a symbol such as ``µg/kg/min``. Every atom after a slash divides.

    With `Role.WEIGHT` the symbol is a body mass: "g" means body grams, not drug grams.
    """
    if role is Role.WEIGHT:
        atom = _WEIGHT_ATOMS.get(text.strip())
        if atom is None:
            raise UnknownUnitError(f"{text!r} is not a weight unit")
        return Unit(((atom, 1),))
    parts = [part.strip() for part in text.strip().split("/")]
    if not parts or any(not part for part in parts):
        raise UnknownUnitError(f"not a unit: {text!r}")
    atoms: list[Atom] = []
    for part in parts:
        atom = _ATOMS.get(part)
        if atom is None:
            raise UnknownUnitError(f"unknown unit symbol {part!r} in {text!r}")
        atoms.append(atom)
    seen = {atom.dimension for atom in atoms}
    if len(seen) != len(atoms):
        raise UnknownUnitError(f"a dimension appears twice in {text!r}")
    head, *rest = atoms
    return Unit(((head, 1), *((atom, -1) for atom in rest)))


def unit(text: str) -> Unit:
    """Shorthand for `parse_unit`, for code and tests that name a unit literally."""
    return parse_unit(text)


class Role(StrEnum):
    """The part a value plays in a calculation. Each role allows a fixed set of units."""

    WEIGHT = "weight"
    DOSE = "dose"
    CONCENTRATION = "concentration"
    PREPARATION_FACTOR = "preparation_factor"
    DRUG_AMOUNT = "drug_amount"
    VOLUME = "volume"
    RATE = "rate"
    DURATION = "duration"


def is_allowed(u: Unit, role: Role) -> bool:
    return _ROLE_RULES[role](u)


def is_weight_based_dose(u: Unit) -> bool:
    terms = u.terms
    return (
        len(terms) == 3
        and terms[0][0] in DOSE_AMOUNT_ATOMS
        and terms[0][1] == 1
        and terms[1] == (KG, -1)
        and terms[2][0] in TIME_ATOMS
        and terms[2][1] == -1
    )


def is_absolute_dose(u: Unit) -> bool:
    terms = u.terms
    return (
        len(terms) == 2
        and terms[0][0] in DOSE_AMOUNT_ATOMS
        and terms[0][1] == 1
        and terms[1][0] in TIME_ATOMS
        and terms[1][1] == -1
    )


_ROLE_RULES: MappingProxyType[Role, Callable[[Unit], bool]] = MappingProxyType(
    {
        Role.WEIGHT: lambda u: u.terms in (((KG, 1),), ((G_BODY, 1),)),
        Role.DURATION: lambda u: u.terms in (((MIN, 1),), ((H, 1),)),
        Role.VOLUME: lambda u: u.terms == ((ML, 1),),
        Role.RATE: lambda u: u.terms == ((ML, 1), (H, -1)),
        Role.DRUG_AMOUNT: lambda u: (
            len(u.terms) == 1 and u.terms[0][1] == 1 and u.terms[0][0] in DRUG_AMOUNT_ATOMS
        ),
        Role.CONCENTRATION: lambda u: _amount_per(u.terms, DOSE_AMOUNT_ATOMS, ML),
        Role.PREPARATION_FACTOR: lambda u: _amount_per(u.terms, FACTOR_AMOUNT_ATOMS, KG),
        Role.DOSE: lambda u: is_weight_based_dose(u) or is_absolute_dose(u),
    }
)


def require_role(u: Unit, role: Role) -> Unit:
    """Return the unit if it is allowed for the role, otherwise raise `UnitRoleError`."""
    if not is_allowed(u, role):
        raise UnitRoleError(f"{u.symbol} is not allowed as {role.value}")
    return u


def _amount_per(terms: tuple[tuple[Atom, int], ...], amounts: frozenset[Atom], per: Atom) -> bool:
    return len(terms) == 2 and terms[0][0] in amounts and terms[0][1] == 1 and terms[1] == (per, -1)
