"""The figgen cast: characters made by scripts/figgen, drawn in toon2d's own ink style.

Registers hair styles, costume parts and a shoulder bag into the hooks of character.py, and one
archetype per spec in scripts/figgen/specs/, named `fg-<spec id>` (use it as a storyboard `type`).
A spike adapter like rigactor.py, not part of the owner's toon2d. The designs are drawn by code,
so they are `claude-drawn` with no image model and no outside asset; the rig gate of rigactor.py
does not apply because no rig file is read.
"""
import math
import os
import pathlib
import sys

from .character import (ARCHETYPES, EXTRA_HAIR, EXTRA_HAIR_BACK, EXTRA_OVERLAY, EXTRA_PARTS, R, ink, shade,
                        stroke)
from .paint import ellipse, fill, path_poly, path_smooth, rrect


def _repo_scripts():
    here = os.path.abspath(os.path.dirname(__file__))
    while here != os.path.dirname(here):
        candidate = os.path.join(here, 'scripts', 'figgen', 'specs')
        if os.path.isdir(candidate):
            return os.path.join(here, 'scripts')
        here = os.path.dirname(here)
    return None


# ---------------------------------------------------------------------------- hair
def _colour(sp):
    return sp.get('hair_colour', '#6a3a1e')


def _cap(x, sp, hx, hy, top=62):
    """Hair over the top of the head, clipped to it, with a fringe line."""
    cv = x.cv
    fo = sp['face'] * 20
    cv.save()
    cv.clipPath(ellipse(hx, hy, R, R), doAntiAlias=True)
    cap = path_smooth([(hx - 120, hy - 10), (hx - 100, hy - 80), (hx - 10, hy - 118), (hx + 90, hy - 90),
                       (hx + 106, hy - 20), (hx + 70, hy - top + 12), (hx + fo, hy - top), (hx - 50, hy - top + 16),
                       (hx - 90, hy - 24)])
    cv.drawPath(cap, x.f(_colour(sp)))
    cv.drawPath(cap, ink(5))
    cv.restore()


def _curls(x, sp, hx, hy, first, last, count, radius, size):
    """A row of inked bumps along an arc of the head, so the hair reads as curls."""
    cv = x.cv
    for i in range(count):
        angle = math.radians(first + (last - first) * i / (count - 1))
        bump = ellipse(hx + math.cos(angle) * radius, hy + math.sin(angle) * radius, size, size)
        cv.drawPath(bump, x.f(_colour(sp)))
        cv.drawPath(bump, ink(4.5))


def _ringlets(x, sp, hx, hy):
    """Long curls hanging at both sides of the face."""
    cv = x.cv
    for side in (-1, 1):
        for i in range(4):
            bump = ellipse(hx + side * (98 - i * 3 + (i % 2) * 8), hy + 34 + i * 34, 27 - i, 27 - i)
            cv.drawPath(bump, x.f(_colour(sp)))
            cv.drawPath(bump, ink(4.5))


def _back_curly_long(x, sp, hx, hy):
    blob = ellipse(hx, hy + 6, 112, 106)
    x.cv.drawPath(blob, x.f(_colour(sp)))
    x.cv.drawPath(blob, ink(5))
    _ringlets(x, sp, hx, hy)


def _back_long(x, sp, hx, hy):
    # Two side locks that frame the face and leave the neck open. One panel behind the head, even a
    # narrow one, reads as a hood over the torso, which is only 50 to 78 wide and sits right below the head.
    crown = ellipse(hx, hy - 4, 108, 104)
    x.cv.drawPath(crown, x.f(_colour(sp)))
    x.cv.drawPath(crown, ink(5))
    for side in (-1, 1):
        lock = path_smooth([(hx + side * 84, hy + 10), (hx + side * 112, hy + 40), (hx + side * 112, hy + 100),
                            (hx + side * 96, hy + 138), (hx + side * 74, hy + 112), (hx + side * 70, hy + 50)])
        x.cv.drawPath(lock, x.f(_colour(sp)))
        x.cv.drawPath(lock, ink(5))


def _front_short(x, sp, hx, hy):
    _cap(x, sp, hx, hy)


def _front_curly(x, sp, hx, hy):
    _cap(x, sp, hx, hy, top=50)
    _curls(x, sp, hx, hy, 192, 348, 9, 84, 26)


def _front_curly_long(x, sp, hx, hy):
    _cap(x, sp, hx, hy, top=46)
    _curls(x, sp, hx, hy, 190, 350, 10, 86, 27)


def _front_bun(x, sp, hx, hy):
    _cap(x, sp, hx, hy)
    bun = ellipse(hx, hy - 116, 36, 34)
    x.cv.drawPath(bun, x.f(_colour(sp)))
    x.cv.drawPath(bun, ink(5))


