"""Objects of puzzles 2 to 10 of the night-train case, drawn like trainprops: standing on y = 0.

Code drawings only, so no picture needs a licence entry. `PROPS` of trainprops takes them in.
"""
import math

import skia

from .light import halo
from .paint import INK, ellipse, fill, ink, path_poly, path_smooth, rrect, stroke

BRASS, WOOD, STEEL, IRON = '#d9a640', '#7a4526', '#9aa2b4', '#3a3848'


def stove(pen, t):
    for x in (-70, 56):
        pen.put(rrect(x, -28, 14, 28, 4), IRON)
    pen.put(rrect(-92, -250, 184, 228, 26), IRON, 5)
    pen.put(rrect(-108, -274, 216, 30, 12), '#55536a')
    pen.put(rrect(-56, -190, 112, 100, 14), '#24222e')
    flick = 0.6 + 0.4 * math.sin(t * 11)
    for x in (-32, 0, 32):
        pen.put(path_smooth([(x - 14, -102), (x, -130 - 34 * flick - x % 17), (x + 14, -102)]), '#ff9a30', 0)
    for y in (-178, -154, -130):
        pen.cv.drawLine(-48, y, 48, y, stroke(INK, 5, 0.5))
    halo(pen.cv, 0, -130, 190, a=0.16)


def flue(pen, t):
    pen.put(rrect(-28, -250, 56, 250, 8), '#6a6880')
    for y in (-226, -120, -20):
        pen.put(rrect(-36, y - 9, 72, 18, 6), IRON)
    for i in range(4):
        u = (t * 0.45 + i / 4) % 1.0
        pen.cv.drawCircle(18 * math.sin(t * 2 + i * 2), -270 - 130 * u, 16 + 26 * u, fill('#e6e8f4', 0.7 * (1 - u)))


def kindling(pen, t):
    for x, y, a in ((-6, -20, -8), (4, -38, 7), (-10, -56, -3), (8, -22, 14), (0, -70, 3)):
        dx, dy = 62 * math.cos(math.radians(a)), 62 * math.sin(math.radians(a))
        pen.line(x - dx, y - dy, x + dx, y + dy, '#b07a48', 12)
    pen.put(rrect(-12, -80, 24, 74, 6), '#c23a4a')


def shovel(pen, t):
    pen.line(0, -60, 0, -170, WOOD, 13)
    pen.line(-24, -172, 24, -172, WOOD, 13)
    pen.put(path_poly([(-42, -64), (42, -64), (56, 0), (-56, 0)]), STEEL, 5)
    for x, y in ((-20, -14), (8, -20), (26, -10)):
        pen.put(ellipse(x, y, 15, 12), '#2a2430', 3)


def bracket(pen, t):
    pen.put(rrect(-52, -130, 22, 130, 8), BRASS)
    arm = path_smooth([(-34, -20), (10, -34), (34, -74), (46, -116)], close=False)
    pen.cv.drawPath(arm, stroke(INK, 22))
    pen.cv.drawPath(arm, stroke(pen.c(BRASS), 13))
    pen.put(ellipse(46, -122, 26, 9), BRASS)


def gaslight(pen, t):
    pen.line(0, 0, 0, -60, BRASS, 11)
    pen.put(ellipse(0, -58, 30, 9), BRASS)
    flick = 1 + 0.1 * math.sin(t * 17)
    halo(pen.cv, 0, -100, 160 * flick, a=0.36)
    pen.put(path_smooth([(-38, -66), (-48, -120), (-26, -158), (26, -158), (48, -120), (38, -66)]), '#fff2b8', 5)
    pen.put(path_smooth([(-9, -76), (0, -76 - 46 * flick), (9, -76)]), '#ff9a30', 0)


def lamplight(pen, t):
    """A pool of light on the floor under a lamp."""
    pulse = 1 + 0.06 * math.sin(t * 5)
    halo(pen.cv, 0, -70, 230 * pulse, a=0.34)
    pen.cv.drawPath(path_poly([(-24, -360), (24, -360), (150, 0), (-150, 0)]), fill('#ffe39a', 0.3))
    pen.cv.drawPath(ellipse(0, -4, 160 * pulse, 30), fill('#ffe9a8', 0.75))


def flannel(pen, t):
    for i, colour in enumerate(('#7aa0c8', '#8ab0d8', '#9ac0e4')):
        y = -22 - i * 22
        pen.put(rrect(-64 + i * 3, y, 128 - i * 6, 26, 9), colour)
        pen.cv.drawLine(-54 + i * 3, y + 9, 54 - i * 3, y + 9, stroke(pen.c('#f6f1ea'), 4))


