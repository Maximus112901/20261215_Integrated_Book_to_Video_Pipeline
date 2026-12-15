"""A quiz episode as the owner approved it (ADR 0006). Built only by the spec parser."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RoundSpec:
    round_id: str
    round_type: str
    puzzle: int
    grid_id: str
    targets: tuple[str, ...]  # grid form, as in the pack
    lines: dict[str, str]


@dataclass(frozen=True)
class ActSpec:
    level: str
    bumper_line: str
    rounds: tuple[RoundSpec, ...]
    engagement_kind: str | None
    engagement_line: str | None


@dataclass(frozen=True)
class EpisodeSpec:
    book_slug: str
    episode_id: str
    profile: str
    audience: str
    style_id: str
    seed: int
    title: str
    hook: str
    acts: tuple[ActSpec, ...]

    def all_lines(self) -> list[str]:
        """Every piece of new text in the episode, for the repeated-line check."""
        lines = [self.hook]
        for act in self.acts:
            lines.append(act.bumper_line)
            if act.engagement_line:
                lines.append(act.engagement_line)
            lines.extend(line for round_ in act.rounds for line in round_.lines.values())
        return lines
