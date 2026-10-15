"""Print a returned Word document with the reviewer's coloured text marked as [[REVIEW: …]].

Usage: python extract_docx_feedback.py <file.docx> > feedback.txt
Original text and corrections stay apart, so a consolidation never mixes them up.
"""

import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def run_text(run: ET.Element) -> str:
    return "".join(t.text or "" for t in run.iter(f"{W}t"))


def is_review(run: ET.Element) -> bool:
    color = run.find(f"{W}rPr/{W}color")
    value = color.get(f"{W}val") if color is not None else None
    return value not in (None, "000000", "auto") or run.find(f"{W}rPr/{W}highlight") is not None


def main(path: str) -> None:
    root = ET.fromstring(ZipFile(path).read("word/document.xml"))
    for paragraph in root.iter(f"{W}p"):
        parts = []
        for run in paragraph.iter(f"{W}r"):
            text = run_text(run)
            if text:
                parts.append(f"[[REVIEW: {text}]]" if is_review(run) else text)
        line = "".join(parts).strip()
        if line:
            print(line)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1])
