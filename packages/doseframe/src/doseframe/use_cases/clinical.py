"""The clinical use cases: match protocols, calculate a new perfusor, check a running one.

Nothing here logs, stores or caches a weight, dose, rate or result (BE-03).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal
from typing import cast

from doseframe.calculation import (
    CalculationStrategy,
    Derivation,
    StructuralError,
    deviation_pct,
    estimate_infused,
    neighbouring_steps,
)
from doseframe.checks import CheckChain, CheckContext, CheckMode
from doseframe.findings import INCOMPATIBLE_UNIT, UNIT_ROLE, Finding, Severity
from doseframe.protocols import (
    DeviceProfile,
    InfusionScheme,
    Medication,
    ProtocolVersion,
    SingleDoseOutcome,
    SingleDoseScheme,
    SingleDoseSetup,
    StockSolution,
    VersionContent,
    Workflow,
    evaluate_single_dose,
    title_of,
    usual_range,
)
from doseframe.rounding import RoundingPolicyRegistry, UnknownRoundingPolicyError
from doseframe.units import (
    IncompatibleUnitError,
    Quantity,
    Role,
    Unit,
    UnitError,
    UnitRoleError,
    is_allowed,
    result_units,
    unit,
)
from doseframe.use_cases.gate import (
    AvailabilityGate,
    VersionUnusableError,
    activate,
    require_workflow,
)
from doseframe.use_cases.ports import Clock, ProtocolRepository
from doseframe.use_cases.results import (
    CalculationResult,
    ConcentrationSource,
    ProtocolMatch,
    ReverseCheckResult,
    SettingStep,
    SingleDoseResult,
    Unavailable,
    VersionRef,
)


def version_ref(repo: ProtocolRepository, version: ProtocolVersion, clock: Clock) -> VersionRef:
    protocol = repo.get_protocol(version.protocol_id)
    medication = repo.get_medication(protocol.medication_id)
    content = version.content
    device = device_of(repo, version)
    title = title_of(medication.name, content.scheme, content.weight_scope, device, protocol.name)
    return VersionRef(
        version_id=version.id,
        protocol_id=protocol.id,
        protocol_name=title.text(),
        medication_name=medication.name,
        number=version.number,
        scheme_kind=content.scheme.key,
        workflow=content.scheme.workflow,
        dose_unit=content.dose_unit,
        usual_dose_units=content.usual_dose_units,
        weight_scope=content.weight_scope,
        stock_solutions=content.scheme.stock_solutions,
        notes=content.notes,
        fictitious=content.fictitious,
        review_overdue=version.is_review_overdue(clock.today()),
        device_name=device.name if device else None,
        title=title,
    )


def device_of(repo: ProtocolRepository, version: ProtocolVersion) -> DeviceProfile | None:
    """The pump profile a version names, if any."""
    profile_id = version.content.device_profile_id
    return repo.get_device_profile(profile_id) if profile_id else None


def to_protocol_unit(dose: Quantity, expected: Unit) -> Quantity:
    """The dose in the protocol's unit (V2-02). A dose of another kind stays as typed, so the
    unit check blocks it and nothing is guessed."""
    return dose.to(expected) if dose.unit.is_compatible(expected) else dose


def views(value: Quantity | None, content: VersionContent) -> tuple[Quantity, ...]:
    """A result in the protocol's unit and in each usual unit; nothing else is offered."""
    if value is None:
        return ()
    return tuple(value.to(u) for u in result_units(content.dose_unit, content.usual_dose_units))


def problem(exc: Exception) -> Finding:
    """Turn an error from the calculation into a BLOCK finding the checks will report."""
    match exc:
        case StructuralError():
            return Finding(exc.code, Severity.BLOCK, str(exc))
        case UnitRoleError():
            return Finding(UNIT_ROLE, Severity.BLOCK, str(exc))
        case IncompatibleUnitError():
            return Finding(INCOMPATIBLE_UNIT, Severity.BLOCK, str(exc))
        case _:
            return Finding("invalid_input", Severity.BLOCK, str(exc))


