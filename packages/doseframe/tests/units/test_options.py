from __future__ import annotations

from doseframe.units import dose_unit_options, result_units, unit


def test_default_first_then_usual_then_the_rest() -> None:
    options = dose_unit_options(unit("µg/kg/min"), [unit("µg/kg/h")])
    assert options.default == unit("µg/kg/min")
    assert options.usual == (unit("µg/kg/h"),)
    assert unit("mg/kg/d") in options.more
    assert unit("µg/kg/min") not in options.more
    assert unit("µg/kg/h") not in options.more


def test_only_the_same_kind_of_unit() -> None:
    options = dose_unit_options(unit("µg/kg/min"))
    assert all(u.is_compatible(unit("µg/kg/min")) for u in options.more)
    assert unit("IU/kg/h") not in options.more
    assert unit("µg/min") not in options.more


def test_absolute_doses_offer_absolute_units() -> None:
    assert unit("mg/h") in dose_unit_options(unit("mg/d")).more


def test_result_units_without_usual_units() -> None:
    assert result_units(unit("µg/kg/min"), []) == (unit("µg/kg/min"),)
    assert result_units(unit("µg/kg/min"), [unit("µg/kg/h"), unit("µg/kg/min")]) == (
        unit("µg/kg/min"),
        unit("µg/kg/h"),
    )
