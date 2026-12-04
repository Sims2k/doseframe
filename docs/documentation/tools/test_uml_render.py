from __future__ import annotations

from tools.uml.overlap import Box, check_overlaps
from tools.uml.render import render
from tools.uml.route import route_view
from tools.uml.views import VIEWS, View


def view_with(names, positions=None):
    positions = positions or {n: (i * 8.0, 0.0) for i, n in enumerate(names)}
    return View("t", "t", positions, {}, {}, {})


def fake_boxes(view, w=4.0, h=2.0):
    return {f"c-{n}": Box(x - w / 2, y - h / 2, x + w / 2, y + h / 2) for n, (x, y) in view.members.items()}


def test_interface_renders_stereotype_and_dashed_realization():
    v = view_with(["Check", "UnitCheck"], {"Check": (0, 0), "UnitCheck": (0, -5)})
    tex = render(v, fake_boxes(v))
    assert "«interface, hot spot 4»" in tex
    assert "uml realization" in tex


def test_abstract_name_is_italic():
    v = view_with(["RoundingPolicy", "NoAutoRounding"])
    assert r"\textit{RoundingPolicy}" in render(v)


def test_association_prints_both_multiplicities_and_label():
    v = view_with(["ProtocolVersion", "VersionContent"], {"ProtocolVersion": (0, 0), "VersionContent": (0, -6)})
    tex = render(v, fake_boxes(v))
    assert "{content}" in tex and "{1}" in tex
    assert "m1-ProtocolVersion-composition-VersionContent" in tex


def test_overlapping_boxes_fail():
    assert check_overlaps({"c-A": Box(0, 0, 2, 2), "c-B": Box(1, 1, 3, 3)}, {}) == ["c-A overlaps c-B"]


def test_boxes_closer_than_clearance_fail():
    assert check_overlaps({"c-A": Box(0, 0, 2, 2), "c-B": Box(2.1, 0, 4, 2)}, {}) == ["c-A overlaps c-B"]


def test_route_through_third_box_fails():
    boxes = {"c-A": Box(-1, -1, 1, 1), "c-B": Box(9, -1, 11, 1), "c-C": Box(4, -1, 6, 1)}
    lines = {"A-association-B": [(1, 0), (9, 0)]}
    assert check_overlaps(boxes, lines) == ["A-association-B crosses c-C"]


def test_label_on_its_line_fails():
    boxes = {"c-A": Box(-1, -1, 1, 1), "c-B": Box(9, -1, 11, 1), "l-A-association-B": Box(4, -0.2, 6, 0.2)}
    lines = {"A-association-B": [(1, 0), (9, 0)]}
    assert check_overlaps(boxes, lines) == ["l-A-association-B sits on A-association-B"]


def test_diagonal_segment_fails():
    boxes = {"c-A": Box(-1, -1, 1, 1), "c-B": Box(9, 4, 11, 6)}
    assert check_overlaps(boxes, {"A-association-B": [(1, 0), (9, 5)]}) == ["A-association-B is not orthogonal"]


def test_collinear_lines_of_two_relations_fail():
    boxes = {"c-A": Box(-1, -1, 1, 1), "c-B": Box(9, -1, 11, 1)}
    lines = {"A-dependency-B": [(1, 0), (9, 0)], "A-association-B": [(1, 0), (9, 0)]}
    assert check_overlaps(boxes, lines) == ["A-association-B runs on A-dependency-B"]


def test_router_goes_around_a_box_in_the_way():
    v = View("t", "t", {"A": (0, 0), "B": (10, 0), "C": (5, 0)}, {}, {}, {})
    boxes = fake_boxes(v, w=2, h=2)
    from tools.uml.classes import RELATIONS  # noqa: F401  (relations come from the model)

    lines = route_view(v, boxes, relations=[_rel("A", "B")])
    assert check_overlaps(boxes, lines) == []


def test_views_cover_every_class_once_as_member():
    from tools.uml.classes import CLASSES

    members = [n for v in VIEWS for n in v.members]
    assert sorted(members) == sorted({c.name for c in CLASSES})


def test_every_relation_is_drawn_in_some_view():
    from tools.uml.classes import RELATIONS

    from tools.uml.route import visible_relations

    drawn = {r.id for v in VIEWS for r in visible_relations(v, RELATIONS)}
    missing = [r.id for r in RELATIONS if r.id not in drawn]
    assert missing == []


def _rel(a, b):
    from tools.uml.model import Relation

    return Relation("association", a, b, "1", "1", "x")
