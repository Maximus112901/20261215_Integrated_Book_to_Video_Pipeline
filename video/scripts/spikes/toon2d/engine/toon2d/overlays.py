"""Panels drawn over the finished picture, fixed on screen to the right of the detective.

A storyboard scene lists them under `overlay`: {"kind": name, "at": seconds, "until": seconds, ...}.
  card     a text card: either `lines` as [[time, text], ...], or a `headline` with a `small` line under it
  strip    the suspects side by side with their letter badges
  ship     the steamer cut open, where the suspects act out the clues (see steamer.py)
  bubble   the thinking pause: a thought bubble whose scratch paper fills in, with a ring timer round it
  paper    the same scratch paper without the bubble, for the answer
The text keeps clear of the safe zone of config/video.toml (72 px margin, clear corners on the right).
"""
import functools
import math

import skia

from .character import draw_character, make
from .fx import _back, _out
from .gridcard import EDGE, INK_COL, PAPER, draw_ring
from .paint import fill, ink, rrect, stroke
from .steamer import ship
from .strokes import draw_badge, draw_strokes
from .text import draw_text, text_width

BOX = (610.0, 80.0, 1230.0, 780.0)              # the panel: x, y, width, height
PAPER_AT, PAPER_SIZE = (655.0, 124.0), (1140.0, 692.0)
OPEN_S, CLOSE_S = 0.35, 0.3
SIZES = range(64, 29, -2)                       # card text: the largest that fits


def _pop(t, at, until, ease=_back):
    """Scale 0..1 with a small overshoot when a panel opens, and a quick shrink when it closes."""
    u = max(0.0, min(1.0, (t - at) / OPEN_S))
    v = max(0.0, min(1.0, (until - t) / CLOSE_S))
    return max(0.01, ease(u) * v)


def _scale_about(cv, k, x, y):
    cv.translate(x, y)
    cv.scale(k, k)
    cv.translate(-x, -y)


def _wrap(text, size, width):
    lines = ['']
    for word in text.split():
        longer = (lines[-1] + ' ' + word).strip()
        if text_width(longer, size) <= width or not lines[-1]:
            lines[-1] = longer
        else:
            lines.append(word)
    return lines


@functools.lru_cache(maxsize=32)              # the same card is drawn on hundreds of frames
def _fit(texts, width, height):
    """The largest text size whose wrapped lines fit the box, the wrapped lines and their height."""
    for size in SIZES:
        blocks = [_wrap(text, size, width) for text in texts]
        tall = sum(len(block) for block in blocks) * size * 1.22 + (len(blocks) - 1) * size * 0.4
        if tall <= height and all(text_width(line, size) <= width for block in blocks for line in block):
            return size, blocks, tall
    raise ValueError('the card text does not fit its box: shorten it')


def _sheet(cv, x, y, w, h):
    cv.drawPath(rrect(x, y, w, h, 28), fill(PAPER))
    cv.drawPath(rrect(x, y, w, h, 28), stroke(EDGE, 7))


def _name_card(cv, item, x, w):
    y, h = 280.0, 380.0
    _sheet(cv, x, y, w, h)
    size = 150
    while text_width(item['headline'], size) > w - 100:
        size -= 4
    draw_text(cv, item['headline'], x + w / 2, y + 205, size, '#a8323c')
    draw_text(cv, item['small'], x + w / 2, y + 300, 54, INK_COL)


def card(cv, t, item, head):
    x, y, w, h = BOX
    _scale_about(cv, _pop(t, item['at'], item['until']), x + w / 2, y + h / 2)
    if 'headline' in item:
        _name_card(cv, item, x, w)
        return
    _sheet(cv, x, y, w, h)
    size, blocks, tall = _fit(tuple(text for _, text in item['lines']), w - 90, h - 70)
    baseline = y + (h - tall) / 2 + size * 0.92
    for (at, _), block in zip(item['lines'], blocks):
        u = max(0.0, min(1.0, (t - at) / 0.3))
        for line in block:
            if u > 0:                            # each line slides in as it is spoken
                cv.save()
                cv.clipRect(skia.Rect.MakeXYWH(x, y, w * u, h))
                draw_text(cv, line, x + 45, baseline, size, INK_COL, align='left')
                cv.restore()
            baseline += size * 1.22
        baseline += size * 0.4


