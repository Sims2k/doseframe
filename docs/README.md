# Doseframe docs

The code is outside this folder: the library in `packages/doseframe`, the hospital app in `apps/doseframe-hospital`. See the repository README for how to run it.

| Folder | What it holds | Edit? |
|---|---|---|
| `documentation/` | Three PDFs from one LaTeX source (see below). New diagrams go in `diagrams/`. | Yes |
| `presentations/` | Talks derived from the documentation: `design-review/` (HTML deck) and `clinical-interview/` (EN and DE interview slides). | Yes |
| `spec/` | `implementation-spec.md`: the agreed basis for the implementation (decisions, domain model, API, milestones). | Yes |
| `research/` | Inputs the project is based on: `specification/` (clinical specification and interview guide, German), `hospital-sources/` (the hospital's original tables, read-only). | Specification only |
| `course/` | Lecture material from the course (PDF, Portuguese). | No |

## The three documents

| Main file | Reader | Language | Text in |
|---|---|---|---|
| `doseframe-documentation.tex` | project team; the full record, changed first | English | `chapters/` |
| `doseframe-klinik.tex` | doctors and nurses at the hospital | German | `klinik/` |
| `doseframe-assignment.tex` | professor | English | `assignment/` |

All three share `preamble.tex`, `diagrams/` and `shared/`. Figures switch language with `\tr{English}{Deutsch}`; wireframe commands (`\wfscreen`, `\wffield`, ...) are documented in `preamble.tex`.

Build from `documentation/` (run each twice for cross-references):

```sh
for d in doseframe-documentation doseframe-klinik doseframe-assignment; do
  pdflatex $d.tex && pdflatex $d.tex
done
```
