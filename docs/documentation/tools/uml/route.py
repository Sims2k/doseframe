"""Orthogonal routing of relations between measured class boxes.

Each relation gets a polyline from the border of its source box to the border of its target box
with horizontal and vertical segments only. Candidates: straight, one elbow, or a Z with a
middle segment in the gap between the boxes; the cheapest candidate wins (crossings of other
boxes first, then lines running on earlier lines, then attach points too close, then length).
A view can fix a route by giving interior waypoints in `View.routes[relation_id]`.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from tools.uml.model import Relation
from tools.uml.overlap import Box, Point, _collinear_overlap

FRACTIONS = (0.5, 0.35, 0.65, 0.25, 0.75, 0.15, 0.85)
MIN_ATTACH_GAP = 0.3  # cm between two attach points on one box
TREE = {"generalization", "realization"}


def visible_relations(view, relations: Iterable[Relation]) -> list[Relation]:
    shown = set(view.members) | set(view.ghosts)
    omit = getattr(view, "omit", frozenset())
    return [r for r in relations if r.source in shown and r.target in shown and r.id not in omit]


def pattern_links(view, patterns) -> list[tuple[str, str, str]]:
    """(link id, pattern node key, participant) for every pattern drawn in the view."""
    shown = set(view.members) | set(view.ghosts)
    links = []
    for p in patterns:
        if p.name in view.patterns:
            key = pattern_key(p.name)
            links += [(f"pattern-{key}-{c}", key, c) for c in p.participants if c in shown]
    return links


def pattern_key(name: str) -> str:
    return name.replace(" ", "")


def _span(lo: float, hi: float, margin: float) -> list[float]:
    lo, hi = lo + margin, hi - margin
    if hi < lo:
        return []
    return [lo + f * (hi - lo) for f in FRACTIONS]


def _length(line: Sequence[Point]) -> float:
    return sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in zip(line, line[1:], strict=False))


def channel_candidates(a: Box, b: Box, lanes) -> list[list[Point]]:
    """Long routes through the gaps between package areas: out of a to a horizontal lane, along it to a
    vertical lane, along that to a second horizontal lane, then into b."""
    xs, ys = lanes
    out: list[list[Point]] = []
    near = lambda vals, c, n: sorted(vals, key=lambda v: abs(v - c))[:n]  # noqa: E731
    for ly1 in near(ys, a.cy, 2):
        for ly2 in near(ys, b.cy, 2):
            for lx in near(xs, (a.cx + b.cx) / 2, 3):
                for d in (0.0, 0.3, -0.3, 0.6, -0.6, 0.9, -0.9):
                    for xa in _span(a.x1, a.x2, 0.15)[:3]:
                        for xb in _span(b.x1, b.x2, 0.15)[:3]:
                            y1, y2, x = ly1 + d, ly2 + d, lx + d
                            sa = (xa, a.y2 if y1 > a.cy else a.y1)
                            eb = (xb, b.y2 if y2 > b.cy else b.y1)
                            out.append(_simplify([sa, (xa, y1), (x, y1), (x, y2), (xb, y2), eb]))
    return out


def candidates(a: Box, b: Box) -> list[list[Point]]:
    """Orthogonal polylines from the border of a to the border of b."""
    out: list[list[Point]] = []
    m = 0.15
    # straight vertical
    lo, hi = max(a.x1, b.x1), min(a.x2, b.x2)
    for x in _span(lo, hi, m):
        if b.y2 <= a.y1:
            out.append([(x, a.y1), (x, b.y2)])
        elif a.y2 <= b.y1:
            out.append([(x, a.y2), (x, b.y1)])
    # straight horizontal
    lo, hi = max(a.y1, b.y1), min(a.y2, b.y2)
    for y in _span(lo, hi, m):
        if b.x2 <= a.x1:
            out.append([(a.x1, y), (b.x2, y)])
        elif a.x2 <= b.x1:
            out.append([(a.x2, y), (b.x1, y)])
    # elbow: leave a vertically, enter b horizontally
    for x in _span(a.x1, a.x2, m):
        for y in _span(b.y1, b.y2, m):
            if a.y1 <= y <= a.y2 or b.x1 <= x <= b.x2:
                continue
            start = (x, a.y1 if y < a.y1 else a.y2)
            end = (b.x2 if x > b.x2 else b.x1, y)
            out.append([start, (x, y), end])
    # elbow: leave a horizontally, enter b vertically
    for y in _span(a.y1, a.y2, m):
        for x in _span(b.x1, b.x2, m):
            if a.x1 <= x <= a.x2 or b.y1 <= y <= b.y2:
                continue
            start = (a.x1 if x < a.x1 else a.x2, y)
            end = (x, b.y2 if y > b.y2 else b.y1)
            out.append([start, (x, y), end])
    # Z with a horizontal middle in the vertical gap
    if b.y2 < a.y1 or a.y2 < b.y1:
        top, bottom = (a, b) if a.y1 > b.y2 else (b, a)
        gap_lo, gap_hi = bottom.y2, top.y1
        for ym in _span(gap_lo, gap_hi, 0.25):
            for xa in _span(a.x1, a.x2, m)[:5]:
                for xb in _span(b.x1, b.x2, m)[:5]:
                    sa = (xa, a.y1 if a is top else a.y2)
                    eb = (xb, b.y2 if b is bottom else b.y1)
                    out.append([sa, (xa, ym), (xb, ym), eb])
    # Z with a vertical middle in the horizontal gap
    if b.x2 < a.x1 or a.x2 < b.x1:
        left, right = (a, b) if a.x2 < b.x1 else (b, a)
        gap_lo, gap_hi = left.x2, right.x1
        for xm in _span(gap_lo, gap_hi, 0.25):
            for ya in _span(a.y1, a.y2, m)[:5]:
                for yb in _span(b.y1, b.y2, m)[:5]:
                    sa = (a.x2 if a is left else a.x1, ya)
                    eb = (b.x1 if b is right else b.x2, yb)
                    out.append([sa, (xm, ya), (xm, yb), eb])
    # C-shaped detours around both boxes (out of one side, back into the same side)
    for d in (0.5, 0.9, 1.4):
        for ya in _span(a.y1, a.y2, m)[:3]:
            for yb in _span(b.y1, b.y2, m)[:3]:
                xl = min(a.x1, b.x1) - d
                out.append([(a.x1, ya), (xl, ya), (xl, yb), (b.x1, yb)])
                xr = max(a.x2, b.x2) + d
                out.append([(a.x2, ya), (xr, ya), (xr, yb), (b.x2, yb)])
        for xa in _span(a.x1, a.x2, m)[:3]:
            for xb in _span(b.x1, b.x2, m)[:3]:
                yt = max(a.y2, b.y2) + d
                out.append([(xa, a.y2), (xa, yt), (xb, yt), (xb, b.y2)])
                yb_ = min(a.y1, b.y1) - d
                out.append([(xa, a.y1), (xa, yb_), (xb, yb_), (xb, b.y1)])
    return [_simplify(line) for line in out]


def _simplify(line: list[Point]) -> list[Point]:
    out = [line[0]]
    for p in line[1:]:
        if abs(p[0] - out[-1][0]) < 1e-9 and abs(p[1] - out[-1][1]) < 1e-9:
            continue
        out.append(p)
    # drop middle points of straight runs
    i = 1
    while i < len(out) - 1:
        a, b, c = out[i - 1], out[i], out[i + 1]
        if (abs(a[0] - b[0]) < 1e-9 and abs(b[0] - c[0]) < 1e-9) or (
            abs(a[1] - b[1]) < 1e-9 and abs(b[1] - c[1]) < 1e-9
        ):
            out.pop(i)
        else:
            i += 1
    return out


def through(a: Box, b: Box, waypoints: Sequence[Point]) -> list[Point]:
    """A fixed route: border of a, the waypoints, border of b (first and last legs straight)."""

    def exit_point(box: Box, p: Point) -> Point:
        x, y = p
        if box.x1 <= x <= box.x2:
            return (x, box.y1 if y < box.y1 else box.y2)
        return (box.x1 if x < box.x1 else box.x2, y)

    return _simplify([exit_point(a, waypoints[0]), *waypoints, exit_point(b, waypoints[-1])])


def _segments(line):
    return list(zip(line, line[1:], strict=False))


def _obstacles(boxes: dict[str, Box]) -> list[tuple[str, tuple[float, float, float, float]]]:
    out = []
    for name, box in boxes.items():
        if name.startswith(("c-", "t-", "p-", "n-")):
            own = name.split("-", 1)[1]
            if name.startswith("t-"):
                own = own.rsplit("-", 1)[0]
            g = box.grown(0.05)
            out.append((own, (g.x1, g.y1, g.x2, g.y2)))
    return out


def _hit(r: tuple[float, float, float, float], p: Point, q: Point) -> bool:
    x1, y1, x2, y2 = r
    (ax, ay), (bx, by) = p, q
    if abs(ay - by) < 1e-9:
        return y1 < ay < y2 and min(ax, bx) < x2 and max(ax, bx) > x1
    return x1 < ax < x2 and min(ay, by) < y2 and max(ay, by) > y1


def _crossings(line, obstacles, ends: set[str]) -> int:
    segs = _segments(line)
    return sum(1 for own, r in obstacles if own not in ends for p, q in segs if _hit(r, p, q))


def route_view(view, boxes: dict[str, Box], relations: Iterable[Relation] = (), links=(), notes=()) -> dict[str, list[Point]]:
    """Polylines per relation id (and per pattern link id) for one view."""
    jobs: list[tuple[str, str, str, str]] = []  # (id, source node, target node, kind)
    for r in visible_relations(view, relations):
        jobs.append((r.id, f"c-{r.source}", f"c-{r.target}", r.kind))
    for link_id, key, participant in links:
        jobs.append((link_id, f"p-{key}", f"c-{participant}", "pattern"))
    for link_id, key, cls in notes:
        jobs.append((link_id, f"n-{key}", f"c-{cls}", "note"))
    jobs = [j for j in jobs if j[1] in boxes and j[2] in boxes]  # nodes not measured are not drawn
    # fixed routes first, then shortest distance first
    def dist(job):
        a, b = boxes[job[1]], boxes[job[2]]
        return (job[0] not in view.routes, abs(a.cx - b.cx) + abs(a.cy - b.cy))

    jobs.sort(key=dist)
    obstacles = _obstacles(boxes)
    lines: dict[str, list[Point]] = {}
    attach: dict[str, list[tuple[Point, str]]] = {}
    for rel_id, src, tgt, kind in jobs:
        a, b = boxes[src], boxes[tgt]
        ends = {src.split("-", 1)[1], tgt.split("-", 1)[1]}
        if rel_id in view.routes:
            lines[rel_id] = through(a, b, view.routes[rel_id])
        else:
            best, best_cost = None, None
            options = sorted(candidates(a, b), key=_length)
            lanes = getattr(view, "lanes", None)
            if lanes:
                options = options + sorted(channel_candidates(a, b, lanes), key=_length)
            for line in sorted(options, key=_length):
                cost = _length(line)
                if best_cost is not None and cost >= best_cost:
                    break
                cost += 1000 * _crossings(line, obstacles, ends)
                for other_id, other in lines.items():
                    if kind in TREE and other_id.split("-")[1] == kind and other_id.endswith(f"-{tgt[2:]}"):
                        continue
                    cost += 300 * sum(_collinear_overlap(s, t) for s in _segments(line) for t in _segments(other))
                for node, p in ((src, line[0]), (tgt, line[-1])):
                    for q, other_kind in attach.get(node, []):
                        shared_tree = kind in TREE and other_kind == kind and node == tgt
                        if not shared_tree and abs(p[0] - q[0]) + abs(p[1] - q[1]) < MIN_ATTACH_GAP:
                            cost += 200
                if best_cost is None or cost < best_cost:
                    best, best_cost = line, cost
            if best is None:  # boxes overlap: fall back to centres
                best = [(a.cx, a.cy), (b.cx, b.cy)]
            lines[rel_id] = best
        attach.setdefault(src, []).append((lines[rel_id][0], kind))
        attach.setdefault(tgt, []).append((lines[rel_id][-1], kind))
    return lines
