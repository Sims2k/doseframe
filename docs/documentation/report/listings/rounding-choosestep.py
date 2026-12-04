class ChooseStep(NoAutoRounding):
    """Offer the adjacent device steps for a person to choose."""

    offers_choice = True

    def candidates(self, value: Quantity, device: DeviceProfile | None) -> tuple[Quantity, ...]:
        if device is None or device.step_size is None:
            return ()
        return neighbouring_steps(value, device.step_size)


def default_registry() -> RoundingPolicyRegistry:
    """The framework's rules: "none" (default), "nearest_pump_step" (floor), "nearest_step"."""
    registry = RoundingPolicyRegistry()
    registry.register("nearest_pump_step", NearestStepRounding(floor_one_step=True))
    registry.register("nearest_step", NearestStepRounding(floor_one_step=False))
    registry.register("choose_step", ChooseStep())
    return registry
