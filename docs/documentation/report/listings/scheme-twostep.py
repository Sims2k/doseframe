@dataclass(frozen=True, slots=True, kw_only=True)
class TwoStepPreparationScheme(InfusionScheme):
    key: ClassVar[str] = "two_step_preparation"

    dilution_product_volume: Quantity
    dilution_diluent_volume: Quantity
    intermediate_diluent: str
    preparation_factor: Quantity
    shelf_life_note: str = ""
    reference_rate: Quantity | None = None
    # ... intermediate_concentration(), named_strength() ...

    def create_calculation(self) -> CalculationStrategy:
        return TwoStepPreparationStrategy(
            self.preparation_factor,
            self.final_volume,
            self.intermediate_concentration(self.stock_solutions[0]),
        )
