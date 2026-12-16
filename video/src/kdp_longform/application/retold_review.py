"""The file the owner reads before approving a first-person retelling (ADR 0014).

Each retold line sits beside the pack text it replaces. The machine check of the parser catches
only a dropped name, so this side-by-side read is the real gate for an added or changed fact.
"""

from pack_contract.book import Puzzle
from pack_contract.story import Mystery

from kdp_longform.application.case_spec import retold_sources
from kdp_longform.domain.case_episode import CaseEpisodeSpec


def review_text(spec: CaseEpisodeSpec, mystery: Mystery, puzzles: list[Puzzle]) -> str:
    """Markdown with one block per retold line, in the order the video says them."""
    sources = retold_sources(mystery, puzzles)
    blocks = [
        f"# Story review: {spec.episode_id}",
        "",
        "Read each retelling next to its pack text. The retelling may change the voice and the "
        "order of words. It may not add, remove or change a fact: names, objects, places, "
        "counts and who saw what. The screen shows the pack text. Only the narrator says the "
        "retelling.",
    ]
    for key, source in sources.items():
        if spec.acts is not None and key not in spec.retold:  # an acts video never says it
            continue
        if key not in spec.retold:
            blocks += [
                "",
                f"## {key}",
                "",
                f"Not retold. The narrator reads the pack text: {source}",
            ]
            continue
        blocks += ["", f"## {key}", "", f"- Pack: {source}", f"- Retold: {spec.retold[key]}"]
    return "\n".join(blocks) + "\n"