def strip(cv, t, item, head):
    x, _, w, _ = BOX
    gap, top, tall = 20.0, 180.0, 440.0
    wide = (w - gap * 3) / 4
    for i, who in enumerate(item['suspects']):
        left = x + i * (wide + gap)
        cv.save()
        _scale_about(cv, _pop(t, item['at'] + i * 0.12, item['until']), left + wide / 2, top + tall / 2)
        tile = rrect(left, top, wide, tall, 26)
        cv.drawPath(tile, fill('#dfe6f5'))
        cv.save()
        cv.clipPath(tile, doAntiAlias=True)
        spec = make(who['type'], face=0.0, **who['look'])
        draw_character(cv, spec, left + wide / 2, top + 660, 1.1, t + i * 0.7, 'interior')
        cv.restore()
        cv.drawPath(tile, ink(7))
        draw_badge(cv, who['letter'], left + 56, top + tall - 52, 44, who['colour'])
        cv.drawPath(rrect(left, top + tall + 14, wide, 100, 18), fill('#2b1d2f', 0.92))
        draw_text(cv, who['name'], left + wide / 2, top + tall + 60, 40, '#fff3d6')
        draw_text(cv, who['role'], left + wide / 2, top + tall + 98, 28, '#e8d9b8')
        cv.restore()


def _pencil(cv, x, y):
    """A short pencil with its point at (x, y)."""
    cv.save()
    cv.translate(x, y)
    cv.rotate(35)
    for path, colour in ((rrect(-13, -170, 26, 138, 5), '#f0b429'), (rrect(-13, -192, 26, 26, 8), '#e87a8a')):
        cv.drawPath(path, fill(colour))
        cv.drawPath(path, ink(5))
    point = skia.Path()
    point.moveTo(-13, -32)
    point.lineTo(13, -32)
    point.lineTo(0, 0)
    point.close()
    cv.drawPath(point, fill('#f6dfb8'))
    cv.drawPath(point, ink(5))
    cv.restore()


def _scratch_paper(cv, t, item):
    cv.drawPath(rrect(*PAPER_AT, *PAPER_SIZE, 14), fill('#fffdf4'))
    cv.drawPath(rrect(*PAPER_AT, *PAPER_SIZE, 14), stroke('#d9ccb0', 4))
    cv.translate(*PAPER_AT)
    note = item.get('note')
    noted = note is not None and t < note['until']
    if noted:
        size, blocks, _ = _fit((note['text'],), PAPER_SIZE[0] - 160, 300)
        layer = skia.Paint()
        layer.setAlphaf(min(1.0, (note['until'] - t) / 0.4))
        cv.saveLayer(None, layer)
        for i, line in enumerate(blocks[0]):
            draw_text(cv, line, PAPER_SIZE[0] / 2, 200 + i * size * 1.25, size, INK_COL)
        cv.restore()
    tip = draw_strokes(cv, item['draw'], t)
    if tip:
        _pencil(cv, *tip)
    elif noted:                                  # tapping: two quick knocks, then a wait
        beat = (t - item['at']) % 1.4
        _pencil(cv, 570, 600 - 34 * abs(math.sin(beat * math.pi / 0.35)) * (beat < 0.7))


def paper(cv, t, item, head):
    _scale_about(cv, _pop(t, item['at'], item['until']), PAPER_AT[0] + PAPER_SIZE[0] / 2, PAPER_AT[1] + PAPER_SIZE[1] / 2)
    _scratch_paper(cv, t, item)


def bubble(cv, t, item, head):
    x, y, w, h = BOX
    k = _pop(t, item['at'], item['until'], _out)   # it grows from its left edge: an overshoot would leave the screen
    if head:                                     # small circles from the bubble towards her head
        start, end = (x - 34, head[1] - head[2] * 0.4), (head[0] + head[2] * 1.2, head[1] - head[2] * 0.9)
        for share, r in ((0.1, 24), (0.5, 16), (0.85, 10)):
            cx, cy = start[0] + (end[0] - start[0]) * share, start[1] + (end[1] - start[1]) * share
            cv.drawCircle(cx, cy, r * k, fill('#f7f4ff'))
            cv.drawCircle(cx, cy, r * k, ink(5))
    _scale_about(cv, k, x, y + h * 0.5)
    shape = rrect(x, y, w, h, 96)
    cv.drawPath(shape, fill('#f7f4ff'))
    cv.drawPath(shape, ink(26))
    draw_ring(cv, shape, item['ring']['at'], item['ring']['dur'], t)
    _scratch_paper(cv, t, item)


KINDS = {f.__name__: f for f in (card, strip, bubble, paper, ship)}


def draw_overlays(cv, items, t, head=None):
    """head: the detective's head on screen as (x, y, radius), for the bubble's small circles."""
    for item in items:
        if item['at'] <= t < item['until']:
            cv.save()
            KINDS[item['kind']](cv, t, item, head)
            cv.restore()
