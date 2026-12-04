"""Check the class model against the code: classes exist, kinds match, members exist."""

from __future__ import annotations

import ast
import re
from collections.abc import Iterable
from pathlib import Path

from tools.uml.model import Relation, UmlClass

_ASSOCIATIVE = {"association", "composition", "aggregation"}


def member_name(member: str) -> str:
    """`+ round(value : Quantity) : Quantity` -> `round`; `/ final_concentration : Q` -> `final_concentration`."""
    text = member.strip().lstrip("+-#~/ ").strip()
    return re.split(r"[\s(:={\[]", text, maxsplit=1)[0]


def _module_file(source: str, roots: dict[str, Path]) -> tuple[Path | None, str]:
    *module, _ = source.split(".")
    root = roots.get(module[0])
    if root is None:
        return None, ".".join(module)
    base = root.joinpath(*module)
    for candidate in (base.with_suffix(".py"), base / "__init__.py"):
        if candidate.exists():
            return candidate, ".".join(module)
    return None, ".".join(module)


class _Index:
    """Every class definition in the parsed modules, by name (for in-repo base classes)."""

    def __init__(self) -> None:
        self.classes: dict[str, ast.ClassDef] = {}
        self.parsed: dict[Path, ast.Module] = {}

    def parse(self, path: Path) -> ast.Module:
        if path not in self.parsed:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            self.parsed[path] = tree
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    self.classes.setdefault(node.name, node)
        return self.parsed[path]

    def parse_tree(self, roots: Iterable[Path]) -> None:
        for root in roots:
            for path in root.rglob("*.py"):
                if "tests" not in path.parts:
                    self.parse(path)


def _base_names(node: ast.ClassDef) -> list[str]:
    names = []
    for base in node.bases:
        target = base.value if isinstance(base, ast.Subscript) else base
        if isinstance(target, ast.Attribute):
            names.append(target.attr)
        elif isinstance(target, ast.Name):
            names.append(target.id)
    return names


def _is_abstract_method(fn: ast.stmt) -> bool:
    return isinstance(fn, ast.FunctionDef | ast.AsyncFunctionDef) and any(
        (isinstance(d, ast.Name) and d.id == "abstractmethod")
        or (isinstance(d, ast.Attribute) and d.attr == "abstractmethod")
        for d in fn.decorator_list
    )


def code_kind(node: ast.ClassDef) -> str:
    bases = _base_names(node)
    if "Protocol" in bases:
        return "interface"
    if {"Enum", "StrEnum", "IntEnum"} & set(bases):
        return "enumeration"
    if "ABC" in bases or any(_is_abstract_method(s) for s in node.body):
        return "abstract"
    return "class"


def _own_members(node: ast.ClassDef) -> set[str]:
    names: set[str] = set()
    for stmt in node.body:
        if isinstance(stmt, ast.FunctionDef | ast.AsyncFunctionDef):
            names.add(stmt.name)
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            names.add(stmt.target.id)
        elif isinstance(stmt, ast.Assign):
            names |= {t.id for t in stmt.targets if isinstance(t, ast.Name)}
        if isinstance(stmt, ast.FunctionDef) and stmt.name == "__init__":
            for node in ast.walk(stmt):
                targets = node.targets if isinstance(node, ast.Assign) else (
                    [node.target] if isinstance(node, ast.AnnAssign) else [])
                names |= {
                    t.attr for t in targets
                    if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "self"
                }
    return names


def members(node: ast.ClassDef, index: _Index, seen: frozenset[str] = frozenset()) -> set[str]:
    names = _own_members(node)
    for base in _base_names(node):
        if base in index.classes and base not in seen:
            names |= members(index.classes[base], index, seen | {node.name})
    return names


def _web_problem(cls: UmlClass, roots: dict[str, Path]) -> list[str]:
    rel = cls.source.removeprefix("web:")
    root = roots.get("web")
    path = root / rel if root else None
    if path is None or not path.exists():
        return [f"{cls.name}: no file {rel}"]
    pattern = rf"export\s+(default\s+)?(async\s+)?(function|const|class)\s+{re.escape(cls.name)}\b"
    if not re.search(pattern, path.read_text(encoding="utf-8")):
        return [f"{cls.name}: not exported by {rel}"]
    return []


def _class_problems(cls: UmlClass, roots: dict[str, Path], index: _Index) -> list[str]:
    if cls.source.startswith("web:"):
        return _web_problem(cls, roots)
    path, module = _module_file(cls.source, roots)
    if path is None:
        return [f"{cls.name}: no module {module}"]
    tree = index.parse(path)
    name = cls.source.rsplit(".", 1)[1]
    node = next((n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == name), None)
    if node is None:
        return [f"{cls.name}: not found in {module}"]
    problems = []
    kind = code_kind(node)
    if kind != cls.kind:
        problems.append(f"{cls.name}: code says {kind}, model says {cls.kind}")
    known = members(node, index)
    for member in (*cls.attributes, *cls.operations):
        if member_name(member) not in known:
            problems.append(f"{cls.name}: no member {member_name(member)}")
    return problems


def _relation_problems(rel: Relation, by_name: dict[str, UmlClass]) -> list[str]:
    problems = [
        f"{rel.id}: unknown {end} {name}"
        for end, name in (("source", rel.source), ("target", rel.target))
        if name not in by_name
    ]
    if problems:
        return problems
    has_mult = rel.source_mult is not None or rel.target_mult is not None
    if rel.kind in _ASSOCIATIVE:
        if rel.source_mult is None or rel.target_mult is None:
            problems.append(f"{rel.id}: {rel.kind} needs both multiplicities")
        if not rel.label:
            problems.append(f"{rel.id}: {rel.kind} needs a label")
    elif rel.kind in {"generalization", "realization"}:
        if has_mult:
            problems.append(f"{rel.id}: {rel.kind} carries no multiplicities")
        target_is_interface = by_name[rel.target].kind == "interface"
        if rel.kind == "realization" and not target_is_interface:
            problems.append(f"{rel.id}: realization target {rel.target} is not an interface")
        if rel.kind == "generalization" and target_is_interface:
            problems.append(f"{rel.id}: generalization target {rel.target} is an interface")
    elif rel.kind == "dependency" and rel.stereotype is None and not rel.label:
        problems.append(f"{rel.id}: dependency needs «use», «create» or a label")
    return problems


def verify(
    classes: Iterable[UmlClass], relations: Iterable[Relation], roots: dict[str, Path]
) -> list[str]:
    """Problems between the model and the code; an empty list means they agree."""
    classes = tuple(classes)
    index = _Index()
    index.parse_tree(r for k, r in roots.items() if k != "web")
    problems: list[str] = []
    names = [c.name for c in classes]
    problems += [f"{n}: drawn twice" for n in sorted({n for n in names if names.count(n) > 1})]
    for cls in classes:
        problems += _class_problems(cls, roots, index)
    by_name = {c.name: c for c in classes}
    rel_ids = [r.id for r in relations]
    problems += [f"{i}: listed twice" for i in sorted({i for i in rel_ids if rel_ids.count(i) > 1})]
    for rel in relations:
        problems += _relation_problems(rel, by_name)
    return problems
