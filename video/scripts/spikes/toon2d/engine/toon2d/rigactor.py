"""Draws the project's approved rigs (assets/rigs) as toon2d actors.

A spike adapter, not part of the owner's toon2d. It reads the rig SVG parts, the joint
turns in poses.toml and the faces in expressions.toml, and draws them with skia's SVG
reader. It refuses any file whose LICENCES.toml entry lacks commercial_use and video_use,
and any rig or kit with no owner likeness record (AGENTS.md, video licence gate).
"""
import math
import os
import re
import tomllib

import skia

RIG_W, RIG_H = 1024, 1536
FEET_Y = 1400.0          # rig y of the soles
RIG_SCALE = 0.37         # puts the rig's head where toon2d draws its own heads (FACE_DY = 375 above the feet)
HEAD_PARTS = ('head', 'hair_back', 'glasses')
HEAD_PREFIXES = ('eyes_', 'brows_', 'mouth_')

_PICTURES = {}
_RIGS = {}
_DATA = {}


def _rigs_root():
    here = os.path.abspath(os.path.dirname(__file__))
    while here != os.path.dirname(here):
        candidate = os.path.join(here, 'assets', 'rigs')
        if os.path.isdir(candidate):
            return candidate
        here = os.path.dirname(here)
    raise RuntimeError('assets/rigs not found above ' + __file__)


def _toml(path):
    if path not in _DATA:
        with open(path, 'rb') as handle:
            _DATA[path] = tomllib.load(handle)
    return _DATA[path]


def _owner_likeness(records):
    for record in records:
        like = record.get('likeness')
        if isinstance(like, dict) and like.get('checked_by') == 'owner':
            return True
    return False


def _gate(folder, kit_root=None):
    """Raise unless every part may be used in a video and the owner signed a likeness record."""
    licences = _toml(os.path.join(folder, 'LICENCES.toml'))
    assets = licences.get('asset', [])
    bad = [a['file'] for a in assets if not (a.get('commercial_use') is True and a.get('video_use') is True)]
    if bad:
        raise RuntimeError(f'{folder}: not cleared for video: {bad[:3]}')
    signed = _owner_likeness(assets)
    if not signed and kit_root:
        sheet = _toml(os.path.join(kit_root, 'LICENCES.toml')).get('sheet', {})
        signed = _owner_likeness([sheet])
    if not signed:
        raise RuntimeError(f'{folder}: no owner likeness record')
    return {a['file'] for a in assets}


def _load_rig(folder, kit_root=None):
    if folder not in _RIGS:
        allowed = _gate(folder, kit_root)
        rig = _toml(os.path.join(folder, 'rig.toml'))
        parts = rig['parts']
        missing = [name for name in parts if name + '.svg' not in allowed]
        if missing:
            raise RuntimeError(f'{folder}: no licence entry for {missing[:3]}')
        _RIGS[folder] = parts
    return _RIGS[folder]


def _recolour(text, colour_map):
    for old, new in colour_map.items():
        text = re.sub(re.escape(old), new, text, flags=re.I)
    return text


def _picture(folder, name, colour_map):
    key = (folder, name, tuple(sorted(colour_map.items())))
    if key not in _PICTURES:
        with open(os.path.join(folder, name + '.svg'), encoding='utf-8') as handle:
            text = _recolour(handle.read(), colour_map)
        # MakeCopy: MakeDirect keeps a pointer to the bytes, which are freed at once here
        dom = skia.SVGDOM.MakeFromStream(skia.MemoryStream.MakeCopy(text.encode('utf-8')))
        if dom is None:
            raise RuntimeError(f'{folder}/{name}.svg did not parse')
        dom.setContainerSize(skia.Size(RIG_W, RIG_H))
        recorder = skia.PictureRecorder()
        canvas = recorder.beginRecording(RIG_W, RIG_H)
        dom.render(canvas)
        _PICTURES[key] = recorder.finishRecordingAsPicture()
    return _PICTURES[key]


