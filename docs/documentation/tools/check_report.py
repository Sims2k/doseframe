"""Check a built Doseframe report from its LaTeX output and source tree."""

from __future__ import annotations

import argparse
import ast
import re
from pathlib import Path

CANVAS_FIELDS = (
    "strength",
    "weaknesses",
    "bigidea",
    "essential",
    "challenge",
    "problems",
    "benchmark",
    "successfactors",
    "stakeholders",
    "synthesis",
    "valueprop",
    "platform",
    "prototypetest",
    "requirements",
    "designrules",
    "indicators",
    "teststrategy",
    "designpatterns",
    "codingrules",
    "refinement",
)


BODY_BUDGET = 62  # accepted 3 Dec 2026: 62 body pages, no external limit
CARD = re.compile(r"\\begin\{gqcard\}\{(GQ\d+\.\d+)\}")
CITE = re.compile(r"\\gqrefs?\{([^{}]+)\}")
OVERFULL = re.compile(r"Overfull \\hbox \(([\d.]+)pt too wide\)[^\n]*")


def gq_cards_and_refs(tex_files: list[Path]) -> list[str]:
    """Every cited guiding question has a card, and every card is cited somewhere."""
    cards: set[str] = set()
    cited: set[str] = set()
    for file in tex_files:
        source = without_comments(file.read_text())
        cards |= set(CARD.findall(source))
        for group in CITE.findall(source):
            cited |= {p.strip() for p in group.split(",") if re.fullmatch(r"GQ\d+\.\d+", p.strip())}
    key = lambda g: tuple(int(n) for n in g[2:].split("."))  # noqa: E731
    return [f"{g} cited but has no card" for g in sorted(cited - cards, key=key)] + [
        f"{g} has a card but is never cited" for g in sorted(cards - cited, key=key)
    ]


def overfull_boxes(log: str, limit_pt: float = 2.0) -> list[str]:
    """Horizontal boxes wider than the text block by more than `limit_pt`."""
    return [m.group(0).strip() for m in OVERFULL.finditer(log) if float(m.group(1)) > limit_pt]


def main_body_pages(aux: str) -> list[str]:
    pages = []
    for label in ("report:mainstart", "report:mainend"):
        match = re.search(r"\\newlabel\{" + label + r"\}\{\{[^{}]*\}\{(\d+)\}", aux)
        if not match:
            return [f"missing page marker {label}"]
        pages.append(int(match[1]))
    count = pages[1] - pages[0] + 1
    if count < 1:
        return ["main body end precedes its start"]
    return [f"main body {count} pages > {BODY_BUDGET}"] if count > BODY_BUDGET else []


def no_undefined_refs(log: str) -> list[str]:
    return [
        " ".join(warning.split())
        for warning in re.findall(
            r"(?:LaTeX|Package \S+) Warning:[^\n]*(?:\n(?!\s*\n|\S+ Warning:)[^\n]*)?",
            log,
        )
        if re.search(r"undefined|Rerun to get cross-references right", warning, re.I)
    ]


def canvas_fields_complete(aux: str) -> list[str]:
    entries = re.findall(r"\\canvasentry\{([^{}]+)\}\{(\d+)\}", aux)
    failures = []
    for key in CANVAS_FIELDS:
        counts = [int(count) for name, count in entries if name == key]
        if not counts or counts == [0]:
            failures.append(f"canvas field {key} has no entries")
        elif len(counts) != 1:
            failures.append(f"canvas field {key} appears more than once")
    return failures


CLASS = re.compile(
    r"\\uml(?:abstract|abstractclass|simpleclass|class|interface|enum)(?:\[([^\]]*)\])?"
    r"\s*\{([^{}]+)\}"
)
LOOP = re.compile(r"\\foreach\s+([^\s]+)\s+in\s*\{([^{}]+)\}")


def diagram_names(source: str) -> set[tuple[str, str]]:
    names = set()
    for options, name in CLASS.findall(source):
        kind = re.search(r"\btype\s*=\s*(function|object)", options)
        role = kind[1] if kind else "class"
        if not name.startswith("\\") or name.startswith(r"\_"):
            names.add((name.replace(r"\_", "_"), role))
            continue
        expanded = set()
        for variables, values in LOOP.findall(source):
            parts = variables.split("/")
            if name not in parts:
                continue
            index = parts.index(name)
            for value in values.split(","):
                fields = value.strip().split("/")
                if index < len(fields):
                    expanded.add(fields[index].strip())
        names.update((value, role) for value in expanded or {name})
    return names


