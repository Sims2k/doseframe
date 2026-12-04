"""Render one view of the class model as TikZ (UML 2.5 notation).

`render(view)` without boxes draws the class nodes only (pass 1, to measure them);
`render(view, boxes)` adds the routed relations, labels, multiplicities and pattern ellipses.
"""

from __future__ import annotations

from tools.uml.classes import CLASSES, PATTERNS, RELATIONS
from tools.uml.model import Relation, UmlClass
from tools.uml.overlap import Box, Point
from tools.uml.route import pattern_key, pattern_links, route_view, visible_relations

BY_NAME = {c.name: c for c in CLASSES}
ROLE = {"hot": "hot spot", "frozen": "frozen spot", "plugin": "plug-in", "instance": "instance"}
HOTSPOT = {"CalculationStrategy": 1, "SingleDoseStrategy": 1, "RoundingPolicy": 2, "PreparationScheme": 3,
           "InfusionScheme": 3, "SingleDoseScheme": 3, "Check": 4, "ProtocolRepository": 5}


def pattern_roles(name: str) -> list[str]:
    """`Strategy: ConcreteStrategy` for every pattern the class takes part in."""
    return [f"{p.name}: {role}" for p in PATTERNS for c, role in zip(p.participants, p.roles, strict=True)
            if c == name]
VCOLOR = {"V1": "umlVone", "V2": "umlVtwo", "V3": "umlVthree"}
CM_PER_CHAR = 0.118  # estimate for 6 pt sans labels


def tex(text: str) -> str:
    out = text
    for a, b in (("\\", r"\textbackslash{}"), ("_", r"\_"), ("&", r"\&"), ("%", r"\%"), ("#", r"\#"),
                 ("{", r"\{"), ("}", r"\}"), ("→", r"$\rightarrow$"), ("|", r"$\mid$")):
        out = out.replace(a, b)
    out = out.replace(r"\textbackslash\{\}", r"\textbackslash{}")
    return out.replace("\n  ", r"\\\quad ")


def stereotype(c: UmlClass) -> str:
    if c.source.startswith("web:"):
        first = "hook" if c.name.startswith("use") else "component" if c.name[0].isupper() and c.name != "ApiError" else "class"
        words = [first] if first != "class" else []
    else:
        words = [] if c.kind == "class" else [c.kind]
    words.append(ROLE[c.role] + (f" {HOTSPOT[c.name]}" if c.name in HOTSPOT else ""))
    return "«" + ", ".join(words) + "»"


def _name(c: UmlClass) -> str:
    name = tex(c.name)
    return rf"\textbf{{\textit{{{name}}}}}" if c.kind == "abstract" else rf"\textbf{{{name}}}"


def class_node(c: UmlClass, x: float, y: float) -> str:
    fill = "uml instance" if c.role == "instance" else "uml framework"
    head = rf"{{\fontsize{{5.5}}{{6.5}}\selectfont {tex(stereotype(c))}}}\\{_name(c)}"
    if c.source.startswith("web:") and not c.attributes and not c.operations:
        body = rf"\node[uml single, {fill}] (c-{c.name}) at ({x:.2f},{y:.2f}) {{{head}}};"
    else:
        attrs = r"\\".join(tex(a) for a in c.attributes)
        ops = r"\\".join(tex(o) for o in c.operations)
        body = (rf"\node[uml class, {fill}] (c-{c.name}) at ({x:.2f},{y:.2f}) {{{head}"
                rf"\nodepart{{two}}{attrs}\nodepart{{three}}{ops}}};")
    version = c.version + (f"→{c.changed_in}" if c.changed_in else "")
    color = VCOLOR[c.changed_in or c.version]
    tags = (rf"\node[uml tag, fill=umlRing, anchor=south west] (t-{c.name}-1) at (c-{c.name}.north west) {{{c.ring}}};"
            rf"\node[uml tag, fill={color}, anchor=south east] (t-{c.name}-2) at (c-{c.name}.north east) "
            rf"{{{tex(version)}}};")
    roles = pattern_roles(c.name)
    if roles:
        text = r"\\".join(tex(x) for x in roles)
        tags += (rf"\node[uml ptag, anchor=south east] (t-{c.name}-3) at ([yshift=0.6pt]t-{c.name}-2.north east) "
                 rf"{{{text}}};")
    return body + "\n" + tags


