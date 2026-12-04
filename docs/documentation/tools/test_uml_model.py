from __future__ import annotations

from tools.uml.classes import CLASSES, PATTERNS, RELATIONS, ROOTS
from tools.uml.model import Relation, UmlClass
from tools.uml.verify import verify


def test_model_matches_code():
    assert verify(CLASSES, RELATIONS, ROOTS) == []


def test_protocol_drawn_as_abstract_is_reported(tmp_path):
    (tmp_path / "m.py").write_text("from typing import Protocol\nclass P(Protocol):\n    def f(self): ...\n")
    bad = UmlClass("P", "abstract", "hot", "E", "V1", "fw", "m.P", operations=("f()",))
    assert "P: code says interface, model says abstract" in verify((bad,), (), {"m": tmp_path})


def test_missing_member_is_reported(tmp_path):
    (tmp_path / "m.py").write_text("class P:\n    x: int\n    def f(self): ...\n")
    bad = UmlClass("P", "class", "frozen", "E", "V1", "fw", "m.P", attributes=("x : int",), operations=("g()",))
    assert verify((bad,), (), {"m": tmp_path}) == ["P: no member g"]


def test_missing_class_is_reported(tmp_path):
    (tmp_path / "m.py").write_text("class Q: ...\n")
    bad = UmlClass("P", "class", "frozen", "E", "V1", "fw", "m.P")
    assert verify((bad,), (), {"m": tmp_path}) == ["P: not found in m"]


def _two(tmp_path):
    (tmp_path / "m.py").write_text("class A: ...\nclass B: ...\n")
    return (
        UmlClass("A", "class", "frozen", "E", "V1", "fw", "m.A"),
        UmlClass("B", "class", "frozen", "E", "V1", "fw", "m.B"),
    )


def test_association_needs_both_multiplicities(tmp_path):
    rel = Relation("association", "A", "B", source_mult="1", label="has")
    assert verify(_two(tmp_path), (rel,), {"m": tmp_path}) == [
        "A-association-B: association needs both multiplicities"
    ]


def test_association_needs_a_label(tmp_path):
    rel = Relation("association", "A", "B", "1", "0..*")
    assert verify(_two(tmp_path), (rel,), {"m": tmp_path}) == ["A-association-B: association needs a label"]


def test_relation_endpoints_exist(tmp_path):
    rel = Relation("dependency", "A", "Nope", stereotype="use")
    assert "A-dependency-Nope: unknown target Nope" in verify(_two(tmp_path), (rel,), {"m": tmp_path})


def test_realization_target_must_be_interface(tmp_path):
    rel = Relation("realization", "A", "B")
    assert "A-realization-B: realization target B is not an interface" in verify(
        _two(tmp_path), (rel,), {"m": tmp_path}
    )


def test_generalization_has_no_multiplicities(tmp_path):
    rel = Relation("generalization", "A", "B", "1", "1")
    assert "A-generalization-B: generalization carries no multiplicities" in verify(
        _two(tmp_path), (rel,), {"m": tmp_path}
    )


def test_web_component_must_exist(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.tsx").write_text("export function Shown() {}\n")
    ok = UmlClass("Shown", "class", "instance", "F", "V1", "web", "web:src/a.tsx")
    gone = UmlClass("Gone", "class", "instance", "F", "V1", "web", "web:src/a.tsx")
    assert verify((ok, gone), (), {"web": tmp_path}) == ["Gone: not exported by src/a.tsx"]


def test_rounding_policy_is_abstract_hot_spot():
    rp = next(c for c in CLASSES if c.name == "RoundingPolicy")
    assert (rp.kind, rp.role) == ("abstract", "hot")


def test_factory_method_name():
    scheme = next(c for c in CLASSES if c.name == "InfusionScheme")
    assert any("create_calculation()" in op for op in scheme.operations)


def test_strategy_and_factory_method_are_separate_patterns():
    names = {p.name for p in PATTERNS}
    assert {"Strategy", "Factory Method"} <= names


def test_attributes_set_in_init_count_as_members(tmp_path):
    (tmp_path / "m.py").write_text("class P:\n    def __init__(self):\n        self.number = 1\n        self._hidden = 2\n")
    ok = UmlClass("P", "class", "frozen", "E", "V1", "fw", "m.P", attributes=("number : int",))
    assert verify((ok,), (), {"m": tmp_path}) == []


def test_pattern_roles_match_participants():
    for p in PATTERNS:
        assert len(p.roles) == len(p.participants), p.name
