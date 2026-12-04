"""Hot-spot 3: preparation schemes (Factory Method), stock solutions, and the preparation.

A scheme holds the approved preparation data of one protocol version. It knows which formula
belongs to it (`create_calculation`, the factory method; `create_strategy` is its deprecated
0.2.0 name), how the syringe is drawn up for a weight (`prepare`), and whether its own data
is complete and consistent (`validate`).

"ad 50 ml" means: fill up *to* a final volume of 50 ml, not 50 ml plus the drug.
"""

from __future__ import annotations

import warnings
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum
from typing import ClassVar

from doseframe.calculation import (
    CalculationStrategy,
    DividedDailyDoseStrategy,
    IndividualPreparationStrategy,
    SingleDoseStrategy,
    StandardConcentrationStrategy,
    StructuralError,
    TwoStepPreparationStrategy,
)
from doseframe.calculation.relation import require_positive
from doseframe.findings import UNIT_ROLE, Finding, Severity
from doseframe.units import Quantity, Role, Unit, UnitError, is_allowed


@dataclass(frozen=True, slots=True)
class StockSolution:
    """An approved product or solution the drug is drawn from, such as "Suprarenin 1 mg/ml".

    Several strengths of one drug exist (Midazolam 1 or 5 mg/ml, insulin U40 or U100); the chosen
    one stays visible in every result, and the withdrawal volume follows from it.
    """

    label: str
    strength: Quantity


class Workflow(StrEnum):
    """The clinical workflow a scheme belongs to; a use case refuses a scheme of another one."""

    INFUSION = "infusion"
    SINGLE_DOSE = "single_dose"


class StepKind(StrEnum):
    DRAW = "draw"  # draw a volume of a solution into the syringe
    FILL_UP = "fill_up"  # fill up with diluent to the final volume
    DILUTE = "dilute"  # prepare an intermediate stock solution


@dataclass(frozen=True, slots=True)
class PreparationStep:
    kind: StepKind
    substance: str
    volume: Quantity
    amount: Quantity | None = None
    total_volume: Quantity | None = None
    concentration: Quantity | None = None


@dataclass(frozen=True, slots=True)
class Preparation:
    """How one syringe is drawn up, with every value carrying its unit."""

    stock: StockSolution
    drug_amount: Quantity
    final_volume: Quantity
    final_concentration: Quantity
    steps: tuple[PreparationStep, ...]
    intermediate_concentration: Quantity | None = None
    shelf_life_note: str | None = None

    @property
    def drawn_volume(self) -> Quantity:
        """The volume of drug solution in the syringe (everything except the fill-up)."""
        draws = [s.volume for s in self.steps if s.kind is StepKind.DRAW]
        total = draws[0]
        for volume in draws[1:]:
            total = total + volume
        return total


