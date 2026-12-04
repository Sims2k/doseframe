@dataclass(frozen=True, slots=True)
class TwoStepPreparationStrategy(_RelationStrategy):
    preparation_factor: Quantity
    final_volume: Quantity
    intermediate_concentration: Quantity

    def concentration_for(self, weight: Quantity) -> Derivation:
        relation.require_positive(weight, Role.WEIGHT, "weight")
        amount = self.preparation_factor * weight
        stock_volume = amount / self.intermediate_concentration
        concentration = amount / self.final_volume
        return (
            Derivation(self.preparation_factor)
            .then(CalculationStep("drug_amount", "×", (self.preparation_factor, weight), amount))
            # ... stock_volume and final_concentration steps ...
