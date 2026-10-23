"""Rounded suggestions obey the same limits as settings typed at the bedside (#3)."""

from __future__ import annotations

from dataclasses import replace

import pytest
from support import adrenaline_content, q
from world import PUMP, build_world, medication_id

from doseframe import CalculationRequest, CalculationResult, Limit, LimitTarget, Range, Severity


@pytest.mark.parametrize("restriction", ["dose", "setting", "rate", "capacity"])
def test_unsafe_suggestion_is_withheld_without_hiding_the_exact_rate(restriction: str) -> None:
    world = build_world()
    content = adrenaline_content(rounding_policy_key="nearest_pump_step")
    if restriction == "dose":
        content = replace(
            content,
            limits=(
                Limit(
                    LimitTarget.DOSE,
                    Severity.WARN,
                    "fictitious",
                    lower=q("0.01", "µg/kg/min"),
                    upper=q("0.0208", "µg/kg/min"),
                ),
                Limit(
                    LimitTarget.DOSE, Severity.BLOCK, "fictitious", upper=q("0.02083", "µg/kg/min")
                ),
            ),
        )
    elif restriction in {"setting", "rate"}:
        content = replace(
            content,
            limits=(
                *content.limits,
                Limit(
                    LimitTarget(restriction),
                    Severity.BLOCK,
                    "fictitious",
                    upper=q("0.099", "ml/h"),
                ),
            ),
        )
    else:
        profile = replace(
            PUMP, id="small-pump", settable_range=Range(q("0.01", "ml/h"), q("0.099", "ml/h"))
        )
        world.office.save_device_profile("eve", profile)
        content = replace(content, device_profile_id=profile.id)
    vid = world.publish(medication_id(world, "Adrenalin"), "Suggestion limit", content)
    result = world.calculate.execute(
        CalculationRequest(vid, q("2.4", "kg"), q("0.02", "µg/kg/min"))
    )
    assert isinstance(result, CalculationResult)
    assert result.is_usable()
    assert result.exact_rate is not None
    assert result.exact_rate.value == q("0.096", "ml/h")
    assert result.suggested_setting is None
    assert result.suggested_dose is None
    assert result.suggested_deviation_pct is None
    assert any(
        f.code == "suggestion_unavailable" and f.severity is Severity.WARN for f in result.findings
    )


def test_safe_suggestion_carries_its_delivered_dose_warning() -> None:
    world = build_world()
    content = adrenaline_content(
        rounding_policy_key="nearest_pump_step",
        limits=(
            Limit(
                LimitTarget.DOSE,
                Severity.WARN,
                "fictitious",
                lower=q("0.01", "µg/kg/min"),
                upper=q("0.0208", "µg/kg/min"),
            ),
            Limit(LimitTarget.DOSE, Severity.BLOCK, "fictitious", upper=q("2", "µg/kg/min")),
        ),
    )
    vid = world.publish(medication_id(world, "Adrenalin"), "Suggestion warning", content)
    result = world.calculate.execute(
        CalculationRequest(vid, q("2.4", "kg"), q("0.02", "µg/kg/min"))
    )
    assert isinstance(result, CalculationResult)
    assert result.is_usable()
    assert result.suggested_setting == q("0.1", "ml/h")
    assert any(
        f.code == "delivered_dose_above_limit" and f.severity is Severity.WARN
        for f in result.findings
    )


def test_rounding_to_zero_withholds_the_suggestion_instead_of_raising() -> None:
    world = build_world()
    content = adrenaline_content(rounding_policy_key="nearest_step")
    vid = world.publish(medication_id(world, "Adrenalin"), "Small rate", content)
    result = world.calculate.execute(
        CalculationRequest(vid, q("2.4", "kg"), q("0.0001", "µg/kg/min"))
    )
    assert isinstance(result, CalculationResult)
    assert result.is_usable()
    assert result.exact_rate is not None
    assert result.exact_rate.value == q("0.00048", "ml/h")
    assert result.suggested_setting is None
    assert result.suggested_dose is None
    assert result.suggested_deviation_pct is None
    assert any(f.code == "suggestion_unavailable" for f in result.findings)
