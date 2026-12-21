"""A code-drawn 1890s railway carriage for the snowbound-train spike. One painter, five rooms.

The world is the portrait world of the other sets: actors stand at y 1620 to 1760.
"""
import skia

from .paint import fill, stroke, ink, rrect, ellipse, rng
from . import textures as tx

FLOOR_Y = 1500
WOOD = {'engine': '#4a3a3a', 'dining': '#7a3a2a', 'lounge': '#5a2a3a', 'sleeper': '#3a3a5a', 'baggage': '#6a4a2a'}


def _rect(cv, x, y, w, h, col, line=3.5):
    cv.drawRect(skia.Rect.MakeXYWH(x, y, w, h), fill(col))
    cv.drawRect(skia.Rect.MakeXYWH(x, y, w, h), ink(line))


def train_car(mood, room='lounge'):
    glow = []

    def back(cv):
        cv.drawImage(tx.wood_planks(3000, 3000, plank=130, base=WOOD[room], vertical=True, seed=11), -900, -1000)
        _rect(cv, -900, 800, 3000, 40, '#c89a4a')
        for i, x in enumerate((-640, -120, 400, 920, 1440)):
            window = rrect(x, 900, 380, 420, 90)
            cv.drawPath(window, fill('#1b2a5a'))
            cv.save()
            cv.clipPath(window, doAntiAlias=True)
            cv.drawPath(ellipse(x + 190, 1350, 330, 120), fill('#dce8ff'))
            r = rng(30 + i)
            for _ in range(90):
                cv.drawCircle(x + r.uniform(0, 380), 900 + r.uniform(0, 390), r.uniform(2, 7), fill('#ffffff', 0.85))
            cv.restore()
            cv.drawPath(window, stroke('#c89a4a', 24))
            cv.drawPath(window, ink(4))
            for side in (x - 34, x + 334):
                _rect(cv, side, 880, 80, 480, '#a8323c')
        for x in (-250, 270, 790, 1310):
            _rect(cv, x - 12, 960, 24, 80, '#c89a4a')
            cv.drawCircle(x, 940, 46, fill('#ffe9a8'))
            cv.drawCircle(x, 940, 46, ink(3.5))
            glow.append(x)
        _rect(cv, -900, 1370, 3000, FLOOR_Y + 60 - 1370, '#4a241c')
        for x in range(-880, 2100, 260):
            _rect(cv, x, 1400, 210, 130, '#5a2e22')
        _rect(cv, -900, FLOOR_Y + 60, 3000, 1900, '#6a2a34')
        _rect(cv, -900, 1640, 3000, 200, '#8a3a3a', 0)

    def lights(cv, mm):
        for x in (-250, 270, 790, 1310):
            cv.drawCircle(x, 940, 260, fill('#ffc860', 0.10, blend=skia.BlendMode.kPlus))

    spec = [('back', 1.0, back, dict(lights=lights))]
    return spec, {}
