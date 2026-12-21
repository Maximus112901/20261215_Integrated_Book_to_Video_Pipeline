"""The Tidewater grid card for a video pack grid: its own placements and words, unchanged."""
import skia

from .gridcard import CARD_SIZE, CARD_X, CARD_Y, GOLD, INK_COL, EDGE, PAPER, draw_timer
from .paint import fill, stroke
from .text import draw_text, text_width

SEARCH_S = 10.0
LETTER_S = 0.09  # each letter of the hidden clue lights this long after the one before
LEFTOVER_LEAD_S = 0.6  # the other words light first, then the leftover letters
PALE = '#ffe6a8'
CLUE_GREEN = '#9fe0a0'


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
    shown = _draw_hidden(cv, puzzle, grid.get('reveal'), t, ox, oy, cell)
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
    if shown is None:
        _header(cv, label)
    else:
        _header(cv, shown or 'The hidden clue')


def _header(cv, label):
    size = 46
    while size > 24 and text_width(label, size) > CARD_SIZE - 36:
        size -= 2
    _box(cv, CARD_X, CARD_Y - 100, CARD_SIZE, 86, 20, fill('#2b1d2f', 0.9))
    draw_text(cv, label, CARD_X + CARD_SIZE / 2, CARD_Y - 41, size, '#fff3d6')


def _cells(item):
    return [(item['row'] + item['dr'] * i, item['col'] + item['dc'] * i) for i in range(len(item['word']))]


def _draw_hidden(cv, puzzle, reveal, t, ox, oy, cell):
    """Light every placed word, then the unused letters in reading order, only as far as the clue
    goes. Returns the sentence so far, or None before the reveal starts."""
    if not reveal or t < reveal['at']:
        return None
    used = {spot for item in puzzle['placements'] for spot in _cells(item)}
    for row, col in used:
        _box(cv, ox + col * cell + 1, oy + row * cell + 1, cell - 2, cell - 2, cell * 0.22, fill(PALE))
    free = [(r, c) for r, line in enumerate(puzzle['rows']) for c in range(len(line)) if (r, c) not in used]
    letters = sum(ch.isalpha() for ch in reveal['text'])
    spelled = ''.join(puzzle['rows'][r][c] for r, c in free[:letters])
    if spelled != ''.join(ch for ch in reveal['text'].upper() if ch.isalpha()):
        raise ValueError(f"the leftover letters do not spell the clue: {reveal['text']}")
    lit = max(0, min(letters, int((t - reveal['at'] - LEFTOVER_LEAD_S) / LETTER_S) + 1))
    for row, col in free[:lit]:
        _box(cv, ox + col * cell + 1, oy + row * cell + 1, cell - 2, cell - 2, cell * 0.22, fill(CLUE_GREEN))
    out, left = '', lit
    for ch in reveal['text']:
        if left <= 0:
            break
        out += ch
        left -= ch.isalpha()
    return out


def draw_board(cv, board, t):
    """Auburn's board: who was where with what. Marks show from their own time on."""
    _box(cv, CARD_X, CARD_Y, CARD_SIZE, CARD_SIZE, 26, fill(PAPER))
    _box(cv, CARD_X, CARD_Y, CARD_SIZE, CARD_SIZE, 26, stroke(EDGE, 6))
    _header(cv, board.get('title', "Auburn's board"))
    marks = [mark for mark in board['marks'] if t >= mark['at']]
    columns = (CARD_X + 110, CARD_X + 335, CARD_X + 575)
    for x, head in zip(columns, ('Suspect', 'Car', 'Carried'), strict=True):
        draw_text(cv, head, x, CARD_Y + 60, 32, '#a8323c')
    for i, name in enumerate(board['suspects']):
        y = CARD_Y + 90 + i * 92
        mine = [mark for mark in marks if mark.get('who') == name]
        states = {mark['kind'] for mark in mine}
        fresh = any(t - mark['at'] < 1.6 for mark in mine)
        fill_col = '#ffc94a' if 'culprit' in states else '#ffe6a8' if fresh else '#f3e2bc'
        _box(cv, CARD_X + 16, y, CARD_SIZE - 32, 80, 14, fill(fill_col))
        draw_text(cv, name, columns[0], y + 52, 33, INK_COL)
        for kind, x in (('car', columns[1]), ('item', columns[2])):
            text = next((mark['text'] for mark in reversed(mine) if mark['kind'] == kind), '?')
            draw_text(cv, text, x, y + 51, 28, INK_COL)
        if 'clear' in states:
            cv.drawLine(CARD_X + 34, y + 40, CARD_X + CARD_SIZE - 34, y + 40, stroke('#c0303c', 9))
    unused = [mark['text'] for mark in marks if mark['kind'] == 'not_weapon']
    places = [mark['text'] for mark in marks if mark['kind'] == 'not_scene']
    draw_text(cv, 'Not the weapon: ' + (', '.join(unused) or '?'), CARD_X + CARD_SIZE / 2, CARD_Y + 610, 30, INK_COL)
    draw_text(cv, 'Nothing happened in: ' + (', '.join(places) or '?'), CARD_X + CARD_SIZE / 2, CARD_Y + 668, 30, INK_COL)
