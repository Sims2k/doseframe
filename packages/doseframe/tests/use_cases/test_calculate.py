"""Calculating a new perfusor (flow 1) through the use case: spec Section 8.3."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import pytest
from support import APPROVER, adrenaline_content, q
from world import World, build_world, medication_id

from doseframe.findings import Severity
from doseframe.protocols import Limit, LimitTarget
from doseframe.units import Quantity, Role, unit
from doseframe.use_cases import (
    CalculationRequest,
    CalculationResult,
    Unavailable,
    UnusableReason,
)


@pytest.fixture
def world() -> World:
    return build_world()


def calculate(world: World, **changes: object) -> CalculationResult:
    request = {
        "version_id": world.adrenaline_low,
        "weight": q("2.4", "kg"),
        "dose": q("0.02", "µg/kg/min"),
        "setting": q("0.10", "ml/h"),
    } | changes
    result = world.calculate.execute(CalculationRequest(**request))  # ty: ignore[invalid-argument-type]
    assert isinstance(result, CalculationResult)
    return result


def codes(result: CalculationResult) -> list[str]:
    return [f.code for f in result.findings]


class TestExampleA:
    def test_full_result(self, world: World) -> None:
        result = calculate(world)
        assert result.is_usable()
        assert result.exact_rate is not None
        assert str(result.exact_rate.value) == "0.096 ml/h"
        assert result.setting == q("0.10", "ml/h")
        assert result.dose_at_setting is not None
        assert result.dose_at_setting.value.symbol == "µg/kg/min"
        assert result.deviation_pct is not None
        assert result.deviation_pct.quantize(Decimal("0.01")) == Decimal("4.17")
        assert codes(result) == ["rate_below_low_rate_threshold"]

    def test_preparation_and_context(self, world: World) -> None:
        result = calculate(world)
        assert result.preparation is not None
        assert [str(s.volume) for s in result.preparation.steps] == ["1.5 ml", "48.5 ml"]
        assert str(result.preparation.final_concentration) == "30 µg/ml"
        assert result.stock is not None
        assert result.stock.label == "Adrenalin 1 mg/ml (fictitious)"
        ref = result.version
        assert ref.title is not None
        assert (ref.medication_name, ref.title.addition, ref.number) == (
            "Adrenalin",
            "Adrenalin < 10 kg",
            1,
        )
        assert ref.fictitious
        assert ref.scheme_kind == "standard_concentration"

    def test_no_rounding_suggestion_without_an_approved_rule(self, world: World) -> None:
        result = calculate(world)
        assert result.suggested_setting is None
        assert result.suggested_dose is None

    def test_without_a_setting(self, world: World) -> None:
        result = calculate(world, setting=None)
        assert result.is_usable()
        assert result.dose_at_setting is None
        assert result.deviation_pct is None


class TestOtherUnits:
    def test_dose_0_2_per_hour_is_converted(self, world: World) -> None:  # AT-13
        r = calculate(world, dose=q("0.2", "µg/kg/h"))
        assert r.dose_entered == q("0.2", "µg/kg/h")
        assert r.dose.unit == unit("µg/kg/min")
        assert r.dose.value.quantize(Decimal("0.00001")) == Decimal("0.00333")
        assert r.exact_rate is not None
        assert ("dose_below_limit", Severity.WARN) in {(f.code, f.severity) for f in r.findings}

    def test_a_dose_of_another_kind_still_blocks(self, world: World) -> None:  # AT-14
        r = calculate(world, dose=q("1", "IU/kg/h"))
        assert not r.is_usable()
        assert "dose_unit_mismatch" in {f.code for f in r.findings}

    def test_weight_in_grams_gives_the_same_rate(self, world: World) -> None:  # AT-15
        grams = calculate(world, weight=Quantity.of("760", "g", Role.WEIGHT))
        kilos = calculate(world, weight=q("0.76", "kg"))
        assert grams.exact_rate is not None
        assert kilos.exact_rate is not None
        assert grams.exact_rate.value == kilos.exact_rate.value

    def test_dose_views_cover_protocol_and_usual_units(self, world: World) -> None:
        r = calculate(world, setting=q("0.10", "ml/h"))
        assert [v.unit for v in r.dose_views] == [unit("µg/kg/min"), unit("µg/kg/h")]
        assert r.dose_views[1] == q("1.25", "µg/kg/h")
        assert r.usual_range is not None

    def test_no_setting_means_no_views(self, world: World) -> None:
        assert calculate(world, setting=None).dose_views == ()

    def test_no_usual_units_means_one_view(self, world: World) -> None:
        r = calculate(
            world,
            version_id=world.individual,
            weight=q("3", "kg"),
            dose=q("0.1", "µg/kg/min"),
            setting=q("1", "ml/h"),
        )
        assert len(r.dose_views) == 1


class TestBlocked:
    def test_implausible_dose_hits_the_hard_limit(self, world: World) -> None:
        """The wireframe: 20 µg/kg/min, probably 20 per hour."""
        result = calculate(world, dose=q("20", "µg/kg/min"), setting=None)
        assert not result.is_usable()
        assert "dose_above_limit" in codes(result)
        blocking = [f for f in result.findings if f.blocks]
        assert blocking[0].params["limit"] == "2 µg/kg/min"

    def test_weight_outside_the_range(self, world: World) -> None:
        result = calculate(world, weight=q("10", "kg"))
        assert not result.is_usable()
        assert codes(result)[0] == "weight_out_of_scope"

    def test_overdraw_blocks(self, world: World) -> None:
        result = calculate(world, version_id=world.individual, weight=q("200", "kg"))
        assert not result.is_usable()
        assert "overdraw" in codes(result)

    def test_unknown_stock(self, world: World) -> None:
        result = calculate(world, stock_label="Adrenalin 10 mg/10 ml")
        assert not result.is_usable()
        assert "unknown_stock" in codes(result)

    def test_setting_between_pump_steps(self, world: World) -> None:
        result = calculate(world, setting=q("0.095", "ml/h"))
        assert "setting_not_a_step" in codes(result)
        assert not result.is_usable()

    def test_setting_in_a_wrong_unit(self, world: World) -> None:
        result = calculate(world, setting=q("0.1", "ml"))
        assert codes(result) == ["unit_role"]

    def test_zero_weight(self, world: World) -> None:
        result = calculate(world, weight=q("0", "kg"))
        assert not result.is_usable()
        assert "not_positive" in codes(result)


class TestRounding:
    def test_a_protocol_with_an_approved_pump_step_rule(self, world: World) -> None:
        version = world.repo.versions[world.adrenaline_low]
        from dataclasses import replace  # noqa: PLC0415

        version._content = replace(version.content, rounding_policy_key="nearest_pump_step")
        result = calculate(world, setting=None)
        assert result.suggested_setting == q("0.10", "ml/h")
        assert result.suggested_deviation_pct is not None
        assert result.suggested_deviation_pct.quantize(Decimal("0.01")) == Decimal("4.17")
        assert result.setting is None

    def test_an_unregistered_rule_blocks(self, world: World) -> None:
        version = world.repo.versions[world.adrenaline_low]
        from dataclasses import replace  # noqa: PLC0415

        version._content = replace(version.content, rounding_policy_key="vial_size")
        result = calculate(world)
        assert codes(result)[0] == "unknown_rounding_policy"
        assert not result.is_usable()


class TestOtherSchemes:
    def test_individual_example_b(self, world: World) -> None:
        result = calculate(
            world,
            version_id=world.individual,
            weight=q("3", "kg"),
            dose=q("0.1", "µg/kg/min"),
            setting=q("1", "ml/h"),
        )
        assert result.is_usable()
        assert result.exact_rate is not None
        assert result.exact_rate.value == q("1", "ml/h")
        assert result.preparation is not None
        assert str(result.preparation.drug_amount) == "0.9 mg"
        assert result.deviation_pct == 0

    def test_two_step_example_e(self, world: World) -> None:
        result = calculate(
            world,
            version_id=world.insulin,
            weight=q("3", "kg"),
            dose=q("0.1", "IU/kg/h"),
            setting=None,
        )
        assert result.is_usable()
        assert result.exact_rate is not None
        assert result.exact_rate.value == q("1", "ml/h")
        assert result.preparation is not None
        assert result.preparation.intermediate_concentration == q("10", "IU/ml")

    def test_insulin_warning_limit_shows_numbers(self, world: World) -> None:
        result = calculate(
            world,
            version_id=world.insulin,
            weight=q("3", "kg"),
            dose=q("0.2", "IU/kg/h"),
            setting=None,
        )
        assert result.is_usable()
        assert [f.severity for f in result.findings] == [Severity.WARN]


class TestAvailability:
    def test_withdrawn_version_gives_no_numbers(self, world: World) -> None:
        """AT-08: withdrawn after the screen confirmed it."""
        world.office.withdraw(
            APPROVER.user_id, world.adrenaline_low, reason="error", fallback_note="Paper table B"
        )
        result = world.calculate.execute(
            CalculationRequest(world.adrenaline_low, q("2.4", "kg"), q("0.02", "µg/kg/min"))
        )
        assert isinstance(result, Unavailable)
        assert result.reason is UnusableReason.WITHDRAWN
        assert result.fallback_note == "Paper table B"
        assert result.since is not None

    def test_storage_down_gives_no_numbers(self, world: World) -> None:
        world.repo.unavailable = True
        result = world.calculate.execute(
            CalculationRequest(world.adrenaline_low, q("2.4", "kg"), q("0.02", "µg/kg/min"))
        )
        assert isinstance(result, Unavailable)
        assert result.reason is UnusableReason.STORAGE_UNAVAILABLE
        assert result.fallback_note == "Paper table and the doctor on duty"

    def test_unknown_version(self, world: World) -> None:
        result = world.calculate.execute(
            CalculationRequest("nope", q("2.4", "kg"), q("0.02", "µg/kg/min"))
        )
        assert isinstance(result, Unavailable)
        assert result.reason is UnusableReason.NOT_FOUND


class TestIntendedSettingMatchesTheStepButtons:
    """Review P1-2: a step the button refuses cannot be typed in instead."""

    @pytest.fixture
    def capped(self, world: World) -> str:
        content = adrenaline_content()
        ceiling = Limit(LimitTarget.RATE, Severity.BLOCK, "fictitious", upper=q("0.099", "ml/h"))
        content = replace(content, limits=(*content.limits, ceiling))
        return world.publish(medication_id(world, "Adrenalin"), "Adrenalin capped", content)

    def test_button_and_typed_setting_agree(self, world: World, capped: str) -> None:
        hints = calculate(world, version_id=capped, setting=None)
        assert hints.is_usable()
        upper = next(s for s in hints.setting_steps if s.setting == q("0.1", "ml/h"))
        assert "rate_above_limit" in [f.code for f in upper.findings if f.blocks]

        typed = calculate(world, version_id=capped, setting=q("0.10", "ml/h"))
        assert not typed.is_usable()
        assert "rate_above_limit" in codes(typed)

    def test_a_setting_inside_the_limits_stays_usable(self, world: World, capped: str) -> None:
        assert calculate(world, version_id=capped, setting=q("0.09", "ml/h")).is_usable()
