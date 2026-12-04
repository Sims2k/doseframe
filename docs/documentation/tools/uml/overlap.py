"""Geometry checks on a rendered view: boxes that overlap, lines through boxes, labels on lines.

Boxes come from the `.boxes` file LaTeX writes (`name x1 y1 x2 y2` in cm); lines are the routed
polylines per relation id (`Source-kind-Target`). Node names: `c-<Class>` class box,
`t-<Class>-<n>` a tag on that class, `l-/m1-/m2-<relation id>` label and multiplicities,
`p-<Pattern>` a collaboration ellipse.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

Point = tuple[float, float]
CLEARANCE = 0.2  # cm between two class boxes
LABEL_CLEARANCE = 0.03  # cm for small nodes
EPS = 1e-6


@dataclass(frozen=True)
class Box:
    x1: float
    y1: float
    x2: float
    y2: float

    @property
    def cx(self) -> float:
        return (self.x1 + self.x2) / 2

    @property
    def cy(self) -> float:
        return (self.y1 + self.y2) / 2

    def grown(self, d: float) -> Box:
        return Box(self.x1 - d, self.y1 - d, self.x2 + d, self.y2 + d)

    def intersects(self, other: Box) -> bool:
        return self.x1 < other.x2 and other.x1 < self.x2 and self.y1 < other.y2 and other.y1 < self.y2

    def hit_by(self, a: Point, b: Point) -> bool:
        """Whether the axis-aligned segment a-b passes through the inside of this box."""
        (ax, ay), (bx, by) = a, b
        if abs(ay - by) < EPS:
            return self.y1 + EPS < ay < self.y2 - EPS and min(ax, bx) < self.x2 - EPS and max(ax, bx) > self.x1 + EPS
        if abs(ax - bx) < EPS:
            return self.x1 + EPS < ax < self.x2 - EPS and min(ay, by) < self.y2 - EPS and max(ay, by) > self.y1 + EPS
        return False


def owner(name: str) -> str:
    """The class or relation a node belongs to (`t-Foo-1` -> `Foo`, `l-A-x-B` -> `A-x-B`)."""
    kind, _, rest = name.partition("-")
    if kind == "t":
        return rest.rsplit("-", 1)[0]
    return rest


def _endpoints(rel_id: str) -> set[str]:
    parts = rel_id.split("-")
    if parts[0] in {"pattern", "note"}:
        return {parts[1], parts[2]}
    return {parts[0], parts[-1]}


def _is_class_node(name: str) -> bool:
    return name.startswith("c-")


def _pair_ignored(a: str, b: str) -> bool:
    if owner(a) == owner(b):
        return True
    # a tag sits on the edge of its own class box
    for x, y in ((a, b), (b, a)):
        if x.startswith("t-") and _is_class_node(y) and owner(x) == owner(y):
            return True
    return False


def _segments(line: list[Point]) -> list[tuple[Point, Point]]:
    return list(zip(line, line[1:], strict=False))


def _collinear_overlap(s: tuple[Point, Point], t: tuple[Point, Point]) -> bool:
    (a, b), (c, d) = s, t
    if abs(a[1] - b[1]) < EPS and abs(c[1] - d[1]) < EPS and abs(a[1] - c[1]) < EPS:
        lo, hi = max(min(a[0], b[0]), min(c[0], d[0])), min(max(a[0], b[0]), max(c[0], d[0]))
        return hi - lo > 0.05
    if abs(a[0] - b[0]) < EPS and abs(c[0] - d[0]) < EPS and abs(a[0] - c[0]) < EPS:
        lo, hi = max(min(a[1], b[1]), min(c[1], d[1])), min(max(a[1], b[1]), max(c[1], d[1]))
        return hi - lo > 0.05
    return False


def _shares_target_tree(i: str, j: str) -> bool:
    """Generalizations or realizations into the same parent may share their trunk (UML tree style)."""
    pi, pj = i.split("-"), j.split("-")
    tree = {"generalization", "realization"}
    return pi[1] in tree and pi[1] == pj[1] and pi[-1] == pj[-1]


def check_overlaps(boxes: dict[str, Box], lines: dict[str, list[Point]]) -> list[str]:
    problems: list[str] = []
    for (a, ba), (b, bb) in combinations(sorted(boxes.items()), 2):
        if _pair_ignored(a, b):
            continue
        gap = CLEARANCE if _is_class_node(a) and _is_class_node(b) else LABEL_CLEARANCE
        if ba.grown(gap / 2).intersects(bb.grown(gap / 2)):
            problems.append(f"{a} overlaps {b}")
    for rel_id, line in sorted(lines.items()):
        segments = _segments(line)
        if any(abs(p[0] - q[0]) > EPS and abs(p[1] - q[1]) > EPS for p, q in segments):
            problems.append(f"{rel_id} is not orthogonal")
            continue
        ends = _endpoints(rel_id)
        for name, box in sorted(boxes.items()):
            own = owner(name)
            if own == rel_id:
                if name.startswith("l-") and any(box.hit_by(p, q) or _touches(box, p, q) for p, q in segments):
                    problems.append(f"{name} sits on {rel_id}")
                continue
            if _is_class_node(name) and own in ends:
                continue
            if name.startswith("t-") and own in ends:
                continue
            if any(box.hit_by(p, q) for p, q in segments):
                problems.append(f"{rel_id} crosses {name}")
    for (i, li), (j, lj) in combinations(sorted(lines.items()), 2):
        if _shares_target_tree(i, j):
            continue
        if any(_collinear_overlap(s, t) for s in _segments(li) for t in _segments(lj)):
            problems.append(f"{i} runs on {j}")
    return problems


def _touches(box: Box, a: Point, b: Point) -> bool:
    return box.grown(0.02).hit_by(a, b)


def read_boxes(text: str) -> dict[str, Box]:
    """Parse `name x1 y1 x2 y2` lines (pt) into boxes in cm."""
    boxes = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 5:
            x1, y1, x2, y2 = (float(v.removesuffix("pt")) / 28.4528 for v in parts[1:])
            boxes[parts[0]] = Box(x1, y1, x2, y2)
    return boxes
