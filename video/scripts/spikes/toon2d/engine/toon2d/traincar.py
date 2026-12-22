"""The snowbound 1890s train: five carriage rooms in depth planes, and the whole train outside.

The world is the portrait world of the other sets: actors stand at y 1620 to 1760. Things that move (snow, swinging
lamps, lit windows) are live effects in fx.py; a storyboard scene lists them.
"""
import skia

from . import textures as tx
from .paint import ellipse, fill, ink, lin_grad, path_poly, path_smooth, rng, rrect, shade, stroke

FLOOR_Y = 1500
WALL_Z, SUBJECT_Z, NEAR_Z = 1.12, 1.0, 0.62
WINDOWS = (-760, -320, 120, 560, 1000, 1440)          # left edges, 340 wide
TABLE = (590, 1470, 480)                              # left, top, width of the dining table
WOOD = {'engine': '#4a3a3a', 'dining': '#8a4a30', 'lounge': '#4f3a5c', 'sleeper': '#3a3a5a', 'baggage': '#6a4a2a', 'objects': '#4f3a5c'}
CURTAIN = {'dining': '#2f7a68', 'lounge': '#b03848', 'sleeper': '#3a5a9a', 'engine': '#5a4a4a', 'baggage': '#7a6a3a'}
CARPET = {'dining': '#3f6a6a', 'lounge': '#8a2f42', 'sleeper': '#3a4a7a'}
FLOOR = {'dining': '#a8683c', 'lounge': '#6a4030', 'sleeper': '#5a4050', 'engine': '#5a5560', 'baggage': '#8a6a44'}


def _rect(cv, x, y, w, h, col, line=3.5):
    cv.drawRect(skia.Rect.MakeXYWH(x, y, w, h), fill(col))
    if line:
        cv.drawRect(skia.Rect.MakeXYWH(x, y, w, h), ink(line))


def _put(cv, path, col, line=4.5):
    cv.drawPath(path, fill(col))
    cv.drawPath(path, ink(line))


def _pine(cv, x, y, s, col):
    for i in range(3):
        w, top = (70 - i * 16) * s, y - (60 + i * 56) * s
        cv.drawPath(path_poly([(x - w, y - i * 56 * s), (x + w, y - i * 56 * s), (x, top - 46 * s)]), fill(col))
        cv.drawPath(path_poly([(x - w * 0.5, top - 4 * s + 6 * s), (x + w * 0.42, top + 4 * s), (x, top - 46 * s)]), fill('#dfe8ff', 0.85))


def _night_sky(cv, y1=1500):
    paint = skia.Paint()
    paint.setShader(lin_grad((0, 300), (0, y1), ['#0e1440', '#27357e', '#5a6cb8']))
    cv.drawRect(skia.Rect.MakeXYWH(-560, -420, 3040, 2760), paint)
    r = rng(5)
    for _ in range(150):
        cv.drawCircle(r.uniform(-560, 2480), r.uniform(-300, 1050), r.uniform(1.2, 3.4), fill('#ffffff', r.uniform(0.4, 0.95)))


def _hills(cv, base, seed, col, pines, size):
    r = rng(seed)
    pts = [(-700, 2400), (-700, base)] + [(-560 + i * 260, base + r.uniform(-60, 50)) for i in range(13)] + [(2700, base), (2700, 2400)]
    cv.drawPath(path_smooth(pts), fill(col))
    for _ in range(pines):
        _pine(cv, r.uniform(-540, 2460), base + r.uniform(30, 90), size * r.uniform(0.7, 1.2), '#20305e')


