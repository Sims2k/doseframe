from __future__ import annotations

from support import q

from doseframe import calculation


def test_neighbouring_steps_keep_zero_and_collapse_an_exact_step() -> None:
    step = q("0.1", "ml")
    neighbours = getattr(calculation, "neighbouring_steps", None)
    assert neighbours is not None
    assert neighbours(q("0.25", "ml"), step) == (q("0.2", "ml"), q("0.3", "ml"))
    assert neighbours(q("0.3", "ml"), step) == (q("0.3", "ml"),)
    assert neighbours(q("0.04", "ml"), step) == (q("0", "ml"), q("0.1", "ml"))
