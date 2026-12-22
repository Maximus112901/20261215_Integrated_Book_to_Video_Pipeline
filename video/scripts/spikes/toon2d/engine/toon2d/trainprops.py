"""Objects of the night-train scenes. Each one is drawn standing on y = 0, centred on x = 0.

`held(name)` gives the drawer for a storyboard `hold`; fx.py puts the same objects on tables and floors.
"""
import json
import math
import os

import numpy as np
import skia

from .caseprops import CASE_PROPS
from .light import MOODS, _grade_arr, grade_color, halo
from .paint import INK, ellipse, fill, from_array, ink, path_poly, path_smooth, rrect, shade, stroke, to_array

BRASS, WOOD, STEEL = '#d9a640', '#7a4526', '#9aa2b4'


class Pen:
    """Fills and outlines in the scene's light, like the characters."""

    def __init__(self, cv, mood):
        self.cv, self.mood = cv, mood

    def c(self, colour):
        return grade_color(colour, MOODS[self.mood])

    def put(self, path, colour, line=4.0, a=1.0):
        self.cv.drawPath(path, fill(self.c(colour), a))
        if line:
            self.cv.drawPath(path, ink(line, a))

    def line(self, x0, y0, x1, y1, colour, w):
        """An inked bar."""
        self.cv.drawLine(x0, y0, x1, y1, stroke(INK, w + 7))
        self.cv.drawLine(x0, y0, x1, y1, stroke(self.c(colour), w))


def lantern(pen, t):
    cv = pen.cv
    cv.drawPath(path_smooth([(-34, -128), (0, -178), (34, -128)], close=False), stroke(INK, 9))
    pen.put(rrect(-40, -20, 80, 20, 6), BRASS)
    pen.put(rrect(-32, -108, 64, 90, 10), '#fff0b0')
    flick = 1 + 0.12 * math.sin(t * 13) + 0.08 * math.sin(t * 23)
    pen.put(path_smooth([(-10, -26), (-12, -50), (0, -52 - 28 * flick), (12, -50), (10, -26)]), '#ff9a30', 0)
    pen.put(path_poly([(-44, -106), (-22, -136), (22, -136), (44, -106)]), BRASS)
    halo(cv, 0, -62, 130 * flick, a=0.34)


def scarf(pen, t):
    pen.put(path_smooth([(-86, 0), (-92, -40), (-40, -58), (30, -56), (88, -38), (84, 0)]), '#c23a4a')
    pen.put(path_smooth([(-60, -30), (-40, -76), (36, -78), (62, -32), (0, -22)]), '#d8505e')
    pen.put(path_poly([(48, -40), (92, -36), (116, 22), (72, 30)]), '#c23a4a')
    for i in range(3):
        pen.cv.drawLine(-52 + i * 40, -66 + i % 2 * 4, -40 + i * 40, -30, stroke(pen.c('#f6e2c0'), 8))
    for i in range(5):
        pen.cv.drawLine(74 + i * 10, 28 - i * 1.5, 77 + i * 10, 44 - i * 1.5, ink(4))


def poker(pen, t):
    pen.line(0, -14, 0, -190, STEEL, 9)
    pen.line(0, -36, 24, -52, STEEL, 8)
    pen.cv.drawCircle(0, -200, 15, fill(pen.c(BRASS)))
    pen.cv.drawCircle(0, -200, 15, ink(4))


def cane(pen, t):
    hook = path_smooth([(0, 0), (0, -170), (8, -204), (36, -210), (52, -186)], close=False)
    pen.cv.drawPath(hook, stroke(INK, 21))
    pen.cv.drawPath(hook, stroke(pen.c(WOOD), 13))
    pen.line(0, -4, 0, -16, BRASS, 13)


def tea_tray(pen, t):
    pen.put(ellipse(0, -8, 112, 14), STEEL)
    pen.put(path_smooth([(-54, -18), (-66, -58), (-34, -92), (18, -92), (46, -58), (34, -18)]), '#eef2f8')
    pen.put(path_smooth([(40, -44), (78, -78), (70, -90), (38, -70)]), '#eef2f8')
    pen.cv.drawPath(path_smooth([(-58, -36), (-92, -50), (-84, -84), (-50, -78)], close=False), stroke(INK, 9))
    pen.put(ellipse(-8, -94, 26, 7), '#dfe5f0')
    pen.cv.drawCircle(-8, -106, 8, fill(pen.c(BRASS)))
    pen.cv.drawCircle(-8, -106, 8, ink(3.5))
    pen.put(rrect(62, -44, 40, 32, 8), '#f4c8c8')


