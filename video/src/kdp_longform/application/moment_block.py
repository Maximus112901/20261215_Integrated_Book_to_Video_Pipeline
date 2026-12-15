"""Read the spec's `moments` block (ADR 0011). Untrusted input: unknown keys are refused.

A moment names no fact outside the pack: its props are items of the case's mystery, and its
actors take poses and faces only from the pack's detective.
"""

import re

from pack_contract.book import Book
from pack_contract.errors import PackError
from pack_contract.story import Mystery
from pack_contract.strict_json import ObjectReader

from kdp_longform.application.episode_spec import ID_PATTERN
from kdp_longform.domain.moment import (
    ACTOR_KINDS,
    ANGLES,
    BEATS,
    CAMERA_PATHS,
    EFFECTS,
    FACINGS,
    TRANSITIONS,
    Actor,
    EffectUse,
    Keyframe,
    Moment,
    MomentRules,
    Shot,
)

BLOCK = "moments"
MAX_MOMENTS = 6
MAX_ACTORS = 4
PLATE_PATTERN = re.compile(r"^[a-z0-9]+(?:_[a-z0-9]+)*-(?:" + "|".join(ANGLES) + ")$")
LINE_KEY = re.compile(r"^[a-z][a-z_]*$")


def read_moments(
    reader: ObjectReader, book: Book, mystery: Mystery, rules: MomentRules
) -> tuple[Moment, ...]:
    if not reader.has(BLOCK):
        return ()
    items = reader.objects(BLOCK)
    if not 1 <= len(items) <= MAX_MOMENTS:
        raise PackError(f"$.{BLOCK}", f"has {len(items)} moments, not 1 to {MAX_MOMENTS}")
    moments = [_read_moment(item, book, mystery, rules) for item in items]
    ids = [moment.moment_id for moment in moments]
    if len(set(ids)) != len(ids):
        raise PackError(f"$.{BLOCK}", "two moments share an id")
    return tuple(moments)


def _read_moment(item: ObjectReader, book: Book, mystery: Mystery, rules: MomentRules) -> Moment:
    moment_id = item.text("id", pattern=ID_PATTERN)
    beat = item.choice("beat", BEATS)
    shot_items = item.objects("shots")
    if not 1 <= len(shot_items) <= rules.max_shots:
        raise PackError(
            f"{item.path}.shots", f"has {len(shot_items)} shots, not 1 to {rules.max_shots}"
        )
    shots = tuple(_read_shot(shot, rules) for shot in shot_items)
    for shot, later in zip(shots, shots[1:], strict=False):
        if shot.plate == later.plate and shot.camera == later.camera:
            raise PackError(f"{item.path}.shots", "two shots in a row repeat plate and camera")
    if shots[-1].transition != "cut":
        raise PackError(f"{item.path}.shots", "the last shot's transition is cut")
    total = sum(shot.seconds for shot in shots)
    if not rules.min_moment_s <= total <= rules.max_moment_s:
        raise PackError(
            f"{item.path}.shots",
            f"last {total:.1f} s, not {rules.min_moment_s:g} to {rules.max_moment_s:g} s",
        )
    detective = book.detective
    faces = tuple(face.name for face in detective.expressions) if detective else ()
    poses = tuple(pose.name for pose in detective.poses) if detective else ()
    actors = tuple(
        _read_actor(actor, faces, poses, total) for actor in item.optional_objects("actors")
    )
    if len(actors) > MAX_ACTORS:
        raise PackError(f"{item.path}.actors", f"has more than {MAX_ACTORS} actors")
    props = tuple(item.texts("props")) if item.has("props") else ()
    items = {name.casefold() for name in mystery.items}
    for prop in props:
        if prop.casefold() not in items:
            raise PackError(f"{item.path}.props", f"{prop!r} is not an item of this mystery")
    effects = tuple(_read_effect(effect, rules) for effect in item.optional_objects("effects"))
    loop = item.boolean("loop") if item.has("loop") else False
    if loop and len(shots) != 1:
        # A loop returns to its first frame. Only a single shot can promise that.
        raise PackError(f"{item.path}.loop", "a loop moment has exactly one shot")
    lines = tuple(item.texts("narration_lines")) if item.has("narration_lines") else ()
    for key in lines:
        if not LINE_KEY.match(key):
            raise PackError(f"{item.path}.narration_lines", f"{key!r} is not a line key")
    item.finish()
    return Moment(moment_id, beat, shots, actors, props, effects, loop, lines)


def _read_shot(shot: ObjectReader, rules: MomentRules) -> Shot:
    plate = shot.text("plate")
    if not PLATE_PATTERN.match(plate):
        raise PackError(f"{shot.path}.plate", f"{plate!r} is not <room>-<angle>, angle in {ANGLES}")
    camera = shot.choice("camera", CAMERA_PATHS)
    seconds = shot.number("seconds", minimum=rules.min_shot_s, maximum=rules.max_moment_s)
    transition = shot.choice("transition", TRANSITIONS)
    shot.finish()
    return Shot(plate, camera, seconds, transition)


def _read_actor(
    actor: ObjectReader, faces: tuple[str, ...], poses: tuple[str, ...], total: float
) -> Actor:
    kind = actor.choice("kind", ACTOR_KINDS)
    facing = actor.choice("facing", FACINGS)
    scale = actor.number("scale", minimum=0.3, maximum=2.0)
    frame_items = actor.objects("keyframes")
    if not 2 <= len(frame_items) <= 8:
        raise PackError(f"{actor.path}.keyframes", "has 2 to 8 keyframes")
    keyframes = []
    for frame in frame_items:
        at = frame.number("at", minimum=0.0, maximum=total)
        x = frame.number("x", minimum=0.0, maximum=1.0)
        y = frame.number("y", minimum=0.0, maximum=1.0)
        if kind == "detective":
            if not faces or not poses:
                raise PackError(frame.path, "the pack's detective has no poses and faces")
            pose, expression = frame.choice("pose", poses), frame.choice("expression", faces)
        else:
            pose = expression = "flat"
        frame.finish()
        if keyframes and at <= keyframes[-1].at:
            raise PackError(f"{frame.path}.at", "keyframes go forward in time")
        keyframes.append(Keyframe(at, x, y, pose, expression))
    actor.finish()
    return Actor(kind, facing, scale, tuple(keyframes))


def _read_effect(effect: ObjectReader, rules: MomentRules) -> EffectUse:
    name = effect.choice("name", EFFECTS)
    intensity = effect.number("intensity", minimum=rules.min_intensity, maximum=rules.max_intensity)
    effect.finish()
    return EffectUse(name, intensity)
