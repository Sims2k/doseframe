"""Rounding: the rounding rule interface (hot-spot 2), the default rules, and their registry."""

from __future__ import annotations

from doseframe.rounding.policy import (
    ChooseStep,
    NearestStepRounding,
    NoAutoRounding,
    RoundingPolicy,
    RoundingPolicyRegistry,
    UnknownRoundingPolicyError,
    default_registry,
)

__all__ = [
    "ChooseStep",
    "NearestStepRounding",
    "NoAutoRounding",
    "RoundingPolicy",
    "RoundingPolicyRegistry",
    "UnknownRoundingPolicyError",
    "default_registry",
]
