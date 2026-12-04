# Doseframe docs

The code is outside this folder: the framework in `packages/doseframe`, the hospital instance in
`apps/doseframe-hospital`. See the [repository README](../README.md) for how to run it.

| File | What it holds |
|---|---|
| [`spec/implementation-spec.md`](spec/implementation-spec.md) | The design basis: decisions, domain model, API and milestones. |
| [`documentation/doseframe-report.pdf`](documentation/doseframe-report.pdf) | The design report: problem, canvases, requirements, framework design (hot and frozen spots, patterns), prototype and evaluation. |
| [`documentation/doseframe-class-diagram.pdf`](documentation/doseframe-class-diagram.pdf) | The UML 2.5 class diagram (A1): the full model and nine package views. |
| [`deploy.md`](deploy.md) | How to deploy and reset the hosted test version. |
| [`releases.md`](releases.md) | How the framework is staged, released to PyPI and recovered. |

## Building the report and the class diagram

The class diagrams are generated from a Python model that is checked against the code
(`documentation/tools/uml/`). From `documentation/`:

```sh
uv run python -m tools.uml.build          # regenerate diagrams/generated/*.tex
xelatex doseframe-report.tex && xelatex doseframe-report.tex
xelatex doseframe-class-diagram.tex
uv run python -m tools.check_report doseframe-report
```

All protocol data and screenshots come from a local instance with fictitious seed data.