EXTRA_HAIR.update({'fg_short': _front_short, 'fg_curly': _front_curly, 'fg_curly_long': _front_curly_long,
                   'fg_long': _front_short, 'fg_bun': _front_bun})
EXTRA_HAIR_BACK.update({'fg_curly_long': _back_curly_long, 'fg_long': _back_long})


# ---------------------------------------------------------------------------- costume
def _dark(sp):
    return sp.get('torso_shade') or shade(sp['torso'], -0.3)


def _coat(x, sp, tp, sw, hw, top, hem):
    cv, g = x.cv, x.g
    fo = sp['face'] * 10
    cv.drawLine(fo + 4, top + 40, fo + 4, hem, ink(3.5))
    for side in (-1, 1):
        lapel = path_poly([(fo + side * 6, top - 4), (fo + side * 42, top + 34), (fo + side * 8, top + 96)])
        cv.drawPath(lapel, x.f(_dark(sp)))
        cv.drawPath(lapel, ink(3.5))
    for i in range(3):
        cv.drawCircle(fo + 16, top + 112 + i * 40, 5.5, x.f(sp['accent']))
        cv.drawCircle(fo + 16, top + 112 + i * 40, 5.5, ink(2.5))
    band = rrect(-hw - 6, hem - 24, hw * 2 + 12, 26, 6)
    cv.drawPath(band, x.f(_dark(sp)))
    cv.drawPath(band, ink(3.5))


def _crewneck(x, sp, tp, sw, hw, top, hem):
    cv = x.cv
    fo = sp['face'] * 10
    neck = ellipse(fo, top + 6, 34, 15)
    cv.drawPath(neck, x.f(_dark(sp)))
    cv.drawPath(neck, ink(3.5))
    cv.drawPath(rrect(-hw - 6, hem - 20, hw * 2 + 12, 22, 6), x.f(_dark(sp)))
    cv.drawPath(rrect(-hw - 6, hem - 20, hw * 2 + 12, 22, 6), ink(3.5))


def _dress(x, sp, tp, sw, hw, top, hem):
    cv = x.cv
    fo = sp['face'] * 10
    vee = path_poly([(fo - 32, top - 4), (fo + 32, top - 4), (fo, top + 58)])
    cv.drawPath(vee, x.f(sp.get('skin', '#f6f1ea')))
    cv.drawPath(vee, ink(3.5))
    belt = rrect(-hw * 0.78, top + 120, hw * 1.56, 16, 6)
    cv.drawPath(belt, x.f(sp['accent']))
    cv.drawPath(belt, ink(3.5))


EXTRA_PARTS.update({'fg_coat': _coat, 'fg_crewneck': _crewneck, 'fg_dress': _dress})


def _bag(x, sp, sw, hw, top, hem):
    """A strap across the body and a satchel at the hip; drawn over the torso outline."""
    cv, g = x.cv, x.g
    colour = sp.get('bag_colour', '#4a220c')
    mid = (top + hem) / 2
    start, end = (-sw + 6, top + 4), (hw * 0.82, mid + 34)
    cv.drawLine(*start, *end, stroke(g('#1b1220'), 12))
    cv.drawLine(*start, *end, stroke(g(colour), 7))
    body = rrect(hw * 0.5 - 4, mid + 22, 62, 48, 8)
    cv.drawPath(body, x.f(colour))
    cv.drawPath(body, ink(4))
    flap = path_poly([(hw * 0.5 - 4, mid + 22), (hw * 0.5 + 58, mid + 22), (hw * 0.5 + 54, mid + 44),
                      (hw * 0.5 + 27, mid + 52), (hw * 0.5, mid + 44)])
    cv.drawPath(flap, x.f(shade(colour, 0.18)))
    cv.drawPath(flap, ink(3.5))


EXTRA_OVERLAY['fg_bag'] = _bag


# ---------------------------------------------------------------------------- the cast
def register_all():
    """One archetype per figgen spec, named `fg-<id>`. Quiet when the specs are not there (a
    copy of the engine used on its own); a spec that does not validate is an error."""
    scripts = _repo_scripts()
    if scripts is None:
        return []
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from figgen.spec import load_spec
    from figgen.toon import archetype, archetype_name
    names = []
    # The bundled specs, then any folder named in FIGGEN_SPEC_DIRS (specs made by
    # scripts/figgen_from_script.py go to build/figgen/specs/ until someone reviews them).
    folders = [os.path.join(scripts, 'figgen', 'specs')]
    folders += [folder for folder in os.environ.get('FIGGEN_SPEC_DIRS', '').split(os.pathsep) if folder]
    for folder in folders:
        for file in sorted(os.listdir(folder)):
            if file.endswith('.toml'):
                spec = load_spec(pathlib.Path(folder, file))
                ARCHETYPES[archetype_name(spec)] = archetype(spec)
                names.append(archetype_name(spec))
    return names


REGISTERED = register_all()
