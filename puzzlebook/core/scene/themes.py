"""Which props a story theme adds to the generic case-file set.

The theme is the story pack's family, the id before ".v" (cruise.v1 and cruise.v2 are both
"cruise"). The mapping lives here, not in the pack: a pack file is never edited once a book uses it
(ADR 0019), but a book may need new art. A new theme is one module like `cruise.py` plus one line
below; a family with no entry simply gets the generic props.
"""

from random import Random

from puzzlebook.core.scene.cruise import CRUISE_PROPS
from puzzlebook.core.scene.props import GENERIC_PROPS, Prop
from puzzlebook.core.seeds import decor_seed

THEME_PROPS: dict[str, tuple[Prop, ...]] = {"cruise": CRUISE_PROPS}

THEME_WEIGHT = 2  # theme props are drawn this many times as often as a generic one


def theme_family(pack_id: str | None) -> str | None:
    """'cruise.v2' -> 'cruise'; None when the book has no story pack."""
    if not pack_id:
        return None
    return pack_id.split(".v", 1)[0]


def port_motif(theme: str | None, book_seed: int, mystery_number: int) -> Prop | None:
    """The one theme prop a mystery's puzzle pages share, so each port has its own recurring
    picture. Standalone props only: a base or topper belongs in a pile. None if there are none."""
    spots = [prop for prop in THEME_PROPS.get(theme or "", ()) if prop.role == "spot"]
    if not spots:
        return None
    return Random(decor_seed(book_seed, mystery_number, "port")).choice(spots)


def props_for(theme: str | None) -> tuple[Prop, ...]:
    """The pool a page draws from: generic props once, theme props THEME_WEIGHT times."""
    return GENERIC_PROPS + THEME_PROPS.get(theme or "", ()) * THEME_WEIGHT
