"""Checks the script of an acts episode before it is accepted (ADR 0027).

It reads the lines as the planner says them, so order and timing are the video's own. It cannot
tell whether free text invents a detail: it checks the names a line may hold, not every claim.
The owner still reads the script.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from pack_contract.story import Mystery, says_name

from kdp_longform.application.release_qa import FAIL, PASS, WARN, Check
from kdp_longform.application.repetition_guard import normalize, spec_lines
from kdp_longform.application.shape_card import same_share, shape_card
from kdp_longform.domain.case_episode import CaseEpisodeSpec
from kdp_longform.domain.deduction import clearing_clue, latest_cleared
from kdp_longform.domain.delivery_markers import plain_words
from kdp_longform.domain.episode_plan import EpisodePlan

HUNCH_LABEL = "my hunch:"
_SENTENCE_END = re.compile(r"(?<=[.?!])\s+")
_RATE = re.compile(r"\bonly \d+\s?(%|percent)", re.IGNORECASE)
_WORD_CALL = re.compile(r"find [a-z' -]+\.", re.IGNORECASE)


@dataclass(frozen=True)
class ScriptRules:
    banned: tuple[str, ...]
    sign_off: str
    sentence_warn_words: int
    sentence_fail_words: int
    line_sentences: int
    reveal_line_sentences: int
    short_line_words: int
    short_lines_per_act: int
    hook_first_words: int
    stake_words: tuple[str, ...]
    promise_by_s: float
    beats_by_s: float
    board_by_s: float
    words_min: int
    words_max: int
    timer_min_s: int
    timer_max_s: int
    repeat_words: int
    same_sentences_max: int
    opener_words: int
    opener_run: int
    relay_hunch_puzzles: int
    same_card_share: float


def _sentences(line: str) -> list[str]:
    return [part for part in _SENTENCE_END.split(line.strip()) if part]


def _check(name: str, fails: Sequence[str], warns: Sequence[str] = ()) -> Check:
    if fails:
        return Check(name, FAIL, "; ".join(dict.fromkeys(fails)))
    if warns:
        return Check(name, WARN, "; ".join(dict.fromkeys(warns)))
    return Check(name, PASS, "ok")


def script_checks(
    spec: CaseEpisodeSpec,
    raw: dict,
    mystery: Mystery,
    plan: EpisodePlan,
    earlier: Sequence[tuple[str, dict]],
    rules: ScriptRules,
) -> list[Check]:
    """`earlier` holds (label, raw spec) of the videos before this one, newest last."""
    said = [plain_words(cue.text) for cue in plan.cues]
    return [
        _banned(said, spec, rules),
        _sentence_length(said, spec, rules),
        _short_lines(said, spec, rules),
        _openers(said, rules),
        _repeats(said, earlier, rules),
        _culprit(said, spec, mystery),
        _beat_names(spec, mystery),
        _hunch(said, spec, mystery, rules),
        _timed(spec, rules),
        *_hook(spec, plan, rules),
        _board_time(plan, rules),
        _shape(raw, earlier, rules),
        _slots(raw, earlier, rules),
    ]


def _banned(said: list[str], spec: CaseEpisodeSpec, rules: ScriptRules) -> Check:
    fails = []
    for line in said:
        fails += [f"{phrase!r} in {line!r}" for phrase in rules.banned if says_name(line, phrase)]
        if _RATE.search(line):
            fails.append(f"a guess rate in {line!r}")
    if plain_words(spec.outro_line) != rules.sign_off:
        fails.append(f"the sign-off must be {rules.sign_off!r}")
    return _check("Banned phrases and sign-off", fails)


def _sentence_length(said: list[str], spec: CaseEpisodeSpec, rules: ScriptRules) -> Check:
    deductions = {plain_words(line) for line in spec.acts.reveal}
    # The solution story is the pack's, retold whole, so only its sentences are measured.
    retold = {plain_words(line) for line in spec.retold.values()}
    fails, warns = [], []
    for line in said:
        sentences = _sentences(line)
        limit = rules.reveal_line_sentences if line in deductions else rules.line_sentences
        if len(sentences) > limit and line not in retold:
            warns.append(f"{len(sentences)} sentences in {line!r}")
        for sentence in sentences:
            count = len(sentence.split())
            if count > rules.sentence_fail_words:
                fails.append(f"{count} words: {sentence!r}")
            elif count > rules.sentence_warn_words:
                warns.append(f"{count} words: {sentence!r}")
    return _check("Sentence length", fails, warns)


def _short_lines(said: list[str], spec: CaseEpisodeSpec, rules: ScriptRules) -> Check:
    """An act ends where a board check starts."""
    starts = {plain_words(check.lines[0]) for check in spec.acts.checks}
    act, short, warns = 1, [], []
    for line in [*said, ""]:
        if line in starts or not line:
            if len(short) > rules.short_lines_per_act:
                warns.append(f"act {act} has {len(short)} very short lines: {short}")
            act, short = act + 1, []
        if line and len(line.split()) <= rules.short_line_words and not _WORD_CALL.fullmatch(line):
            short.append(line)
    return _check("Very short lines per act", (), warns)


def _openers(said: list[str], rules: ScriptRules) -> Check:
    fails, run = [], []
    for line in said:
        if _WORD_CALL.fullmatch(line):  # the fixed call repeats by design
            run = []
            continue
        first = normalize(line).split()[:1]
        run = [*run, line] if run and normalize(run[-1]).split()[:1] == first else [line]
        if len(run) == rules.opener_run:
            fails.append(f"{len(run)} lines in a row open with {' '.join(first)!r}: {run}")
    return _check("Line openers", fails)


def _spoken_sentences(lines: Sequence[str], rules: ScriptRules) -> list[str]:
    """Normalized sentences without the fixed sign-off."""
    sign_off = {normalize(part) for part in _sentences(rules.sign_off)}
    found = [normalize(part) for line in lines for part in _sentences(plain_words(line))]
    return [part for part in found if part not in sign_off]


def _repeats(said: list[str], earlier: Sequence[tuple[str, dict]], rules: ScriptRules) -> Check:
    mine = _spoken_sentences(said, rules)
    long = [part for part in mine if len(part.split()) >= rules.repeat_words]
    fails = [f"said twice: {part!r}" for part in sorted(set(long)) if long.count(part) > 1]
    # A word call ("Find brickwork.") is two words long and never counts as copied.
    own = {part for part in mine if len(part.split()) > 2}
    for label, raw in earlier[-2:]:
        shared = sorted(own & set(_spoken_sentences(spec_lines(raw), rules)))
        if len(shared) > rules.same_sentences_max:
            fails.append(f"{len(shared)} sentences copy {label}: {shared}")
    return _check("Repeated sentences", fails)


def _culprit(said: list[str], spec: CaseEpisodeSpec, mystery: Mystery) -> Check:
    """Before the reveal the culprit is named only in the suspect list, in the beat of a clue
    that names them, or in a labelled hunch."""
    culprit = mystery.solution.culprit
    allowed = {plain_words(line) for line in spec.acts.meet}
    for choice, clue in zip(spec.rounds, mystery.clues, strict=True):
        if any(culprit in fact[1:] for fact in clue.facts()):
            allowed |= {plain_words(line) for line in choice.evidence}
    first = plain_words(spec.acts.reveal[0])
    before = said[: said.index(first)] if first in said else said
    fails = [
        f"names the culprit: {line!r}"
        for line in before
        if says_name(line, culprit)
        and line not in allowed
        and not line.casefold().startswith(HUNCH_LABEL)
    ]
    return _check("Culprit before the reveal", fails)


def _beat_names(spec: CaseEpisodeSpec, mystery: Mystery) -> Check:
    """A beat names only what its book clue names, and names at least one of it, so the board
    never changes on something the viewer did not hear."""
    names = (*mystery.suspects, *mystery.places, *mystery.items)
    fails = []
    for choice, clue in zip(spec.rounds, mystery.clues, strict=True):
        stated = {name for fact in clue.facts() for name in fact[1:]}
        beat = " ".join(plain_words(line) for line in choice.evidence)
        named = {name for name in names if says_name(beat, name)}
        where = f"puzzle {choice.puzzle}"
        fails += [f"{where}: {name!r} is not in its clue" for name in sorted(named - stated)]
        if not named & stated:
            fails.append(f"{where}: the beat names nothing that its clue names")
    return _check("Beats match the book clues and the board", fails)


def _hunch(said: list[str], spec: CaseEpisodeSpec, mystery: Mystery, rules: ScriptRules) -> Check:
    """An innocent hunch must still be open at the act break, and should die as late as it can."""
    name = "Hunch survives"
    hunch = spec.hunch
    if hunch is None or hunch.suspect == mystery.solution.culprit:
        return _check(name, ())
    positions = [choice.puzzle for choice in spec.rounds]
    act_break = positions.index(hunch.after_puzzle)  # puzzles of the video, from 0
    cleared = clearing_clue(mystery, hunch.suspect)
    if cleared <= act_break:
        early = f"{hunch.suspect} is cleared by puzzle {cleared + 1}, before the hunch"
        return _check(name, [early])
    warns = []
    later = latest_cleared(mystery)
    if clearing_clue(mystery, later) > cleared:
        warns.append(f"{later} stays open longer than {hunch.suspect}")
    elif cleared < min(rules.relay_hunch_puzzles, len(mystery.clues)) and (
        sum(line.casefold().startswith(HUNCH_LABEL) for line in said) < 2
    ):
        warns.append(f"cleared at puzzle {cleared + 1}: add a second 'My hunch:' line at the turn")
    return _check(name, (), warns)


def _timed(spec: CaseEpisodeSpec, rules: ScriptRules) -> Check:
    """Words per puzzle, seconds per word, and silence during a timer."""
    fails = []
    for choice in spec.rounds:
        where = f"puzzle {choice.puzzle}"
        if not rules.words_min <= len(choice.spotlights) <= rules.words_max:
            fails.append(f"{where}: {len(choice.spotlights)} timed words")
        if not rules.timer_min_s <= choice.timer_s <= rules.timer_max_s:
            fails.append(f"{where}: {choice.timer_s} s per word")
        teases = 0
        for spotlight in choice.spotlights:
            call = plain_words(spotlight.lines.get("prompt", ""))
            if call.casefold() != f"find {spotlight.word}.".casefold():
                fails.append(f"{where}: the call for {spotlight.word} is {call!r}")
            teases += "hint" in spotlight.lines
        if teases > 1:
            fails.append(f"{where}: {teases} lines during its timers besides the calls")
    return _check("Timed words and silent timers", fails)


def _hook(spec: CaseEpisodeSpec, plan: EpisodePlan, rules: ScriptRules) -> list[Check]:
    first = plain_words(spec.acts.opening[0])
    count = len(first.split())
    long = []
    if count > rules.hook_first_words:
        long.append(f"{count} words, at most {rules.hook_first_words}: {first!r}")
    stake = []
    if "?" not in first and not any(says_name(first, word) for word in rules.stake_words):
        stake.append(f"no stake word and no question: {first!r}")

    starts = {plain_words(cue.text): cue.start_s for cue in plan.cues}
    beats = {
        "promise": spec.acts.promise,
        "proof and plan": spec.acts.contract[-1],
        "persona": spec.acts.persona,
    }
    late, soon = [], []
    for name, line in beats.items():
        at = starts.get(plain_words(line))
        if at is None or at > rules.beats_by_s:
            late.append(f"{name} is not said by {rules.beats_by_s:g} s")
        elif name != "proof and plan" and at > rules.promise_by_s:
            soon.append(f"{name} starts at {at:.0f} s, aim {rules.promise_by_s:g} s")
    return [
        _check("Hook first line", long),
        _check("Hook stake", (), stake),
        _check("Promise, proof, plan, persona", late, soon),
    ]


def _board_time(plan: EpisodePlan, rules: ScriptRules) -> Check:
    name = "Case board by 1:10"
    start = 0.0
    for segment in plan.segments:
        screen = segment.round_plan
        if getattr(screen, "kind", "") == "board":
            shown = start + screen.build_s
            late = [f"the names are all up at {shown:.0f} s"] if shown > rules.board_by_s else []
            return _check(name, late)
        start += segment.frames / plan.fps
    return _check(name, ["the video has no case board"])


def _shape(raw: dict, earlier: Sequence[tuple[str, dict]], rules: ScriptRules) -> Check:
    card = shape_card(raw)
    cards = [(label, shape_card(spec)) for label, spec in earlier]
    cards = [(label, other) for label, other in cards if other]
    fails = []
    if cards:
        label, previous = cards[-1]
        share = same_share(card, previous)
        if share > rules.same_card_share:
            fails.append(f"{share:.0%} of the shape card is the same as {label}")
    return _check("Shape card differs", fails)


def _slot_lines(raw: dict) -> dict[str, list[object]]:
    """The first line of each recurring slot."""
    rounds = raw.get("rounds", [])
    lines = [item.get("lines", {}) for item in rounds]
    return {
        "puzzle intro": [item["intro"] for item in lines if "intro" in item],
        "evidence opener": [item["evidence"][0] for item in rounds if item.get("evidence")],
        "bridge": [item["reveal"] for item in lines if "reveal" in item],
        "hint opener": [line for key, line in raw.get("lines", {}).items() if key == "hint_1"],
    }


def _slots(raw: dict, earlier: Sequence[tuple[str, dict]], rules: ScriptRules) -> Check:
    def opening(line: object) -> str:
        text = line["text"] if isinstance(line, dict) else str(line)
        return " ".join(normalize(text).split()[: rules.opener_words])

    mine = _slot_lines(raw)
    fails = []
    acts_episodes = [(label, spec) for label, spec in earlier if spec.get("structure") == "acts"]
    for label, other in acts_episodes[-2:]:
        for slot, lines in _slot_lines(other).items():
            used = {opening(line) for line in lines}
            fails += [
                f"the {slot} {opening(line)!r} is used in {label}"
                for line in mine[slot]
                if opening(line) in used
            ]
    return _check("Slot phrasings", fails)