class MatchProtocolsUseCase:
    """Published versions whose weight range contains the weight. It never chooses (ST-03)."""

    def __init__(self, repo: ProtocolRepository, clock: Clock) -> None:
        self._repo = repo
        self._clock = clock

    def medications_in_use(self) -> list[Medication]:
        """Medications with at least one published version, for the first screen."""
        result: list[Medication] = []
        with self._repo.transaction():
            for medication in self._repo.list_medications():
                protocols = self._repo.list_protocols(medication.id)
                if any(
                    v.is_usable()
                    for p in protocols
                    for v in activate(self._repo, p.id, self._clock)
                ):
                    result.append(medication)
        return sorted(result, key=lambda m: m.name)

    def execute(self, medication_id: str, weight: Quantity) -> list[ProtocolMatch]:
        if not is_allowed(weight.unit, Role.WEIGHT) or not weight.is_positive():
            return []
        matches: list[ProtocolMatch] = []
        with self._repo.transaction():
            for protocol in self._repo.list_protocols(medication_id):
                for version in activate(self._repo, protocol.id, self._clock):
                    content = version.content
                    if version.is_usable() and content.weight_scope.contains(weight):
                        matches.append(self._match(version, weight))
        return sorted(matches, key=lambda m: (m.version.protocol_name, m.version.number))

    def label_required(self, medication_id: str, weight: Quantity) -> bool:
        """True when published infusion protocols for this drug differ in concentration.

        All weight bands count: a running syringe may still hold a preparation from the band the
        patient has just left, so the protocol chosen today cannot tell which strength it is. A
        concentration that cannot be worked out counts as different (fail closed).
        """
        if not is_allowed(weight.unit, Role.WEIGHT) or not weight.is_positive():
            return False
        concentrations: list[Quantity | None] = []
        with self._repo.transaction():
            for protocol in self._repo.list_protocols(medication_id):
                for version in activate(self._repo, protocol.id, self._clock):
                    scheme = version.content.scheme
                    if not version.is_usable() or scheme.workflow is not Workflow.INFUSION:
                        continue
                    try:
                        strategy = cast(InfusionScheme, scheme).create_calculation()
                        concentrations.append(strategy.concentration_for(weight).value)
                    except (UnitError, StructuralError):
                        concentrations.append(None)
        if None in concentrations:
            return len(concentrations) > 1
        return any(c != concentrations[0] for c in concentrations[1:])

    def _match(self, version: ProtocolVersion, weight: Quantity) -> ProtocolMatch:
        ref = version_ref(self._repo, version, self._clock)
        if version.content.scheme.workflow is not Workflow.INFUSION:
            return ProtocolMatch(ref, None, None)  # a single dose has no syringe concentration
        scheme = cast(InfusionScheme, version.content.scheme)
        try:
            concentration: Quantity | None = scheme.shown(
                scheme.create_calculation().concentration_for(weight).value
            )
        except (UnitError, StructuralError):
            concentration = None
        reference = scheme.reference_dose()
        if reference is not None and reference.unit.is_compatible(version.content.dose_unit):
            reference = reference.to(version.content.dose_unit)
        return ProtocolMatch(ref, concentration, reference)


@dataclass(frozen=True, slots=True)
class CalculationRequest:
    version_id: str
    weight: Quantity
    dose: Quantity
    stock_label: str | None = None
    setting: Quantity | None = None


