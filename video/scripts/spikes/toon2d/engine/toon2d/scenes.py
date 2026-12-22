"""Render a project one scene at a time and stitch the clips, so an edit re-renders only its scene.

    python -m toon2d.scenes PROJECT [--only ID,ID] [--all] [--workers N] [--list]

Each scene is planned and rendered on its own clock, so a longer line earlier in the video does not
change a later scene's clip. A clip is reused while the scene's storyboard, words and grid are the
same. A change to drawing code is not detected: name the scenes with --only, or use --all. Scenes
join with a hard cut. The sound is mixed again over the whole video each time.
"""
import argparse
import hashlib
import json
import multiprocessing as mp
import os
import subprocess
import sys
from pathlib import Path

import skia

from . import audio, director as dr, render, trainprops

CLOSE_S = 0.006  # two times this far apart are the same moment (they are stored in milliseconds)
NEVER = 1e8  # a default "until" that no rebase may touch


def _time(value, start):
    return value if value >= NEVER else round(value - start, 3)


def _rebase(node, start):
    """Move every absolute time in a live effect, shake or grid to the scene's own clock."""
    if isinstance(node, list):
        return [_rebase(item, start) for item in node]
    if not isinstance(node, dict):
        return node
    out = {}
    for key, value in node.items():
        if key in ('at', 'until', 'kick', 'from') and isinstance(value, (int, float)):
            out[key] = _time(value, start)
        elif key in ('off', 'slide', 'lines') and isinstance(value, list):
            # off: [from, to] pairs; slide and lines: [time, value] pairs
            out[key] = [[_time(a, start), _time(b, start) if key == 'off' else b] for a, b in value]
        elif key == 'lift':
            out[key] = [_time(item, start) for item in value]
        else:
            out[key] = _rebase(value, start)
    return out


def scene_stories(story, words):
    """One stand-alone storyboard per scene: (id, sub-story, sub-words, frame count)."""
    scenes, fps = story['scenes'], story.get('fps', dr.FPS)
    end = words[-1]['e'] + story.get('end_pad', 0.68)
    starts = [0.0] + [dr.onset(words, scene['start_word']) for scene in scenes[1:]] + [end]
    for index, scene in enumerate(scenes):
        t0, t1 = starts[index], starts[index + 1]
        first, last = round(t0 * fps), round(t1 * fps)
        inside = [i for i, word in enumerate(words) if t0 - CLOSE_S <= word['s'] < t1 - CLOSE_S]
        sub_words = [dict(words[i], s=_time(words[i]['s'], t0), e=_time(words[i]['e'], t0),
                          sent=words[i]['sent'] - words[inside[0]]['sent']) for i in inside]
        acts = []
        for act in scene.get('acts', []):
            at = dr.onset(words, act['w']) + act.get('delay', 0.0)
            # A mouth mark belongs to the scene that hears it. Any other act of this scene that
            # falls just before its first word happens as the scene opens.
            if at >= t1 - CLOSE_S or ('talk' in act and at < t0 - CLOSE_S):
                continue
            acts.append(dict(act, w=0, delay=max(0.0, _time(at, t0))))
        acts.sort(key=lambda act: (act['delay'], json.dumps(act, sort_keys=True)))
        keys = [dict(key, w=max(0, min(len(inside) - 1, key['w'] - inside[0]))) for key in scene.get('keys', [])
                if key['w'] <= inside[-1]]
        part = dict(scene, start_word=0, acts=acts, keys=keys, live=_rebase(scene.get('live', []), t0),
                    shakes=_rebase(scene.get('shakes', []), t0))
        for key in ('overlay', 'holds'):
            if scene.get(key):
                part[key] = _rebase(scene[key], t0)
        grid = scene.get('grid')
        if grid:
            grid = _rebase(grid, t0)
            if 'board' in grid:  # marks of later scenes are not part of this one
                grid['board']['marks'] = [m for m in grid['board']['marks'] if m['at'] < (t1 - t0)]
            part['grid'] = grid
        used = {grid['puzzle']: story['puzzles'][grid['puzzle']]} if grid and 'puzzle' in grid else {}
        sub = {key: value for key, value in story.items() if key not in ('scenes', 'puzzles')}
        sub.update(scenes=[part], puzzles=used, end_pad=0.0)
        yield scene['id'], sub, sub_words, last - first


