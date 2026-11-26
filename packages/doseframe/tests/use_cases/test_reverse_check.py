"""Checking a running perfusor (flow 2): spec Section 8.3, RP-01 to RP-03, AT-06."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import pytest
from support import q
from world import World, build_world

from doseframe.units import Quantity, Role, unit
from doseframe.use_cases import (
    ConcentrationSource,
    ReverseCheckRequest,
    ReverseCheckResult,
    Unavailable,
)


@pytest.fixture
def world() -> World:
    return build_world()


def check(world: World, **changes: object) -> ReverseCheckResult:
    request = {
        "version_id": world.adrenaline_low,
        "weight": q("2.4", "kg"),
        "rate": q("0.10", "ml/h"),
    } | changes
    result = world.check.execute(ReverseCheckRequest(**request))  # ty: ignore[invalid-argument-type]
    assert isinstance(result, ReverseCheckResult)
    return result


def codes(result: ReverseCheckResult) -> list[str]:
    return [f.code for f in result.findings]


def test_dose_from_the_protocol_concentration(world: World) -> None:
    result = check(world, prescribed_dose=q("0.02", "µg/kg/min"))
    assert result.is_usable()
    assert result.delivered_dose is not None
    assert result.delivered_dose.value.value.quantize(Decimal("1E-6")) == Decimal("0.020833")
    assert result.concentration_source is ConcentrationSource.PROTOCOL
    assert result.concentration == q("30", "µg/ml")
    assert result.deviation_pct is not None
    assert result.deviation_pct.quantize(Decimal("0.01")) == Decimal("4.17")


def test_label_with_ten_times_the_concentration_is_flagged(world: World) -> None:
    result = check(world, label_drug_amount=q("15", "mg"), label_final_volume=q("50", "ml"))
    assert result.concentration_source is ConcentrationSource.LABEL
    assert "label_concentration_differs" in codes(result)
    assert result.delivered_dose is not None
    assert result.delivered_dose.value.value.quantize(Decimal("1E-5")) == Decimal("0.20833")
    assert result.is_usable()


def test_matching_label_is_quiet(world: World) -> None:
    result = check(world, label_drug_amount=q("1.5", "mg"), label_final_volume=q("50", "ml"))
    assert "label_concentration_differs" not in codes(result)


def test_individual_syringe_prepared_for_another_weight(world: World) -> None:
    """AT-06: the label of a syringe prepared for 3 kg, the child now weighs 3.4 kg."""
    result = check(
        world,
        version_id=world.individual,
        weight=q("3.4", "kg"),
        rate=q("1", "ml/h"),
        label_drug_amount=q("0.9", "mg"),
        label_final_volume=q("50", "ml"),
    )
    assert result.implied_preparation_weight == q("3", "kg")
    assert "prepared_for_other_weight" in codes(result)
    assert result.delivered_dose is not None
    assert result.delivered_dose.value.value.quantize(Decimal("1E-5")) == Decimal("0.08824")
    assert result.protocol_concentration == q("20.4", "µg/ml")


def test_individual_syringe_for_this_weight(world: World) -> None:
    result = check(
        world,
        version_id=world.individual,
        weight=q("3", "kg"),
        rate=q("1", "ml/h"),
        label_drug_amount=q("0.9", "mg"),
        label_final_volume=q("50", "ml"),
    )
    assert "prepared_for_other_weight" not in codes(result)
    assert result.delivered_dose is not None
    assert result.delivered_dose.value == q("0.1", "µg/kg/min")


def test_dose_above_hard_limit_still_shows_the_numbers(world: World) -> None:
    """Spec S-1: the running pump delivers 2.08 µg/kg/min, above the hard limit of 2."""
    result = check(world, rate=q("10", "ml/h"))
    assert result.is_usable()
    assert "delivered_dose_above_limit" in codes(result)


def test_incomplete_label(world: World) -> None:
    result = check(world, label_drug_amount=q("15", "mg"))
    assert not result.is_usable()
    assert "label_incomplete" in codes(result)


@pytest.mark.parametrize(
    ("amount", "volume", "code"),
    [(q("15", "mg/ml"), q("50", "ml"), "unit_role"), (q("0", "mg"), q("50", "ml"), "not_positive")],
)
def test_invalid_label(world: World, amount: object, volume: object, code: str) -> None:
    result = check(world, label_drug_amount=amount, label_final_volume=volume)
    assert not result.is_usable()
    assert code in codes(result)


def test_insulin_label_in_mg_is_refused(world: World) -> None:
    result = check(
        world,
        version_id=world.insulin,
        weight=q("3", "kg"),
        rate=q("1", "ml/h"),
        label_drug_amount=q("15", "mg"),
        label_final_volume=q("50", "ml"),
    )
    assert not result.is_usable()


def test_prescribed_dose_of_another_kind_blocks(world: World) -> None:
    result = check(world, prescribed_dose=q("1.25", "IU/kg/h"))
    assert "dose_unit_mismatch" in codes(result)
    assert not result.is_usable()


def test_rate_in_a_wrong_unit(world: World) -> None:
    result = check(world, rate=q("0.1", "ml"))
    assert not result.is_usable()


def test_weight_outside_scope_blocks(world: World) -> None:
    result = check(world, weight=q("0", "kg"))
    assert not result.is_usable()


def test_withdrawn(world: World) -> None:
    world.repo.unavailable = True
    result = world.check.execute(
        ReverseCheckRequest(world.adrenaline_low, q("2.4", "kg"), q("0.1", "ml/h"))
    )
    assert isinstance(result, Unavailable)


def test_prescribed_dose_in_another_unit_is_converted(world: World) -> None:  # AT-13
    r = check(world, rate=q("0.096", "ml/h"), prescribed_dose=q("1.2", "µg/kg/h"))
    assert r.prescribed_dose == q("0.02", "µg/kg/min")
    assert r.deviation_pct == Decimal("0")
    assert [v.unit for v in r.dose_views] == [unit("µg/kg/min"), unit("µg/kg/h")]
    assert r.usual_range is not None


def test_infused_estimate_uses_the_rate_on_the_pump(world: World) -> None:  # AT-19
    r = world.check.execute(
        ReverseCheckRequest(
            version_id=world.adrenaline_low,
            weight=q("2.4", "kg"),
            rate=q("0.10", "ml/h"),
            running_for=Quantity.of("2", "h", Role.DURATION),
        )
    )
    assert isinstance(r, ReverseCheckResult)
    assert r.infused is not None
    assert r.infused.volume == q("0.2", "ml")
    assert r.infused.drug_amount == q("6", "µg")


LABELS = {
    "adrenaline_low": (q("1.5", "mg"), q("50", "ml")),
    "individual": (q("0.9", "mg"), q("50", "ml")),
    "insulin": (q("15", "IU"), q("50", "ml")),
}


@pytest.mark.parametrize("fixture_id", sorted(LABELS))
def test_weight_change_keeps_the_label(world: World, fixture_id: str) -> None:  # AT-28
    amount, volume = LABELS[fixture_id]
    base = ReverseCheckRequest(
        version_id=getattr(world, fixture_id),
        weight=q("3", "kg"),
        rate=q("1", "ml/h"),
        label_drug_amount=amount,
        label_final_volume=volume,
    )
    light = world.check.execute(base)
    heavy = world.check.execute(replace(base, weight=q("6", "kg")))
    assert isinstance(light, ReverseCheckResult)
    assert isinstance(heavy, ReverseCheckResult)
    assert light.concentration == heavy.concentration
    assert light.delivered_dose is not None
    assert heavy.delivered_dose is not None
    # Decimal rounds the last digit differently for 1/3 and 1/6; compare at 6 places.
    halved = light.delivered_dose.value.value / 2
    heavy_value = heavy.delivered_dose.value.value
    assert heavy_value.quantize(Decimal("1E-6")) == halved.quantize(Decimal("1E-6"))


@pytest.mark.parametrize("fixture_id", ["individual", "insulin"])
@pytest.mark.parametrize("weight", ["3", "3.4"])
def test_label_dilution_is_checked_independently_of_implied_weight(
    world: World,
    fixture_id: str,
    weight: str,
) -> None:
    amount, _ = LABELS[fixture_id]
    result = check(
        world,
        version_id=getattr(world, fixture_id),
        weight=q(weight, "kg"),
        rate=q("1", "ml/h"),
        label_drug_amount=amount,
        label_final_volume=q("5", "ml"),
    )
    assert result.is_usable()
    assert result.implied_preparation_weight == q("3", "kg")
    assert "label_concentration_differs" in codes(result)
    assert ("prepared_for_other_weight" in codes(result)) == (weight != "3")


@pytest.mark.parametrize("fixture_id", ["individual", "insulin"])
def test_equivalent_matching_label_has_no_dilution_or_weight_warning(
    world: World,
    fixture_id: str,
) -> None:
    amount, _ = LABELS[fixture_id]
    if fixture_id == "individual":
        amount = amount.to("µg")
    result = check(
        world,
        version_id=getattr(world, fixture_id),
        weight=q("3", "kg"),
        label_drug_amount=amount,
        label_final_volume=q("50", "ml"),
    )
    assert "label_concentration_differs" not in codes(result)
    assert "prepared_for_other_weight" not in codes(result)
