"""A small world of fictitious protocols, wired like a hospital container would wire it."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from memory import Directory, FixedClock, MemoryRepository
from support import (
    ADMIN,
    ADRENALINE_1MG,
    APPROVER,
    EDITOR,
    EDITOR_2,
    INSULIN_U100,
    SYRINGE_1ML,
    SYRINGE_2ML,
    TODAY,
    adrenaline_content,
    ampicillin_content,
    caffeine_content,
    q,
)

from doseframe.checks import CheckChain
from doseframe.findings import Severity
from doseframe.protocols import (
    CaseDirection,
    DeviceProfile,
    IndividualPreparationScheme,
    Limit,
    LimitTarget,
    Range,
    ReferenceCase,
    StandardConcentrationScheme,
    StockSolution,
    TwoStepPreparationScheme,
    VersionContent,
    WeightScope,
)
from doseframe.rounding import default_registry
from doseframe.units import unit
from doseframe.use_cases import (
    AvailabilityGate,
    CalculateRateUseCase,
    CalculateSingleDoseUseCase,
    CheckRunningPerfusorUseCase,
    MatchProtocolsUseCase,
    ProtocolOffice,
)

FALLBACK = "Paper table and the doctor on duty"
PUMP = DeviceProfile(
    "demo-pump",
    "Demo syringe pump 50 ml",
    step_size=q("0.01", "ml/h"),
    settable_range=Range(q("0.01", "ml/h"), q("999.99", "ml/h")),
    approved_range=Range(q("0.01", "ml/h"), q("200", "ml/h")),
    low_rate_warning_below=q("0.1", "ml/h"),
)


@dataclass
class World:
    repo: MemoryRepository
    clock: FixedClock
    office: ProtocolOffice
    match: MatchProtocolsUseCase
    calculate: CalculateRateUseCase
    single_dose: CalculateSingleDoseUseCase
    check: CheckRunningPerfusorUseCase
    chain: CheckChain
    adrenaline_low: str = ""
    adrenaline_high: str = ""
    individual: str = ""
    insulin: str = ""
    ampicillin: str = ""
    caffeine: str = ""

    def publish(self, medication_id: str, name: str, content: VersionContent) -> str:
        version = self.office.create_protocol(
            EDITOR.user_id, medication_id=medication_id, name=name, content=content
        )
        self.office.submit(EDITOR.user_id, version.id)
        self.office.approve(APPROVER.user_id, version.id, effective_from=self.clock.today())
        return version.id


def build_world(today: date = TODAY) -> World:
    repo = MemoryRepository()
    clock = FixedClock(today)
    users = Directory({a.user_id: a for a in (EDITOR, EDITOR_2, APPROVER, ADMIN)})
    registry = default_registry()
    chain = CheckChain()
    gate = AvailabilityGate(repo, clock, FALLBACK)
    world = World(
        repo=repo,
        clock=clock,
        office=ProtocolOffice(repo, users, clock, registry),
        match=MatchProtocolsUseCase(repo, clock),
        calculate=CalculateRateUseCase(repo, gate, registry, chain, clock),
        single_dose=CalculateSingleDoseUseCase(repo, gate, registry, chain, clock),
        check=CheckRunningPerfusorUseCase(repo, gate, chain, clock),
        chain=chain,
    )
    world.office.save_device_profile(EDITOR.user_id, PUMP)
    adrenaline = world.office.create_medication(
        EDITOR.user_id, name="Adrenalin", active_ingredient="Epinephrin"
    )
    world.adrenaline_low = world.publish(adrenaline.id, "Adrenalin < 10 kg", adrenaline_content())
    world.adrenaline_high = world.publish(adrenaline.id, "Adrenalin ≥ 10 kg", _adrenaline_high())
    example = world.office.create_medication(
        EDITOR.user_id, name="Example drug B", active_ingredient="fictitious"
    )
    world.individual = world.publish(example.id, "Example B, individual", _individual())
    insulin = world.office.create_medication(
        EDITOR.user_id, name="Insulin", active_ingredient="Insulin human"
    )
    world.insulin = world.publish(insulin.id, "Insulin, two-step", _insulin())
    world.office.save_device_profile(EDITOR.user_id, SYRINGE_2ML)
    world.office.save_device_profile(EDITOR.user_id, SYRINGE_1ML)
    ampicillin = world.office.create_medication(
        EDITOR.user_id, name="Ampicillin", active_ingredient="Ampicillin"
    )
    world.ampicillin = world.publish(ampicillin.id, "Ampicillin, divided", ampicillin_content())
    caffeine = world.office.create_medication(
        EDITOR.user_id, name="Coffeincitrat", active_ingredient="Coffeincitrat"
    )
    world.caffeine = world.publish(caffeine.id, "Coffeincitrat, divided", caffeine_content())
    return world


def medication_id(world: World, name: str) -> str:
    return next(m.id for m in world.repo.list_medications() if m.name == name)


def _adrenaline_high() -> VersionContent:
    return adrenaline_content(
        weight_scope=WeightScope(q("10", "kg"), q("150", "kg")),
        scheme=StandardConcentrationScheme(
            drug_amount=q("15", "mg"),
            final_volume=q("50", "ml"),
            diluent="G 5 %",
            stock_solutions=(ADRENALINE_1MG,),
            concentration_unit=unit("µg/ml"),
        ),
        reference_cases=(
            ReferenceCase(
                CaseDirection.DOSE_TO_RATE, q("20", "kg"), q("0.05", "µg/kg/min"), q("0.2", "ml/h")
            ),
            ReferenceCase(
                CaseDirection.DOSE_TO_RATE,
                q("10.0", "kg"),
                q("0.05", "µg/kg/min"),
                q("0.1", "ml/h"),
            ),
        ),
    )


def _individual() -> VersionContent:
    return VersionContent(
        weight_scope=WeightScope(q("0.3", "kg"), q("150", "kg")),
        dose_unit=unit("µg/kg/min"),
        scheme=IndividualPreparationScheme(
            preparation_factor=q("0.3", "mg/kg"),
            final_volume=q("50", "ml"),
            diluent="NaCl 0.9 %",
            stock_solutions=(StockSolution("Example drug 1 mg/ml", q("1", "mg/ml")),),
            concentration_unit=unit("µg/ml"),
            reference_rate=q("1", "ml/h"),
        ),
        reference_cases=(
            ReferenceCase(
                CaseDirection.RATE_TO_DOSE, q("3", "kg"), q("1", "ml/h"), q("0.1", "µg/kg/min")
            ),
        ),
        limits=(
            Limit(
                LimitTarget.DOSE,
                Severity.WARN,
                "fictitious",
                lower=q("0.05", "µg/kg/min"),
                upper=q("0.5", "µg/kg/min"),
            ),
            Limit(LimitTarget.DOSE, Severity.BLOCK, "fictitious", upper=q("1", "µg/kg/min")),
        ),
        review_due=date(2027, 10, 1),
        device_profile_id="demo-pump",
        fictitious=True,
    )


def _insulin() -> VersionContent:
    return VersionContent(
        weight_scope=WeightScope(q("0.3", "kg"), q("150", "kg")),
        dose_unit=unit("IU/kg/h"),
        scheme=TwoStepPreparationScheme(
            stock_solutions=(INSULIN_U100,),
            dilution_product_volume=q("1", "ml"),
            dilution_diluent_volume=q("9", "ml"),
            intermediate_diluent="Aqua",
            preparation_factor=q("5", "IU/kg"),
            final_volume=q("50", "ml"),
            diluent="NaCl 0.9 %",
            shelf_life_note="Stock solution 24 h in the fridge (fictitious)",
            reference_rate=q("1", "ml/h"),
        ),
        reference_cases=(
            ReferenceCase(
                CaseDirection.RATE_TO_DOSE, q("3", "kg"), q("1", "ml/h"), q("0.1", "IU/kg/h")
            ),
        ),
        limits=(
            Limit(
                LimitTarget.DOSE,
                Severity.WARN,
                "fictitious",
                lower=q("0.01", "IU/kg/h"),
                upper=q("0.1", "IU/kg/h"),
            ),
            Limit(LimitTarget.DOSE, Severity.BLOCK, "fictitious", upper=q("0.2", "IU/kg/h")),
        ),
        review_due=date(2027, 10, 1),
        device_profile_id="demo-pump",
        fictitious=True,
    )