def gloves(pen, t):
    for x, tilt in ((-30, -10), (34, 12)):
        pen.cv.save()
        pen.cv.translate(x, 0)
        pen.cv.rotate(tilt)
        pen.put(rrect(-22, -22, 44, 22, 5), '#f6e2c0')
        pen.put(path_smooth([(-22, -18), (-28, -62), (-14, -92), (14, -92), (26, -60), (22, -18)]), '#8a3a6a')
        pen.put(ellipse(math.copysign(30, x), -48, 10, 20), '#8a3a6a')
        pen.cv.restore()


def bugle(pen, t):
    loop = path_smooth([(-60, -52), (-20, -84), (30, -74), (30, -38), (-20, -28), (-60, -52)], close=False)
    pen.cv.drawPath(loop, stroke(INK, 23))
    pen.cv.drawPath(loop, stroke(pen.c(BRASS), 14))
    pen.put(path_poly([(24, -72), (86, -108), (92, -20), (24, -44)]), BRASS, 5)
    pen.put(ellipse(-66, -54, 9, 13), BRASS)


def ironwork(pen, t):
    pen.put(rrect(-96, -18, 192, 18, 6), IRON)
    pen.put(rrect(-96, -130, 192, 16, 6), IRON)
    for i in range(6):
        x = -80 + i * 32
        pen.line(x, -16, x, -150, IRON, 10)
        pen.put(path_poly([(x - 11, -148), (x, -178), (x + 11, -148)]), IRON)
    pen.cv.drawCircle(0, -72, 30, stroke(INK, 17))
    pen.cv.drawCircle(0, -72, 30, stroke(pen.c(IRON), 9))


def fire_stand(pen, t):
    pen.put(ellipse(0, -10, 58, 13), IRON)
    pen.line(0, -12, 0, -176, BRASS, 9)
    pen.line(-42, -150, 42, -150, BRASS, 8)
    pen.line(-36, -28, -36, -176, STEEL, 9)
    pen.line(-36, -44, -14, -60, STEEL, 8)
    pen.cv.drawCircle(-36, -186, 13, fill(pen.c(BRASS)))
    pen.cv.drawCircle(-36, -186, 13, ink(4))


def brake(pen, t):
    pen.put(path_poly([(-64, 0), (-44, -44), (44, -44), (64, 0)]), IRON, 5)
    lean = -18 + 36 * max(0.0, math.sin(t * 1.4))
    pen.cv.save()
    pen.cv.translate(0, -34)
    pen.cv.rotate(lean)
    pen.line(0, 0, 0, -150, STEEL, 13)
    pen.put(rrect(-15, -200, 30, 56, 12), '#c23a4a')
    pen.cv.restore()
    pen.cv.drawCircle(0, -34, 15, fill(pen.c(BRASS)))
    pen.cv.drawCircle(0, -34, 15, ink(4))


def coupling(pen, t):
    for x in (-52, 52):
        pen.put(rrect(x - 34, -86, 68, 70, 14), IRON, 5)
        pen.cv.drawCircle(x, -52, 12, fill(pen.c(STEEL)))
    pen.cv.drawPath(rrect(-44, -68, 88, 32, 16), stroke(INK, 17))
    pen.cv.drawPath(rrect(-44, -68, 88, 32, 16), stroke(pen.c(STEEL), 9))


def piston(pen, t):
    slide = 34 * math.sin(t * 5)
    pen.put(rrect(-96, -92, 112, 76, 16), '#8a3a34', 5)
    pen.line(14, -54, 66 + slide, -54, STEEL, 18)
    pen.put(rrect(58 + slide, -82, 34, 56, 9), STEEL)
    for x in (-78, -10):
        pen.put(rrect(x, -20, 24, 20, 4), IRON)


def crumpet(pen, t):
    pen.put(rrect(-48, -48, 96, 46, 20), '#d8984a', 5)
    pen.put(ellipse(0, -44, 46, 12), '#f0c070')
    for x, y in ((-24, -44), (-6, -49), (12, -42), (28, -46), (2, -39)):
        pen.cv.drawCircle(x, y, 4.5, fill(pen.c('#a86a30')))


