"""Scratch-paper drawings that appear as if drawn by hand. Every drawing of a round goes through here.

A drawing is a list of items, each with `at` (seconds) and `dur`, in paper units (pixels of the paper):
  {"line": [[x, y], ...]}   {"cross": [x, y]}   {"tick": [x, y]}      strokes, trimmed along their length
  {"text": "...", "x", "y", "size"}                                   wiped from left to right
  {"badge": "A", "x", "y", "colour"}                                  pops in
  {"sole": "print" | "ship" | "frost", "x", "y"}                      a sole or its print; with "flip"
                                        it turns over, from "start" to (x, y), into what it would print
A pure function of the time, so frames can render in any order.
"""
import json
import math
import zlib

import skia

from .fx import _back
from .paint import fill, ink, path_smooth, rng, stroke
from .text import draw_text, text_width

PENCIL, RED, GREEN = '#3b3350', '#d0353f', '#1f8f4e'
WOBBLE, STEP = 2.2, 60.0     # how far a drawn line strays, and how often, in pixels


def _hand_line(path, points, random):
    """A slightly uneven line through the points, like one drawn without a ruler."""
    path.moveTo(*points[0])
    for (x0, y0), (x1, y1) in zip(points[:-1], points[1:]):
        parts = max(1, int(max(abs(x1 - x0), abs(y1 - y0)) / STEP))
        for i in range(1, parts + 1):
            stray = WOBBLE if i < parts else 0.0
            path.lineTo(x0 + (x1 - x0) * i / parts + random.uniform(-stray, stray),
                        y0 + (y1 - y0) * i / parts + random.uniform(-stray, stray))


def _contours(item):
    if 'line' in item:
        return [item['line']], PENCIL, 6
    x, y = item.get('cross') or item.get('tick')
    if 'cross' in item:
        return [[(x - 34, y - 34), (x + 34, y + 34)], [(x + 34, y - 34), (x - 34, y + 34)]], RED, 11
    return [[(x - 38, y + 2), (x - 10, y + 32), (x + 42, y - 36)]], GREEN, 14


def _stroke(cv, item, u):
    contours, colour, width = _contours(item)
    shape = json.dumps([item.get(key) for key in ('line', 'cross', 'tick')])
    random = rng(zlib.crc32(shape.encode()))
    lengths, paths = [], []
    for points in contours:
        path = skia.Path()
        _hand_line(path, points, random)
        paths.append(path)
        lengths.append(skia.PathMeasure(path, False).getLength())
    left, tip = u * sum(lengths), None
    for path, length in zip(paths, lengths):
        if left <= 0:
            break
        part = min(1.0, left / length)
        paint = stroke(colour, width)
        if part < 0.999:                    # nearer to 1, Skia's 32-bit float makes it 1 and returns no effect
            paint.setPathEffect(skia.TrimPathEffect.Make(0.0, part))
        cv.drawPath(path, paint)
        tip = skia.PathMeasure(path, False).getPosTan(length * part)[0]
        left -= length
    return (tip.x(), tip.y()) if tip is not None else None


def _text(cv, item, u):
    width = text_width(item['text'], item['size'])
    cv.save()
    cv.clipRect(skia.Rect.MakeXYWH(item['x'] - 4, item['y'] - item['size'] * 1.2, (width + 8) * u, item['size'] * 1.7))
    draw_text(cv, item['text'], item['x'], item['y'], item['size'], PENCIL, align='left')
    cv.restore()
    return item['x'] + width * u, item['y']


def draw_badge(cv, letter, x, y, r, colour):
    cv.drawCircle(x, y, r, fill(colour))
    cv.drawCircle(x, y, r, ink(max(3.0, r * 0.12)))
    draw_text(cv, letter, x, y + r * 0.46, r * 1.3, '#ffffff')


SOLES = ('print', 'ship', 'frost')   # the stamp reads "R" on a ship slipper and mirrored on Dr. Frost's
PRINT_COL = '#241b30'


def _sole_shape():
    return path_smooth([(0, -115), (40, -96), (46, -48), (28, 6), (34, 66), (24, 108), (0, 116), (-24, 108),
                        (-34, 66), (-28, 6), (-46, -48), (-40, -96)])


def draw_sole(cv, kind, x, y, scale=1.0, turn=None):
    """A sole with its stamp, centred on (x, y). `turn` 0..1 flips it over into its print: the
    stamp comes out mirrored. A print is a ship slipper turned all the way."""
    printed = kind == 'print' or (turn is not None and turn >= 0.5)
    mirror = -1.0 if kind in ('frost', 'print') else 1.0
    if turn is not None:
        mirror *= math.cos(math.pi * turn)
    cv.save()
    cv.translate(x, y)
    cv.scale(scale, scale)
    shape = _sole_shape()
    cv.drawPath(shape, fill(PRINT_COL if printed else '#b06a3a'))
    cv.drawPath(shape, ink(5))
    cv.scale(mirror if abs(mirror) > 0.02 else 0.02, 1.0)
    draw_text(cv, 'R', 0, -34, 68, '#f4ecd8')
    cv.restore()


def draw_strokes(cv, items, t):
    """Draw every item as far as it has got at time t. Returns the pencil's place while it draws, else None."""
    pencil = None
    for item in items:
        if t < item['at']:
            continue
        u = min(1.0, (t - item['at']) / item['dur']) if item['dur'] > 0 else 1.0
        if 'sole' in item:
            x, y = item['x'], item['y']
            if item.get('flip'):
                from_x, from_y = item.get('start', (x, y))
                eased = u * u * (3 - 2 * u)
                draw_sole(cv, item['sole'], from_x + (x - from_x) * eased, from_y + (y - from_y) * eased, turn=eased)
            else:
                draw_sole(cv, item['sole'], x, y, scale=max(0.01, _back(u)))
            tip = (x, y)
        elif 'badge' in item:
            draw_badge(cv, item['badge'], item['x'], item['y'], 36 * max(0.01, _back(u)), item['colour'])
            tip = (item['x'], item['y'])
        elif 'text' in item:
            tip = _text(cv, item, u)
        else:
            tip = _stroke(cv, item, u)
        if u < 1:
            pencil = tip
    return pencil
