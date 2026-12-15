"""KDP AI-disclosure answers worked out from provenance, never from memory (ADR-4, FR-61)."""

from dataclasses import dataclass, field

from sqlmodel import Session

from puzzlebook.compliance.provenance import FirstDraft, first_drafts

CATEGORIES = ("text", "images", "translations")
# Only these first drafts are known not to be AI-generated. Anything else, including a missing
# event or an unknown source, counts as AI: when unsure, the answer is "yes".
NOT_AI = {"human", "algorithm", "stock"}


@dataclass(frozen=True)
class Answer:
    ai_generated: bool
    evidence: list[str] = field(default_factory=list)  # the items whose first draft was AI


def derive(drafts: list[FirstDraft]) -> dict[str, Answer]:
    """Draft-one rule per category: a later human edit never turns a yes into a no."""
    unknown = {draft.category for draft in drafts} - set(CATEGORIES)
    if unknown:
        raise ValueError(f"Unknown disclosure categories: {sorted(unknown)}")
    answers = {}
    for category in CATEGORIES:
        evidence = [
            f"{draft.label} (first draft: {draft.source or 'no record'})"
            for draft in drafts
            if draft.category == category and draft.source not in NOT_AI
        ]
        answers[category] = Answer(bool(evidence), evidence)
    return answers


def book_disclosure(session: Session, book_id: int) -> dict[str, Answer]:
    return derive(first_drafts(session, book_id))


def render_disclosure(answers: dict[str, Answer]) -> str:
    lines = ["# AI-generated content disclosure", ""]
    for category, answer in answers.items():
        lines.append(f"- {category}: {'YES, AI-generated' if answer.ai_generated else 'No'}")
        lines += [f"  - {item}" for item in answer.evidence]
    return "\n".join(lines) + "\n"