def violin_case(pen, t):
    pen.put(path_smooth([(-34, 0), (-58, -40), (-40, -86), (-46, -126), (-22, -196), (22, -196), (46, -126), (40, -86),
                         (58, -40), (34, 0)]), '#4a2c22', 5)
    pen.cv.drawPath(path_smooth([(-20, -26), (-34, -52), (-20, -84)], close=False), stroke(pen.c('#8a5a40'), 5))
    for y in (-60, -140):
        pen.put(rrect(24, y, 18, 14, 3), BRASS, 3)


def magnifier(pen, t):
    pen.line(0, 0, 0, -52, WOOD, 13)
    pen.cv.drawCircle(0, -98, 44, fill(pen.c('#cfeaf6'), 0.55))
    pen.cv.drawCircle(0, -98, 44, stroke(INK, 17))
    pen.cv.drawCircle(0, -98, 44, stroke(pen.c(BRASS), 9))
    pen.cv.drawPath(path_smooth([(-26, -104), (-16, -124), (4, -128)], close=False), stroke('#ffffff', 6, 0.85))


def luggage_cart(pen, t):
    pen.line(-86, -30, -116, -250, BRASS, 8)
    pen.put(rrect(-76, -116, 150, 80, 8), '#8a5030')
    pen.put(rrect(-58, -178, 116, 60, 8), '#3d6a72')
    pen.put(rrect(-36, -222, 78, 42, 8), '#b8863a')
    for x, y, h in ((-46, -116, 80), (44, -116, 80), (-34, -178, 60), (34, -178, 60)):
        pen.cv.drawLine(x, y + 4, x, y + h - 4, stroke(pen.c('#e8c878'), 8))
    pen.put(rrect(-96, -38, 188, 14, 5), BRASS)
    for x in (-60, 60):
        pen.cv.drawCircle(x, -16, 17, fill(pen.c('#3a2a30')))
        pen.cv.drawCircle(x, -16, 17, ink(4))
        pen.cv.drawCircle(x, -16, 5, fill(pen.c(BRASS)))


def decanter(pen, t):
    pen.put(path_smooth([(-36, 0), (-44, -36), (-14, -76), (-12, -116), (12, -116), (14, -76), (44, -36), (36, 0)]), '#dff0f6')
    pen.put(path_smooth([(-34, -4), (-40, -34), (-22, -54), (22, -54), (40, -34), (34, -4)]), '#a8283c', 0)
    pen.put(ellipse(0, -130, 15, 17), '#dff0f6')


def napkin(pen, t):
    pen.put(path_poly([(-46, 0), (0, -84), (46, 0)]), '#ffffff')
    pen.put(path_poly([(-46, 0), (0, -44), (46, 0)]), '#e4ecf6')


def plate(pen, t):
    pen.put(ellipse(0, -54, 52, 54), '#f6fafc')
    pen.cv.drawPath(ellipse(0, -54, 38, 40), stroke(pen.c('#3a6ab0'), 5))


def cloche(pen, t):
    dome = skia.Path()
    dome.addArc(skia.Rect.MakeLTRB(-76, -92, 76, 74), 180, 180)
    dome.close()
    pen.put(dome, '#c8d0de', 5)
    pen.cv.drawPath(path_smooth([(-52, -28), (-44, -56), (-20, -74)], close=False), stroke('#ffffff', 8, 0.8))
    pen.cv.drawCircle(0, -100, 11, fill(pen.c(BRASS)))
    pen.cv.drawCircle(0, -100, 11, ink(4))


def biscuit(pen, t):
    pen.put(ellipse(0, -5, 66, 9), '#f6fafc')
    pen.put(ellipse(0, -26, 28, 20), '#d8984a')
    for x, y in ((-10, -30), (6, -22), (12, -34)):
        pen.cv.drawCircle(x, y, 4, fill(pen.c('#5a3020')))


