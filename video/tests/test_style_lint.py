"""The style lint (docs/voice-style.md)."""

from pathlib import Path

import pytest

from kdp_longform.application.repetition_guard import normalize
from kdp_longform.application.style_lint import style_findings
from kdp_longform.infrastructure.config import ConfigError
from kdp_longform.infrastructure.style_files import load_style_rules

CONFIG = Path(__file__).resolve().parents[1] / "config" / "style.toml"
RULES = load_style_rules(CONFIG)


def test_spoken_lines_pass():
    lines = [
        "Well, here's the thing about that lamp.",
        "It's cold. Somebody left the deck door open all night and nobody noticed.",
        "Case closed. Mind how you go, detective.",
        "Stuck? All right, one more hint, and then I'm telling.",
        "Let's see what they have to tell us.",
        "Nobody moved.",
    ]
    assert style_findings(lines, RULES) == []


@pytest.mark.parametrize(
    ("lines", "found"),
    [
        (["We do not know yet."], "no contraction"),
        (["They searched the cabin, the deck, and the galley."], "three-part list"),
        (
            ["The lamp was never lit. The door was never shut. The cat was never fed."],
            "in a row of",
        ),
        (["Someone lied about the lamp.", "Someone else moved it."], "open with 'Someone'"),
        (["Well, look at that.", "Now, what's this then?"], "open with a filler"),
    ],
)
def test_each_rule_reports(lines, found):
    assert any(found in finding for finding in style_findings(lines, RULES))


def test_markers_and_placeholders_are_not_words():
    assert style_findings(["TODO: write what is not yet written."], RULES) == []
    assert normalize("Wait, {pause 300} the *lamp* was lit.") == "wait the lamp was lit"


def test_a_wrong_config_is_refused(tmp_path):
    path = tmp_path / "style.toml"
    path.write_text(
        CONFIG.read_text(encoding="utf-8").replace(
            "max_filler_share = 0.25", "max_filler_share = 2"
        ),
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="max_filler_share"):
        load_style_rules(path)
