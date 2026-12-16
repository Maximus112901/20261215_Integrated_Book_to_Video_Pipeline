"""The style lint (docs/voice-style.md): narration that sounds written and not spoken. It reports
and never blocks. It reads only the words, so it cannot judge warmth or humour."""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from kdp_longform.domain.delivery_markers import plain_words

_LONG_FORMS = re.compile(
    r"\b(?:(?:it|that|there|here|what|who|he|she) is|(?:you|we|they) are|I am|"
    r"(?:I|you|we|they) (?:will|have(?!\s+to\b))|"
    r"(?:do|does|did|is|are|was|were|have|has|would|could|"
    r"should|will) not|cannot|let us)\b",
    re.IGNORECASE,
)
# "the rope, the lamp, and the key": three short items, each with or without an article.
_ITEM = r"(?:(?:the|a|an|my|your|his|her) )?[\w']+"
_THREE_PART_LIST = re.compile(rf"\b{_ITEM}, {_ITEM}, (?:and|or) {_ITEM}", re.IGNORECASE)
_SENTENCE_END = re.compile(r"(?<=[.!?…])\s+")


@dataclass(frozen=True)
class StyleRules:
    same_length_run: int
    length_spread: int
    min_length_words: int
    fillers: tuple[str, ...]
    max_filler_share: float
    exempt: tuple[str, ...]


def _opens_with_filler(line: str, fillers: tuple[str, ...]) -> bool:
    start = line.lower()
    return any(re.match(rf"{re.escape(word)}\b[,.]", start) for word in fillers)


def style_findings(lines: Sequence[str], rules: StyleRules) -> list[str]:
    """One sentence per finding, in the order the lines are given."""
    checked = []
    for line in lines:
        text = plain_words(line)
        for exempt in rules.exempt:
            text = text.replace(exempt, "")
        text = text.strip()
        if text and not text.startswith("TODO:"):
            checked.append(text)
    findings = []
    sentences = []
    for text in checked:
        long_form = _LONG_FORMS.search(text)
        if long_form:
            findings.append(f"no contraction, {long_form.group(0)!r}: {text!r}")
        if _THREE_PART_LIST.search(text):
            findings.append(f"a three-part list: {text!r}")
        sentences += [part for part in _SENTENCE_END.split(text) if part]
    findings += _same_length(sentences, rules)
    for before, after in zip(checked, checked[1:], strict=False):
        if before.split()[0].lower() == after.split()[0].lower():
            findings.append(f"two lines in a row open with {after.split()[0]!r}: {after!r}")
    opened = [_opens_with_filler(text, rules.fillers) for text in checked]
    used = sum(opened)
    if checked and used > rules.max_filler_share * len(checked):
        findings.append(f"{used} of {len(checked)} lines open with a filler, too many")
    for i in range(1, len(checked)):
        if opened[i] and opened[i - 1]:
            findings.append(f"two lines in a row open with a filler: {checked[i]!r}")
    return findings


def _same_length(sentences: list[str], rules: StyleRules) -> list[str]:
    findings, run = [], []
    for sentence in sentences:
        words = len(sentence.split())
        counts = [len(item.split()) for item in run] + [words]
        fits = words >= rules.min_length_words and max(counts) - min(counts) <= rules.length_spread
        if fits:
            run.append(sentence)
        else:
            run = [sentence] if words >= rules.min_length_words else []
        if len(run) == rules.same_length_run:  # reported once per run
            findings.append(
                f"{rules.same_length_run} sentences in a row of about {words} words: {run[0]!r} ..."
            )
    return findings