@dataclass(frozen=True, slots=True)
class DosePreparation:
    """How one dose is drawn up from a made-up product, such as 110 mg from 100 mg/ml = 1.1 ml."""

    stock: StockSolution
    amount: Quantity
    volume: Quantity
    steps: tuple[PreparationStep, ...]
    diluent: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class PreparationScheme(ABC):
    """Abstract base of all preparation schemes. Subclasses declare their own fields."""

    key: ClassVar[str]
    workflow: ClassVar[Workflow]

    diluent: str
    stock_solutions: tuple[StockSolution, ...]
    concentration_unit: Unit | None = None
    """The approved unit for showing the final concentration, such as µg/ml for 1.5 mg in 50 ml."""

    def __init_subclass__(cls, **kwargs: object) -> None:
        """Keep 0.2.0 plug-ins working: a subclass that still defines only `create_strategy`.

        Its method becomes the factory method `create_calculation`, with a DeprecationWarning.
        Idempotent, because `@dataclass(slots=True)` builds the class a second time.
        """
        super(PreparationScheme, cls).__init_subclass__(**kwargs)
        legacy = cls.__dict__.get("create_strategy")
        if legacy is not None and "create_calculation" not in cls.__dict__:
            warnings.warn(
                f"{cls.__name__}: define create_calculation(); "
                "create_strategy() is deprecated since 0.2.1",
                DeprecationWarning,
                stacklevel=2,
            )
            cls.create_calculation = legacy  # type: ignore[attr-defined]

    def create_strategy(self) -> object:
        """Deprecated name of the factory method; use `create_calculation()`."""
        warnings.warn(
            "create_strategy() is deprecated since 0.2.1; call create_calculation()",
            DeprecationWarning,
            stacklevel=2,
        )
        # The first real factory method in the MRO: a 0.2.0 plug-in's create_strategy() is aliased
        # as create_calculation, and may itself call super().create_strategy() (no recursion).
        for klass in type(self).__mro__:
            method = klass.__dict__.get("create_calculation")
            if method is not None and method is not klass.__dict__.get("create_strategy"):
                return method(self)
        raise NotImplementedError(f"{type(self).__name__} defines no create_calculation()")

    def validate(self) -> list[Finding]:
        """Findings about the scheme's own data. A BLOCK here prevents approval (guard G1).

        Subclasses call this as `PreparationScheme.validate(self)`: a zero-argument `super()`
        fails inside slotted dataclasses on early Python 3.13 patch releases.
        """
        findings: list[Finding] = []
        if not self.diluent.strip():
            findings.append(_missing("diluent"))
        if not self.stock_solutions:
            findings.append(_missing("stock_solutions"))
        if self.concentration_unit is not None and not is_allowed(
            self.concentration_unit, Role.CONCENTRATION
        ):
            findings.append(
                Finding(
                    UNIT_ROLE,
                    Severity.BLOCK,
                    f"{self.concentration_unit.symbol} is not a concentration unit",
                    {"field": "concentration_unit", "unit": self.concentration_unit.symbol},
                )
            )
        labels = [s.label for s in self.stock_solutions]
        if len(set(labels)) != len(labels):
            findings.append(
                Finding("duplicate_stock", Severity.BLOCK, "stock solution labels must be unique")
            )
        for stock in self.stock_solutions:
            if not stock.label.strip():
                findings.append(_missing("stock_solutions.label"))
            findings += _check_quantity(stock.strength, Role.CONCENTRATION, "stock.strength")
        return findings

    def named_strength(self) -> Quantity | None:
        """The strength the standard protocol name shows (V3-12); None if the scheme has none."""
        return None

    def named_carrier(self) -> str | None:
        """The carrier the standard name shows: the fill-up solution of the syringe."""
        return self.diluent.strip() or None

    names_syringe: ClassVar[bool] = False
    """Whether the standard name shows the syringe instead of the carrier (single doses)."""

    def stock(self, label: str) -> StockSolution:
        """The approved stock solution with this label."""
        for stock in self.stock_solutions:
            if stock.label == label:
                return stock
        raise StructuralError("unknown_stock", f"{label!r} is not an approved stock solution")

    def shown(self, concentration: Quantity) -> Quantity:
        """A concentration in the approved display unit, or in drug unit per ml."""
        if self.concentration_unit is not None:
            return concentration.to(self.concentration_unit)
        return concentration.to(f"{concentration.unit.terms[0][0].symbol}/ml")

    def _require_known(self, stock: StockSolution) -> None:
        if stock not in self.stock_solutions:
            raise StructuralError(
                "unknown_stock", f"{stock.label!r} is not an approved stock solution"
            )


@dataclass(frozen=True, slots=True, kw_only=True)
class InfusionScheme(PreparationScheme):
    """A syringe for a perfusor, filled up to a final volume; its strategy gives a pump rate."""

    workflow: ClassVar[Workflow] = Workflow.INFUSION

    final_volume: Quantity

    @abstractmethod
    def create_calculation(self) -> CalculationStrategy:
        """Factory method: the calculation strategy that belongs to this scheme."""

    @abstractmethod
    def prepare(self, weight: Quantity, stock: StockSolution) -> Preparation:
        """How the syringe is drawn up for this weight, from the chosen stock solution."""

    def validate(self) -> list[Finding]:
        return _check_quantity(self.final_volume, Role.VOLUME, "final_volume") + (
            PreparationScheme.validate(self)  # not super(): see PreparationScheme.validate
        )

    def reference_dose(self) -> Quantity | None:
        """The dose per kg at the reference rate, for schemes that have one."""
        return None

    def _per_kg_strength(self, factor: Quantity) -> Quantity:
        """A per-kg amount made up to the final volume, e.g. 5 IU/kg ad 50 ml = 0.1 IU/kg/ml."""
        per_kg = factor / self.final_volume
        if self.concentration_unit is None:
            return per_kg
        amount = self.concentration_unit.terms[0][0].symbol
        try:
            return per_kg.to(f"{amount}/kg/ml")
        except UnitError:
            return per_kg

    def implied_preparation_weight(self, drug_amount: Quantity) -> Quantity | None:
        """The weight a syringe with this drug amount was prepared for, if the amount scales.

        For a standard concentration the amount does not depend on weight, so there is none.
        """
        return None