class CalculateRateUseCase:
    """Facade: the one call that runs a calculation on a confirmed protocol version.

    Order: availability gate, preparation, exact rate, rounding rule, dose at the setting,
    deviation, check chain. It does no arithmetic itself.
    """

    def __init__(
        self,
        repo: ProtocolRepository,
        gate: AvailabilityGate,
        registry: RoundingPolicyRegistry,
        chain: CheckChain,
        clock: Clock,
    ) -> None:
        self._repo = repo
        self._gate = gate
        self._registry = registry
        self._chain = chain
        self._clock = clock

    def execute(self, request: CalculationRequest) -> CalculationResult | Unavailable:
        try:
            version = self._gate.ensure_usable(request.version_id)
        except VersionUnusableError as exc:
            return exc.unavailable
        wrong = require_workflow(version, Workflow.INFUSION, self._gate.fallback_note)
        if wrong:
            return wrong
        content = version.content
        scheme = cast(InfusionScheme, content.scheme)
        problems: list[Finding] = []
        weight, entered = request.weight, request.dose
        dose = to_protocol_unit(entered, content.dose_unit)

        stock = _choose_stock(scheme.stock_solutions, request.stock_label, problems)
        preparation = None
        if stock is not None:
            try:
                preparation = scheme.prepare(weight, stock)
            except (StructuralError, UnitError) as exc:
                problems.append(problem(exc))

        strategy = scheme.create_calculation()
        concentration = exact = None
        if dose.unit == content.dose_unit:  # another kind: UnitCheck blocks
            try:
                concentration = strategy.concentration_for(weight)
                exact = strategy.dose_to_rate(dose, weight)
            except (StructuralError, UnitError) as exc:
                problems.append(problem(exc))

        device = device_of(self._repo, version)
        suggested = None
        if exact is not None:
            try:
                policy = self._registry.get(content.rounding_policy_key)
                suggested = policy.round(exact.value, device)
            except UnknownRoundingPolicyError as exc:
                problems.append(Finding("unknown_rounding_policy", Severity.BLOCK, str(exc)))

        dose_at_setting: Derivation | None = None
        deviation: Decimal | None = None
        if request.setting is not None and exact is not None:
            try:
                dose_at_setting = strategy.rate_to_dose(request.setting, weight, content.dose_unit)
                deviation = deviation_pct(dose_at_setting.value, dose)
            except (StructuralError, UnitError) as exc:
                problems.append(problem(exc))

        ctx = CheckContext(
            mode=CheckMode.CALCULATION,
            today=self._clock.today(),
            expected_dose_unit=content.dose_unit,
            weight_scope=content.weight_scope,
            weight=weight,
            dose=dose,
            rate=exact.value if exact else None,
            setting=request.setting if dose_at_setting else None,
            delivered_dose=dose_at_setting.value if dose_at_setting else None,
            withdrawal_volume=preparation.drawn_volume if preparation else None,
            limits=content.limits,
            device=device,
            review_due=content.review_due,
            problems=tuple(problems),
        )
        suggested, suggested_dose, suggested_deviation, findings = self._check_suggestion(
            ctx, suggested, strategy
        )
        if ctx.setting is not None:
            # A typed setting is what the pump will run, so it passes the same checks as a
            # pump-step button: a step the button refuses cannot be typed in instead.
            intended = self._evaluate_setting(ctx, ctx.setting, strategy)
            findings += [f for f in intended.findings if f.blocks and f not in findings]
        setting_steps = ()
        step = device.step_size if device is not None else None
        if (
            suggested is None
            and exact is not None
            and step is not None
            and step.unit.is_compatible(exact.value.unit)
            and step.is_positive()
            and not any(f.blocks for f in findings)
        ):
            setting_steps = tuple(
                self._evaluate_setting(ctx, candidate, strategy)
                for candidate in neighbouring_steps(exact.value, step)
                if candidate.is_positive()
            )
        return CalculationResult(
            version=version_ref(self._repo, version, self._clock),
            weight=weight,
            dose=dose,
            dose_entered=entered,
            stock=stock,
            preparation=preparation,
            concentration=concentration,
            exact_rate=exact,
            suggested_setting=suggested,
            suggested_dose=suggested_dose,
            suggested_deviation_pct=suggested_deviation,
            setting=request.setting,
            dose_at_setting=dose_at_setting,
            deviation_pct=deviation,
            usual_range=usual_range(content.limits),
            dose_views=views(dose_at_setting.value if dose_at_setting else None, content),
            findings=tuple(findings),
            setting_steps=setting_steps,
        )

    def _check_suggestion(
        self, ctx: CheckContext, suggested: Quantity | None, strategy: CalculationStrategy
    ) -> tuple[Quantity | None, Quantity | None, Decimal | None, list[Finding]]:
        """A suggestion must pass the same checks as a setting entered by the clinician."""
        findings = self._chain.run(ctx)
        if suggested is None:
            return None, None, None, findings
        step = self._evaluate_setting(ctx, suggested, strategy)
        if any(f.blocks for f in step.findings):
            return None, None, None, [*findings, _suggestion_unavailable()]
        findings += [f for f in step.findings if f not in findings]
        return step.setting, step.delivered_dose, step.deviation_pct, findings

    def _evaluate_setting(
        self, ctx: CheckContext, setting: Quantity, strategy: CalculationStrategy
    ) -> SettingStep:
        assert ctx.dose is not None
        try:
            dose, deviation = _dose_and_deviation(
                strategy.rate_to_dose(setting, ctx.weight, ctx.expected_dose_unit).value, ctx.dose
            )
            findings = self._chain.run(
                replace(ctx, rate=setting, setting=setting, delivered_dose=dose)
            )
        except (StructuralError, UnitError) as exc:
            return SettingStep(setting, None, None, (problem(exc),))
        return SettingStep(setting, dose, deviation, tuple(findings))


