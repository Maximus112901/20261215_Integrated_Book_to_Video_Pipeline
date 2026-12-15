"""Page count, page sizes, embedded fonts and raster images of PDFs, form XObjects included.

uv run python .claude/skills/interior-art/scripts/check_pdf.py <pdf> ...

Unlike render-pages.ps1 it counts image references: the interior must stay vector only (ADR 0024).
"""

import argparse
from collections import Counter

from pypdf import PdfReader
from scratch import readable


def walk(resources, fonts: dict[str, bool], images: list[int], seen: set[int]) -> None:
    resources = resources.get_object()
    for reference in (resources.get("/Font") or {}).values():
        font = reference.get_object()
        inner = font["/DescendantFonts"][0].get_object() if "/DescendantFonts" in font else font
        descriptor = inner.get("/FontDescriptor")
        files = ("/FontFile", "/FontFile2", "/FontFile3")
        # A Type3 font is drawn by the PDF itself; any other needs a font file inside it.
        embedded = font.get("/Subtype") == "/Type3" or (
            descriptor is not None and any(key in descriptor.get_object() for key in files)
        )
        fonts[str(font.get("/BaseFont", font.get("/Subtype")))] = embedded
    for reference in (resources.get("/XObject") or {}).values():
        item = reference.get_object()
        if item.get("/Subtype") == "/Image":
            images.append(reference.idnum)
        elif "/Resources" in item and reference.idnum not in seen:
            seen.add(reference.idnum)
            walk(item["/Resources"], fonts, images, seen)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pdfs", nargs="+")
    arguments = parser.parse_args()
    for name in arguments.pdfs:
        path = readable(name)
        reader = PdfReader(path)
        sizes = Counter(
            (
                round(float(page.mediabox.width) / 72, 4),
                round(float(page.mediabox.height) / 72, 4),
            )
            for page in reader.pages
        )
        fonts: dict[str, bool] = {}
        images: list[int] = []
        seen: set[int] = set()
        for page in reader.pages:
            walk(page["/Resources"], fonts, images, seen)
        print(
            f"{path}: {len(reader.pages)} pages, sizes in {dict(sizes)}, image refs {len(images)}"
        )
        for font, embedded in sorted(fonts.items()):
            print(f"   {font} {'embedded' if embedded else 'NOT EMBEDDED'}")


if __name__ == "__main__":
    main()
