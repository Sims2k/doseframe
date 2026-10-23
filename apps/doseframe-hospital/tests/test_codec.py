"""The protocol content codec (spec Section 9.2)."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from typing import Any

import pytest
from app_support import adrenaline_like, ampicillin_json

from doseframe import (
    CaseDirection,
    DeviceProfile,
    SingleDoseScheme,
    SingleDoseSetup,
    VersionContent,
    default_registry,
    parse_unit,
)
from doseframe_hospital.adapters.persistence.codec import CodecError, ContentCodec
from doseframe_hospital.infrastructure.container import DoseframeContainer
from doseframe_hospital.seed.loader import seed_data

CODEC = ContentCodec()
REGISTRY = default_registry()


@pytest.fixture
def codec() -> ContentCodec:
    return ContentCodec()


def seed_contents() -> list[dict[str, Any]]:
    return [p["content"] for m in seed_data()["medications"] for p in m["protocols"]]


@pytest.mark.parametrize("raw", seed_contents())
def test_seed_contents_round_trip(raw: dict[str, Any]) -> None:
    content = CODEC.decode_content(raw)
    assert isinstance(content, VersionContent)
    assert content.fictitious
    assert CODEC.encode(content) == raw
    profiles = {p["id"]: CODEC.decode(DeviceProfile, p) for p in seed_data()["device_profiles"]}
    setup = SingleDoseSetup(
        REGISTRY.get(content.rounding_policy_key), profiles.get(content.device_profile_id)
    )
    assert all(f.severity.name != "BLOCK" for f in content.validate(REGISTRY.keys(), setup))


def test_single_dose_content_round_trips(container: DoseframeContainer) -> None:
    content = CODEC.decode_content(ampicillin_json(container))
    assert isinstance(content.scheme, SingleDoseScheme)
    assert content.scheme.doses_per_day == 3
    assert content.max_rounding_deviation_pct == Decimal("15")
    [case] = content.reference_cases
    assert case.direction is CaseDirection.DAILY_DOSE_TO_ADMINISTRATION
    assert case.stock_label == "Ampicillin 100 mg/ml (fictitious)"
    assert str(case.expected_volume) == "1.1 ml"
    assert CODEC.encode(content) == ampicillin_json(container)


def test_device_profile_round_trip() -> None:
    raw = seed_data()["device_profiles"][0]
    profile = CODEC.decode(DeviceProfile, raw)
    assert profile.low_rate_warning_below is not None
    assert str(profile.low_rate_warning_below) == "0.01 ml/h"
    assert CODEC.encode(profile) == raw


def mutate(path: list[str | int], value: object) -> dict[str, Any]:
    import copy  # noqa: PLC0415

    raw = copy.deepcopy(seed_contents()[0])
    target: Any = raw
    for key in path[:-1]:
        target = target[key]
    if value is KeyError:
        del target[path[-1]]
    else:
        target[path[-1]] = value
    return raw


@pytest.mark.parametrize(
    ("path", "value", "message"),
    [
        (["scheme", "final_volume"], {"value": 50, "unit": "ml"}, "scheme.final_volume"),
        (["scheme", "final_volume"], {"value": "50", "unit": "litre"}, "scheme.final_volume"),
        (["scheme", "kind"], "body_surface_area", "scheme.kind"),
        (["review_due"], "next year", "review_due"),
        (["dose_unit"], 42, "dose_unit"),
        (["fictitious"], "yes", "fictitious"),
        (["limits", 0, "severity"], 7, "limits[0].severity"),
        (["scheme", "surprise"], 1, "unknown fields"),
        (["dose_unit"], KeyError, "dose_unit: missing"),
        (["reference_cases"], {"a": 1}, "reference_cases"),
    ],
)
def test_invalid_content_is_refused_with_a_path(
    path: list[str | int], value: object, message: str
) -> None:
    with pytest.raises(CodecError, match=message.replace("[", r"\[").replace("]", r"\]")):
        CODEC.decode_content(mutate(path, value))


def test_value_object_that_refuses_its_data() -> None:
    from doseframe import Quantity  # noqa: PLC0415

    raw = {"value": "1", "unit": "ml"}
    assert CODEC.decode(Quantity, raw) == Quantity.of("1", "ml")
    with pytest.raises(CodecError):
        CODEC.decode(Quantity, {"value": "1"})
    with pytest.raises(CodecError):
        CODEC.encode(object())
    with pytest.raises(CodecError):
        CODEC.decode(complex, 1)
    with pytest.raises(CodecError):
        CODEC.decode(int, True)


def test_decimal_round_trip(codec: ContentCodec) -> None:
    content = replace(adrenaline_like(codec), max_rounding_deviation_pct=Decimal("15"))
    data = codec.encode(content)
    assert isinstance(data, dict)
    assert data["max_rounding_deviation_pct"] == "15"
    assert codec.decode_content(data).max_rounding_deviation_pct == Decimal("15")


def test_decimal_none_round_trip(codec: ContentCodec) -> None:
    data = codec.encode(adrenaline_like(codec))
    assert isinstance(data, dict)
    assert data["max_rounding_deviation_pct"] is None
    assert codec.decode_content(data).max_rounding_deviation_pct is None


@pytest.mark.parametrize("raw", [15, 15.0, True, "NaN", "Infinity", "1e3", "15,0", ""])
def test_decimal_refuses_other_forms(codec: ContentCodec, raw: object) -> None:
    encoded = codec.encode(adrenaline_like(codec))
    assert isinstance(encoded, dict)
    data = {**encoded, "max_rounding_deviation_pct": raw}
    with pytest.raises(CodecError, match="max_rounding_deviation_pct"):
        codec.decode_content(data)


def test_usual_units_round_trip(codec: ContentCodec) -> None:
    content = replace(adrenaline_like(codec), usual_dose_units=(parse_unit("µg/kg/h"),))
    assert codec.decode_content(codec.encode(content)).usual_dose_units == (parse_unit("µg/kg/h"),)
