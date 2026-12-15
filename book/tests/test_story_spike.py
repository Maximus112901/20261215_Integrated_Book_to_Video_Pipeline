"""Spike for ADR 0019 (story layer): each test pins one finding that the ADR rests on.

The prototype is in tests/story_spike.py. Nothing here tests product code."""

from random import Random

from tests import story_spike as spike
from tests.demo_words import word_lists

GRID_SIZE = 13  # the paused book's size


def _missing_word(words: list[str]) -> str:
    """A list word that is not a piece of another word, read forwards or backwards."""
    return next(
        word
        for word in words
        if not any(word in other or word[::-1] in other for other in words if other != word)
    )


def _clue_sentence(mystery: spike.Mystery, seed: int) -> str:
    rng = Random(seed)
    _, facts = spike.true_facts(mystery, rng)
    return spike.letters_only(spike.render_clue(rng.choice(facts)))


MYSTERY = spike.Mystery(spike.SUSPECTS[:5], spike.PLACES[:5], spike.ITEMS[:5])


def test_clue_fits_the_unused_cells_and_a_solver_reads_it_back():
    for index, words in enumerate(word_lists(20)):
        missing = _missing_word(words)
        grid_words = [word for word in words if word != missing]
        sentence = _clue_sentence(MYSTERY, index)
        built = spike.build_case_grid(grid_words, missing, sentence, GRID_SIZE, Random(index))
        assert built is not None
        assert spike.solver_reading(built.rows, built.placements, len(sentence)) == sentence
        assert not spike.contains_word(built.rows, missing)
        again = spike.build_case_grid(grid_words, missing, sentence, GRID_SIZE, Random(index))
        assert again is not None and again.rows == built.rows


def test_a_missing_word_inside_a_grid_word_can_never_be_hidden():
    # TRAIL sits inside TRAILMIX, so the grid always shows it: check-cases must refuse this pair.
    built = spike.build_case_grid(
        ["TRAILMIX", "CAMPFIRE", "LANTERN"], "TRAIL", "THECHEFWASINTHEGALLEY", 13, Random(1), 30
    )
    assert built is None


def test_a_decoy_word_corrupts_what_the_solver_reads():
    plain_wrong, decoy_wrong, decoy_built = 0, 0, 0
    for index, words in enumerate(word_lists(30)):
        missing = _missing_word(words)
        grid_words = [word for word in words if word != missing]
        sentence = _clue_sentence(MYSTERY, index)
        plain = spike.build_case_grid(grid_words, missing, sentence, GRID_SIZE, Random(index))
        decoyed = spike.build_case_grid(
            grid_words, missing, sentence, GRID_SIZE, Random(index), decoy="LIGHTHOUSE"
        )
        plain_wrong += spike.solver_reading(plain.rows, plain.placements, len(sentence)) != sentence
        if decoyed is not None:
            decoy_built += 1
            reading = spike.solver_reading(decoyed.rows, decoyed.placements, len(sentence))
            decoy_wrong += reading != sentence
    # The decoy's letters sit in cells the printed list does not cover, so the solver counts them
    # as leftover letters and the message comes out with the decoy mixed in.
    assert plain_wrong == 0
    assert decoy_wrong > decoy_built // 2


def test_a_random_box_per_puzzle_leaves_puzzles_with_no_letter_but_matching_does_not():
    phrase = spike.letters_only(
        "THE PURSER HID THE TROPHY IN THE GALLEY BEFORE THE STORM HIT THE PORT ONCE"
    )
    assert len(phrase) == 60
    mystery = spike.Mystery(spike.SUSPECTS[:6], spike.PLACES[:6], spike.ITEMS[:6])
    for seed in range(8):
        rng = Random(seed)
        clues = []
        while len(clues) < 60:
            _, facts = spike.true_facts(mystery, rng)
            clues += [spike.letters_only(spike.render_clue(fact)) for fact in rng.sample(facts, 10)]
        clues = clues[:60]
        assert spike.assign_boxes_by_permutation(phrase, clues, Random(seed)) > 0
        boxes = spike.assign_boxes_by_matching(phrase, clues, Random(seed))
        assert boxes is not None and sorted(boxes) == list(range(60))
        assert all(phrase[box] in clue for box, clue in zip(boxes, clues, strict=True))


def test_the_closed_grammar_reaches_one_answer_in_ten_clues_on_a_five_by_five_board():
    assert len(spike.solve(MYSTERY, [])) == 5 * 5 * 5  # no clues: every triple is still possible
    for seed in range(8):
        truth, facts = spike.true_facts(MYSTERY, Random(seed))
        chosen = spike.greedy_clue_set(MYSTERY, truth, facts)
        assert len(chosen) <= 10
        assert spike.solve(MYSTERY, chosen) == {truth}
        for fact in chosen:  # trimmed, so every clue is needed
            rest = [other for other in chosen if other is not fact]
            assert spike.solve(MYSTERY, rest) != {truth}


def test_clues_that_contradict_each_other_leave_no_answer():
    facts = [("at", "Purser", "Galley"), ("not_at", "Purser", "Galley")]
    assert spike.solve(MYSTERY, facts) == set()
