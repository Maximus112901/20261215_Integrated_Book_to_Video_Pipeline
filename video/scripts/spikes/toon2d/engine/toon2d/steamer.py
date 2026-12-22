"""A paddle steamer cut open like a doll's house: four rooms where the suspects act out each clue.

Overlay kind `ship`, full screen. The item holds:
  suspects  the same list as the strip
  views     [{"at": s, "room": name or "all"}, ...]   where the camera looks, in order
  events    [{"do": name, "at": s, "until": s, ...}, ...]
              crew    the suspects in a row in front of the dark ship
              light   a room lights up and shows its name (`room`)
              absent  a suspect (`who`) tries a `room`; at `cross` a red cross takes them out
              sneeze  a sneeze from behind the infirmary curtain, heard by a guest
              ask     a question mark in every room, or in one `room`
              person  a suspect (`who`) stands at `spot` in a `room`; may say words (`says`), show a
                      boot (`shoe`), an ink blot (`ink`) or act (`act`)
              thing   an object (`what`) in a `room`
              tag     a short note (`text`) in a `room`
              keys    the key board, with one key gone, unnumbered so that it gives nothing away
Crosses leave with their clue, so no picture adds up the clues before the viewer has.
"""
import math

import skia

from .character import draw_character, make
from .fit import fit
from .fx import _back, _out, _u
from .light import halo
from .paint import ellipse, fill, ink, lin_grad, path_poly, path_smooth, rng, rrect, stroke
from .strokes import draw_badge
from .text import draw_text, text_width

W, H = 1920, 1080
ROOM_W, ROOM_H, FLOOR = 868, 400, 352
ROOMS = {'pilot': (82, 60, 'Pilot-house deck'), 'saloon': (970, 60, 'Saloon'),
         'boiler': (82, 480, 'Boiler deck'), 'infirmary': (970, 480, 'Infirmary')}
MOVE_S, ZOOM, SIZE = 0.55, 1.75, 0.56      # camera move, close view, height of a figure in a room
STAND_X = 470
FADE_S = 0.3


def _box(cv, x, y, w, h, colour, line=4, r=4):
    cv.drawPath(rrect(x, y, w, h, r), fill(colour))
    if line:
        cv.drawPath(rrect(x, y, w, h, r), ink(line))


def _walls(cv, wall, dado, floor):
    _box(cv, 0, 0, ROOM_W, ROOM_H, wall, 0)
    _box(cv, 0, 236, ROOM_W, FLOOR - 236, dado, 0)
    cv.drawLine(0, 236, ROOM_W, 236, ink(4))
    _box(cv, 0, FLOOR - 22, ROOM_W, ROOM_H - FLOOR + 22, floor, 0)
    cv.drawLine(0, FLOOR - 22, ROOM_W, FLOOR - 22, ink(4))


def _porthole(cv, x, y, r=40):
    cv.drawPath(ellipse(x, y, r, r), fill('#d9a441'))
    cv.drawPath(ellipse(x, y, r, r), ink(4))
    cv.drawPath(ellipse(x, y, r - 11, r - 11), fill('#1d2c66'))
    cv.drawPath(ellipse(x, y, r - 11, r - 11), ink(3))
    cv.drawLine(x - 12, y + 4, x + 4, y - 14, stroke('#8fa8e8', 5))


def saloon(cv, t):
    _walls(cv, '#a83246', '#6e2234', '#8a5530')
    for x in range(24, ROOM_W, 48):
        cv.drawLine(x, 0, x, 236, stroke('#bb4658', 8))
    _porthole(cv, 330, 130)
    _porthole(cv, 640, 130)
    for x, side in ((0, 1), (150, -1)):                             # a small stage with its curtain
        cv.drawPath(path_smooth([(x, 0), (x + 62 * side, 0), (x + 48 * side, 170), (x + 14 * side, 330), (x, 330)]), fill('#d9a441'))
        cv.drawPath(path_smooth([(x, 0), (x + 62 * side, 0), (x + 48 * side, 170), (x + 14 * side, 330), (x, 330)]), ink(4))
    _box(cv, 0, 318, 190, 40, '#5a3020')
    _box(cv, 640, 214, 200, 130, '#3a2030', 5, 8)                   # an upright piano
    _box(cv, 628, 262, 224, 26, '#f4ecd8', 4)
    for x in range(644, 846, 22):
        cv.drawLine(x, 264, x, 276, ink(7))
    cv.save()                                                       # the chandelier sways with the ship
    cv.translate(480, 0)
    cv.rotate(4 * math.sin(t * 1.5))
    cv.drawLine(0, 0, 0, 44, ink(5))
    cv.drawPath(path_smooth([(-70, 44), (0, 74), (70, 44)], close=False), stroke('#d9a441', 9))
    for x in (-68, 0, 68):
        cv.drawPath(ellipse(x, 34 if x else 62, 9, 14), fill('#fff0b8'))
        halo(cv, x, 34 if x else 62, 60, a=0.4)
    cv.restore()


