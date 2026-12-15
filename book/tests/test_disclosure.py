import pytest

from puzzlebook.compliance import FirstDraft, derive


def answers(*drafts):
    return {category: answer.ai_generated for category, answer in derive(list(drafts)).items()}


def test_llm_first_draft_means_yes_for_that_category_only():
    result = answers(FirstDraft("text", "Fruit", "llm"), FirstDraft("text", "Herbs", "human"))
    assert result == {"text": True, "images": False, "translations": False}


def test_human_and_algorithm_drafts_mean_no():
    assert not any(
        answers(FirstDraft("text", "Fruit", "human"), FirstDraft("images", "x", "stock")).values()
    )


def test_no_items_means_no():
    assert not any(answers().values())


@pytest.mark.parametrize("source", [None, "mystery"])
def test_missing_or_unknown_source_counts_as_yes(source):
    assert answers(FirstDraft("text", "Fruit", source))["text"]


def test_evidence_names_the_items_behind_a_yes():
    answer = derive([FirstDraft("text", "Fruit", "llm"), FirstDraft("text", "Herbs", "human")])[
        "text"
    ]
    assert answer.evidence == ["Fruit (first draft: llm)"]


def test_unknown_category_is_an_error():
    with pytest.raises(ValueError, match="categories"):
        derive([FirstDraft("audio", "x", "human")])
