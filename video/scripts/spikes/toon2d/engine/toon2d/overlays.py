"""Panels drawn over the finished picture, fixed on screen to the right of the detective.

A storyboard scene lists them under `overlay`: {"kind": name, "at": seconds, "until": seconds, ...}.
  strip    the suspects side by side with their letter badges; `notes` adds a line under one
  ship     the steamer cut open, where the suspects act out the clues (see steamer.py)
  bubble   the thinking pause: a thought bubble that holds the clues, with a ring timer round it
  paper    the same scratch paper without the bubble, for the answer
  case     the case board: the ship's rooms with what is known after each round
  verdict  the dark stage with a spotlight on the culprit
The text keeps clear of the safe zone of config/video.toml (72 px margin, clear corners on the right).
"""
import math

import skia

from .character import draw_character, make
from .fit import fit
from .fx import _back, _out, _u
from .gridcard import EDGE, INK_COL, PAPER, draw_ring
from .paint import ellipse, fill, ink, path_poly, rrect, stroke
from .steamer import ship
from .strokes import draw_badge, draw_strokes
from .text import draw_text, text_width

BOX = (610.0, 80.0, 1230.0, 780.0)              # the panel: x, y, width, height
PAPER_AT, PAPER_SIZE = (655.0, 124.0), (1140.0, 692.0)
OPEN_S, CLOSE_S = 0.35, 0.3


def _pop(t, at, until, ease=_back):
    """Scale 0..1 with a small overshoot when a panel opens, and a quick shrink when it closes."""
    u = max(0.0, min(1.0, (t - at) / OPEN_S))
    v = max(0.0, min(1.0, (until - t) / CLOSE_S))
    return max(0.01, ease(u) * v)


def _scale_about(cv, k, x, y):
    cv.translate(x, y)
    cv.scale(k, k)
    cv.translate(-x, -y)


def _sheet(cv, x, y, w, h):
    cv.drawPath(rrect(x, y, w, h, 28), fill(PAPER))
    cv.drawPath(rrect(x, y, w, h, 28), stroke(EDGE, 7))


def strip(cv, t, item, head):
    x, _, w, _ = BOX
    gap, top, tall = 20.0, 180.0, 440.0
    ring = item.get('ring')
    if ring and t >= ring['at']:
        frame = rrect(x - 18, top - 24, w + 36, tall + 156, 36)
        cv.drawPath(frame, fill('#1b1230', 0.7))
        draw_ring(cv, frame, ring['at'], ring['dur'], t, 18)
        left = max(0, math.ceil(ring['at'] + ring['dur'] - t))
        cv.drawCircle(x + w / 2, top - 70, 54, fill('#f7f4ff'))
        cv.drawCircle(x + w / 2, top - 70, 54, ink(7))
        draw_text(cv, str(left), x + w / 2, top - 46, 68, INK_COL)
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
        for note in item.get('notes', []):
            if note['letter'] == who['letter'] and t >= note['at']:
                cv.save()
                _scale_about(cv, _pop(t, note['at'], item['until']), left + wide / 2, top + tall + 190)
                cv.drawPath(rrect(left, top + tall + 126, wide, 128, 18), fill('#ffd84a'))
                cv.drawPath(rrect(left, top + tall + 126, wide, 128, 18), ink(5))
                size, blocks, tall_text = fit((note['text'],), wide - 24, 116, range(34, 23, -2))
                for j, line in enumerate(blocks[0]):
                    draw_text(cv, line, left + wide / 2, top + tall + 190 - tall_text / 2 + size * 0.95 + j * size * 1.22,
                              size, INK_COL)
                cv.restore()


CASE_ROOMS = (('pilot', 'Pilot house'), ('saloon', 'Saloon'), ('boiler', 'Boiler deck'),
              ('infirmary', 'Infirmary'))       # in the places they take in the cutaway ship


