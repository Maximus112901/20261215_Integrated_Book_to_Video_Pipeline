"""A paddle steamer cut open like a doll's house: four rooms where the suspects act out each clue.

Overlay kind `ship`, full screen. The item holds:
  suspects  the same list as the strip
  views     [{"at": s, "room": name or "all"}, ...]   where the camera looks, in order
  events    [{"do": name, "at": s, "until": s, ...}, ...]
              crew    the suspects in a row in front of the dark ship
              light   a room lights up and shows its name (`room`)
              ask     a question mark in every room, or in one `room`
              person  a suspect (`who`) stands at `spot` in a `room`; may say words (`says`)
              extra   the same for somebody who is not a suspect (`who`: pike)
              show    a large picture of one thing over the ship (`what`, with `text`)
"""
import math

import skia

from .character import draw_character, make
from .fit import fit
from .fx import _back, _u
from .light import halo
from .paint import ellipse, fill, ink, lin_grad, path_poly, path_smooth, rng, rrect, stroke
from .strokes import draw_badge, draw_sole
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
EXTRAS = {'pike': {'type': 'fg-marigold-pike', 'look': {}, 'name': 'Mr. Pike'}}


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
    extra = EXTRAS.get(item['who']) if item['do'] == 'extra' else None
    who = extra or next(s for s in suspects if s['letter'] == item['who'])
    x = SPOTS[item['spot']]
    k = max(0.01, _back(_u(t, item['at'], 0.28)))
    cv.save()
    cv.translate(x, FLOOR + 14)
    cv.scale(k, k)
    _figure(cv, who, 0, 0, SIZE, t, 'wave', None, 0.3 if x < 500 else -0.3)
    cv.restore()
    if extra:
        _box(cv, x - 92, 354, 184, 40, '#2b1d2f', 3, 10)
        draw_text(cv, extra['name'], x, 384, 30, '#fff3d6')
    else:
        draw_badge(cv, who['letter'], x - 118 if x > 140 else x + 118, 320, 36 * k, who['colour'])
    later = _back(_u(t, item['at'] + 0.35, 0.3))
    if later > 0 and 'says' in item:
        _speech(cv, item['says'], 292 if item['spot'] != 'mid' else 560, 88, 290, max(0.01, later))


def _lines(cv, words, x, y, w, h, colour='#2b1d2f', sizes=range(64, 27, -2)):
    """Words centred in a box."""
    size, blocks, tall = fit((words,), w, h, sizes)
    for i, line in enumerate(blocks[0]):
        draw_text(cv, line, x, y - tall / 2 + size * 0.95 + i * size * 1.22, size, colour)


def _dial(cv, x, y, r, time):
    """A clock face with its hands at `time` ("h:mm")."""
    hours, minutes = (int(part) for part in time.split(':'))
    cv.drawPath(ellipse(x, y, r, r), fill('#d9a441'))
    cv.drawPath(ellipse(x, y, r, r), ink(8))
    cv.drawPath(ellipse(x, y, r * 0.83, r * 0.83), fill('#fbf6e6'))
    cv.drawPath(ellipse(x, y, r * 0.83, r * 0.83), ink(5))
    for i in range(12):
        a = i * math.tau / 12
        cv.drawLine(x + r * 0.66 * math.sin(a), y - r * 0.66 * math.cos(a),
                    x + r * 0.76 * math.sin(a), y - r * 0.76 * math.cos(a), ink(8))
    for share, length, width in (((hours % 12 + minutes / 60) / 12, 0.42, 20), (minutes / 60, 0.66, 12)):
        a = share * math.tau
        cv.drawLine(x, y, x + r * length * math.sin(a), y - r * length * math.cos(a), ink(width))


def _clock_prop(cv, t, text):
    _dial(cv, 0, -10, 210, text)
    draw_text(cv, 'the landing clock: ' + text, 0, 270, 56, '#fff3d6')


def _watch_prop(cv, t, text):
    cv.drawPath(ellipse(0, -232, 40, 40), stroke('#d9a441', 22))
    _dial(cv, 0, -10, 210, text)
    for points in (((60, -60), (130, -55), (172, -90)), ((60, -60), (50, -130), (70, -168)), ((60, -60), (90, 20), (150, 60))):
        cv.drawPath(path_poly(points, close=False), stroke('#5a4a6a', 4))
    draw_text(cv, "Pike's watch: " + text, 0, 270, 56, '#fff3d6')


def _lid_prop(cv, t, text):
    cv.drawPath(ellipse(0, 0, 270, 270), fill('#d9a441'))
    cv.drawPath(ellipse(0, 0, 270, 270), ink(8))
    cv.drawPath(ellipse(0, 0, 230, 230), stroke('#a8782a', 6))
    _lines(cv, text, 0, 0, 360, 300)


