"""Build the class-diagram views: pass 1 measures the boxes, pass 2 routes and renders.

    uv run python -m tools.uml.build [--check] [view ...]   (from docs/documentation)

Writes diagrams/generated/<key>.tex (for \\input in the report and the A1 sheet) and compiles
each view on its own to build/uml/<key>.pdf; --check runs the overlap checker and exits 1 on
problems.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from tools.uml.overlap import check_overlaps, read_boxes
from tools.uml.render import lines_for, render
from tools.uml.views import ALL_VIEWS

DOC = Path(__file__).resolve().parents[2]
OUT = DOC / "diagrams" / "generated"
BUILD = DOC / "build" / "uml"
PREAMBLE = Path(__file__).with_name("uml-preamble.tex")

STANDALONE = r"""\documentclass[border=6pt]{standalone}
\usepackage{fontspec}
\setmainfont{TeX Gyre Pagella}
\setsansfont{TeX Gyre Heros}
\usepackage{xcolor,tikz}
\input{%s}
\begin{document}
\input{%s}
\end{document}
"""


def compile_view(key: str, body: str) -> dict:
    BUILD.mkdir(parents=True, exist_ok=True)
    (BUILD / f"{key}-body.tex").write_text(body, encoding="utf-8")
    main = BUILD / f"{key}.tex"
    main.write_text(STANDALONE % (PREAMBLE.as_posix(), (BUILD / f"{key}-body.tex").as_posix()), encoding="utf-8")
    run = subprocess.run(
        ["xelatex", "-interaction=nonstopmode", "-halt-on-error", main.name],
        cwd=BUILD, capture_output=True, text=True, check=False,
    )
    if run.returncode != 0:
        tail = "\n".join(run.stdout.splitlines()[-25:])
        raise RuntimeError(f"xelatex failed for {key}:\n{tail}")
    return read_boxes((BUILD / f"uml-{key}.boxes").read_text(encoding="utf-8"))


def build(view, check: bool) -> list[str]:
    boxes = compile_view(view.key, render(view))
    body = render(view, boxes)
    final_boxes = compile_view(view.key, body)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{view.key}.tex").write_text(body, encoding="utf-8")
    if not check:
        return []
    return check_overlaps(final_boxes, lines_for(view, boxes))


def main(argv: list[str]) -> int:
    check = "--check" in argv
    wanted = [a for a in argv if not a.startswith("--")]
    total = 0
    for view in ALL_VIEWS:
        if wanted and view.key not in wanted:
            continue
        problems = build(view, check)
        total += len(problems)
        print(f"{view.key}: {len(problems)} problems")
        for p in problems:
            print("  ", p)
    if check:
        print(f"{total} problems")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
