"""Costume pieces for the night-train suspects, from the features in the case notes.

They fill the cast hooks of character.py, so a storyboard can add them with `parts`, `overlay` or `hair`.
"""
from .character import EXTRA_HAIR, EXTRA_OVERLAY, EXTRA_PARTS, ink, stroke
from .paint import path_poly, path_smooth, rrect


def _medals(x, sp, sw, hw, top, hem):
    """Two rows of medals on the chest."""
    cv = x.cv
    for i, ribbon in enumerate(('#c8343c', '#2d5bb0', '#2f9a5a', '#e0a030', '#7a3a8a')):
        cx, cy = -hw * 0.62 + (i % 3) * 21, top + 52 + (i // 3) * 40
        strip = rrect(cx - 7, cy - 14, 14, 18, 2)
        cv.drawPath(strip, x.f(ribbon)); cv.drawPath(strip, ink(2.5))
        cv.drawCircle(cx, cy + 11, 8.5, x.f('#f0c84a')); cv.drawCircle(cx, cy + 11, 8.5, ink(2.5))


def _floured_apron(x, sp, tp, sw, hw, top, hem):
    """A bib apron with flour smudges."""
    cv = x.cv
    apron = path_poly([(-hw * 0.4, top + 30), (hw * 0.4, top + 30), (hw * 0.72, top + 100), (hw * 0.8, hem - 14),
                       (-hw * 0.8, hem - 14), (-hw * 0.72, top + 100)])
    cv.drawPath(apron, x.f('#fbf7ee')); cv.drawPath(apron, ink(3.5))
    cv.drawLine(-hw * 0.72, top + 102, hw * 0.72, top + 102, stroke(x.g('#d8cfc0'), 5))
    for dx, dy, r in ((-22, 60, 7), (18, 128, 10), (-14, 150, 6)):
        cv.drawCircle(dx, top + dy, r, x.f('#ddd2c0'))


def _pillbox_curls(x, sp, hx, hy):
    """The porter's curls under a small round cap with a chin strap."""
    EXTRA_HAIR['fg_curly'](x, sp, hx, hy)
    cv = x.cv
    cap = path_smooth([(hx - 56, hy - 92), (hx - 50, hy - 150), (hx, hy - 158), (hx + 50, hy - 150), (hx + 56, hy - 92),
                       (hx, hy - 82)])
    cv.drawPath(cap, x.f('#22653a')); cv.drawPath(cap, ink(5.5))
    band = rrect(hx - 56, hy - 108, 112, 18, 7)
    cv.drawPath(band, x.f('#f0c84a')); cv.drawPath(band, ink(4))
    cv.drawCircle(hx, hy - 128, 7, x.f('#f0c84a')); cv.drawCircle(hx, hy - 128, 7, ink(2.5))


EXTRA_OVERLAY['medals'] = _medals
EXTRA_PARTS['floured_apron'] = _floured_apron
EXTRA_HAIR['fg_curly_pillbox'] = _pillbox_curls
