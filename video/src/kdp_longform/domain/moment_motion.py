"""How a moment moves on the HyperFrames page (ADR 0028). Pure functions of time.

`moment.py` says where an actor is. This module eases between its keyframes: a gesture flows from
the pose before, a walk bobs, the eyes blink, and a surprise is a reaction the page answers.
"""

import math
from dataclasses import dataclass

from kdp_longform.domain.moment import Actor, Keyframe

GESTURE_S = 0.5  # one pose flows into the next in this time
WALK_SHARE = 0.03  # a move of more than this share of the plate is a walk, not a shift
STEP_S = 0.38  # one step of a walk
BOB_PX = 16.0  # the head's rise on a step, in plate pixels
LEG_DEG = 9.0
BLINK_EVERY_S = 3.2
BLINK_S = 0.13
BREATHE_UNITS = 5.0  # viewbox units
BREATHE_S = 2.6
REACTION_FACES = ("surprised", "scared")


@dataclass(frozen=True)
class ActorFrame:
    x: float  # feet, as shares of the plate
    y: float
    from_pose: str
    pose: str
    blend: float  # 0 is `from_pose`, 1 is `pose`, a little above 1 overshoots
    expression: str
    blink: bool
    lift: float  # breathing, in viewbox units
    bob_px: float  # a walking step raises the figure
    legs: float  # degrees: one leg forward, the other back
    opacity: float


def ease_out_back(progress: float) -> float:
    """Past the goal by a tenth, then back: a gesture that lands."""
    overshoot = 1.4
    shifted = progress - 1
    return 1 + (overshoot + 1) * shifted**3 + overshoot * shifted**2


def _smooth(progress: float) -> float:
    return progress * progress * (3 - 2 * progress)


def reaction_at(actor: Actor) -> float | None:
    """The first time the actor turns surprised or scared, after its entrance."""
    for before, after in zip(actor.keyframes, actor.keyframes[1:], strict=False):
        if after.expression in REACTION_FACES and before.expression not in REACTION_FACES:
            return after.at
    return None


def _walks(before: Keyframe, after: Keyframe) -> bool:
    return abs(after.x - before.x) > WALK_SHARE


def actor_frame(actor: Actor, t: float) -> ActorFrame | None:
    """The actor at `t`. None before the first keyframe and after the last one."""
    frames = actor.keyframes
    if t < frames[0].at - 1e-9 or t > frames[-1].at + 1e-9:
        return None
    index = max(i for i, frame in enumerate(frames) if frame.at <= t + 1e-9)
    current = frames[index]
    previous = frames[index - 1] if index else current
    following = frames[min(index + 1, len(frames) - 1)]
    span = following.at - current.at
    share = 0.0 if span <= 0 else min(1.0, (t - current.at) / span)
    eased = _smooth(share)
    bob, legs = 0.0, 0.0
    if _walks(current, following) and 0 < share < 1:
        stride = math.sin(math.pi * (t - current.at) / STEP_S)
        bob, legs = BOB_PX * abs(stride), LEG_DEG * stride
    progress = min(1.0, max(0.0, (t - current.at) / GESTURE_S))
    changed = index > 0 and previous.pose != current.pose
    blend = ease_out_back(progress) if changed else 1.0
    since = (t + 1.1) % BLINK_EVERY_S  # the offset keeps the first frame open
    return ActorFrame(
        x=current.x + (following.x - current.x) * eased,
        y=current.y + (following.y - current.y) * eased,
        from_pose=previous.pose if changed else current.pose,
        pose=current.pose,
        blend=blend,
        expression=current.expression,
        blink=since < BLINK_S,
        lift=BREATHE_UNITS * math.sin(2 * math.pi * t / BREATHE_S),
        bob_px=bob,
        legs=legs,
        opacity=min(1.0, (t - frames[0].at) / 0.3 + 0.15),
    )