def train_car(mood, room='lounge'):
    wood = WOOD[room]
    curtain = CURTAIN.get(room, '#a8323c')

    def outside(cv):
        _night_sky(cv)
        cv.drawCircle(1180, 780, 62, fill('#fff6d8'))
        _hills(cv, 1010, 8, '#8fa4de', 16, 0.8)
        _hills(cv, 1070, 9, '#dfe8ff', 6, 1.1)

    def wall(cv):
        holes = skia.Path()
        for x in WINDOWS:
            holes.addPath(rrect(x, 900, 340, 400, 70))
        cv.save()
        cv.clipPath(holes, skia.ClipOp.kDifference, True)
        cv.drawImage(tx.wood_planks(3040, 1980, plank=118, base=wood, vertical=True, seed=11), -560, -420)
        cv.restore()
        for x in WINDOWS:
            frame = rrect(x, 900, 340, 400, 70)
            cv.drawPath(frame, stroke('#1b1220', 34))
            cv.drawPath(frame, stroke('#d0a048', 24))
            cv.drawLine(x + 170, 900, x + 170, 1300, stroke('#1b1220', 18))
            cv.drawLine(x + 170, 900, x + 170, 1300, stroke('#d0a048', 10))
            cv.drawPath(path_smooth([(x + 6, 1296), (x + 90, 1268), (x + 180, 1284), (x + 270, 1264), (x + 336, 1296)]), fill('#f2f7ff'))
            _rect(cv, x - 40, 862, 420, 22, '#d0a048')
            for left in (True, False):
                a, b = (x - 34, x + 62) if left else (x + 374, x + 278)
                drape = path_smooth([(a, 880), (b, 880), (b - (b - a) * 0.25, 1080), (a + (b - a) * 0.36, 1200), (a + (b - a) * 0.7, 1370), (a, 1370)])
                _put(cv, drape, curtain)
                cv.drawLine(a + (b - a) * 0.35, 900, a + (b - a) * 0.22, 1180, stroke(shade(curtain, -0.35), 6))
        _rect(cv, -560, 820, 3040, 26, '#d0a048')
        _rect(cv, -560, 1376, 3040, 600, shade(wood, -0.3))
        _rect(cv, -560, 1366, 3040, 22, '#d0a048')
        for x in range(-540, 2460, 220):
            _rect(cv, x, 1402, 180, 74, shade(wood, -0.12))

    def subject(cv):
        floor = FLOOR.get(room, '#6a4632')
        _rect(cv, -560, FLOOR_Y, 3040, 900, floor, 0)
        for i in range(-24, 26):                               # boards run to a point behind the wall
            cv.drawLine(540 + i * 92, FLOOR_Y, 540 + i * 250, 2340, stroke(shade(floor, -0.4), 4))
        cv.drawLine(-560, FLOOR_Y, 2480, FLOOR_Y, ink(6))
        rug = CARPET.get(room)
        if rug:
            _put(cv, path_poly([(-300, 1590), (1380, 1590), (1640, 1880), (-560, 1880)]), rug, 5)
            cv.drawPath(path_poly([(-250, 1608), (1330, 1608), (1550, 1860), (-470, 1860)]), stroke('#e0b860', 7))
        if room == 'lounge':
            _armchair(cv, -190, 1600, '#3f6a58')
            _armchair(cv, 1270, 1600, '#3f6a58')
            _bookcase(cv, 1500, 1560)
        if room == 'sleeper':                                  # two berths, one above the other
            for x in (-420, 1230):
                for y in (1250, 1530):
                    _rect(cv, x, y, 460, 90, '#e8e4f4')
                    _put(cv, rrect(x + 20, y - 40, 130, 56, 24), '#ffffff')
                    _rect(cv, x, y + 62, 460, 34, '#3a5a9a')
                for post in (x - 14, x + 450):
                    _rect(cv, post, 1140, 24, 500, '#7a4526')
        if room == 'engine':                                   # the firebox, pipes and dials
            _put(cv, rrect(-380, 1150, 420, 470, 60), '#3a3848', 7)
            _put(cv, rrect(-280, 1360, 220, 170, 40), '#ff8a30', 7)
            for i in range(4):
                cv.drawLine(-250 + i * 55, 1360, -250 + i * 55, 1530, stroke('#24222e', 14))
            for y in (1080, 1130):
                cv.drawLine(-560, y, 2400, y, stroke('#1b1220', 30))
                cv.drawLine(-560, y, 2400, y, stroke('#b87a40', 20))
            for x in (60, 190, 1300):
                cv.drawCircle(x, 1250, 52, fill('#f6f1ea'))
                cv.drawCircle(x, 1250, 52, stroke('#d0a048', 14))
                cv.drawLine(x, 1250, x + 30, 1222, ink(7))
        if room == 'baggage':                                  # luggage racks with plain suitcases
            for y in (1180, 1380):
                _rect(cv, -500, y, 2900, 22, '#7a4526')
                for i, col in enumerate(('#8a3a34', '#2f5a86', '#3f6a58', '#7a5a34') * 3):
                    x = -440 + i * 230
                    _put(cv, rrect(x, y - 96 - (i % 3) * 14, 170, 96 + (i % 3) * 14, 16), col)
                    cv.drawLine(x + 20, y - 50, x + 150, y - 50, stroke('#d0a048', 7))
        if room == 'objects':                                  # one long table across the picture
            _table(cv, -420, 1500, 1920)
        if room == 'dining':
            _table(cv, *TABLE)
            _table(cv, -470, 1450, 380)
            _table(cv, 1360, 1450, 420)

    def near(cv):
        if room == 'dining':
            _put(cv, path_smooth([(-560, 1720), (-260, 1700), (-120, 1760), (-100, 2340), (-560, 2340)]), '#f0e6d2', 8)
            _put(cv, rrect(1420, 1560, 70, 800, 20), '#5a2e22', 8)
            _put(cv, rrect(1420, 1560, 520, 70, 30), '#5a2e22', 8)
        else:
            _put(cv, path_smooth([(-560, 1640), (-250, 1620), (-150, 1740), (-160, 2340), (-560, 2340)]), '#6a2434', 8)
            _put(cv, path_smooth([(1380, 1700), (1500, 1600), (2100, 1600), (2100, 2340), (1370, 2340)]), '#6a2434', 8)

    return [
        ('outside', 6.0, outside, dict(blur=1.2)),
        ('wall', WALL_Z, wall, {}),
        ('subject', SUBJECT_Z, subject, {}),
        ('near', NEAR_Z, near, dict(blur=11)),
    ], {}