def _log_prop(cv, t, text):
    _box(cv, -440, -230, 440, 460, '#fbf6e6', 8, 14)
    _box(cv, 0, -230, 440, 460, '#fbf6e6', 8, 14)
    for i in range(7):
        cv.drawLine(-400, -150 + i * 52, -40, -150 + i * 52, stroke('#8a7a9a', 7))
    draw_text(cv, "Captain's log", 220, -140, 54, '#a8323c')
    _lines(cv, text, 220, 40, 360, 260)


def _river_prop(cv, t, text):
    _box(cv, -500, -40, 1000, 190, '#2c4a92', 6, 20)
    for i in range(3):
        cv.drawPath(path_smooth([(x, 20 + i * 45 + 10 * math.sin(x * 0.03 + t * 2)) for x in range(-480, 481, 40)], close=False),
                    stroke('#8fa8e8', 6))
    cv.drawPath(path_poly([(-140, -60), (120, -60), (80, 10), (-110, 10)]), fill('#efe6d4'))
    cv.drawPath(path_poly([(-140, -60), (120, -60), (80, 10), (-110, 10)]), ink(7))
    _box(cv, -70, -140, 130, 80, '#a8323c', 6, 8)
    _box(cv, 10, -200, 40, 60, '#2b1d2f', 0)
    _lines(cv, text, 0, 225, 940, 120, '#fff3d6')


def _stair_prop(cv, t, text):
    for k in range(12):
        x, y = -470 + k * 78, 190 - k * 34
        _box(cv, x, y - 34, 80, 200 - y + 34, '#9a6a3c', 5)
        draw_text(cv, str(k + 1), x + 40, y + 12, 32, '#fff3d6')
    _lines(cv, text, -220, -200, 480, 130, '#fff3d6')


def _tin_prop(cv, t, text):
    _box(cv, -190, -170, 380, 390, '#b8c4d0', 8, 24)
    cv.drawPath(ellipse(0, -170, 190, 40), fill('#f4f6fb'))
    cv.drawPath(ellipse(0, -170, 190, 40), ink(8))
    _box(cv, -190, -90, 380, 240, '#f4ecd8', 6)
    _lines(cv, text, 0, 30, 340, 220)
    draw_text(cv, 'PAINT', 0, 200, 44, '#2b1d2f')


def _print_prop(cv, t, text):
    draw_sole(cv, 'print', 0, 0, scale=1.9)


def _soles_prop(cv, t, text):
    for x, sole, name in ((-330, 'ship', 'Odette, Silas'), (0, 'ship', 'Barnaby'), (330, 'frost', 'Dr. Frost')):
        draw_sole(cv, sole, x, -35, scale=1.5)
        draw_text(cv, name, x, 230, 48, '#fff3d6')


def _jar_prop(cv, t, text):
    cv.drawPath(rrect(-200, -200, 400, 380, 60), fill('#cfe6f0', 0.9))
    cv.drawPath(rrect(-200, -200, 400, 380, 60), ink(8))
    _box(cv, -150, -250, 300, 55, '#b06a3a', 7, 12)
    random = rng(17)
    for i in range(17 if text.endswith('left') else 30):
        x, y = -135 + (i % 6) * 54 + random.uniform(-6, 6), 135 - (i // 6) * 46 + random.uniform(-6, 6)
        cv.drawPath(ellipse(x, y, 25, 20), fill('#c8503c'))
        cv.drawPath(ellipse(x, y, 25, 20), ink(4))
    _box(cv, -170, -150, 340, 130, '#fbf6e6', 5, 10)
    _lines(cv, 'Cough drops', 0, -85, 300, 100, sizes=range(46, 29, -2))
    draw_text(cv, text, 0, 250, 56, '#fff3d6')


def _paper_prop(cv, t, text):
    _box(cv, -240, -270, 480, 540, '#fbf6e6', 8, 10)
    draw_text(cv, 'Bill of sale', 0, -180, 60, '#2b1d2f')
    for i in range(3):
        cv.drawLine(-190, -130 + i * 46, 190, -130 + i * 46, stroke('#8a7a9a', 7))
    _lines(cv, text, 0, 90, 420, 200, '#a8323c')


PROPS = {'clock': _clock_prop, 'watch': _watch_prop, 'lid': _lid_prop, 'log': _log_prop, 'river': _river_prop,
         'stair': _stair_prop, 'tin': _tin_prop, 'print': _print_prop, 'soles': _soles_prop, 'jar': _jar_prop,
         'paper': _paper_prop}


def show(cv, t, item, suspects):
    """A large picture of one thing, so that it reads on a phone."""
    k = max(0.01, _back(_u(t, item['at'], 0.35)))
    cv.save()
    cv.translate(W / 2, H / 2 - 50)
    cv.scale(k, k)
    _box(cv, -560, -320, 1120, 640, '#2b1d2f', 10, 30)
    PROPS[item['what']](cv, t, item.get('text', ''))
    cv.restore()


IN_ROOM = {'person': person, 'extra': person}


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
        elif event['do'] == 'show':
            show(cv, t, event, item['suspects'])
    cv.restore()
    cv.restore()