def snowman(pen, t):
    pen.cv.drawPath(path_smooth([(-60, -120), (-104, -150 + 14 * math.sin(t * 7))], close=False), ink(7))
    pen.cv.drawPath(path_smooth([(60, -120), (104, -146)], close=False), ink(7))
    pen.put(ellipse(0, -60, 84, 74), '#eef4ff', 5)
    pen.put(ellipse(0, -172, 58, 56), '#f6faff', 5)
    for x in (-20, 20):
        pen.cv.drawCircle(x, -184, 7, fill(INK))
    pen.put(path_poly([(-4, -176), (-6, -162), (44, -164)]), '#f08a30')
    pen.cv.drawPath(path_smooth([(-22, -148), (0, -138), (22, -148)], close=False), ink(5))
    pen.put(rrect(-52, -228, 104, 13, 5), '#2a2438')
    pen.put(rrect(-34, -284, 68, 58, 5), '#2a2438')


PROPS = {f.__name__: f for f in (lantern, scarf, poker, cane, tea_tray, violin_case, magnifier, luggage_cart, decanter,
                                 napkin, plate, cloche, biscuit, snowman)}
PROPS.update(CASE_PROPS)
# How an object hangs in the hand: x, y, degrees, size.
GRIP = {'violin_case': (4, 160, 0, 0.78), 'magnifier': (0, 6, 14, 1.0), 'poker': (0, 40, 60, 0.9), 'lantern': (0, 170, 0, 0.9), 'cane': (6, 190, 0, 0.9)}


SPRITES = {}    # name -> {image, height, grip}: pictures that replace a code drawing
_TINTED = {}    # (name, mood) -> the picture in that scene's light


def load_sprites(folder):
    """The cut pictures of a project (cut_sprites.py wrote them). No folder: every object stays code-drawn."""
    SPRITES.clear()
    _TINTED.clear()
    index = os.path.join(folder, 'sprites.json')
    if not os.path.isfile(index):
        return
    with open(index, encoding='utf-8') as handle:
        for name, entry in json.load(handle).items():
            image = skia.Image.open(os.path.join(folder, name + '.png')).makeRasterImage()
            SPRITES[name] = dict(entry, image=image)


def _tinted(name, mood):
    """The same grading the code drawings get from Pen.c."""
    if (name, mood) not in _TINTED:
        pixels = to_array(SPRITES[name]['image']).copy()
        graded = _grade_arr(pixels[..., :3].astype(np.float32) / 255.0, MOODS[mood], MOODS[mood]['camb'])
        pixels[..., :3] = (graded * 255 + 0.5).astype(np.uint8)
        _TINTED[name, mood] = from_array(pixels)
    return _TINTED[name, mood]


def _picture(cv, name, mood, anchor):
    """The sprite, `height` units tall, with the point `anchor` (fractions of it) on the origin."""
    image = _tinted(name, mood)
    height = SPRITES[name]['height']
    width = height * image.width() / image.height()
    place = skia.Rect.MakeXYWH(-anchor[0] * width, -anchor[1] * height, width, height)
    cv.drawImageRect(image, place, skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear))


def draw(cv, name, x, y, s, t, mood, angle=0.0):
    cv.save()
    cv.translate(x, y)
    cv.rotate(angle)
    cv.scale(s, s)
    if name in SPRITES:
        _picture(cv, name, mood, (0.5, 1.0))
    else:
        PROPS[name](Pen(cv, mood), t)
    cv.restore()


def held(name):
    """The `hold` drawer of an object, or None for a name this module does not know."""
    if name not in PROPS:
        return None
    x, y, angle, size = GRIP.get(name, (0, 20, 0, 0.8))

    def hold(cv, t, mood):
        grip = SPRITES.get(name, {}).get('grip')
        if not grip:
            return draw(cv, name, x, y, size, t, mood, angle)
        cv.save()     # a marked grip goes on the hand itself
        cv.rotate(angle)
        cv.scale(size, size)
        _picture(cv, name, mood, grip)
        cv.restore()

    return hold


def tint(colour, mood, k=0.0):
    return grade_color(shade(colour, k) if k else colour, MOODS[mood])
