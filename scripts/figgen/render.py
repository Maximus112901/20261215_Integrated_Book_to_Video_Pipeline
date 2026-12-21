"""Optional PNG preview. PyMuPDF is imported only here, only when called (ADR 0013)."""


def svg_to_png(svg: str, width: int, transparent: bool = False) -> bytes:
    try:
        import pymupdf
    except ImportError as error:  # the root environment does not ship it
        raise RuntimeError(
            "PNG preview needs PyMuPDF. Run: "
            "uv run --project video python scripts/build_figures.py --png"
        ) from error
    document = pymupdf.open(stream=svg.encode("utf-8"), filetype="svg")
    page = document[0]
    pixmap = page.get_pixmap(
        matrix=pymupdf.Matrix(width / page.rect.width, width / page.rect.width),
        alpha=transparent,
    )
    return pixmap.tobytes("png")