def ghost_node(c: UmlClass, x: float, y: float) -> str:
    return (rf"\node[uml ghost] (c-{c.name}) at ({x:.2f},{y:.2f}) {{{_name(c)}\\"
            rf"{{\fontsize{{5}}{{6}}\selectfont see {tex(c.package)}}}}};")


def _pt(p: Point) -> str:
    return f"({p[0]:.3f},{p[1]:.3f})"


def _label_text(r: Relation) -> str | None:
    if r.kind == "dependency":
        if r.stereotype == "create":
            return "«create»"
        return tex(r.label) if r.label else None
    if r.kind in {"association", "composition", "aggregation"}:
        return tex(r.label or "")
    return None


def _segments(line):
    return list(zip(line, line[1:], strict=False))


def _clashes(box: Box, taken: list[Box], segments) -> int:
    hit = sum(box.intersects(t) for t in taken)
    g = box.grown(0.04)
    return hit + sum(g.hit_by(p, q) for p, q in segments)


def _place_label(text: str, line: list[Point], taken: list[Box], segments=()) -> tuple[str, Box]:
    """Anchor and position beside the longest free segment (never on the line)."""
    w, h = len(text.replace("\\", "")) * CM_PER_CHAR + 0.1, 0.28
    best = None
    for p, q in sorted(_segments(line), key=lambda s: -(abs(s[0][0] - s[1][0]) + abs(s[0][1] - s[1][1]))):
      for t in (0.5, 0.3, 0.7, 0.18, 0.82):
        mx, my = p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])
        horizontal = abs(p[1] - q[1]) < 1e-9
        options = (
            [("south", mx, my + 0.06, Box(mx - w / 2, my + 0.06, mx + w / 2, my + 0.06 + h)),
             ("north", mx, my - 0.06, Box(mx - w / 2, my - 0.06 - h, mx + w / 2, my - 0.06))]
            if horizontal else
            [("west", mx + 0.08, my, Box(mx + 0.08, my - h / 2, mx + 0.08 + w, my + h / 2)),
             ("east", mx - 0.08, my, Box(mx - 0.08 - w, my - h / 2, mx - 0.08, my + h / 2))])
        for anchor, x, y, box in options:
            clash = _clashes(box, taken, segments)
            if best is None or clash < best[0]:
                best = (clash, anchor, x, y, box)
        if best and best[0] == 0:
            break
      if best and best[0] == 0:
        break
    _, anchor, x, y, box = best
    return f"anchor={anchor}] at ({x:.3f},{y:.3f})", box


def _place_mult(text: str, end: Point, before: Point, label_side: str, taken=(), segments=()) -> tuple[str, Box]:
    other = {"south": "north", "north": "south", "west": "east", "east": "west"}[label_side]
    best = None
    for along in (0.12, 0.4, 0.7):
        for side in (label_side, other):
            cand = _place_mult_side(text, end, before, side, along)
            clash = _clashes(cand[1], list(taken), segments)
            if clash == 0:
                return cand
            if best is None or clash < best[0]:
                best = (clash, cand)
    return best[1]


def _place_mult_side(text: str, end: Point, before: Point, label_side: str, along: float = 0.12) -> tuple[str, Box]:
    """A multiplicity next to an end of the line, on the side opposite the label."""
    w, h = len(text) * CM_PER_CHAR + 0.08, 0.26
    ex, ey = end
    if abs(end[1] - before[1]) < 1e-9:  # horizontal end segment
        sx = along if before[0] > ex else -along
        below = label_side == "south"
        anchor = ("north" if below else "south") + (" west" if sx > 0 else " east")
        y = ey - 0.05 if below else ey + 0.05
        x = ex + sx
        box = Box(min(x, x + (w if sx > 0 else -w)), y - h if below else y, max(x, x + (w if sx > 0 else -w)), y if below else y + h)
    else:  # vertical end segment
        sy = along if before[1] > ey else -along
        left = label_side == "west"
        anchor = ("south" if sy > 0 else "north") + (" east" if left else " west")
        x = ex - 0.06 if left else ex + 0.06
        y = ey + sy
        box = Box(x - w if left else x, min(y, y + (h if sy > 0 else -h)), x if left else x + w, max(y, y + (h if sy > 0 else -h)))
    return f"anchor={anchor}] at ({x:.3f},{y:.3f})", box


