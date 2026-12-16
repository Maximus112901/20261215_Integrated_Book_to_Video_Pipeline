"""A canvas that draws no line under the printable width (`kdp.preflight.min_line_pt`).

The floor sits where lines are drawn, so it holds for every page kind and plugin, including ones
written later. It reads the width before any scale transform, so art drawn under a scale keeps its
own strokes, and the pre-flight panel still measures the finished page.
"""

from reportlab.pdfgen.canvas import Canvas


class LineFloorCanvas(Canvas):
    def __init__(self, *args, min_line_pt: float = 0.0, **kwargs):
        # Set first: ReportLab's own __init__ may already set a line width.
        self._min_line_pt = min_line_pt
        super().__init__(*args, **kwargs)

    def setLineWidth(self, width):
        super().setLineWidth(max(width, self._min_line_pt))