def sandwich(pen, t):
    pen.put(path_poly([(-60, -4), (0, -84), (60, -4)]), '#f6ead0', 5)
    pen.put(path_poly([(-48, -12), (0, -76), (48, -12)]), '#8ac060', 0)
    pen.put(path_poly([(-44, -4), (0, -62), (44, -4)]), '#fbf4e0')


def saucer(pen, t):
    pen.put(ellipse(0, -12, 74, 17), '#f6fafc', 5)
    pen.cv.drawPath(ellipse(0, -14, 40, 8), stroke(pen.c('#3a6ab0'), 5))


def bundle(pen, t):
    pen.put(path_smooth([(-70, 0), (-84, -52), (-38, -96), (40, -96), (82, -50), (70, 0)]), '#b8963a', 5)
    pen.put(path_smooth([(-16, -92), (-34, -128), (0, -104), (34, -128), (16, -92)]), '#b8963a')
    pen.cv.drawPath(path_smooth([(-20, -92), (0, -84), (20, -92)], close=False), stroke(INK, 9))
    pen.cv.drawPath(path_smooth([(-60, -28), (0, -48), (58, -26)], close=False), stroke(pen.c('#7a5a20'), 6))


def crate(pen, t):
    pen.put(rrect(-82, -150, 164, 150, 8), '#b8783a', 5)
    for y in (-118, -36):
        pen.put(rrect(-82, y - 11, 164, 22, 4), '#8a5428')
    pen.line(-66, -24, 66, -126, '#8a5428', 16)


def holdall(pen, t):
    handle = path_smooth([(-38, -86), (-22, -130), (22, -130), (38, -86)], close=False)
    pen.cv.drawPath(handle, stroke(INK, 17))
    pen.cv.drawPath(handle, stroke(pen.c(WOOD), 9))
    pen.put(rrect(-100, -96, 200, 96, 40), '#3d6a72', 5)
    pen.cv.drawLine(-82, -68, 82, -68, stroke(pen.c(BRASS), 8))
    for x in (-52, 52):
        pen.put(rrect(x - 9, -92, 18, 90, 5), WOOD)


def trunk(pen, t):
    pen.put(rrect(-128, -172, 256, 172, 18), '#5a3a5a', 5)
    pen.put(rrect(-128, -172, 256, 46, 18), '#6a4a6a')
    for x in (-88, 70):
        pen.put(rrect(x, -172, 18, 172, 4), BRASS)
    pen.put(rrect(-16, -138, 32, 28, 6), BRASS)


def chalk_mark(pen, t):
    white = stroke(pen.c('#ffffff'), 11)
    pen.cv.drawLine(-30, -30, 30, -90, white)
    pen.cv.drawLine(-30, -90, 30, -30, white)


def flag(pen, t):
    pen.line(-50, 0, -50, -190, WOOD, 11)
    wave = 14 * math.sin(t * 6)
    pen.put(path_smooth([(-46, -188), (0, -194 + wave), (56, -172 - wave), (52, -120 - wave), (0, -132 + wave), (-46, -118)]),
            '#3f9a6a', 5)


def punch(pen, t):
    squeeze = 7 * max(0.0, math.sin(t * 7))
    for side in (-1, 1):
        pen.line(-8, -40, 62, -40 + side * (34 - squeeze), '#c23a4a', 12)
        pen.put(path_poly([(-10, -40), (-66, -40 + side * (26 - squeeze)), (-58, -40 + side * (8 - squeeze / 2))]), STEEL)
    pen.cv.drawCircle(-6, -40, 10, fill(pen.c(BRASS)))
    pen.cv.drawCircle(-6, -40, 10, ink(4))


def semaphore(pen, t):
    pen.line(0, 0, 0, -300, IRON, 17)
    pen.cv.save()
    pen.cv.translate(0, -270)
    pen.cv.rotate(-40 * max(0.0, math.sin(t * 1.6)))
    pen.put(rrect(0, -22, 140, 44, 8), '#c23a4a', 5)
    pen.put(rrect(92, -22, 24, 44, 0), '#f6f1ea', 3)
    pen.cv.restore()
    pen.cv.drawCircle(0, -310, 18, fill(pen.c(BRASS)))
    pen.cv.drawCircle(0, -310, 18, ink(4))


CASE_PROPS = {
    f.__name__: f
    for f in (stove, flue, kindling, shovel, bracket, gaslight, lamplight, flannel, gloves, bugle, ironwork, fire_stand,
              brake, coupling, piston, crumpet, sandwich, saucer, bundle, crate, holdall, trunk, chalk_mark, flag, punch,
              semaphore)
}
