"""A word-search card drawn over the picture, with exact answer highlights.

Spike overlay, not the project's puzzle renderer. The grid comes from the storyboard's 'puzzle'
and a highlight lights exactly the cells of the word's stored placement.
"""
import math
import textwrap

import skia

from .paint import fill, stroke
from .text import draw_text

CARD_X, CARD_Y, CARD_SIZE = 1096.0, 168.0, 716.0      # kept inside the safe zone and above the captions
INK_COL, PAPER, EDGE, GOLD = '#4a2e1b', '#fff3d6', '#7a4f2d', '#ffc94a'


def _round(cv, x, y, w, h, r, paint):
    cv.drawRoundRect(skia.Rect.MakeXYWH(x, y, w, h), r, r, paint)


def draw_grid(cv, puzzle, clue, found, t):
    """found: [(word, time)]: highlight each word from its time on, with a short pop."""
    n = puzzle['size']
    cell = (CARD_SIZE - 40) / n
    ox, oy = CARD_X + 20, CARD_Y + 20
    shadow = skia.Paint(AntiAlias=True)
    shadow.setColor4f(skia.Color4f(0, 0, 0, 0.35))
    shadow.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 14))
    _round(cv, CARD_X + 6, CARD_Y + 14, CARD_SIZE, CARD_SIZE, 26, shadow)
    _round(cv, CARD_X, CARD_Y, CARD_SIZE, CARD_SIZE, 26, fill(PAPER))
    _round(cv, CARD_X, CARD_Y, CARD_SIZE, CARD_SIZE, 26, stroke(EDGE, 6))
    for word, t0 in found:
        age = t - t0
        if age < 0:
            continue
        k = min(1.0, age / 0.35)
        pop = 1.0 + 0.18 * math.sin(k * math.pi) * (1 - k)
        for row, col in _cells(puzzle, word):
            cx, cy = ox + (col + 0.5) * cell, oy + (row + 0.5) * cell
            cv.save()
            cv.translate(cx, cy)
            cv.scale(pop, pop)
            paint = fill(GOLD, k)
            cv.drawRoundRect(skia.Rect.MakeXYWH(-cell * 0.47, -cell * 0.47, cell * 0.94, cell * 0.94), cell * 0.22, cell * 0.22, paint)
            cv.restore()
    size = int(cell * 0.66)
    for row, line in enumerate(puzzle['rows']):
        for col, letter in enumerate(line):
            draw_text(cv, letter, ox + (col + 0.5) * cell, oy + (row + 0.5) * cell + size * 0.36, size, INK_COL)
    if clue:                                          # the clue the viewer is searching for
        lines = textwrap.wrap(clue, 34)[:3]
        band = 40 + 42 * len(lines)
        top = CARD_Y - band - 14
        _round(cv, CARD_X, top, CARD_SIZE, band, 20, fill('#2b1d2f', 0.88))
        for i, ln in enumerate(lines):
            draw_text(cv, ln, CARD_X + CARD_SIZE / 2, top + 20 + 42 * (i + 1) - 8, 32, '#fff3d6')


def _cells(puzzle, word):
    p = puzzle['placements'][word]
    return [(p['row'] + p['d_row'] * i, p['col'] + p['d_col'] * i) for i in range(len(word))]
