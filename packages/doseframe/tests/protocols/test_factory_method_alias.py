"""Factory Method rename: create_calculation(), with create_strategy() kept as a deprecated alias.

0.2.0 plug-ins that define only create_strategy() must keep working (with a DeprecationWarning).
"""

from __future__ import annotations

import inspect
import warnings
from dataclasses import dataclass, fields
from typing import Any, ClassVar, cast

import pytest
from support import q

from doseframe.calculation import CalculationStrategy, StandardConcentrationStrategy
from doseframe.protocols import (
    InfusionScheme,
    Preparation,
    StandardConcentrationScheme,
    StockSolution,
)
from doseframe.units import Quantity


def _copy_fields(scheme: StandardConcentrationScheme) -> dict[str, Any]:
    return {f.name: getattr(scheme, f.name) for f in fields(scheme)}


def test_create_calculation_returns_the_scheme_strategy(
    example_a_scheme: StandardConcentrationScheme,
) -> None:
    assert isinstance(example_a_scheme.create_calculation(), StandardConcentrationStrategy)


def test_create_strategy_still_works_and_warns(
    example_a_scheme: StandardConcentrationScheme,
) -> None:
    with pytest.warns(DeprecationWarning, match="create_calculation"):
        strategy = example_a_scheme.create_strategy()
    assert isinstance(strategy, StandardConcentrationStrategy)


def test_plugin_defining_only_create_strategy_still_instantiates(
    example_a_scheme: StandardConcentrationScheme,
) -> None:
    with pytest.warns(DeprecationWarning, match="create_calculation"):

        @dataclass(frozen=True, slots=True, kw_only=True)
        class Legacy(StandardConcentrationScheme):
            key: ClassVar[str] = "legacy"

            def create_strategy(self) -> CalculationStrategy:
                return StandardConcentrationStrategy(q("1", "mg/ml"))

    scheme = Legacy(**_copy_fields(example_a_scheme))
    strategy = scheme.create_calculation()
    assert isinstance(strategy, StandardConcentrationStrategy)
    assert strategy.concentration_for(q("3", "kg")).value == q("1", "mg/ml")


def test_direct_infusion_plugin_with_only_create_strategy_is_not_abstract() -> None:
    with pytest.warns(DeprecationWarning, match="create_calculation"):

        @dataclass(frozen=True, slots=True, kw_only=True)
        class LegacyDirect(InfusionScheme):
            key: ClassVar[str] = "legacy_direct"

            def create_strategy(self) -> CalculationStrategy:
                return StandardConcentrationStrategy(q("1", "mg/ml"))

            def prepare(self, weight: Quantity, stock: StockSolution) -> Preparation:
                raise NotImplementedError

    assert inspect.isabstract(LegacyDirect) is False


def test_new_plugin_does_not_warn() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")

        @dataclass(frozen=True, slots=True, kw_only=True)
        class Modern(StandardConcentrationScheme):
            key: ClassVar[str] = "modern"

    assert not inspect.isabstract(Modern)


def test_legacy_plugin_delegating_to_super_does_not_recurse(
    example_a_scheme: StandardConcentrationScheme,
) -> None:
    with pytest.warns(DeprecationWarning, match="create_calculation"):

        @dataclass(frozen=True, slots=True, kw_only=True)
        class Wrapping(StandardConcentrationScheme):
            key: ClassVar[str] = "wrapping"

            def create_strategy(self) -> CalculationStrategy:
                return cast(CalculationStrategy, super(Wrapping, self).create_strategy())

    scheme = Wrapping(**_copy_fields(example_a_scheme))
    with pytest.warns(DeprecationWarning, match="create_calculation"):
        strategy = scheme.create_calculation()
    assert strategy == example_a_scheme.create_calculation()
