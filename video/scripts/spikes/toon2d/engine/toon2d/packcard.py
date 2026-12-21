"""The Tidewater grid card for a video pack grid: its own placements and words, unchanged."""
import skia

from .gridcard import CARD_SIZE, CARD_X, CARD_Y, GOLD, INK_COL, EDGE, PAPER, draw_timer
from .paint import fill, stroke
from .text import draw_text

SEARCH_S = 10.0


def _box(cv, x, y, w, h, r, paint):
    cv.drawRoundRect(skia.Rect.MakeXYWH(x, y, w, h), r, r, paint)


def draw_card(cv, puzzle, grid, t):
    rows = puzzle['rows']
    cell = (CARD_SIZE - 40) / len(rows)
    ox, oy = CARD_X + 20, CARD_Y + 20
    _box(cv, CARD_X, CARD_Y, CARD_SIZE, CARD_SIZE, 26, fill(PAPER))
    _box(cv, CARD_X, CARD_Y, CARD_SIZE, CARD_SIZE, 26, stroke(EDGE, 6))
    places = {item['word']: item for item in puzzle['placements']}
    for found in grid['found']:
        if t < found['at']:
            continue
        item = places[found['word']]
        for i in range(len(found['word'])):
            row, col = item['row'] + item['dr'] * i, item['col'] + item['dc'] * i
            _box(cv, ox + col * cell + 1, oy + row * cell + 1, cell - 2, cell - 2, cell * 0.22, fill(GOLD))
    size = int(cell * 0.66)
    for row, line in enumerate(rows):
        for col, letter in enumerate(line):
            draw_text(cv, letter, ox + (col + 0.5) * cell, oy + (row + 0.5) * cell + size * 0.36, size, INK_COL)
    current = next((f for f in grid['found'] if t < f['at'] + 1.5), None)
    label = grid['title']
    if current:
        label = ('Found: ' if t >= current['at'] else 'Find: ') + current['word']
        if current['at'] - SEARCH_S <= t < current['at']:
            draw_timer(cv, current['at'] - SEARCH_S, current['at'], t)
    _box(cv, CARD_X, CARD_Y - 100, CARD_SIZE, 86, 20, fill('#2b1d2f', 0.9))
    draw_text(cv, label, CARD_X + CARD_SIZE / 2, CARD_Y - 41, 46, '#fff3d6')
