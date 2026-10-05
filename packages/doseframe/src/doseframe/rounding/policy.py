"""Hot-spot 2: rounding rules (Strategy), the safe default (Null Object), and the registry."""

from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Decimal
from typing import Protocol, runtime_checkable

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

    def round(self, value: Quantity, device: DeviceProfile | None) -> Quantity | None:
        return None


class NearestPumpStepRounding:
    """The nearest multiple of the pump's step size, from the device profile."""

    def round(self, value: Quantity, device: DeviceProfile | None) -> Quantity | None:
        if device is None or device.step_size is None:
            return None
        step = device.step_size
        in_steps = CONTEXT.divide(value.to(step.unit).value, step.value)
        # Never round a running infusion down to zero: the smallest setting is one step.
        steps = max(
            in_steps.quantize(Decimal(1), rounding=ROUND_HALF_EVEN, context=CONTEXT), Decimal(1)
        )
        return Quantity(CONTEXT.multiply(steps, step.value), step.unit).to(value.unit)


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
    """A registry with the framework's default rules: "none" and "nearest_pump_step"."""
    registry = RoundingPolicyRegistry()
    registry.register("nearest_pump_step", NearestPumpStepRounding())
    return registry
