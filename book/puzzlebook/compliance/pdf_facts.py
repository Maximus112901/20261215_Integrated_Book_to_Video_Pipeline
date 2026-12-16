"""What a built PDF really draws, read from its content streams: fonts used, the smallest text,
the thinnest stroked line, the lightest grey fill and the blank pages.

It reads only what our two writers (ReportLab and Edge) emit. It does not read inside images,
shading patterns or soft masks, so the pre-flight panel is a second look, not KDP's Previewer.
"""

import math
from dataclasses import dataclass, field
from pathlib import Path

from pypdf import PdfReader
from pypdf.generic import ContentStream

_STROKES = {b"S", b"s", b"B", b"B*", b"b", b"b*"}
_FILLS = {b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*"}
_SHOWS = {b"Tj", b"TJ", b"'", b'"'}


@dataclass
class PageFacts:
    blank: bool = True
    min_line_pt: float | None = None
    lightest_gray: float | None = None  # ink share of the faintest grey fill, 0 to 1
    min_text_pt: float | None = None
    fonts_not_embedded: set[str] = field(default_factory=set)
    text: str = ""


@dataclass
class _State:
    ctm: tuple[float, ...] = (1, 0, 0, 1, 0, 0)
    line_width: float = 1.0
    gray: float | None = None  # brightness of a grey fill; None for a colour
    font: object = None

    def copy(self) -> "_State":
        return _State(self.ctm, self.line_width, self.gray, self.font)

    @property
    def scale(self) -> float:
        a, b, c, d = self.ctm[:4]
        return math.sqrt(abs(a * d - b * c))


def _times(first: tuple, then: tuple) -> tuple[float, ...]:
    a, b, c, d, e, f = first
    a2, b2, c2, d2, e2, f2 = then
    return (
        a * a2 + b * c2,
        a * b2 + b * d2,
        c * a2 + d * c2,
        c * b2 + d * d2,
        e * a2 + f * c2 + e2,
        e * b2 + f * d2 + f2,
    )


def _lower(current: float | None, value: float) -> float:
    return value if current is None else min(current, value)


def _embedded(font) -> bool:
    if font.get("/Subtype") == "/Type3":  # its glyphs are drawing commands inside the file
        return True
    if font.get("/Subtype") == "/Type0":
        font = font["/DescendantFonts"][0].get_object()
    descriptor = font.get("/FontDescriptor")
    if descriptor is None:
        return False
    descriptor = descriptor.get_object()
    return any(key in descriptor for key in ("/FontFile", "/FontFile2", "/FontFile3"))


def _walk(stream, resources, reader, state: _State, facts: PageFacts, depth: int) -> None:
    stack: list[_State] = []
    fonts = resources.get("/Font", {})
    xobjects = resources.get("/XObject", {})
    for operands, operator in ContentStream(stream, reader).operations:
        if operator == b"q":
            stack.append(state.copy())
        elif operator == b"Q" and stack:
            state = stack.pop()
        elif operator == b"cm":
            state.ctm = _times(tuple(float(value) for value in operands), state.ctm)
        elif operator == b"w":
            state.line_width = float(operands[0])
        elif operator == b"g":
            state.gray = float(operands[0])
        elif operator == b"rg":
            red, green, blue = (float(value) for value in operands)
            state.gray = red if red == green == blue else None
        elif operator == b"k":
            cyan, magenta, yellow, black = (float(value) for value in operands)
            state.gray = 1 - black if cyan == magenta == yellow == 0 else None
        elif operator in (b"cs", b"sc", b"scn"):
            state.gray = None
        elif operator == b"Tf":
            state.font = fonts.get(operands[0])
        elif operator in _SHOWS and state.font is not None:
            font = state.font.get_object()
            facts.blank = False
            if not _embedded(font):
                facts.fonts_not_embedded.add(str(font.get("/BaseFont", "unnamed")))
        elif operator == b"Do":
            target = xobjects.get(operands[0])
            target = target.get_object() if target is not None else None
            if target is not None and target.get("/Subtype") == "/Form" and depth < 8:
                inner = state.copy()
                matrix = target.get("/Matrix")
                if matrix:
                    inner.ctm = _times(tuple(float(value) for value in matrix), inner.ctm)
                own = target.get("/Resources", resources)
                _walk(target, own.get_object(), reader, inner, facts, depth + 1)
            else:
                facts.blank = False
        if operator in _STROKES:
            facts.blank = False
            # A width of 0 means the thinnest line the device draws, so it counts as 0.
            facts.min_line_pt = _lower(facts.min_line_pt, state.line_width * state.scale)
        if operator in _FILLS:
            facts.blank = False
            if state.gray is not None and 0 < 1 - state.gray:
                facts.lightest_gray = _lower(facts.lightest_gray, 1 - state.gray)
        if operator == b"sh":
            facts.blank = False


def _text_facts(page, number: int, facts: PageFacts) -> None:
    def visit(text, cm, tm, font_dict, font_size):
        if not text.strip():
            return
        size = font_size * math.hypot(tm[2], tm[3]) * math.hypot(cm[2], cm[3])
        if size > 0:
            facts.min_text_pt = _lower(facts.min_text_pt, size)

    facts.text = page.extract_text(visitor_text=visit)
    if facts.text.strip() == str(number):
        facts.blank = True  # a page number alone does not make a page used


def read_pdf(path: Path) -> list[PageFacts]:
    reader = PdfReader(path)
    pages = []
    for number, page in enumerate(reader.pages, start=1):
        facts = PageFacts()
        contents = page.get_contents()
        if contents is not None:
            resources = page.get("/Resources", {}).get_object()
            _walk(contents, resources, reader, _State(), facts, 0)
        drew_lines_or_fills = facts.min_line_pt is not None or facts.lightest_gray is not None
        _text_facts(page, number, facts)
        if drew_lines_or_fills:
            facts.blank = False
        pages.append(facts)
    return pages