@dataclass(frozen=True, slots=True, kw_only=True)
class StandardConcentrationScheme(InfusionScheme):
    """A fixed drug amount made up to the final volume: the same syringe for every patient."""

    key: ClassVar[str] = "standard_concentration"

    drug_amount: Quantity

    @property
    def final_concentration(self) -> Quantity:
        return self.shown(self.drug_amount / self.final_volume)

    def named_strength(self) -> Quantity | None:
        return self.final_concentration

    def create_calculation(self) -> CalculationStrategy:
        return StandardConcentrationStrategy(self.final_concentration)

    def prepare(self, weight: Quantity, stock: StockSolution) -> Preparation:
        _require_weight(weight)
        self._require_known(stock)
        return _single_step(self, stock, self.drug_amount, self.final_concentration)

    def validate(self) -> list[Finding]:
        findings = InfusionScheme.validate(self)  # not super(): see PreparationScheme.validate
        findings += _check_quantity(self.drug_amount, Role.DRUG_AMOUNT, "drug_amount")
        if findings:
            return findings
        for stock in self.stock_solutions:
            findings += _check_draw(self.drug_amount, stock, self.final_volume)
        return findings


@dataclass(frozen=True, slots=True, kw_only=True)
class IndividualPreparationScheme(InfusionScheme):
    """A drug amount per kg of body weight made up to the final volume.

    With the same factor and final volume, the reference rate (often 1 ml/h) gives the same dose
    per kg for every weight. The factor is stored; the reference dose is derived from it, so the
    two can never contradict each other (IN-03).
    """

    key: ClassVar[str] = "individual_preparation"

    preparation_factor: Quantity
    reference_rate: Quantity | None = None

    def named_strength(self) -> Quantity | None:
        return self._per_kg_strength(self.preparation_factor)

    def create_calculation(self) -> CalculationStrategy:
        return IndividualPreparationStrategy(self.preparation_factor, self.final_volume)

    def prepare(self, weight: Quantity, stock: StockSolution) -> Preparation:
        _require_weight(weight)
        self._require_known(stock)
        amount = self.preparation_factor * weight
        return _single_step(self, stock, amount, amount / self.final_volume)

    def reference_dose(self) -> Quantity | None:
        """The dose per kg delivered at the reference rate, the same for every weight."""
        if self.reference_rate is None:
            return None
        return self.preparation_factor * self.reference_rate / self.final_volume

    def implied_preparation_weight(self, drug_amount: Quantity) -> Quantity | None:
        return (drug_amount / self.preparation_factor).to("kg")

    def validate(self) -> list[Finding]:
        findings = InfusionScheme.validate(self)  # not super(): see PreparationScheme.validate
        findings += _check_quantity(
            self.preparation_factor, Role.PREPARATION_FACTOR, "preparation_factor"
        )
        if self.reference_rate is not None:
            findings += _check_quantity(self.reference_rate, Role.RATE, "reference_rate")
        if findings:
            return findings
        for stock in self.stock_solutions:
            findings += _check_amount_matches(self.preparation_factor, stock)
        return findings


