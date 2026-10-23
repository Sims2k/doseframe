"""Architecture rule (spec Section 12): no code chooses behaviour by the kind of a plug-in.

Choosing a formula or rounding rule by checking a concrete class or a key string would quietly
undo the hot-spots. Registries are the only place keys are looked up.
"""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SOURCES = [ROOT / "packages/doseframe/src", ROOT / "apps/doseframe-hospital/src"]
PLUG_INS = {
    "StandardConcentrationScheme",
    "IndividualPreparationScheme",
    "TwoStepPreparationScheme",
    "SingleDoseScheme",
    "DividedDailyDoseStrategy",
    "StandardConcentrationStrategy",
    "IndividualPreparationStrategy",
    "TwoStepPreparationStrategy",
    "NoAutoRounding",
    "NearestStepRounding",
}
KEYS = {
    "standard_concentration",
    "individual_preparation",
    "two_step_preparation",
    "single_dose",
    "none",
    "nearest_pump_step",
    "nearest_step",
}


def violations() -> list[str]:
    found: list[str] = []
    for source in SOURCES:
        for path in source.rglob("*.py"):
            tree = ast.parse(path.read_text("utf-8"))
            for node in ast.walk(tree):
                if _isinstance_on_plug_in(node) or _compares_with_key(node):
                    found.append(f"{path.relative_to(ROOT)}:{getattr(node, 'lineno', 0)}")
    return found


def _isinstance_on_plug_in(node: ast.AST) -> bool:
    if not (isinstance(node, ast.Call) and getattr(node.func, "id", None) == "isinstance"):
        return False
    classes = node.args[1] if len(node.args) > 1 else None
    names = {n.id for n in ast.walk(classes) if isinstance(n, ast.Name)} if classes else set()
    return bool(names & PLUG_INS)


def _compares_with_key(node: ast.AST) -> bool:
    if not isinstance(node, ast.Compare):
        return False
    operands = [node.left, *node.comparators]
    return any(isinstance(o, ast.Constant) and o.value in KEYS for o in operands)


def test_no_dispatch_on_plug_in_kind() -> None:
    assert violations() == []


def test_the_rule_detects_a_violation() -> None:
    bad = ast.parse("if scheme.key == 'two_step_preparation': pass\nisinstance(s, NoAutoRounding)")
    nodes = list(ast.walk(bad))
    assert any(_compares_with_key(n) for n in nodes)
    assert any(_isinstance_on_plug_in(n) for n in nodes)


def test_detector_flags_the_new_names() -> None:
    tree = ast.parse(
        "if isinstance(rule, NearestStepRounding): pass\nif key == 'nearest_step': pass\n"
        "isinstance(s, SingleDoseScheme)"
    )
    flagged = [n for n in ast.walk(tree) if _isinstance_on_plug_in(n) or _compares_with_key(n)]
    assert len(flagged) == 3