@dataclass(frozen=True, slots=True)
class SingleDoseRequest:
    version_id: str
    weight: Quantity
    daily_dose: Quantity
    stock_label: str | None = None


class CalculateSingleDoseUseCase:
    """Facade for a divided daily dose: gate, workflow, conversion, shared evaluation, checks."""

    def __init__(
        self,
        repo: ProtocolRepository,
        gate: AvailabilityGate,
        registry: RoundingPolicyRegistry,
        chain: CheckChain,
        clock: Clock,
    ) -> None:
        self._repo = repo
        self._gate = gate
        self._registry = registry
        self._chain = chain
        self._clock = clock

    def execute(self, request: SingleDoseRequest) -> SingleDoseResult | Unavailable:
        try:
            version = self._gate.ensure_usable(request.version_id)
        except VersionUnusableError as exc:
            return exc.unavailable
        wrong = require_workflow(version, Workflow.SINGLE_DOSE, self._gate.fallback_note)
        if wrong:
            return wrong
        content = version.content
        scheme = cast(SingleDoseScheme, content.scheme)
        problems: list[Finding] = []
        weight, entered = request.weight, request.daily_dose
        daily = to_protocol_unit(entered, content.dose_unit)
        stock = _choose_stock(scheme.stock_solutions, request.stock_label, problems)
        outcome: SingleDoseOutcome | None = None
        if stock is not None and daily.unit == content.dose_unit:
            outcome = evaluate_single_dose(
                scheme,
                stock,
                daily,
                weight,
                self._setup(content),
                content.max_rounding_deviation_pct,
            )
            problems += outcome.findings
        ctx = CheckContext(
            mode=CheckMode.CALCULATION,
            today=self._clock.today(),
            expected_dose_unit=content.dose_unit,
            weight_scope=content.weight_scope,
            weight=weight,
            dose=daily,
            limits=content.limits,
            device=None,  # the syringe was checked by evaluate_single_dose; there is no pump rate
            review_due=content.review_due,
            problems=tuple(problems),
        )
        offers_choice = outcome is not None and outcome.offers_choice
        only = outcome.options[0] if outcome is not None and outcome.options else None
        if not offers_choice and only is not None and only.amount is not None:
            # One rounded amount: the checks see it as before V3, with the delivered dose and the
            # withdrawal volume filled in. Only a choice runs them once without, then per option.
            ctx = replace(
                ctx, delivered_dose=only.delivered_daily_dose, withdrawal_volume=only.volume
            )
        findings = tuple(f for f in self._chain.run(ctx) if f.code != "device_not_on_file")
        options = ()
        if outcome is not None:
            options = tuple(
                replace(
                    option,
                    findings=option.findings
                    + tuple(
                        f
                        for f in self._chain.run(
                            replace(
                                ctx,
                                delivered_dose=option.delivered_daily_dose,
                                withdrawal_volume=option.volume
                                if option.amount is not None
                                else None,
                            )
                        )
                        if f not in findings and f.code != "device_not_on_file"
                    ),
                )
                for option in outcome.options
            )
            if not offers_choice and options:
                findings += tuple(f for f in options[0].findings if f not in findings)
        return SingleDoseResult(
            version=version_ref(self._repo, version, self._clock),
            weight=weight,
            daily_dose_entered=entered,
            daily_dose=daily,
            stock=stock,
            exact=outcome.exact if outcome is not None else None,
            exact_volume=outcome.exact_volume if outcome is not None else None,
            options=options,
            offers_choice=offers_choice,
            doses_per_day=scheme.doses_per_day,
            usual_range=usual_range(content.limits),
            fallback_note=self._gate.fallback_note,
            findings=findings,
        )

    def _setup(self, content: VersionContent) -> SingleDoseSetup | None:
        try:
            rounding = self._registry.get(content.rounding_policy_key)
        except UnknownRoundingPolicyError:
            return None
        device = (
            self._repo.get_device_profile(content.device_profile_id)
            if content.device_profile_id
            else None
        )
        return SingleDoseSetup(rounding, device)


