"""The divided daily dose through the use case."""

from __future__ import annotations

from decimal import Decimal

import pytest
from support import q
from world import World, build_world

from doseframe import (
    CalculationRequest,
    Quantity,
    Role,
    SingleDoseRequest,
    SingleDoseResult,
    Unavailable,
    UnusableReason,
)


@pytest.fixture
def world() -> World:
    return build_world()


def run(
    world: World, version: str, weight: str, daily: str, u: str = "mg/kg/d"
) -> SingleDoseResult:
    r = world.single_dose.execute(SingleDoseRequest(version, q(weight, "kg"), q(daily, u)))
    assert isinstance(r, SingleDoseResult)
    return r


def codes(r: SingleDoseResult) -> set[str]:
    return {f.code for f in r.findings}


def test_ampicillin(world: World) -> None:  # AT-20
    r = run(world, world.ampicillin, "3.2", "100")
    assert r.is_usable()
    assert r.rounded == q("110", "mg")
    assert r.rounded_volume == q("1.1", "ml")
    assert r.deviation_pct is not None
    assert r.deviation_pct.quantize(Decimal("0.1")) == Decimal("3.1")
    assert r.usual_range is not None
    assert r.usual_range.upper == q("200", "mg/kg/d")


def test_caffeine(world: World) -> None:  # AT-21
    r = run(world, world.caffeine, "0.76", "10")
    assert r.rounded == q("4", "mg")
    assert r.rounded_volume == q("0.2", "ml")
    assert r.deviation_pct is not None
    assert r.deviation_pct.quantize(Decimal("0.1")) == Decimal("5.3")


def test_daily_dose_in_another_unit_is_converted(world: World) -> None:  # AT-13
    r = run(world, world.ampicillin, "3.2", "4.1667", "mg/kg/h")
    assert r.daily_dose.unit.symbol == "mg/kg/d"
    assert r.rounded == q("110", "mg")


def test_grams(world: World) -> None:
    r = world.single_dose.execute(
        SingleDoseRequest(world.caffeine, Quantity.of("760", "g", Role.WEIGHT), q("10", "mg/kg/d"))
    )
    assert isinstance(r, SingleDoseResult)
    assert r.rounded == q("4", "mg")


def test_a_dose_too_small_to_draw_blocks(world: World) -> None:  # AT-25
    r = run(world, world.ampicillin, "0.3", "0.1")
    assert not r.is_usable()
    assert "not_drawable" in codes(r)


def test_a_dose_above_the_syringe_blocks(world: World) -> None:  # AT-26
    assert "above_syringe_capacity" in codes(run(world, world.ampicillin, "9", "100"))


def test_rounding_deviation_warns_then_blocks(world: World) -> None:  # AT-27
    warn = run(world, world.ampicillin, "0.5", "100")
    assert warn.is_usable()
    assert ("rounding_deviation_high", "WARN") in {(f.code, f.severity.name) for f in warn.findings}
    assert not run(world, world.ampicillin, "0.4", "50").is_usable()


def test_the_infusion_version_is_refused(world: World) -> None:
    r = world.single_dose.execute(
        SingleDoseRequest(world.adrenaline_low, q("2.4", "kg"), q("100", "mg/kg/d"))
    )
    assert isinstance(r, Unavailable)
    assert r.reason is UnusableReason.WRONG_WORKFLOW


def test_infusion_use_case_refuses_a_single_dose_version(world: World) -> None:
    r = world.calculate.execute(
        CalculationRequest(
            version_id=world.ampicillin, weight=q("3.2", "kg"), dose=q("100", "mg/kg/d")
        )
    )
    assert isinstance(r, Unavailable)
    assert r.reason is UnusableReason.WRONG_WORKFLOW


def test_missing_syringe_profile_at_runtime(world: World) -> None:  # P-04
    world.repo.delete_device_profile_for_test("syringe-2")
    r = run(world, world.ampicillin, "3.2", "100")
    assert not r.is_usable()
    assert "syringe_profile_missing" in codes(r)
