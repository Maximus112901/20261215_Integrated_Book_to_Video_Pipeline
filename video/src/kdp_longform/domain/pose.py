"""Variety of the detective between clue scenes: face, gesture, side, mirroring and crop."""

import random
from dataclasses import dataclass

EXPRESSIONS = ("neutral", "side-eye", "gasp", "smug")
SIDES = ("left", "right")
CROPS = ("full", "close")


@dataclass(frozen=True)
class Pose:
    expression: str
    side: str
    mirrored: bool
    crop: str
    gesture: str = "stand"  # a pose of the pack's rig, from the spec

    @property
    def label(self) -> str:
        """The name that goes in the release log. It holds the position too."""
        flip = "mirrored" if self.mirrored else "front"
        move = "" if self.gesture == "stand" else f"-{self.gesture}"
        return f"{self.expression}{move}-{self.crop}-{flip}@{self.side}"


def pose_sequence(expressions: list[str], seed: int) -> tuple[Pose, ...]:
    """One pose per scene. The side alternates, so no two scenes in a row can be the same."""
    chance = random.Random(f"{seed}-poses")
    first_side = chance.randrange(len(SIDES))
    poses = []
    for index, expression in enumerate(expressions):
        poses.append(
            Pose(
                expression,
                SIDES[(first_side + index) % len(SIDES)],
                mirrored=chance.random() < 0.5,
                crop=CROPS[chance.randrange(len(CROPS))],
            )
        )
    return tuple(poses)


def motif_puzzles(count: int, seed: int) -> tuple[int, ...]:
    """The two video puzzle numbers whose clue scene shows the recurring character. The choice
    uses only the seed, so it can never point at the culprit."""
    numbers = random.Random(f"{seed}-motif").sample(range(1, count + 1), min(2, count))
    return tuple(sorted(numbers))