@dataclass(frozen=True, slots=True)
class ReverseCheckRequest:
    version_id: str
    weight: Quantity
    rate: Quantity
    label_drug_amount: Quantity | None = None
    label_final_volume: Quantity | None = None
    prescribed_dose: Quantity | None = None
    running_for: Quantity | None = None
    comparison_rate: Quantity | None = None
    require_label_if_ambiguous: bool = False


class CheckRunningPerfusorUseCase:
    """The dose a running pump delivers, from the rate on the pump and the syringe label."""

    def __init__(
        self, repo: ProtocolRepository, gate: AvailabilityGate, chain: CheckChain, clock: Clock
    ) -> None:
        self._repo = repo
        self._gate = gate
        self._chain = chain
        self._clock = clock

    def execute(self, request: ReverseCheckRequest) -> ReverseCheckResult | Unavailable:
        try:
            version = self._gate.ensure_usable(request.version_id)
        except VersionUnusableError as exc:
            return exc.unavailable
        wrong = require_workflow(version, Workflow.INFUSION, self._gate.fallback_note)
        if wrong:
            return wrong
        content = version.content
        scheme = cast(InfusionScheme, content.scheme)
        strategy = scheme.create_calculation()
        problems: list[Finding] = []
        weight, rate = request.weight, request.rate

        protocol_concentration = None
        try:
            protocol_concentration = scheme.shown(strategy.concentration_for(weight).value)
        except (StructuralError, UnitError) as exc:
            problems.append(problem(exc))

        label = self._read_label(version, request, problems)
        implied_weight = None
        if label is not None and request.label_drug_amount is not None:
            try:
                implied_weight = scheme.implied_preparation_weight(request.label_drug_amount)
            except UnitError as exc:
                problems.append(problem(exc))
        notices = _label_notices(label, protocol_concentration, implied_weight, weight)

        used = label if label is not None else protocol_concentration
        source = ConcentrationSource.LABEL if label is not None else ConcentrationSource.PROTOCOL
        delivered: Derivation | None = None
        if used is not None and not problems:
            try:
                delivered = strategy.rate_to_dose(rate, weight, content.dose_unit, used)
            except (StructuralError, UnitError) as exc:
                problems.append(problem(exc))

        infused = None
        if request.running_for is not None and used is not None and delivered is not None:
            try:
                infused = estimate_infused(rate, request.running_for, used)
            except (StructuralError, UnitError) as exc:
                problems.append(problem(exc))

        prescribed = (
            to_protocol_unit(request.prescribed_dose, content.dose_unit)
            if request.prescribed_dose is not None
            else None
        )
        deviation = None
        if (
            delivered is not None
            and prescribed is not None
            and prescribed.unit == content.dose_unit
        ):
            try:
                deviation = deviation_pct(delivered.value, prescribed)
            except StructuralError as exc:
                problems.append(problem(exc))

        ctx = CheckContext(
            mode=CheckMode.REVERSE_CHECK,
            today=self._clock.today(),
            expected_dose_unit=content.dose_unit,
            weight_scope=content.weight_scope,
            weight=weight,
            dose=prescribed,
            rate=rate if is_allowed(rate.unit, Role.RATE) else None,
            delivered_dose=delivered.value if delivered else None,
            limits=content.limits,
            device=device_of(self._repo, version),
            review_due=content.review_due,
            problems=tuple(problems),
        )
        findings = tuple(notices + self._chain.run(ctx))
        return ReverseCheckResult(
            version=version_ref(self._repo, version, self._clock),
            weight=weight,
            rate=rate,
            concentration=used,
            concentration_source=source,
            protocol_concentration=protocol_concentration,
            implied_preparation_weight=implied_weight,
            delivered_dose=delivered,
            prescribed_dose=prescribed,
            deviation_pct=deviation,
            findings=findings,
            dose_views=views(delivered.value if delivered else None, content),
            usual_range=usual_range(content.limits),
            infused=infused,
            rate_difference=rate - request.comparison_rate
            if request.comparison_rate is not None
            and delivered is not None
            and rate.unit.is_compatible(request.comparison_rate.unit)
            else None,
        )

    def _read_label(
        self,
        version: ProtocolVersion,
        request: ReverseCheckRequest,
        problems: list[Finding],
    ) -> Quantity | None:
        if (
            request.require_label_if_ambiguous
            and request.label_drug_amount is None
            and request.label_final_volume is None
        ):
            matcher = MatchProtocolsUseCase(self._repo, self._clock)
            medication_id = self._repo.get_protocol(version.protocol_id).medication_id
            if matcher.label_required(medication_id, request.weight):
                problems.append(
                    Finding(
                        "label_concentration_required",
                        Severity.BLOCK,
                        "enter the syringe label when approved concentrations differ",
                    )
                )
        return _label_concentration(request, problems)


