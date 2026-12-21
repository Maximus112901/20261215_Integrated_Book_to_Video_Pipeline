"""Moving things in a scene that are not characters: snow, lamps, dropped props, puffs, shadows, signs.

A storyboard scene lists them under `live`: {"fx": name, "z": plane, "at": seconds, ...}. Every effect is a pure
function of the time, so chunks can render in any order. Times are absolute seconds of the video.
"""
import math

import skia

from . import trainprops as tp
from .light import halo
from .paint import INK, blurred, ellipse, fill, ink, path_smooth, rng, rrect, stroke
from .text import draw_text, text_width


def _u(t, at, dur):
    return max(0.0, min(1.0, (t - at) / dur))


def _out(u):
    return 1 - (1 - u) ** 3


def _back(u):
    """Ease out with an overshoot, for things that pop."""
    return 1 + 2.7 * (u - 1) ** 3 + 1.7 * (u - 1) ** 2


def snow(cv, t, mood, p):
    """Falling flakes that wrap inside a box; `slant` is the wind."""
    x0, y0, x1, y1 = p.get('box', (-700, 300, 1800, 1700))
    r = rng(p.get('seed', 1))
    w, h, size = x1 - x0, y1 - y0, p.get('size', 5)
    paint = fill('#ffffff', p.get('alpha', 0.9))
    for _ in range(p.get('n', 140)):
        fx, fy, k = r.uniform(0, w), r.uniform(0, h), r.uniform(0.55, 1.25)
        y = (fy + t * p.get('speed', 110) * k) % h
        x = (fx + t * p.get('slant', -50) * k + 14 * math.sin(t * 1.3 + fx)) % w
        cv.drawCircle(x0 + x, y0 + y, size * k, paint)


def lamp(cv, t, mood, p):
    """A hanging lamp that swings; `kick` is a time when something sets it swinging harder."""
    swing = 3.0 * math.sin(t * 1.7 + p['x'] * 0.01)
    if 'kick' in p and t > p['kick']:
        age = t - p['kick']
        swing += 15 * math.exp(-age * 0.8) * math.sin(age * 4.2)
    glow = 1.0
    for a, b in p.get('off', []):
        if a <= t < b:
            glow = 0.0 if b - t > 0.35 else float(int(t * 18) % 2)      # it flickers back on
    cv.save()
    cv.translate(p['x'], p.get('y', 640))
    cv.rotate(swing)
    drop = p.get('drop', 250)
    cv.drawLine(0, 0, 0, drop, ink(7))
    pen = tp.Pen(cv, mood)
    if glow:
        halo(cv, 0, drop + 40, 300, a=0.30)
    pen.put(ellipse(0, drop + 38, 30, 30), '#fff0b8' if glow else '#6a5a60')
    pen.put(path_smooth([(-74, drop + 26), (-44, drop - 20), (0, drop - 34), (44, drop - 20), (74, drop + 26), (0, drop + 34)]), '#2f7a68', 5)
    cv.restore()


def prop(cv, t, mood, p):
    """One object. `at`: it drops in and bounces. `until`: it is gone. `slide`: [[time, x], ...]. `lift`: [from, to]."""
    at = p.get('at')
    if (at is not None and t < at) or t >= p.get('until', 1e9):
        return
    x, y, s = p['x'], p['y'], p.get('s', 1.0)
    for (ta, xa), (tb, xb) in zip(p.get('slide', [])[:-1], p.get('slide', [])[1:]):
        if t >= ta:
            u = _u(t, ta, tb - ta)
            x = xa + (xb - xa) * u * u * (3 - 2 * u)
    angle = p.get('angle', 0.0)
    if at is not None:
        age = t - at
        if p.get('entry', 'drop') == 'drop':
            fall = _u(t, at, 0.22)
            y -= 420 * (1 - fall * fall) + (46 * abs(math.sin((age - 0.22) * 11)) * math.exp(-(age - 0.22) * 6) if age > 0.22 else 0)
            angle += 14 * math.exp(-age * 4) * math.sin(age * 16)
        else:
            s *= _back(_u(t, at, 0.3))
    if 'lift' in p:
        a, b = p['lift']
        k = _out(_u(t, a, 0.35)) - _out(_u(t, b, 0.25))
        y -= 130 * k
        angle += 24 * k
    if s > 0.01:
        tp.draw(cv, p['prop'], x, y, s, t, mood, angle)
    if p.get('label') and at is not None and t > at + 0.1:
        sign(cv, t, mood, dict(x=p['x'], y=p['y'] + p.get('label_dy', 74), at=at + 0.1, text=p['label'], size=p.get('label_size', 34)))