def infirmary(cv, t):
    _walls(cv, '#cfe6dc', '#8fbfb0', '#a9b7b4')
    for x in range(0, ROOM_W, 58):
        cv.drawLine(x, 236, x, FLOOR - 22, stroke('#7aab9c', 3))
    _porthole(cv, 470, 128)
    _box(cv, 620, 66, 200, 150, '#f4f1e6', 5, 6)                    # the medicine cabinet
    cv.drawLine(620, 142, 820, 142, ink(4))
    for i, colour in enumerate(('#c8503c', '#3f7fae', '#e0b040', '#5a9a5a', '#8a5aa8', '#c8503c')):
        _box(cv, 640 + (i % 3) * 58, 92 + (i // 3) * 74, 28, 46, colour, 3, 7)
    _box(cv, 600, 268, 248, 34, '#f8f8f4', 4, 12)                   # a bed
    _box(cv, 604, 298, 240, 22, '#7a8a96', 4)
    _box(cv, 612, 246, 74, 32, '#ffffff', 4, 14)
    for x in (614, 824):
        _box(cv, x, 318, 12, 30, '#7a8a96', 3)


def boiler(cv, t):
    _walls(cv, '#4c3c46', '#3a2c38', '#2c2430')
    for y in (60, 100):
        cv.drawLine(0, y, ROOM_W, y, ink(26))
        cv.drawLine(0, y, ROOM_W, y, stroke('#b06a3a', 17))
    _box(cv, 560, 40, 250, 304, '#6a6472', 6, 60)                   # the boiler and its fire
    for x in (586, 784):
        for y in range(90, 330, 44):
            cv.drawPath(ellipse(x, y, 5, 5), fill('#2a2430'))
    flicker = 0.75 + 0.15 * math.sin(t * 11) + 0.1 * math.sin(t * 17.3)
    _box(cv, 620, 214, 130, 96, '#2a1a20', 5, 14)
    for i in range(5):
        tall = 44 + 22 * math.sin(t * 9 + i * 2.1)
        cv.drawPath(path_smooth([(632 + i * 22, 304), (643 + i * 22, 304 - tall), (656 + i * 22, 304)]), fill('#ff9a2e' if i % 2 else '#ffd04a'))
    halo(cv, 685, 262, 240, a=0.42 * flicker)
    cv.drawPath(ellipse(685, 134, 40, 40), fill('#f4ecd8'))         # the pressure gauge
    cv.drawPath(ellipse(685, 134, 40, 40), ink(5))
    turn = 0.8 + 0.25 * math.sin(t * 2.3)
    cv.drawLine(685, 134, 685 + 28 * math.sin(turn), 134 - 28 * math.cos(turn), stroke('#c8323c', 6))
    cv.drawPath(path_smooth([(60, 350), (110, 286), (170, 256), (238, 290), (290, 350)]), fill('#1c1822'))
    cv.drawPath(path_smooth([(60, 350), (110, 286), (170, 256), (238, 290), (290, 350)]), ink(4))
    for i in range(3):                                              # steam from the pipe
        age = (t * 0.5 + i / 3) % 1
        cv.drawPath(ellipse(400 + 26 * math.sin(age * 5 + i), 96 - 70 * age, 14 + 26 * age, 14 + 22 * age), fill('#e8e4f0', 0.4 * (1 - age)))


def pilot(cv, t):
    cv.drawRect(skia.Rect.MakeWH(ROOM_W, ROOM_H), fill('#ffffff', shader=lin_grad((0, 0), (0, 330), ['#141c4a', '#3a4f96'])))
    random = rng(5)
    for _ in range(46):
        x, y, phase = random.uniform(0, ROOM_W), random.uniform(0, 210), random.uniform(0, 6)
        cv.drawCircle(x, y, 2.4, fill('#ffffff', 0.55 + 0.4 * math.sin(t * 2 + phase)))
    cv.drawPath(ellipse(120, 116, 40, 40), fill('#fdf3cf'))
    halo(cv, 120, 116, 130, col=(220, 225, 255), a=0.3)
    _box(cv, 0, FLOOR - 22, ROOM_W, ROOM_H - FLOOR + 22, '#9a6a3c', 0)
    cv.drawLine(0, FLOOR - 22, ROOM_W, FLOOR - 22, ink(4))
    _box(cv, 590, 84, 250, 248, '#f0e6d0', 5, 6)                    # the pilot house with its wheel
    _box(cv, 570, 62, 290, 30, '#a8323c', 5, 8)
    _box(cv, 616, 116, 198, 128, '#ffdf8c', 5, 4)
    halo(cv, 715, 180, 170, a=0.25)
    cv.save()
    cv.translate(715, 214)
    cv.rotate(12 * math.sin(t * 0.9))
    for i in range(4):
        cv.rotate(45)
        cv.drawLine(-58, 0, 58, 0, stroke('#6a3a1e', 9))
    cv.drawPath(ellipse(0, 0, 40, 40), stroke('#6a3a1e', 11))
    cv.restore()
    _box(cv, 616, 244, 198, 88, '#f0e6d0', 0)
    cv.drawLine(616, 244, 814, 244, ink(5))
    for x in range(30, 580, 78):                                    # the rail
        _box(cv, x, 262, 10, 68, '#f4f0e6', 3)
    _box(cv, 0, 252, 580, 14, '#f4f0e6', 4)


PAINTERS = {'pilot': pilot, 'saloon': saloon, 'boiler': boiler, 'infirmary': infirmary}


def _plaque(cv, name):
    wide = text_width(name, 40) + 44
    _box(cv, 14, 12, wide, 58, '#2b1d2f', 4, 12)
    draw_text(cv, name, 36, 55, 40, '#fff3d6', align='left')


def _hull(cv, t):
    cv.drawRect(skia.Rect.MakeLTRB(-600, -400, W + 600, H + 400), fill('#ffffff', shader=lin_grad((0, 0), (0, H), ['#10183f', '#2a427e'])))
    cv.drawPath(path_poly([(20, 24), (1900, 24), (1880, 960), (90, 960)]), fill('#efe6d4'))
    cv.drawPath(path_poly([(20, 24), (1900, 24), (1880, 960), (90, 960)]), ink(8))
    _box(cv, 60, 896, 1826, 26, '#a8323c', 4)
    for row, colour in enumerate(('#2c4a92', '#1f3878')):
        top = 960 + row * 48
        points = [(x, top + 13 * math.sin(x * 0.012 + t * (1.6 + row * 0.5) + row * 2)) for x in range(-600, W + 650, 50)]
        cv.drawPath(path_poly([*points, (W + 600, H + 400), (-600, H + 400)]), fill(colour))


def _view(room):
    """The camera for a view: its centre in the picture and the zoom. The caption keeps room below."""
    if room == 'all':
        return W / 2, H / 2, 1.0
    x, y, _ = ROOMS[room]
    return x + ROOM_W / 2, y + ROOM_H / 2 + 56, ZOOM


def _camera(views, t):
    now = _view(views[0]['room'])
    for item in views[1:]:
        u = _u(t, item['at'], MOVE_S)
        u = u * u * (3 - 2 * u)
        now = tuple(a + (b - a) * u for a, b in zip(now, _view(item['room'])))
    return now


def _figure(cv, who, x, y, size, t, pose='stand', expr=None, face=0.3):
    look = dict(who['look'], pose=pose, face=face)
    if expr:
        look['expr'] = expr
    draw_character(cv, make(who['type'], **look), x, y, size, t, 'interior')


def crew(cv, t, item, suspects):
    for i, who in enumerate(suspects):
        rise = _back(_u(t, item['at'] + i * 0.12, 0.4)) * (1 - _u(t, item['until'] - 0.35 + i * 0.03, 0.25))
        x = 420 + i * 360
        _figure(cv, who, x, 850 + 900 * (1 - rise), 1.05, t + i * 0.7)
        draw_badge(cv, who['letter'], x + 92, 640 + 900 * (1 - rise), 46, who['colour'])


def absent(cv, t, item, suspects):
    who = next(s for s in suspects if s['letter'] == item['who'])
    crossed = t >= item['cross']
    k = max(0.01, _back(_u(t, item['at'], 0.28)))
    layer = skia.Paint()
    layer.setAlphaf(1 - 0.6 * _u(t, item['cross'] + 0.1, 0.3))      # crossed out, the figure turns pale
    cv.saveLayer(None, layer)
    cv.save()
    cv.translate(STAND_X, FLOOR + 14)
    cv.scale(k, k)
    _figure(cv, who, 0, 0, SIZE, t, 'shrug' if crossed else 'wave', 'sad' if crossed else 'happy')
    cv.restore()
    cv.restore()
    draw_badge(cv, who['letter'], STAND_X - 160, 150, 40 * k, who['colour'])
    if crossed:
        first, second = _u(t, item['cross'], 0.14), _u(t, item['cross'] + 0.14, 0.14)
        for (x0, y0, x1, y1), u in (((-110, 90, 110, 350), first), ((110, 90, -110, 350), second)):
            if u > 0:
                line = (STAND_X + x0, y0, STAND_X + x0 + (x1 - x0) * u, y0 + (y1 - y0) * u)
                cv.drawLine(*line, ink(34))
                cv.drawLine(*line, stroke('#e03a46', 24))


GUEST = {'type': 'fg-marigold-guest', 'look': {}}


def sneeze(cv, t, item, suspects):
    """The curtain hides who it is: the clue gives only the sound."""
    age = t - item['cross']
    shake = 9 * math.exp(-age * 3) * math.sin(age * 38) if age > 0 else 0.0
    slide = _out(_u(t, item['at'], 0.3))
    cv.save()
    cv.translate(shake, 0)
    right = 470 + 390 * slide
    cv.drawLine(462, 62, 868, 62, ink(9))
    folds = [(470 + (right - 470) * i / 16, 330 + (8 if i % 2 else 0)) for i in range(17)]
    curtain = path_poly([(470, 66), (right, 66), *reversed(folds)])
    cv.drawPath(curtain, fill('#f4f6fb'))
    for i in range(1, 16):
        x = folds[i][0]
        cv.drawLine(x, 70, x + 3 * math.sin(t * 1.6 + i), 328, stroke('#c3cee4', 6 if i % 2 else 3))
    cv.drawPath(curtain, ink(5))
    cv.restore()
    jump = 34 * math.sin(math.pi * min(1.0, age / 0.3)) if age > 0 else 0.0
    _figure(cv, GUEST, 250, FLOOR + 14 - jump, SIZE, t, 'stand' if age > 0 else 'think', 'shocked' if age > 0 else 'neutral', 0.6)
    _box(cv, 178, 354, 144, 40, '#2b1d2f', 3, 10)
    draw_text(cv, 'a guest', 250, 384, 30, '#fff3d6')
    if age > 0:
        k = max(0.01, _back(_u(t, item['cross'], 0.25)))
        cv.save()
        cv.translate(665, 190)
        cv.rotate(-5)
        cv.scale(k, k)
        burst = [((205 if i % 2 else 158) * math.cos(i * math.pi / 13), (104 if i % 2 else 70) * math.sin(i * math.pi / 13)) for i in range(26)]
        cv.drawPath(path_poly(burst), fill('#ffd84a'))
        cv.drawPath(path_poly(burst), ink(6))
        draw_text(cv, 'ACHOO!', 0, 24, 68, '#a8323c')
        cv.restore()


def _question_marks(cv, t, event):
    rooms = [ROOMS[event['room']]] if 'room' in event else list(ROOMS.values())
    for i, (x, y, _) in enumerate(rooms):
        k = _back(_u(t, event['at'] + i * 0.1, 0.3)) * (1 + 0.05 * math.sin(t * 5 + i))
        if t > event['at'] + i * 0.1:
            cv.save()
            cv.translate(x + ROOM_W / 2, y + 220)
            cv.scale(max(0.01, k), max(0.01, k))
            cv.drawPath(ellipse(0, 0, 92, 92), fill('#ffd84a'))
            cv.drawPath(ellipse(0, 0, 92, 92), ink(8))
            draw_text(cv, '?', 0, 50, 140, '#a8323c')
            cv.restore()


SPOTS = {'left': 170, 'mid': 450, 'right': 710}
INKS = {'blue': '#1d3470', 'brown': '#4a2a14'}


def _boot(cv, x, y, heel):
    """A shoe seen from the side, in a round inset: the clue is the heel."""
    cv.drawCircle(x, y, 82, fill('#f7f4ff'))
    cv.drawCircle(x, y, 82, ink(6))
    if heel:
        shape = [(x - 42, y - 56), (x - 2, y - 56), (x + 4, y - 4), (x + 54, y + 12), (x + 56, y + 30),
                 (x + 2, y + 30), (x - 18, y + 16), (x - 24, y + 48), (x - 40, y + 48), (x - 46, y)]
    else:
        shape = [(x - 46, y - 14), (x - 12, y - 6), (x + 20, y + 2), (x + 54, y + 16), (x + 56, y + 36),
                 (x - 50, y + 36), (x - 56, y + 8)]
    cv.drawPath(path_poly(shape), fill('#6a3a22'))
    cv.drawPath(path_poly(shape), ink(5))


def _blot(cv, x, y, colour, r=58):
    random = rng(11)
    points = [(x + r * random.uniform(0.6, 1.15) * math.cos(i * math.tau / 14),
               y + r * random.uniform(0.6, 1.15) * math.sin(i * math.tau / 14)) for i in range(14)]
    cv.drawPath(path_smooth(points), fill(colour))
    cv.drawCircle(x + r * 1.15, y + r * 0.6, r * 0.18, fill(colour))


def _speech(cv, words, x, y, w, k):
    size, blocks, tall = fit((words,), w - 40, 190, range(40, 21, -2))
    cv.save()
    cv.translate(x + w / 2, y + 100)
    cv.scale(k, k)
    cv.translate(-x - w / 2, -y - 100)
    h = tall + 34
    cv.drawPath(rrect(x, y, w, h, 26), fill('#ffffff'))
    cv.drawPath(rrect(x, y, w, h, 26), ink(6))
    for i, line in enumerate(blocks[0]):
        draw_text(cv, line, x + w / 2, y + 17 + size * 0.92 + i * size * 1.22, size, '#2b1d2f')
    cv.restore()


def person(cv, t, item, suspects):
    who = next(s for s in suspects if s['letter'] == item['who'])
    x = SPOTS[item['spot']]
    k = max(0.01, _back(_u(t, item['at'], 0.28)))
    act = item.get('act', 'wave')
    cv.save()
    cv.translate(x, FLOOR + 14)
    cv.scale(k, k)
    if act == 'sleep':                                 # lying on the coal
        cv.translate(200, -40)
        cv.rotate(-78)
        _figure(cv, who, 0, 0, SIZE, t, 'stand', 'asleep')
    else:
        _figure(cv, who, 0, 0, SIZE, t, 'think' if act == 'mirror' else act, 'smug' if act == 'mirror' else None,
                0.3 if x < 500 else -0.3)
    cv.restore()
    if act == 'sleep':
        for i in range(3):
            age = (t * 0.6 + i / 3) % 1
            draw_text(cv, 'Z', x + 40 + 70 * age, 230 - 120 * age, 34 + 30 * age, '#fff3d6')
    if act == 'mirror':
        cv.drawLine(x + 96, 250, x + 112, 300, ink(14))
        cv.drawPath(ellipse(x + 90, 214, 40, 46), fill('#d9a441'))
        cv.drawPath(ellipse(x + 90, 214, 40, 46), ink(6))
        cv.drawPath(ellipse(x + 90, 214, 28, 34), fill('#cfe4ff'))
        cv.drawLine(x + 76, 214, x + 96, 190, stroke('#ffffff', 6))
    draw_badge(cv, who['letter'], x - 118 if x > 140 else x + 118, 320, 36 * k, who['colour'])
    later = _back(_u(t, item['at'] + 0.35, 0.3))
    if later <= 0:
        return
    side = 1 if x < 500 else -1
    if 'shoe' in item:
        _boot(cv, x + 160 * side, 190, item['shoe'] == 'heel')
    if 'ink' in item:
        _blot(cv, x + 160 * side, 290, INKS[item['ink']], 50 * later)
    if 'says' in item:
        _speech(cv, item['says'], 292 if item['spot'] != 'mid' else 560, 88, 290, max(0.01, later))


def _clock(cv, x, y):
    cv.drawPath(ellipse(x, y, 96, 96), fill('#d9a441'))
    cv.drawPath(ellipse(x, y, 96, 96), ink(7))
    cv.drawPath(ellipse(x, y, 78, 78), fill('#fbf6e6'))
    cv.drawPath(ellipse(x, y, 78, 78), ink(5))
    for i in range(12):
        a = i * math.tau / 12
        cv.drawLine(x + 62 * math.sin(a), y - 62 * math.cos(a), x + 72 * math.sin(a), y - 72 * math.cos(a), ink(6))
    cv.drawLine(x, y, x, y - 62, ink(7))              # both hands at twelve
    cv.drawLine(x, y, x, y - 42, ink(14))


def _watch(cv, x, y):
    cv.drawPath(ellipse(x, y - 108, 22, 22), stroke('#d9a441', 12))
    cv.drawPath(ellipse(x, y, 92, 92), fill('#d9a441'))
    cv.drawPath(ellipse(x, y, 92, 92), ink(7))
    cv.drawPath(ellipse(x, y, 72, 72), fill('#f4ecd8'))
    for points in (((-58, -30), (-6, 4), (-24, 30), (-8, 66)), ((-6, 4), (40, -16), (62, -40)), ((-6, 4), (30, 34))):
        cv.drawPath(path_poly([(x + a, y + b) for a, b in points], close=False), ink(5))
    draw_text(cv, '?', x + 6, y - 14, 70, '#a8323c')


def _prints(cv, x, y, t, age):
    """Narrow-heeled prints walk away from the pilot house: a sole and a small square heel."""
    for i in range(6):
        if age < i * 0.22:
            break
        px, py = x - i * 88, y + (20 if i % 2 else -6)
        cv.drawPath(ellipse(px - 12, py, 30, 16), fill('#1c1424'))
        cv.drawPath(rrect(px + 27, py - 7, 13, 14, 3), fill('#1c1424'))


def _door(cv, x, y, age):
    _box(cv, x - 80, y - 170, 160, 252, '#8a5a3a', 7, 8)
    for top in (y - 150, y - 34):
        _box(cv, x - 58, top, 116, 96, '#a87048', 4, 6)
    cv.drawCircle(x + 54, y - 34, 12, fill('#e6b43c'))
    cv.drawCircle(x + 54, y - 34, 12, ink(4))
    for i, at in enumerate((0.2, 0.55, 0.9)):
        if age > at:
            draw_text(cv, 'knock', x - 130, y - 120 + i * 62, 40, '#a8323c')


def _handle(cv, x, y):
    cv.drawCircle(x, y, 140, fill('#8a5a3a'))
    cv.drawCircle(x, y, 140, ink(8))
    cv.drawPath(rrect(x - 90, y - 22, 180, 44, 22), fill('#e6b43c'))
    cv.drawPath(rrect(x - 90, y - 22, 180, 44, 22), ink(6))
    cv.drawCircle(x - 66, y, 42, fill('#e6b43c'))
    cv.drawCircle(x - 66, y, 42, ink(6))
    _blot(cv, x + 22, y - 4, INKS['blue'], 34)


def _log(cv, x, y):
    _box(cv, x - 170, y - 90, 170, 190, '#fbf6e6', 6, 8)
    _box(cv, x, y - 90, 170, 190, '#fbf6e6', 6, 8)
    for i in range(5):
        for left in (x - 148, x + 22):
            cv.drawLine(left, y - 50 + i * 30, left + 126, y - 50 + i * 30, stroke('#8a7a9a', 6))


def thing(cv, t, item, suspects):
    age = t - item['at']
    k = max(0.01, _back(_u(t, item['at'], 0.3)))
    what = item['what']
    if what == 'prints':
        _prints(cv, 560, 366, t, age)
        return
    x, y = {'clock': (750, 180), 'watch': (710, 210), 'door': (770, 260), 'handle': (600, 200),
            'log': (434, 200), 'shout': (440, 140)}[what]
    cv.save()
    cv.translate(x, y)
    cv.scale(k, k)
    cv.translate(-x, -y)
    if what == 'clock':
        _clock(cv, x, y)
    elif what == 'watch':
        _watch(cv, x, y)
    elif what == 'door':
        _door(cv, x, y, age)
    elif what == 'handle':
        _handle(cv, x, y)
    elif what == 'log':
        _log(cv, x, y)
    else:
        burst = [((180 if i % 2 else 138) * math.cos(i * math.pi / 13), (96 if i % 2 else 64) * math.sin(i * math.pi / 13))
                 for i in range(26)]
        shape = path_poly([(x + a, y + b) for a, b in burst])
        cv.drawPath(shape, fill('#ffd84a'))
        cv.drawPath(shape, ink(6))
        draw_text(cv, 'MURDER!', x, y + 20, 54, '#a8323c')
    cv.restore()


def tag(cv, t, item, suspects):
    k = max(0.01, _back(_u(t, item['at'], 0.3)))
    wide = text_width(item['text'], 52) + 60
    x, y = ROOM_W - wide / 2 - 20, 300
    cv.save()
    cv.translate(x, y)
    cv.scale(k, k)
    _box(cv, -wide / 2, -44, wide, 88, '#ffd84a', 6, 18)
    draw_text(cv, item['text'], 0, 19, 52, '#2b1d2f')
    cv.restore()


def _key(cv, x, y, swing):
    cv.save()
    cv.translate(x, y)
    cv.rotate(swing)
    cv.drawPath(ellipse(0, 26, 24, 24), stroke('#e6b43c', 14))
    cv.drawLine(0, 50, 0, 124, stroke('#e6b43c', 14))
    for tooth in (98, 120):
        cv.drawLine(0, tooth, 24, tooth, stroke('#e6b43c', 13))
    cv.restore()


def keys(cv, t, item, suspects):
    """Twelve hooks, one empty, hung unevenly: with tidy rows a viewer could count to a wrong key."""
    k = max(0.01, _back(_u(t, item['at'], 0.35)))
    cv.save()
    cv.translate(W / 2, H / 2 - 40)
    cv.scale(k, k)
    _box(cv, -520, -300, 1040, 600, '#8a5a3a', 10, 30)
    draw_text(cv, "Purser's spare keys, 1 to 12", 0, -214, 56, '#fff3d6')
    random = rng(8)
    for i in range(12):
        x = -400 + (i % 6) * 160 + random.uniform(-48, 48)
        y = -150 + (i // 6) * 200 + random.uniform(-45, 45)
        cv.drawCircle(x, y, 11, fill('#2b1d2f'))
        if i != 4:
            _key(cv, x, y, 5 * math.sin(t * 2 + i * 1.7))
        else:
            draw_text(cv, '?', x, y + 110, 90, '#ffd84a')
    cv.restore()


IN_ROOM = {'absent': absent, 'sneeze': sneeze, 'person': person, 'thing': thing, 'tag': tag}


def ship(cv, t, item, head):
    events = item['events']
    live = [event for event in events if event['at'] <= t < event['until']]
    layer = skia.Paint()
    layer.setAlphaf(min(1.0, _u(t, item['at'], FADE_S), _u(item['until'], t, FADE_S)))
    cv.saveLayer(None, layer)
    x, y, zoom = _camera(item['views'], t)
    cv.save()
    cv.translate(W / 2, H / 2)
    cv.scale(zoom, zoom)
    cv.translate(-x, -y)
    _hull(cv, t)
    for name, (left, top, label) in ROOMS.items():
        lit = max((_u(t, event['at'], 0.25) for event in events if event['do'] == 'light' and event['room'] == name), default=1.0)
        cv.save()
        cv.translate(left, top)
        cv.save()
        cv.clipPath(rrect(0, 0, ROOM_W, ROOM_H, 10), doAntiAlias=True)
        PAINTERS[name](cv, t)
        for event in live:
            if event.get('room') == name and event['do'] in IN_ROOM:
                IN_ROOM[event['do']](cv, t, event, item['suspects'])
        if lit < 1:
            cv.drawRect(skia.Rect.MakeWH(ROOM_W, ROOM_H), fill('#0c1030', 0.86 * (1 - lit)))
        cv.restore()
        cv.drawPath(rrect(0, 0, ROOM_W, ROOM_H, 10), ink(9))
        if lit > 0:
            cv.save()
            cv.scale(max(0.01, _back(lit)), max(0.01, _back(lit)))
            _plaque(cv, label)
            cv.restore()
        cv.restore()
    for event in live:
        if event['do'] == 'crew':
            crew(cv, t, event, item['suspects'])
        elif event['do'] == 'ask':
            _question_marks(cv, t, event)
        elif event['do'] == 'keys':
            keys(cv, t, event, item['suspects'])
    cv.restore()
    cv.restore()