@dataclass(frozen=True, slots=True, kw_only=True)
class TwoStepPreparationScheme(InfusionScheme):
    """A stock solution is diluted first, then a per-kg amount of it is made up to the final volume.

    Step 1: `dilution_product_volume` of the product + `dilution_diluent_volume` of
    `intermediate_diluent` gives the intermediate solution (for example U100 insulin 1 ml + 9 ml
    = 10 IU/ml). Step 2: `preparation_factor` × weight is drawn from the intermediate solution and
    filled up to the final volume. The shelf life is approved display text only.
    """

    key: ClassVar[str] = "two_step_preparation"

    dilution_product_volume: Quantity
    dilution_diluent_volume: Quantity
    intermediate_diluent: str
    preparation_factor: Quantity
    shelf_life_note: str = ""
    reference_rate: Quantity | None = None

    def named_strength(self) -> Quantity | None:
        return self._per_kg_strength(self.preparation_factor)

    def intermediate_concentration(self, stock: StockSolution) -> Quantity:
        total = self.dilution_product_volume + self.dilution_diluent_volume
        return stock.strength * self.dilution_product_volume / total

    def create_calculation(self) -> CalculationStrategy:
        return TwoStepPreparationStrategy(
            self.preparation_factor,
            self.final_volume,
            self.intermediate_concentration(self.stock_solutions[0]),
        )

    def prepare(self, weight: Quantity, stock: StockSolution) -> Preparation:
        _require_weight(weight)
        self._require_known(stock)
        intermediate = self.intermediate_concentration(stock)
        intermediate_volume = self.dilution_product_volume + self.dilution_diluent_volume
        amount = self.preparation_factor * weight
        draw = amount / intermediate
        _require_fits(draw, self.final_volume)
        dilution = PreparationStep(
            StepKind.DILUTE,
            stock.label,
            self.dilution_product_volume,
            amount=stock.strength * self.dilution_product_volume,
            total_volume=intermediate_volume,
            concentration=intermediate,
        )
        diluent_step = PreparationStep(
            StepKind.DILUTE, self.intermediate_diluent, self.dilution_diluent_volume
        )
        return Preparation(
            stock=stock,
            drug_amount=amount,
            final_volume=self.final_volume,
            final_concentration=self.shown(amount / self.final_volume),
            steps=(
                dilution,
                diluent_step,
                PreparationStep(StepKind.DRAW, "intermediate", draw, amount=amount),
                PreparationStep(
                    StepKind.FILL_UP,
                    self.diluent,
                    self.final_volume - draw,
                    total_volume=self.final_volume,
                ),
            ),
            intermediate_concentration=intermediate,
            shelf_life_note=self.shelf_life_note or None,
        )

    def reference_dose(self) -> Quantity | None:
        if self.reference_rate is None:
            return None
        return self.preparation_factor * self.reference_rate / self.final_volume

    def implied_preparation_weight(self, drug_amount: Quantity) -> Quantity | None:
        return (drug_amount / self.preparation_factor).to("kg")

    def validate(self) -> list[Finding]:
        findings = InfusionScheme.validate(self)  # not super(): see PreparationScheme.validate
        findings += _check_quantity(
            self.dilution_product_volume, Role.VOLUME, "dilution_product_volume"
        )
        findings += _check_quantity(
            self.dilution_diluent_volume, Role.VOLUME, "dilution_diluent_volume"
        )
        findings += _check_quantity(
            self.preparation_factor, Role.PREPARATION_FACTOR, "preparation_factor"
        )
        if self.reference_rate is not None:
            findings += _check_quantity(self.reference_rate, Role.RATE, "reference_rate")
        if not self.intermediate_diluent.strip():
            findings.append(_missing("intermediate_diluent"))
        if findings:
            return findings
        if len(self.stock_solutions) != 1:
            findings.append(
                Finding(
                    "two_step_single_stock",
                    Severity.BLOCK,
                    "a two-step preparation names exactly one product for its stock solution",
                )
            )
        for stock in self.stock_solutions:
            findings += _check_amount_matches(self.preparation_factor, stock)
        return findings


@dataclass(frozen=True, slots=True, kw_only=True)
class SingleDoseScheme(PreparationScheme):
    """A divided daily dose drawn neat from a made-up product (for example 100 mg/ml).

    `diluent` names the solvent the product is made up with; the dose itself is not diluted.
    """

    key: ClassVar[str] = "single_dose"
    workflow: ClassVar[Workflow] = Workflow.SINGLE_DOSE
    names_syringe: ClassVar[bool] = True

    def named_strength(self) -> Quantity | None:
        """The product's strength when every approved product has the same one."""
        strengths = {s.strength for s in self.stock_solutions}
        return next(iter(strengths)) if len(strengths) == 1 else None

    def named_carrier(self) -> str | None:
        return None  # the solvent makes up the product; the dose itself is not diluted

    doses_per_day: int

    def create_calculation(self) -> SingleDoseStrategy:
        return DividedDailyDoseStrategy(self.doses_per_day)

    def prepare_dose(self, amount: Quantity, stock: StockSolution) -> DosePreparation:
        self._require_known(stock)
        require_positive(amount, Role.DRUG_AMOUNT, "amount")
        mismatch = _check_amount_matches(amount, stock)
        if mismatch:
            raise StructuralError("stock_does_not_match", mismatch[0].message)
        volume = (amount / stock.strength).to("ml")
        step = PreparationStep(StepKind.DRAW, stock.label, volume, amount=amount)
        return DosePreparation(stock, amount, volume, (step,), self.diluent)

    def validate(self) -> list[Finding]:
        findings = PreparationScheme.validate(self)  # not super(): see PreparationScheme.validate
        if type(self.doses_per_day) is not int or self.doses_per_day < 1:
            findings.append(
                Finding(
                    "not_positive",
                    Severity.BLOCK,
                    "doses_per_day must be a positive integer",
                    {"field": "doses_per_day"},
                )
            )
        return findings


# --- helpers --------------------------------------------------------------------------------


