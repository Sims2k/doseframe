from __future__ import annotations

from pathlib import Path

from tools.check_report import (
    CANVAS_FIELDS,
    canvas_fields_complete,
    diagram_classes_exist,
    main_body_pages,
    no_undefined_refs,
)


def test_main_body_pages():
    def aux(end):
        return (
            r"\newlabel{report:mainstart}{{1}{3}{Reader}{chapter.1}{}}"
            + "\n"
            + rf"\newlabel{{report:mainend}}{{{{8}}{{{end}}}{{Future work}}{{chapter.8}}{{}}}}"
        )

    assert "main body 42 pages > 40" in main_body_pages(aux(44))[0]
    assert main_body_pages(aux(42)) == []
    assert main_body_pages("")


def test_no_undefined_refs():
    assert no_undefined_refs("LaTeX Warning: Reference `x' on page 2\n undefined")
    assert no_undefined_refs("LaTeX Warning: There were undefined references.")
    assert no_undefined_refs("No warnings") == []


def test_canvas_fields_complete():
    complete = "\n".join(rf"\canvasentry{{{key}}}{{2}}" for key in CANVAS_FIELDS)
    assert "strength" in canvas_fields_complete(complete.split("\n", 1)[1])[0]
    assert (
        "strength" in canvas_fields_complete(complete.replace("{strength}{2}", "{strength}{0}"))[0]
    )
    assert canvas_fields_complete(complete) == []


def test_diagram_classes_exist(tmp_path):
    diagram = tmp_path / "diagram.tex"
    diagram.write_text(r"\umlclass[x=1]{NoSuchClass}{}{}")
    repo = Path(__file__).resolve().parents[3]
    roots = [repo / "packages/doseframe/src"]
    assert "NoSuchClass" in diagram_classes_exist([diagram], roots)[0]
    diagram.write_text(r"\umlsimpleclass{ProtocolTitle}")
    assert diagram_classes_exist([diagram], roots) == []


def test_class_loop_and_typescript(tmp_path):
    diagram = tmp_path / "diagram.tex"
    diagram.write_text(r"\foreach \s/\y in {Pending/2,Missing/0} {\umlsimpleclass{\s}}")
    (tmp_path / "view.tsx").write_text(
        "export function Pending() {}\nexport { Missing } from './absent';"
    )
    assert diagram_classes_exist([diagram], [tmp_path]) == [
        "class Missing is missing from the code (diagram.tex)"
    ]


def test_abstract_and_private_names_are_checked(tmp_path):
    diagram = tmp_path / "diagram.tex"
    diagram.write_text(
        r"\umlabstract[x=1]{MissingBase}{}{}" "\n"
        r"\umlinterface[name=Port]{\_Port}{}{}"
    )
    (tmp_path / "port.py").write_text("class _Port: pass\n")
    assert diagram_classes_exist([diagram], [tmp_path]) == [
        "class MissingBase is missing from the code (diagram.tex)"
    ]
