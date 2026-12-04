"""Figure: how the class model grew from V1 to V3 (generated from the model, never hand-edited).

    uv run python -m tools.uml.changes   (from docs/documentation) -> diagrams/generated/changes.tex
"""

from __future__ import annotations

from pathlib import Path

from tools.uml.classes import CLASSES
from tools.uml.render import tex

OUT = Path(__file__).resolve().parents[2] / "diagrams" / "generated" / "changes.tex"
GQ = {  # the guiding questions behind a V2/V3 addition or change
    "InfusionScheme": "GQ2.3", "SingleDoseScheme": "GQ2.3", "SingleDoseStrategy": "GQ2.3",
    "DividedDailyDoseStrategy": "GQ2.3", "NearestStepRounding": "GQ2.3", "CalculateSingleDoseUseCase": "GQ2.3",
    "SingleDoseResult": "GQ2.3", "PreparationScheme": "GQ2.3", "useLiveResult": "GQ2.2",
    "SingleDosePanel": "GQ2.3", "ChooseStep": "GQ3.2", "DoseOption": "GQ3.2", "SettingStep": "GQ3.1",
    "RoundingPolicy": "GQ3.2", "NoAutoRounding": "GQ3.2", "CalculationResult": "GQ3.1",
    "ReverseCheckResult": "GQ3.4", "PrintSyringeLabel": "GQ3.7", "CrossCheckPage": "GQ3.5",
    "CalculatePage": "GQ3.1", "ProtocolStep": "GQ3.3", "ReferenceCase": "GQ3.2",
}


def _chip(name: str, instance: bool) -> tuple[str, str]:
    gq = GQ.get(name)
    fill = "umlInstance" if instance else "umlFramework"
    extra = rf"\hfill{{\color{{mutedColor}}\fontsize{{5.5}}{{6}}\selectfont {gq}}}" if gq else ""
    return f"chip, fill={fill}", rf"\texttt{{{tex(name)}}}{extra}"


def build() -> str:
    out = [r"\begin{tikzpicture}[font=\sffamily\scriptsize,",
           r"  chip/.style={draw=inkColor!35, rounded corners=1pt, inner sep=1.3pt, text width=4.45cm},",
           r"  colhead/.style={text=white, font=\sffamily\bfseries\small, inner sep=3pt, text width=4.45cm},",
           r"  sub/.style={text=mutedColor, font=\sffamily\scriptsize\itshape, inner sep=1.3pt, text width=4.45cm}]"]
    titles = {"V1": "V1 (14 Oct)", "V2": "V2 (23 Oct)", "V3": "V3 (27 Nov)"}
    for i, (v, color) in enumerate((("V1", "umlVone"), ("V2", "umlVtwo"), ("V3", "umlVthree"))):
        added = [c for c in CLASSES if c.version == v]
        changed = [c for c in CLASSES if c.changed_in == v]
        items = [(f"colhead, fill={color}", titles[v]), ("sub", f"added ({len(added)})")]
        if v == "V1":  # the base: counted per package instead of listed
            packages: dict[str, int] = {}
            for c in added:
                packages[c.package] = packages.get(c.package, 0) + 1
            items += [(f"chip, fill={'umlInstance' if k.startswith('hospital') else 'umlFramework'}",
                       rf"{k}\hfill {n}") for k, n in packages.items()]
        else:
            items += [_chip(c.name, c.role == "instance") for c in added]
        if changed:
            items.append(("sub", f"members changed ({len(changed)})"))
            items += [_chip(c.name, c.role == "instance") for c in changed]
        prev = None
        for j, (style, text) in enumerate(items):
            name = f"n{i}x{j}"
            where = f"anchor=north west] ({name}) at ({i * 4.95:.2f},0)" if prev is None else f"anchor=north west] ({name}) at ([yshift=-1.2pt]{prev}.south west)"
            out.append(rf"\node[{style}, {where} {{{text}}};")
            prev = name
    out.append(r"\end{tikzpicture}")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    OUT.write_text(build(), encoding="utf-8")
    print(OUT)