def _armchair(cv, x, y, col):
    _put(cv, path_smooth([(x - 130, y), (x - 126, y - 230), (x - 70, y - 300), (x + 70, y - 300), (x + 126, y - 230), (x + 130, y)]), col, 6)
    for bx in (-50, 0, 50):
        cv.drawCircle(x + bx, y - 210, 6, fill('#e0b860'))
    _put(cv, rrect(x - 112, y - 112, 224, 74, 26), shade(col, 0.14), 5)
    for side in (-1, 1):
        _put(cv, rrect(x + side * 126 - 34, y - 160, 68, 170, 30), shade(col, 0.06), 6)


def _bookcase(cv, x, y):
    _rect(cv, x, y - 560, 420, 560, '#5a3020', 6)
    r = rng(21)
    for shelf in range(4):
        top = y - 540 + shelf * 134
        _rect(cv, x + 18, top, 384, 116, '#331a18', 4)
        bx = x + 26
        while bx < x + 372:
            w, h = r.uniform(16, 32), r.uniform(70, 104)
            _rect(cv, bx, top + 116 - h, w, h, r.choice(('#b03848', '#2f7a68', '#d0a048', '#3f5a9a', '#7a4a8a')), 3)
            bx += w + 2


def _table(cv, x, top, w):
    cv.drawPath(ellipse(x + w / 2, top + 268, w * 0.56, 26), fill('#2a1626', 0.45))
    cloth = path_poly([(x, top), (x + w, top), (x + w + 24, top + 210)] +
                      [(x + w + 24 - (w + 48) * i / 12, top + (244 if i % 2 else 210)) for i in range(1, 13)])
    _put(cv, cloth, '#d8dcec', 5)
    for i in range(1, 6):
        cv.drawLine(x + w * i / 6, top + 40, x + w * i / 6 + (i - 3) * 6, top + 214, stroke('#aab0cc', 5))
    if w > 900:
        _put(cv, rrect(x - 10, top - 44, w + 20, 64, 10), '#fbfaf4', 5)
    else:
        _put(cv, ellipse(x + w / 2, top, w / 2 + 6, 30), '#fbfaf4', 5)


