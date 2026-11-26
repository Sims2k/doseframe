"""The divided daily dose through the use case."""

from __future__ import annotations

from dataclasses import replace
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
from doseframe.checks import CheckContext
from doseframe.findings import Finding, Severity
from doseframe.protocols import Limit, LimitTarget, SingleDoseScheme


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
    # A BLOCK limit just above the delivered 10.53 mg/kg/d (4 mg x 2 / 0.76 kg) but above the
    # entered 10: only the delivered dose, computed from the gram weight, can trip it.
    limit = Limit(LimitTarget.DOSE, Severity.BLOCK, "fictitious", upper=q("10.2", "mg/kg/d"))
    _set_content(world, world.caffeine, limits=(limit,))
    r = world.single_dose.execute(
        SingleDoseRequest(world.caffeine, Quantity.of("760", "g", Role.WEIGHT), q("10", "mg/kg/d"))
    )
    assert isinstance(r, SingleDoseResult)
    assert r.rounded == q("4", "mg")
    assert "delivered_dose_above_limit" in codes(r)
    assert not r.is_usable()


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
    assert "device_not_on_file" not in codes(r)


def test_no_stock_solution_blocks_with_a_reason(world: World) -> None:
    _set_content(
        world,
        world.ampicillin,
        scheme=replace(_scheme(world, world.ampicillin), stock_solutions=()),
    )
    r = run(world, world.ampicillin, "3.2", "100")
    assert not r.is_usable()
    assert "no_stock_solution" in codes(r)
    assert any(f.severity is Severity.BLOCK for f in r.findings)


_DELIVERED = Limit(LimitTarget.DOSE, Severity.BLOCK, "fictitious", upper=q("101", "mg/kg/d"))


@pytest.mark.parametrize(
    ("changes", "daily", "unit", "label", "expected"),
    [
        ({}, "100", "mg/h", None, {"dose_unit_mismatch"}),
        ({}, "100", "mg/kg/d", "no such stock", {"unknown_stock"}),
        (
            {"max_rounding_deviation_pct": None},
            "100",
            "mg/kg/d",
            None,
            {"rounding_deviation_missing"},
        ),
        (
            {"max_rounding_deviation_pct": Decimal(0)},
            "100",
            "mg/kg/d",
            None,
            {"rounding_deviation_invalid"},
        ),
        ({"rounding_policy_key": "no_such_rule"}, "100", "mg/kg/d", None, {"rounding_unavailable"}),
        (
            {"limits": (_DELIVERED,)},
            "100",
            "mg/kg/d",
            None,
            {"delivered_dose_above_limit"},
        ),
    ],
)
def test_fail_closed(  # noqa: PLR0917
    world: World,
    changes: dict[str, object],
    daily: str,
    unit: str,
    label: str | None,
    expected: set[str],
) -> None:
    _set_content(world, world.ampicillin, **changes)
    r = world.single_dose.execute(
        SingleDoseRequest(world.ampicillin, q("3.2", "kg"), q(daily, unit), label)
    )
    assert isinstance(r, SingleDoseResult)
    assert not r.is_usable()
    assert expected <= codes(r)


def _scheme(world: World, version_id: str) -> SingleDoseScheme:
    scheme = world.repo.get_version(version_id).content.scheme
    assert isinstance(scheme, SingleDoseScheme)
    return scheme


def _set_content(world: World, version_id: str, **changes: object) -> None:
    """Change a published version in place, as a corrupted store would."""
    version = world.repo.versions[version_id]
    version._content = replace(version.content, **changes)


class NeedsWithdrawalVolume:
    """A hospital check (hot-spot 4) that relies on the withdrawal volume being filled in."""

    def check(self, ctx: CheckContext) -> list[Finding]:
        if ctx.withdrawal_volume is None:
            return [Finding("ward_volume_missing", Severity.BLOCK, "no withdrawal volume")]
        return []


def test_custom_check_sees_the_rounded_volume_for_one_amount(world: World) -> None:
    # Review P2-3: with one rounded amount (nearest_step) the checks get the same context as in V2.
    world.chain.append(NeedsWithdrawalVolume())
    result = run(world, world.ampicillin, "3.2", "100")
    assert not result.offers_choice
    assert "ward_volume_missing" not in codes(result)
    assert result.is_usable()