def _same(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= CLOSE_S
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(map(_same, a, b))
    return a == b


def drawing_code():
    """A fingerprint of the engine's code, to warn that old clips may look out of date."""
    digest = hashlib.sha256()
    for path in sorted(Path(__file__).parent.glob('*.py')):
        if path.name != 'scenes.py':
            digest.update(path.read_bytes())
    return digest.hexdigest()


def _plan(sub, words, frames):
    dr.validate(sub, words)
    plan = dr.plan(sub, words, total=frames / sub.get('fps', dr.FPS))
    plan['words'] = words
    plan['story'] = {key: value for key, value in sub.items() if key != 'scenes'}
    return plan


def _render(job):
    project, name, sub, words, frames = job
    trainprops.load_sprites(os.path.join(project, 'sprites'))
    plan = _plan(sub, words, frames)
    runtime = render.Runtime(project, plan)
    out = os.path.join(project, 'scenes', name + '.mp4')
    command = [render.ffmpeg_exe(), '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba',
               '-s', '%dx%d' % (render.W, render.H), '-r', str(plan['fps']), '-i', '-', '-c:v', 'libx264',
               '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', '-threads', '1', out + '.part.mp4']
    encoder = subprocess.Popen(command, stdin=subprocess.PIPE)
    info = skia.ImageInfo.Make(render.W, render.H, skia.kRGBA_8888_ColorType, skia.kPremul_AlphaType)
    pixels = bytearray(render.W * render.H * 4)
    for frame in range(frames):
        runtime.frame(frame).readPixels(info, pixels, render.W * 4, 0, 0)
        encoder.stdin.write(pixels)
    encoder.stdin.close()
    if encoder.wait() != 0:
        raise RuntimeError('ffmpeg failed on scene %s' % name)
    os.replace(out + '.part.mp4', out)
    Path(project, 'scenes', name + '.json').write_text(
        json.dumps({'story': sub, 'words': words, 'frames': frames, 'code': drawing_code()}), encoding='utf-8')
    return name, frames


def main(argv=None):
    parser = argparse.ArgumentParser(prog='toon2d.scenes')
    parser.add_argument('project')
    parser.add_argument('--only', default='', help='render these scene ids again, and keep every other clip')
    parser.add_argument('--all', action='store_true', help='render every scene again')
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--list', action='store_true', help='show what would render, then stop')
    args = parser.parse_args(argv)
    project = os.path.abspath(args.project)
    load = lambda name: json.loads(Path(project, name).read_text(encoding='utf-8'))
    story, words = load('storyboard.json'), load('words.json')
    os.makedirs(os.path.join(project, 'scenes'), exist_ok=True)
    scenes = list(scene_stories(story, words))
    only = {name for name in args.only.split(',') if name}
    unknown = only - {name for name, *_ in scenes}
    if unknown:
        raise SystemExit('unknown scene ids: %s' % ', '.join(sorted(unknown)))
    jobs, stale = [], []
    for name, sub, sub_words, frames in scenes:
        made = Path(project, 'scenes', name + '.json')
        old = json.loads(made.read_text(encoding='utf-8')) if made.is_file() else None
        current = (old is not None and Path(project, 'scenes', name + '.mp4').is_file()
                   and old['frames'] == frames and _same(old['story'], json.loads(json.dumps(sub)))
                   and _same(old['words'], sub_words))
        if args.all or name in only or not current:
            jobs.append((project, name, sub, sub_words, frames))
        elif old['code'] != drawing_code():
            stale.append(name)
    print('%d scenes, %d to render: %s' % (len(scenes), len(jobs), ' '.join(job[1] for job in jobs) or '-'))
    if stale:
        print('drawing code changed since these clips were made (use --only or --all): %s' % ' '.join(stale))
    if args.list:
        return 0
    if jobs:
        trainprops.load_sprites(os.path.join(project, 'sprites'))
        for _, _, sub, sub_words, frames in jobs:  # bake each set once, before the workers read the cache
            render.Runtime(project, _plan(sub, sub_words, frames)).shot(0)
        with mp.get_context('spawn').Pool(max(1, min(args.workers, os.cpu_count() or 1))) as pool:
            for name, frames in pool.imap_unordered(_render, jobs):
                print('rendered %s (%d frames)' % (name, frames), flush=True)
    listing = Path(project, 'scenes', 'list.txt')
    listing.write_text(''.join("file '%s.mp4'\n" % name for name, *_ in scenes), encoding='utf-8')
    duration = sum(scene[3] for scene in scenes) / story.get('fps', dr.FPS)
    mix = audio.build_mix(project, duration)
    out = os.path.join(project, 'final.mp4')
    # The extra level cut and limiter keep the encoded peaks under -1 dBTP.
    subprocess.run([render.ffmpeg_exe(), '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(listing),
                    '-i', mix, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                    '-af', 'volume=-1.5dB,alimiter=limit=0.7:level=disabled', '-c:a', 'aac', '-b:a', '192k',
                    '-t', '%.3f' % duration, '-movflags', '+faststart', out], check=True)
    print('stitched %s (%.1f s)' % (out, duration))
    return 0


if __name__ == '__main__':
    sys.exit(main())
