"""The protocol content codec (spec Section 9.2)."""

from __future__ import annotations

from typing import Any

import pytest

from doseframe import DeviceProfile, VersionContent
from doseframe_hospital.adapters.persistence.codec import CodecError, ContentCodec
from doseframe_hospital.seed.loader import seed_data

CODEC = ContentCodec()


def seed_contents() -> list[dict[str, Any]]:
    return [p["content"] for m in seed_data()["medications"] for p in m["protocols"]]


@pytest.mark.parametrize("raw", seed_contents())
def test_seed_contents_round_trip(raw: dict[str, Any]) -> None:
    content = CODEC.decode_content(raw)
    assert isinstance(content, VersionContent)
    assert content.fictitious
    assert CODEC.encode(content) == raw
    assert all(f.severity.name != "BLOCK" for f in content.validate({"none", "nearest_pump_step"}))


def test_device_profile_round_trip() -> None:
    raw = seed_data()["device_profiles"][0]
    profile = CODEC.decode(DeviceProfile, raw)
    assert profile.low_rate_warning_below is not None
    assert str(profile.low_rate_warning_below) == "0.1 ml/h"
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