# --- helpers ----------------------------------------------------------------------------------


def _choose_stock(
    stocks: tuple[StockSolution, ...], label: str | None, problems: list[Finding]
) -> StockSolution | None:
    if label is None:
        if not stocks:
            problems.append(
                Finding(
                    "no_stock_solution",
                    Severity.BLOCK,
                    "the protocol has no approved stock solution",
                )
            )
        return stocks[0] if stocks else None
    for stock in stocks:
        if stock.label == label:
            return stock
    problems.append(
        Finding(
            "unknown_stock",
            Severity.BLOCK,
            f"{label!r} is not an approved stock solution",
            {"stock": label},
        )
    )
    return None


def _suggestion_unavailable() -> Finding:
    return Finding(
        "suggestion_unavailable",
        Severity.WARN,
        "the rounded pump suggestion violates a protocol or device limit",
    )


def _dose_and_deviation(dose_at: Quantity, prescribed: Quantity) -> tuple[Quantity, Decimal]:
    return dose_at, deviation_pct(dose_at, prescribed)


def _label_concentration(request: ReverseCheckRequest, problems: list[Finding]) -> Quantity | None:
    amount, volume = request.label_drug_amount, request.label_final_volume
    if amount is None and volume is None:
        return None
    if amount is None or volume is None:
        problems.append(
            Finding("label_incomplete", Severity.BLOCK, "drug amount and final volume are needed")
        )
        return None
    if not (is_allowed(amount.unit, Role.DRUG_AMOUNT) and is_allowed(volume.unit, Role.VOLUME)):
        problems.append(Finding(UNIT_ROLE, Severity.BLOCK, "label values need mg/IU and ml"))
        return None
    if not (amount.is_positive() and volume.is_positive()):
        problems.append(Finding("not_positive", Severity.BLOCK, "label values must be positive"))
        return None
    # The label keeps the unit the nurse entered; the concentration needs a strength unit the
    # catalogue accepts, so a mass in g (g/ml is no strength unit) is expressed in mg first.
    if not is_allowed(
        unit(f"{amount.unit.symbol}/ml"), Role.CONCENTRATION
    ) and amount.unit.is_compatible(unit("mg")):
        amount = amount.to("mg")
    concentration = amount / volume
    return concentration.to(f"{amount.unit.symbol}/ml")


def _label_notices(
    label: Quantity | None,
    protocol: Quantity | None,
    implied_weight: Quantity | None,
    weight: Quantity,
) -> list[Finding]:
    """Compare the label with the protocol: a factor of ten shows here (RP-02, AT-06)."""
    if label is None or protocol is None or not label.unit.is_compatible(protocol.unit):
        return []
    findings: list[Finding] = []
    if implied_weight is not None and implied_weight != weight:
        findings.append(
            Finding(
                "prepared_for_other_weight",
                Severity.WARN,
                f"the syringe was prepared for {implied_weight}, the patient weighs {weight}",
                {"implied_weight": str(implied_weight), "weight": str(weight)},
            )
        )
    if label == protocol:
        return findings
    findings.append(
        Finding(
            "label_concentration_differs",
            Severity.WARN,
            f"label {label.to(protocol.unit)} differs from the protocol's {protocol}",
            {"label": str(label.to(protocol.unit)), "protocol": str(protocol)},
        )
    )
    return findings