def render(view, boxes: dict[str, Box] | None = None) -> str:
    out = [r"\begin{tikzpicture}[uml]", rf"\umldumpopen{{uml-{view.key}}}"]
    nodes: list[str] = []
    for name, (x, y) in view.members.items():
        out.append(class_node(BY_NAME[name], x, y))
        nodes += [f"c-{name}", f"t-{name}-1", f"t-{name}-2"]
        if pattern_roles(name):
            nodes.append(f"t-{name}-3")
    for name, (x, y) in view.ghosts.items():
        out.append(ghost_node(BY_NAME[name], x, y))
        nodes.append(f"c-{name}")
    for key, (x, y, width, text, _) in getattr(view, "notes", {}).items():
        out.append(rf"\node[uml note, text width={width}cm] (n-{key}) at ({x:.2f},{y:.2f}) {{{text}}};")
        nodes.append(f"n-{key}")
    for pname, (x, y) in view.patterns.items():
        out.append(rf"\node[uml pattern] (p-{pattern_key(pname)}) at ({x:.2f},{y:.2f}) {{{tex(pname)}}};")
        nodes.append(f"p-{pattern_key(pname)}")
    if boxes is not None:
        rels = visible_relations(view, RELATIONS)
        links = pattern_links(view, PATTERNS)
        lines = route_view(view, boxes, rels, links, note_links(view))
        drawn = ["\\begin{pgfonlayer}{background}"] if False else []
        taken = list(boxes.values())
        all_segments = [s for ln in lines.values() for s in _segments(ln)]
        for r in rels:
            others = [s for k, ln in lines.items() if k != r.id for s in _segments(ln)]
            line = lines[r.id]
            drawn.append(rf"\draw[uml {r.kind}] " + " -- ".join(_pt(p) for p in line) + ";")
            text = _label_text(r)
            side = "south"
            if text:
                where, box = _place_label(text, line, taken, others)
                taken.append(box)
                side = where.split("=")[1].split("]")[0]
                drawn.append(rf"\node[uml label, {where} (l-{r.id}) {{{text}}};")
                nodes.append(f"l-{r.id}")
            if r.source_mult and r.target_mult:
                for tag, mult, end, before in (("m1", r.source_mult, line[0], line[1]),
                                               ("m2", r.target_mult, line[-1], line[-2])):
                    where, box = _place_mult(mult, end, before, side, taken, others)
                    taken.append(box)
                    drawn.append(rf"\node[uml mult, {where} ({tag}-{r.id}) {{{tex(mult)}}};")
                    nodes.append(f"{tag}-{r.id}")
        for link_id, _, _ in links:
            drawn.append(r"\draw[uml pattern link] " + " -- ".join(_pt(p) for p in lines[link_id]) + ";")
        for key, (_, _, _, _, cls) in getattr(view, "notes", {}).items():
            drawn.append(r"\draw[uml pattern link] " + " -- ".join(_pt(p) for p in lines[f"note-{key}-{cls}"]) + ";")
        # lines go under the boxes: draw them first
        out = out[:2] + drawn + out[2:]
    out += [rf"\umldump{{{n}}}" for n in nodes]
    out += [r"\umldumpclose", r"\end{tikzpicture}"]
    return "\n".join(out) + "\n"


def lines_for(view, boxes: dict[str, Box]) -> dict[str, list[Point]]:
    return route_view(view, boxes, visible_relations(view, RELATIONS), pattern_links(view, PATTERNS),
                      note_links(view))


def note_links(view) -> list[tuple[str, str, str]]:
    return [(f"note-{k}-{cls}", k, cls) for k, (*_, cls) in getattr(view, "notes", {}).items()]
