"""What a masked frame of the cold open shows of the hidden figure (ADR 0023, decision 4).

A masked frame draws the figure near-black, lit only at its outline below the mouth, the mouth and
the hands. Darkness covers everything above the mouth line, and no frame shows the whole figure.
So each beat shows only some of the six silhouette parts. Every part that a masked frame shows
must be a trait that several suspects share, or the frame narrows the suspects.
"""

from kdp_longform.domain.cold_open_facts import SILHOUETTE_PARTS, ColdOpenFacts
from kdp_longform.domain.errors import PlanError

# Per beat, the silhouette parts that its masked frames show. Beat 3 has no figure. Beat 2 shows
# only the hands. Beat 4 rim-lights the sleeves, so their shape shows, and its shadow is too
# blurred to read. Height, hair, hat and a carried prop never show.
MASKED_SHOWS: dict[int, tuple[str, ...]] = {
    0: (),
    1: ("build",),  # the shoulder in the foreground
    2: (),
    3: (),
    4: ("clothing shape",),  # the rim-lit sleeves
    5: ("build", "clothing shape"),  # chest-up, below the mouth line
    6: ("build", "clothing shape"),
    7: ("build", "clothing shape"),
}
# The rig parts that never show in a masked frame, whatever the pose.
HIDDEN_PARTS = ("hair_back",)
HIDDEN_GROUPS = ("eyes", "brows")


def shown_parts() -> tuple[str, ...]:
    """Every silhouette part that some masked frame shows, in the factory's order."""
    shown = {part for parts in MASKED_SHOWS.values() for part in parts}
    return tuple(part for part in SILHOUETTE_PARTS if part in shown)


def unshared_traits(facts: ColdOpenFacts) -> tuple[str, ...]:
    """The POV figure's traits that a masked frame shows but `SHARED_TRAITS` does not list."""
    own = dict(zip(SILHOUETTE_PARTS, facts.silhouette(facts.pov_figure), strict=True))
    shared = facts.shared_parts()
    return tuple(f"{part}: {own[part]}" for part in shown_parts() if part not in shared)


def check_mask(facts: ColdOpenFacts) -> None:
    """Stop before any frame is drawn when a masked frame would show a trait of its own."""
    missing = unshared_traits(facts)
    if missing:
        raise PlanError(
            "a masked frame would show a trait that SHARED_TRAITS does not list, so it could "
            f"single out the figure: {'; '.join(missing)}"
        )
