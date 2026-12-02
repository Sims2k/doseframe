"""Rounding rules (hot-spot 2, spec Section 5)."""

from __future__ import annotations

from decimal import Decimal

import pytest
from support import q

from doseframe.protocols.device import DeviceProfile
from doseframe.rounding import (
    NearestStepRounding,
    NoAutoRounding,
    RoundingPolicy,
    RoundingPolicyRegistry,
    UnknownRoundingPolicyError,
    default_registry,
)
from doseframe.units import CONTEXT, Quantity

PUMP = DeviceProfile("pump", "Demo pump", step_size=q("0.01", "ml/h"))
SYRINGE = DeviceProfile("syringe-1", "Spritze 1 ml", step_size=q("0.1", "ml"))


def test_no_auto_rounding_suggests_nothing() -> None:
    assert NoAutoRounding().round(q("0.096", "ml/h"), PUMP) is None


@pytest.mark.parametrize(
    ("exact", "setting"),
    [("0.096", "0.10"), ("0.094", "0.09"), ("0.095", "0.10"), ("0.105", "0.10"), ("1.234", "1.23")],
)
def test_nearest_pump_step(exact: str, setting: str) -> None:
    assert NearestStepRounding().round(q(exact, "ml/h"), PUMP) == q(setting, "ml/h")


def test_the_pump_rule_never_rounds_to_zero() -> None:
    assert NearestStepRounding().round(q("0.002", "ml/h"), PUMP) == q("0.01", "ml/h")


def test_a_draw_volume_rounds_to_the_syringe_step() -> None:
    rule = NearestStepRounding(floor_one_step=False)
    assert rule.round(q("1.0667", "ml"), SYRINGE) == q("1.1", "ml")
    assert rule.round(q("0.19", "ml"), SYRINGE) == q("0.2", "ml")


def test_without_floor_a_tiny_volume_rounds_to_zero() -> None:
    assert NearestStepRounding(floor_one_step=False).round(q("0.001", "ml"), SYRINGE) == q(
        "0", "ml"
    )


def test_no_step_means_no_suggestion() -> None:
    assert NearestStepRounding().round(q("0.096", "ml/h"), None) is None
    assert NearestStepRounding().round(q("0.096", "ml/h"), DeviceProfile("x", "x")) is None


class RoundUpToHalfMl:
    """A second, hospital-specific rule: the hot-spot accepts any RoundingPolicy."""

    def round(self, value: Quantity, device: DeviceProfile | None) -> Quantity | None:
        halves = CONTEXT.divide(value.to("ml/h").value, Decimal("0.5"))
        return Quantity(
            halves.to_integral_value(rounding="ROUND_CEILING") * Decimal("0.5"), value.unit
        )


def test_a_hospital_can_plug_in_its_own_rule() -> None:
    registry = default_registry()
    registry.register("round_up_half_ml", RoundUpToHalfMl())
    policy = registry.get("round_up_half_ml")
    assert isinstance(policy, RoundingPolicy)
    assert policy.round(q("0.096", "ml/h"), None) == q("0.5", "ml/h")


def test_subclass_inherits_candidate_and_choice_defaults() -> None:
    class CustomRule(RoundingPolicy):
        def round(self, value: Quantity, device: DeviceProfile | None) -> Quantity | None:
            return value if device is not None else None

    rule = CustomRule()
    value = q("0.09", "ml/h")
    assert rule.offers_choice is False
    assert rule.candidates(value, PUMP) == (value,)
    assert rule.candidates(value, None) == ()


def test_registry() -> None:
    registry = RoundingPolicyRegistry()
    assert registry.keys() == {"none"}
    assert isinstance(registry.get("none"), NoAutoRounding)
    with pytest.raises(UnknownRoundingPolicyError):
        registry.get("nearest_pump_step")
    with pytest.raises(ValueError, match="already"):
        registry.register("none", NoAutoRounding())
    with pytest.raises(ValueError, match="empty"):
        registry.register(" ", NoAutoRounding())


def test_registry_keys() -> None:
    assert default_registry().keys() == frozenset(
        {"none", "nearest_pump_step", "nearest_step", "choose_step"}
    )
