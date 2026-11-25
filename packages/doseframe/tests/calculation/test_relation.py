from __future__ import annotations

from support import q

from doseframe.calculation import rate_to_dose
from doseframe.units import unit


def test_reverse_calculation_changes_time_before_amount() -> None:
    result = rate_to_dose(q("0.1", "ml/h"), q("2.4", "kg"), q("0.03", "mg/ml"), unit("µg/kg/min"))
    assert [step.key for step in result.steps] == [
        "to_amount",
        "per_weight",
        "to_time_unit",
        "to_amount_unit",
    ]
    hourly, per_minute, converted = result.steps[-3:]
    assert per_minute.operands == (hourly.result,)
    assert per_minute.result == hourly.result.to("mg/kg/min")
    assert converted.operands == (per_minute.result,)
    assert converted.result == hourly.result.to("µg/kg/min")
    assert result.value == converted.result