def sign(cv, t, mood, p):
    """A small wooden sign that pops up."""
    if t < p['at']:
        return
    k = _back(_u(t, p['at'], 0.28))
    size = p.get('size', 36)
    w, h = text_width(p['text'], size) + 40, size * 1.65
    cv.save()
    cv.translate(p['x'], p['y'])
    cv.scale(max(0.01, k), max(0.01, k))
    tp.Pen(cv, mood).put(rrect(-w / 2, -h / 2, w, h, 12), '#4a2438', 5)
    draw_text(cv, p['text'], 0, size * 0.36, size, '#fff3d6')
    cv.restore()


def puff(cv, t, mood, p):
    """A burst of round clouds (flour, snow, dust) or, with `sparks`, of short bright streaks."""
    age = t - p['at']
    if not 0 <= age < 1.1:
        return
    r = rng(p.get('seed', 3))
    u = _out(age / 1.1)
    for _ in range(p.get('n', 14)):
        a, reach, size = r.uniform(0, 2 * math.pi), r.uniform(0.35, 1.0) * p.get('r', 150), r.uniform(16, 40)
        x, y = p['x'] + math.cos(a) * reach * u, p['y'] + math.sin(a) * reach * 0.7 * u - 40 * u
        if p.get('sparks'):
            cv.drawLine(x, y, x + math.cos(a) * 24 * (1 - u), y + math.sin(a) * 24 * (1 - u), stroke('#ffd45a', 7, 1 - u))
        else:
            cv.drawCircle(x, y, size * (0.5 + u * 0.7), fill(p.get('col', '#ffffff'), 0.85 * (1 - age / 1.1)))


def snow_heap(cv, t, mood, p):
    """A lump of snow that falls onto a head at `at` and slides off at `until`."""
    if t < p['at'] - 0.3 or t > p['until'] + 0.5:
        return
    fall = _u(t, p['at'] - 0.3, 0.3)
    off = _u(t, p['until'], 0.5)
    y = p['y'] - 500 * (1 - fall * fall) + 420 * off * off
    x = p['x'] + 190 * off
    cv.save()
    cv.translate(x, y)
    cv.rotate(28 * off)
    tp.Pen(cv, mood).put(path_smooth([(-98, 24), (-84, -30), (-36, -66), (10, -58), (52, -70), (92, -24), (100, 24), (0, 8)]), '#f4f8ff', 6)
    cv.restore()


def wall_shadow(cv, t, mood, p):
    """A looming figure on the wall that shrinks away: a scare whose cause walks in a moment later."""
    u = _u(t, p['at'], p['until'] - p['at'])
    if u <= 0 or u >= 1:
        return
    grow = 1.75 - 0.75 * u
    a = 0.8 * min(1.0, u * 8, (1 - u) * 5)
    paint = blurred(fill('#120c22', a), 5)
    cv.save()
    cv.translate(p['x0'] + (p['x1'] - p['x0']) * u, p.get('y', 1640))
    cv.scale(grow, grow)
    body = skia.Path()
    body.addPath(ellipse(0, -380, 112, 108))
    body.addPath(path_smooth([(-58, -300), (58, -300), (96, 0), (-96, 0)]))
    for side in (-1, 1):
        body.addPath(ellipse(side * 104, -300, 34, 80))
    body.setFillType(skia.PathFillType.kWinding)
    cv.drawPath(body, paint)
    cv.restore()


def glow(cv, t, mood, p):
    """Soft lamp light on whoever stands at (x, y), so a face stays readable in a night scene."""
    k = _out(_u(t, p.get('at', 0.0), 0.8))
    if k > 0:
        halo(cv, p['x'], p['y'], p.get('r', 480), a=0.24 * k, hot=False)


