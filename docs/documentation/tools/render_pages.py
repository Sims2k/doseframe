"""Render PDF pages to PNG for a visual check: render_pages.py <pdf> <out-dir> [dpi]."""

import sys
from pathlib import Path

import fitz  # PyMuPDF

pdf, out = Path(sys.argv[1]), Path(sys.argv[2])
dpi = int(sys.argv[3]) if len(sys.argv) > 3 else 70
out.mkdir(parents=True, exist_ok=True)
pages = fitz.open(pdf)
for number, page in enumerate(pages, start=1):
    page.get_pixmap(dpi=dpi).save(out / f"{pdf.stem}-{number:03d}.png")
print(f"rendered {len(pages)} pages to {out}")