def case(cv, t, item, head):
    """The case board. What differs from `before` pops in at `new_at`."""
    x, y, w, h = BOX
    _scale_about(cv, _pop(t, item['at'], item['until']), x + w / 2, y + h / 2)
    _sheet(cv, x, y, w, h)
    now, before, new_at = item['state'], item['before'], item['new_at']
    k = max(0.01, _back(_u(t, new_at, 0.35)))

    def fresh(changed, cx, cy, draw):
        """Draw what was there already; make what is new wait and then pop."""
        if not changed:
            draw()
        elif t >= new_at:
            cv.save()
            _scale_about(cv, k, cx, cy)
            draw()
            cv.restore()

    draw_text(cv, 'Case board', x + 40, y + 76, 58, '#a8323c', align='left')
    fresh(now['time'] != before['time'], x + w - 200, y + 56,
          lambda: draw_text(cv, 'Time: ' + now['time'], x + w - 200, y + 76, 54, INK_COL))
    wide, tall = (w - 90) / 2, 224.0
    for i, (room, label) in enumerate(CASE_ROOMS):
        left, top = x + 30 + (i % 2) * (wide + 30), y + 104 + (i // 2) * (tall + 14)
        killer = now['placed'].get('A') == room == 'pilot'
        cv.drawPath(rrect(left, top, wide, tall, 14), fill('#ffd9d4' if killer else '#e9eefb'))
        cv.drawPath(rrect(left, top, wide, tall, 14), ink(5))
        draw_text(cv, label, left + 20, top + 48, 40, INK_COL, align='left')
        note = now['notes'].get(room)
        if note:
            fresh(note != before['notes'].get(room), left + wide / 2, top + 100,
                  lambda left=left, top=top, note=note: draw_text(cv, note, left + wide / 2, top + 112, 44, '#a8323c'))
        here = [who for who in item['suspects'] if now['placed'].get(who['letter']) == room]
        for j, who in enumerate(here):
            cx, cy = left + 70 + j * 120, top + 166
            fresh(before['placed'].get(who['letter']) != room, cx, cy,
                  lambda cx=cx, cy=cy, who=who: draw_badge(cv, who['letter'], cx, cy, 42, who['colour']))
    for i, who in enumerate(item['suspects']):
        letter = who['letter']
        cx, cy = x + 90 + i * 300, y + 640
        out = letter in now['cleared']
        draw_badge(cv, letter, cx, cy, 44, who['colour'])
        draw_text(cv, who['name'], cx + 60, cy + 4, 36, INK_COL, align='left')
        if out:
            where = ' (on the bank)' if now['placed'].get(letter) == 'bank' else ''

            def mark(cx=cx, cy=cy, where=where):
                draw_text(cv, 'cleared', cx + 60, cy + 46, 34, '#1f8f4e', align='left')
                draw_strokes(cv, [{'tick': [cx, cy + 74], 'at': 0.0, 'dur': 0.0}], t)
                if where:
                    draw_text(cv, where.strip(' ()'), cx + 60, cy + 82, 28, INK_COL, align='left')

            fresh(letter not in before['cleared'], cx + 60, cy + 40, mark)


def verdict(cv, t, item, head):
    """The dark stage with one spotlight on the culprit."""
    who = item['suspect']
    fade = min(1.0, _u(t, item['at'], 0.4), _u(item['until'], t, 0.3))
    layer = skia.Paint()
    layer.setAlphaf(fade)
    cv.saveLayer(None, layer)
    cv.drawRect(skia.Rect.MakeWH(1920, 1080), fill('#06040f', 0.93))
    beam = path_poly([(900, -20), (1020, -20), (1350, 910), (570, 910)])
    cv.drawPath(beam, fill('#fff3c4', 0.20))
    cv.drawPath(ellipse(960, 905, 390, 62), fill('#fff3c4', 0.34))
    draw_character(cv, make(who['type'], face=0.0, pose='shrug', expr='shocked', **who['look']),
                   960, 900, 1.35, t, 'interior')
    k = max(0.01, _back(_u(t, item['at'] + 0.35, 0.35)))
    cv.save()
    _scale_about(cv, k, 1480, 420)
    draw_badge(cv, who['letter'], 1480, 360, 120, who['colour'])
    draw_text(cv, who['name'], 1480, 570, 80, '#fff3d6')
    cv.restore()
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
    clues = item.get('lines')
    if clues:                                    # the pause shows the clues, and nothing to solve them with
        room = 290 if item['draw'] else PAPER_SIZE[1] - 60
        size, blocks, tall = fit(tuple(text for _, text in clues), PAPER_SIZE[0] - 90, room, range(64, 29, -2))
        baseline = (30 if item['draw'] else (PAPER_SIZE[1] - tall) / 2) + size * 0.92
        for (at, _), block in zip(clues, blocks):
            u = max(0.0, min(1.0, (t - at) / 0.3))
            for line in block:
                if u > 0:
                    cv.save()
                    cv.clipRect(skia.Rect.MakeXYWH(0, 0, PAPER_SIZE[0] * u, PAPER_SIZE[1]))
                    draw_text(cv, line, 45, baseline, size, INK_COL, align='left')
                    cv.restore()
                baseline += size * 1.22
            baseline += size * 0.4
    tip = draw_strokes(cv, item['draw'], t)
    if tip:
        _pencil(cv, *tip)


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


KINDS = {f.__name__: f for f in (strip, bubble, paper, case, ship, verdict)}


def draw_overlays(cv, items, t, head=None):
    """head: the detective's head on screen as (x, y, radius), for the bubble's small circles."""
    for item in items:
        if item['at'] <= t < item['until']:
            cv.save()
            KINDS[item['kind']](cv, t, item, head)
            cv.restore()