def notice(cv, t, mood, p):
    """A slate on two cords that drops down and fills line by line. lines: [[time, text], ...]."""
    u = _u(t, p['at'], 0.5)
    if u <= 0:
        return
    w, row = p.get('w', 520), 84
    h = 50 + row * len(p['lines'])
    cv.save()
    cv.translate(p['x'], p['y'] - 900 * (1 - _back(u)))
    cv.rotate(1.4 * math.sin(t * 1.6))
    for side in (-1, 1):
        cv.drawLine(side * w * 0.36, -900, side * w * 0.36, 0, ink(7))
    pen = tp.Pen(cv, mood)
    pen.put(rrect(-w / 2 - 16, -16, w + 32, h + 32, 16), '#8a5030', 6)
    pen.put(rrect(-w / 2, 0, w, h, 8), '#26403a', 4)
    for i, (at, text) in enumerate(p['lines']):
        if t >= at:
            k = _back(_u(t, at, 0.25))
            cv.save()
            cv.translate(0, 25 + row * (i + 0.5))
            cv.scale(max(0.01, k), max(0.01, k))
            draw_text(cv, text, 0, 18, 52, '#f4f1e2')
            cv.restore()
    cv.restore()


def lens_eye(cv, t, mood, p):
    """The magnifying glass held to the lens of the camera: one huge eye that looks around."""
    u = _u(t, p['at'], 0.35)
    if u <= 0:
        return
    k = max(0.01, _back(u))
    pen = tp.Pen(cv, mood)
    cv.save()
    cv.translate(p['x'], p['y'])
    cv.scale(k, k)
    pen.line(56, 130, 120, 270, '#7a4526', 26)
    cv.drawCircle(0, 0, 138, fill(pen.c('#fee0c5')))
    look = 24 * math.sin((t - p['at']) * 2.6)
    blink = (t - p['at']) % 1.9 > 1.78
    if blink:
        cv.drawLine(-70, 6, 70, 6, ink(16))
    else:
        cv.drawPath(ellipse(0, 4, 88, 74), fill('#ffffff'))
        cv.drawPath(ellipse(0, 4, 88, 74), ink(10))
        cv.drawCircle(look, 6, 42, fill(pen.c('#4a8a5a')))
        cv.drawCircle(look, 6, 24, fill(INK))
        cv.drawCircle(look - 12, -8, 11, fill('#ffffff'))
    cv.drawPath(path_smooth([(-92, -52), (-70, -104), (-10, -120)], close=False), stroke('#ffffff', 13, 0.8))
    cv.drawCircle(0, 0, 138, stroke(INK, 34))
    cv.drawCircle(0, 0, 138, stroke(pen.c('#d9a640'), 20))
    cv.restore()


def hand_prints(cv, t, mood, p):
    """Floury hand prints that show one by one along a cloth."""
    for i in range(p.get('n', 4)):
        u = _u(t, p['at'] + i * p.get('step', 0.28), 0.2)
        if u <= 0:
            continue
        cv.save()
        cv.translate(p['x'] + i * p.get('dx', 92), p['y'] + (i % 2) * 34)
        cv.rotate(-18 + 30 * (i % 2))
        paint = fill(p.get('col', '#ffffff'), 0.95 * u)
        cv.drawPath(ellipse(0, 0, 22, 20), paint)
        for j in range(4):
            cv.drawPath(ellipse(-19 + j * 12.5, -31 - (4 if j in (1, 2) else 0), 5.5, 15), paint)
        cv.save()
        cv.rotate(50)
        cv.drawPath(ellipse(24, -14, 13, 6), paint)
        cv.restore()
        cv.restore()


def train_windows(cv, t, mood, p):
    """The lit windows of the snowbound train, and steam from its chimney. `off`: spans when every lamp is out."""
    lit = True
    for a, b in p.get('off', []):
        if a <= t < b:
            lit = b - t < 0.4 and int(t * 16) % 2 == 0
    for i in range(5):
        for j in range(1 if i == 0 else 3):
            x = -300 + i * 335 + (196 if i == 0 else 38 + j * 86)
            pane = rrect(x, 1040, 66, 78, 12)
            cv.drawPath(pane, fill('#ffd878' if lit else '#1c1e40'))
            cv.drawPath(pane, ink(4))
            if lit:
                halo(cv, x + 33, 1080, 110, a=0.20)
    for i in range(7):
        u = (t * 0.22 + i / 7) % 1.0
        cv.drawCircle(-238 - 170 * u + 18 * math.sin(i * 2 + t), 900 - 330 * u, 20 + 62 * u, fill('#dfe6ff', 0.55 * (1 - u)))


FX = {f.__name__: f for f in (snow, lamp, prop, sign, puff, snow_heap, wall_shadow, glow, notice, lens_eye, hand_prints, train_windows)}