def _single_step(
    scheme: InfusionScheme, stock: StockSolution, amount: Quantity, concentration: Quantity
) -> Preparation:
    try:
        draw = amount / stock.strength
        volume = draw.to("ml")
    except UnitError as exc:
        raise StructuralError(
            "stock_does_not_match", f"{stock.strength} does not fit a drug amount of {amount}"
        ) from exc
    _require_fits(volume, scheme.final_volume)
    steps = [PreparationStep(StepKind.DRAW, stock.label, volume, amount=amount)]
    fill = scheme.final_volume - volume
    if fill.is_positive():
        steps.append(
            PreparationStep(
                StepKind.FILL_UP, scheme.diluent, fill, total_volume=scheme.final_volume
            )
        )
    return Preparation(
        stock=stock,
        drug_amount=amount,
        final_volume=scheme.final_volume,
        final_concentration=scheme.shown(concentration),
        steps=tuple(steps),
    )


def _require_weight(weight: Quantity) -> None:
    if not is_allowed(weight.unit, Role.WEIGHT):
        raise StructuralError(UNIT_ROLE, f"{weight.unit.symbol} is not a weight")
    if not weight.is_positive():
        raise StructuralError("not_positive", f"weight must be greater than zero, got {weight}")


def _require_fits(drawn: Quantity, final_volume: Quantity) -> None:
    """Drawing more than the final volume is impossible; drawing exactly all of it is "pur"."""
    if drawn > final_volume:
        raise StructuralError(
            "overdraw", f"drawn volume {drawn} is larger than the final volume {final_volume}"
        )


def _check_quantity(q: Quantity, role: Role, name: str) -> list[Finding]:
    if not is_allowed(q.unit, role):
        return [
            Finding(
                UNIT_ROLE,
                Severity.BLOCK,
                f"{name}: {q.unit.symbol} is not allowed as {role.value}",
                {"field": name, "unit": q.unit.symbol},
            )
        ]
    if not q.is_positive():
        return [
            Finding(
                "not_positive",
                Severity.BLOCK,
                f"{name} must be greater than zero",
                {"field": name, "value": str(q)},
            )
        ]
    return []


def _check_draw(amount: Quantity, stock: StockSolution, final_volume: Quantity) -> list[Finding]:
    found = _check_amount_matches(amount, stock)
    if found:
        return found
    drawn = (amount / stock.strength).to("ml")
    if drawn > final_volume:
        return [
            Finding(
                "overdraw",
                Severity.BLOCK,
                f"{stock.label}: drawn volume {drawn} is larger than the final volume",
                {"stock": stock.label, "drawn": str(drawn), "final_volume": str(final_volume)},
            )
        ]
    return []


def _check_amount_matches(amount: Quantity, stock: StockSolution) -> list[Finding]:
    """The stock's drug unit must fit the drug amount: IU never with mg (AT-03)."""
    amount_dimension = amount.unit.terms[0][0].dimension
    stock_dimension = stock.strength.unit.terms[0][0].dimension
    if amount_dimension is stock_dimension:
        return []
    return [
        Finding(
            "stock_does_not_match",
            Severity.BLOCK,
            f"{stock.label} ({stock.strength.unit.symbol}) does not fit {amount.unit.symbol}",
            {"stock": stock.label},
        )
    ]


def _missing(name: str) -> Finding:
    return Finding("missing_field", Severity.BLOCK, f"{name} is required", {"field": name})


class SchemeRegistry:
    """Maps a scheme's `key` to its class, so stored protocol data can name its scheme.

    A hospital that brings its own scheme registers it here; no code branches on the kind.
    """

    def __init__(self) -> None:
        self._schemes: dict[str, type[PreparationScheme]] = {}

    def register(self, scheme: type[PreparationScheme]) -> None:
        if scheme.key in self._schemes:
            raise ValueError(f"scheme {scheme.key!r} is already registered")
        self._schemes[scheme.key] = scheme

    def get(self, key: str) -> type[PreparationScheme]:
        try:
            return self._schemes[key]
        except KeyError:
            raise StructuralError("unknown_scheme", f"no preparation scheme {key!r}") from None

    def keys(self) -> frozenset[str]:
        return frozenset(self._schemes)


def default_schemes() -> SchemeRegistry:
    """The schemes shipped with the framework."""
    registry = SchemeRegistry()
    for scheme in (
        StandardConcentrationScheme,
        IndividualPreparationScheme,
        TwoStepPreparationScheme,
        SingleDoseScheme,
    ):
        registry.register(scheme)
    return registry