def build(spec):
    """spec: {'folder': 'auburn-curls'} or {'kit': 'kit', 'body': 'kit-d', 'head': 'kit-d', 'colour': 'blue'}."""
    root = _rigs_root()
    if 'kit' in spec:
        kit_root = os.path.join(root, spec['kit'])
        kit = _toml(os.path.join(kit_root, 'kit.toml'))
        groups = {fig: group for group, figs in kit['groups'].items() for fig in figs}
        if groups[spec['body']] != groups[spec['head']]:
            raise RuntimeError('a suspect takes head and body from one kit group')
        body_dir = os.path.join(kit_root, spec['body'])
        head_dir = os.path.join(kit_root, spec['head'])
        colour = kit.get('colours', {}).get(spec.get('colour'), {}).get(spec['body'], {})
        parts = _load_rig(body_dir, kit_root)
        head_parts = _load_rig(head_dir, kit_root)
        sources = {}
        for name in parts:
            is_head = name in HEAD_PARTS or name.startswith(HEAD_PREFIXES)
            sources[name] = (head_dir, {}) if is_head else (body_dir, colour)
        layout = {name: (head_parts[name] if sources[name][0] == head_dir and name in head_parts else parts[name])
                  for name in parts}
    else:
        folder = os.path.join(root, spec['folder'])
        layout = _load_rig(folder)
        sources = {name: (folder, {}) for name in layout}
    return {'parts': layout, 'sources': sources}


def _poses():
    return _toml(os.path.join(_rigs_root(), 'poses.toml'))


def _faces():
    return _toml(os.path.join(_rigs_root(), 'expressions.toml'))


POSE_ALIAS = {'idle': 'stand', 'talk': 'stand', 'walk': 'stand', 'run': 'stand', 'hold': 'stand',
              'hips': 'hands_on_hips', 'cheer': 'wave'}
EXPR_ALIAS = {'worried': 'scared', 'sly': 'suspicious', 'smug': 'suspicious', 'calm': 'neutral',
              'excited': 'happy', 'shock': 'surprised', 'shocked': 'surprised', 'laughing': 'happy',
              'think': 'thinking'}


def _matrix(rig, name, turns, cache):
    if name in cache:
        return cache[name]
    part = rig['parts'][name]
    parent = part.get('parent')
    base = _matrix(rig, parent, turns, cache) if parent else skia.Matrix()
    angle = turns.get(name, 0.0)
    mat = base
    if angle:
        mat = skia.Matrix.Concat(base, skia.Matrix.RotateDeg(angle, skia.Point(part['pivot'][0], part['pivot'][1])))
    cache[name] = mat
    return mat


def draw(cv, spec, st, x, y, scale, t):
    """Draw one rig actor with its feet at (x, y). st holds pose, expr, dir and talk."""
    rig = build(spec)
    poses, faces = _poses(), _faces()
    pose_name = POSE_ALIAS.get(st.get('pose', 'stand'), st.get('pose', 'stand'))
    pose = poses.get(pose_name, poses['stand'])
    expr_name = EXPR_ALIAS.get(st.get('expr', 'neutral'), st.get('expr', 'neutral'))
    face = faces.get(expr_name, faces['neutral'])

    breath = math.sin(t * 2 * math.pi / 3.4 + st.get('seed', 0))
    turns = dict(pose.get('turns', {}))
    turns['head'] = turns.get('head', 0.0) + breath * 1.2 + math.sin(t * 0.7 + st.get('seed', 0)) * 1.5
    turns['arm_left'] = turns.get('arm_left', 0.0) + breath * 0.8
    turns['arm_right'] = turns.get('arm_right', 0.0) - breath * 0.8

    chosen = {'eyes': face['eyes'], 'brows': face['brows'], 'mouth': face['mouth'],
              'hand_left': pose.get('hand_left', 'hand_left_open'),
              'hand_right': pose.get('hand_right', 'hand_right_open')}
    if (t + st.get('seed', 0)) % 4.3 < 0.12:
        chosen['eyes'] = 'eyes_closed'
    if st.get('talk'):
        chosen['mouth'] = ('mouth_open', 'mouth_closed', 'mouth_wide', 'mouth_closed')[int(t * 9) % 4]

    front = set(pose.get('front', []))
    cache = {}
    order = []
    for name, part in rig['parts'].items():
        swap = part.get('swap')
        if swap:
            if chosen.get(swap) != name:
                continue
        elif not part.get('rest', True):
            continue
        z = part['z']
        node = name
        while node:
            if node in front:
                z += 1000
                break
            node = rig['parts'][node].get('parent')
        order.append((z, name))
    order.sort()

    cv.save()
    cv.translate(x, y + breath * 2.0 * scale)
    k = RIG_SCALE * scale
    cv.scale(k * st.get('dir', 1), k)
    cv.translate(-RIG_W / 2, -FEET_Y)
    for _, name in order:
        folder, colour = rig['sources'][name]
        cv.save()
        cv.concat(_matrix(rig, name, turns, cache))
        cv.drawPicture(_picture(folder, name, colour))
        cv.restore()
    cv.restore()
