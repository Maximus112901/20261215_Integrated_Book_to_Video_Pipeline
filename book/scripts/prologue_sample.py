"""Writes a sample sheet of the prologue pages from fixtures (root ADR 0010).

Uses no saved book and no database. The output goes to the git-ignored
book/previews/prologue-sample/ and never to book/out/.
Run from book/: uv run python scripts/prologue_sample.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from reportlab.pdfgen.canvas import Canvas  # noqa: E402
from test_prologue import sample_mystery  # noqa: E402

from puzzlebook.config import load_config  # noqa: E402
from puzzlebook.core.layout import page_geometry  # noqa: E402
from puzzlebook.core.pdf import register_fonts  # noqa: E402
from puzzlebook.core.story_pages import draw_prologue_notice, draw_prologue_scene  # noqa: E402
from puzzlebook.core.story_shape import StoryWording  # noqa: E402


def main() -> None:
    config = load_config()
    register_fonts(config)
    out = ROOT / "previews" / "prologue-sample"
    out.mkdir(parents=True, exist_ok=True)
    target = out / "prologue-sample.pdf"
    canvas = Canvas(str(target), invariant=1)
    geometry = page_geometry(config, 7, 40)
    wording = StoryWording()
    for number, kind in enumerate(("culprit", "fake_out"), start=1):
        mystery = sample_mystery(kind)
        draw_prologue_scene(canvas, geometry, mystery, number, wording)
        canvas.showPage()
        draw_prologue_notice(canvas, geometry, mystery, number, wording)
        canvas.showPage()
    canvas.save()
    print(target)


if __name__ == "__main__":
    main()