def diagram_classes_exist(tex_files: list[Path], code_roots: list[Path]) -> list[str]:
    classes, functions, objects = set(), set(), set()
    for root in code_roots:
        for file in root.rglob("*"):
            if file.suffix not in {".py", ".tsx", ".ts"} or not file.is_file():
                continue
            source = file.read_text()
            if file.suffix == ".py":
                tree = ast.parse(source, filename=str(file))
                classes.update(
                    node.name for node in ast.walk(tree) if isinstance(node, ast.ClassDef)
                )
                functions.update(
                    node.name
                    for node in tree.body
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                )
                objects.update(
                    f"{file.stem}.{target.id}"
                    for node in tree.body
                    if isinstance(node, ast.Assign)
                    for target in node.targets
                    if isinstance(target, ast.Name)
                )
            else:
                source = re.sub(r"/\*[\s\S]*?\*/|^\s*//[^\n]*", "", source, flags=re.M)
                classes.update(
                    re.findall(r"\b(?:function|const|class)\s+([A-Za-z_$][\w$]*)", source)
                )
    symbols = {"class": classes, "function": functions, "object": objects}
    return [
        f"{role} {name} is missing from the code ({file.name})"
        for file in sorted(set(tex_files))
        for name, role in sorted(diagram_names(without_comments(file.read_text())))
        if name not in symbols[role]
    ]


def uml_overlaps(build_dir: Path, keys: tuple[str, ...] | None = None) -> list[str]:
    """Overlap check of every class-diagram view from the boxes its last build measured."""
    from tools.uml.overlap import check_overlaps, read_boxes  # noqa: PLC0415
    from tools.uml.render import lines_for  # noqa: PLC0415
    from tools.uml.views import ALL_VIEWS as VIEWS  # noqa: PLC0415

    problems: list[str] = []
    for view in VIEWS:
        if keys is not None and view.key not in keys:
            continue
        file = build_dir / f"uml-{view.key}.boxes"
        if not file.exists():
            problems.append(f"no boxes for {view.key} (run python -m tools.uml.build)")
            continue
        boxes = read_boxes(file.read_text())
        problems += [f"{view.key}: {p}" for p in check_overlaps(boxes, lines_for(view, boxes))]
    return problems


def class_model_problems() -> list[str]:
    """The class diagram's model agrees with the code (tools/uml/verify.py)."""
    from tools.uml.classes import CLASSES, RELATIONS, ROOTS  # noqa: PLC0415
    from tools.uml.verify import verify  # noqa: PLC0415

    return verify(CLASSES, RELATIONS, ROOTS)


def without_comments(source: str) -> str:
    return re.sub(r"(?<!\\)%[^\n]*", "", source)


def source_files(root: Path) -> set[Path]:
    pending = [root]
    seen = set()
    while pending:
        file = pending.pop()
        if file in seen:
            continue
        seen.add(file)
        source = without_comments(file.read_text())
        for name in re.findall(r"\\(?:input|include)\{([^#{}]+)\}", source):
            pending.append(root.parent / (name if name.endswith(".tex") else name + ".tex"))
        for name in re.findall(r"\\umlfigure\*?\{([^#{}]+)\}", source):
            pending.append(root.parent / "diagrams" / (name + ".tex"))
    return seen


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="report path without the extension")
    parser.add_argument("--output-dir", type=Path, help="LaTeX output directory")
    args = parser.parse_args()
    root = args.root.resolve().with_suffix(".tex")
    output = args.output_dir or root.parent
    repo = root.parents[2]
    try:
        aux = "\n".join(
            (output / file.relative_to(root.parent)).with_suffix(".aux").read_text()
            for file in aux_files(output / root.with_suffix(".aux").name, root.parent)
        )
        log = (output / root.with_suffix(".log").name).read_text(errors="replace")
        diagrams = source_files(root) | source_files(root.parent / "doseframe-class-diagram.tex")
        checks = {
            "main_body_pages": main_body_pages(aux),
            "no_undefined_refs": no_undefined_refs(log),
            "canvas_fields_complete": canvas_fields_complete(aux),
            "gq_cards_and_refs": gq_cards_and_refs(sorted(source_files(root))),
            "overfull_boxes": overfull_boxes(log),
            "class_model_matches_code": class_model_problems(),
            "uml_overlaps": uml_overlaps(root.parent / "build" / "uml"),
            "diagram_classes_exist": diagram_classes_exist(
                diagrams,
                [
                    repo / "packages/doseframe/src",
                    repo / "apps/doseframe-hospital/src",
                    repo / "apps/doseframe-hospital/web/src",
                ],
            ),
        }
    except (OSError, ValueError, SyntaxError) as error:
        print(f"report check could not run: {error}")
        return 1
    for name, failures in checks.items():
        if failures:
            for msg in failures:
                print(f"{name}: {msg}")
        else:
            print(f"{name}: PASS")
    return int(any(checks.values()))


def aux_files(main_aux: Path, source_root: Path) -> list[Path]:
    return [
        source_root / main_aux.name,
        *(
            source_root / name
            for name in re.findall(r"\\@input\{([^{}]+\.aux)\}", main_aux.read_text())
        ),
    ]


if __name__ == "__main__":
    raise SystemExit(main())
