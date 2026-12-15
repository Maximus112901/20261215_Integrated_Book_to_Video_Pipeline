"""Words a cold open may never use (ADR 0023 keeps the ADR 0022 checks).

Pure rules only. The silhouette scene of ADR 0022 is gone (Run B); what stays is the word list
that both the spec parser and `release` must refuse, so the list lives in one place.
"""

from collections.abc import Sequence

from kdp_longform.domain.story import says_name

# Words that show harm. The cold open may imply a crime, never show or say it (ADR 0023).
VIOLENCE_WORDS = (
    "kill",
    "killed",
    "killing",
    "murder",
    "murdered",
    "stab",
    "stabbed",
    "shoot",
    "shot",
    "strangle",
    "strangled",
    "blood",
    "bloody",
    "bleed",
    "bleeding",
    "dead",
    "die",
    "died",
    "dying",
    "death",
    "corpse",
    "body",
    "weapon",
    "knife",
    "gun",
    "wound",
    "attack",
    "attacked",
    "victim",
)


def banned_words(
    texts: Sequence[str], words: Sequence[str], names: Sequence[str] = ()
) -> list[str]:
    """The `words` (whole words, any case) and `names` that the texts use, in that order."""
    return [word for word in (*words, *names) if any(says_name(text, word) for text in texts)]