def snow_train(mood):
    """The train from outside, side on: engine, dining, lounge, sleeper and baggage car, stuck in a drift."""
    def far(cv):
        _night_sky(cv, 1200)
        cv.drawCircle(1120, 640, 84, fill('#fff6d8'))

    def hills(cv):
        _hills(cv, 1010, 14, '#6f86cc', 22, 1.0)

    def train(cv):
        cv.drawPath(path_smooth([(-700, 1230), (-200, 1206), (400, 1222), (1000, 1204), (1700, 1226), (2600, 1210), (2600, 2400), (-700, 2400)]), fill('#c9d6fa'))
        for i, col in enumerate(('#3a4258', '#8a3a34', '#5a3a7a', '#2f5a86', '#7a5a34')):
            x = -300 + i * 335
            if i:
                _rect(cv, x - 24, 1160, 30, 14, '#2a2438')
                _put(cv, rrect(x, 992, 312, 188, 14), col, 6)
                _put(cv, rrect(x - 10, 962, 332, 40, 18), shade(col, -0.35), 6)
                cv.drawPath(path_smooth([(x - 14, 972), (x + 60, 940), (x + 170, 950), (x + 270, 938), (x + 326, 972)]), fill('#f4f8ff'))
                cv.drawLine(x + 12, 1140, x + 300, 1140, stroke('#e0b860', 6))
            else:
                _put(cv, rrect(x - 20, 1046, 220, 130, 46), col, 6)
                _put(cv, rrect(x + 176, 976, 136, 204, 12), '#a83a34', 6)
                _put(cv, rrect(x + 164, 948, 160, 36, 14), '#5a2430', 6)
                _put(cv, path_poly([(x + 36, 1050), (x + 28, 930), (x + 96, 930), (x + 88, 1050)]), col, 6)
                _rect(cv, x + 20, 916, 84, 22, '#e0b860', 5)
                _put(cv, path_poly([(x - 20, 1190), (x - 90, 1230), (x + 10, 1230), (x + 10, 1190)]), '#a83a34', 5)
                cv.drawCircle(x - 14, 1090, 20, fill('#ffe9a0'))
                cv.drawCircle(x - 14, 1090, 20, ink(5))
            for wx in (60, 130, 200, 262):
                cv.drawCircle(x + wx, 1194, 30, fill('#2a2438'))
                cv.drawCircle(x + wx, 1194, 30, stroke('#8a90a8', 6))

    def drift(cv):
        r = rng(4)
        pts = [(-700, 1240)] + [(-600 + i * 190, 1206 + r.uniform(-26, 26)) for i in range(17)] + [(2700, 1240), (2700, 2400), (-700, 2400)]
        cv.drawPath(path_smooth(pts), fill('#eef4ff'))
        cv.drawPath(path_smooth([(-700, 1420), (0, 1360), (700, 1430), (1500, 1370), (2700, 1420), (2700, 2400), (-700, 2400)]), fill('#d5e0fb'))

    def near(cv):
        for x, s in ((-330, 3.4), (1560, 4.0)):
            _pine(cv, x, 1700, s, '#141c40')

    return [
        ('far', 30.0, far, dict(grade=False)),
        ('hills', 5.0, hills, {}),
        ('train', 1.0, train, {}),
        ('drift', 0.96, drift, {}),
        ('near', NEAR_Z, near, dict(blur=9)),
    ], {}
