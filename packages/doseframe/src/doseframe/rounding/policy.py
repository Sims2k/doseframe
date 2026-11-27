"""Hot-spot 2: rounding rules (Strategy), the safe default (Null Object), and the registry."""

from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Decimal
from typing import Protocol, runtime_checkable

from doseframe.calculation import neighbouring_steps
from doseframe.protocols.device import DeviceProfile
from doseframe.units import CONTEXT, DoseframeError, Quantity


@runtime_checkable
class RoundingPolicy(Protocol):
    """Turns an exact value into one that is actually given, or suggests nothing (None).

    `value` is any quantity: a pump rate, or a single dose for a rule that rounds to vials.
    """

    def round(self, value: Quantity, device: DeviceProfile | None) -> Quantity | None: ...


class NoAutoRounding:
    """The framework default: never suggests a setting. No one approved a rounding decision."""

    offers_choice = False

    def round(self, value: Quantity, device: DeviceProfile | None) -> Quantity | None:
        return None

    def candidates(self, value: Quantity, device: DeviceProfile | None) -> tuple[Quantity, ...]:
        return ()


class NearestStepRounding:
    """The nearest multiple of the device's step: a pump's setting step or a syringe's scale.

    `floor_one_step` keeps a running infusion from rounding to zero. Single doses switch it off,
    so a dose too small to draw rounds to 0 ml and is blocked instead of multiplied (V2-18).
    """

    offers_choice = False

    def __init__(self, floor_one_step: bool = True) -> None:
        self._floor = floor_one_step

    def round(self, value: Quantity, device: DeviceProfile | None) -> Quantity | None:
        if device is None or device.step_size is None:
            return None
        step = device.step_size
        in_steps = CONTEXT.divide(value.to(step.unit).value, step.value)
        steps = in_steps.quantize(Decimal(1), rounding=ROUND_HALF_EVEN, context=CONTEXT)
        if self._floor:
            steps = max(steps, Decimal(1))
        return Quantity(CONTEXT.multiply(steps, step.value), step.unit).to(value.unit)

    def candidates(self, value: Quantity, device: DeviceProfile | None) -> tuple[Quantity, ...]:
        rounded = self.round(value, device)
        return () if rounded is None else (rounded,)


class ChooseStep(NoAutoRounding):
    """Offer the adjacent device steps for a person to choose."""

    offers_choice = True

    def candidates(self, value: Quantity, device: DeviceProfile | None) -> tuple[Quantity, ...]:
        if device is None or device.step_size is None:
            return ()
        return neighbouring_steps(value, device.step_size)


class UnknownRoundingPolicyError(DoseframeError):
    """A protocol names a rounding rule that no one registered."""


class RoundingPolicyRegistry:
    """Maps the `rounding_policy_key` of a protocol (approved data) to a registered rule."""

    NONE = "none"

    def __init__(self) -> None:
        self._policies: dict[str, RoundingPolicy] = {self.NONE: NoAutoRounding()}

    def register(self, key: str, policy: RoundingPolicy) -> None:
        if not key.strip():
            raise ValueError("a rounding policy key must not be empty")
        if key in self._policies:
            raise ValueError(f"rounding policy {key!r} is already registered")
        self._policies[key] = policy

    def get(self, key: str) -> RoundingPolicy:
        try:
            return self._policies[key]
        except KeyError:
            raise UnknownRoundingPolicyError(f"no rounding policy registered as {key!r}") from None

    def keys(self) -> frozenset[str]:
        return frozenset(self._policies)


def default_registry() -> RoundingPolicyRegistry:
    """The framework's rules: "none" (default), "nearest_pump_step" (floor), "nearest_step"."""
    registry = RoundingPolicyRegistry()
    registry.register("nearest_pump_step", NearestStepRounding(floor_one_step=True))
    registry.register("nearest_step", NearestStepRounding(floor_one_step=False))
    registry.register("choose_step", ChooseStep())
    return registry
