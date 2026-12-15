"""What one killer's POV cold open screen draws (ADR 0023, Run B).

The same plan, with another `mode`, is the opening (masked), the beat-7 still of the flash and
the board card, and the finale replay (unmasked, same beats and times). The planner names the
POV figure: only the replay and the owner's notes may receive it.
"""

from dataclasses import dataclass, replace

from kdp_longform.domain.cold_open_timeline import PlacedLine, SoundCue

MASKED, UNMASKED, FLASH = "masked", "unmasked", "flash"
REMEMBER_TITLE = "Remember this?"
COLD_OPEN_TYPE = "pov"  # the release log's cold_open_type for a killer's POV cold open (ADR 0023)


@dataclass(frozen=True)
class PovColdOpenPlan:
    mode: str  # MASKED, UNMASKED or FLASH
    kind: str  # the sheet's TYPE: "culprit" or "fake_out"
    pov_figure: str  # the hidden figure (the culprit, or the suspect of a fake-out)
    frame_target: str  # the innocent suspect blamed in beat 1
    location: str
    time: str
    lines: tuple[PlacedLine, ...]  # the typed thoughts, placed in their beats
    card: PlacedLine  # beat 0's location card
    cues: tuple[SoundCue, ...]  # every synthesized sound, in time order
    duration_s: float  # the whole cold open, title sting included
    detective_line: str  # Auburn's first line after the sting, spoken on the roadmap
    caption: str = ""  # fake-out only: why the figure looked guilty, over the replay's end
    shared_traits: tuple[str, ...] = ()  # traits a masked frame may show (the fact sheet's)
    fits: int = 0  # suspects indistinguishable from the figure in the parts a frame shows

    def as_mode(self, mode: str) -> "PovColdOpenPlan":
        return replace(self, mode=mode)
