"""Checks on the files that wire other agent tools to the shared rules.

A project may delete the files of a tool it does not use; those checks are then skipped.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SKILLS = ("slice", "commit")


def read(name: str) -> str:
    """A file's text, from the project or from the unfilled template."""
    for candidate in (ROOT / name, ROOT / f"{name}.tmpl"):
        if candidate.is_file():
            return candidate.read_text(encoding="utf-8").replace("uv run --no-project --quiet python", "python")
    pytest.skip(f"{name} is not in this project")


def front_matter(text: str) -> dict[str, str]:
    lines = text.split("---\n")[1].splitlines()
    return dict(line.split(": ", 1) for line in lines if ": " in line and not line.startswith(" "))


@pytest.mark.parametrize("folder", [".agents", ".kiro"])
@pytest.mark.parametrize("skill", SKILLS)
def test_pointer_skills_match_the_claude_copy(folder, skill):
    pointer = read(f"{folder}/skills/{skill}/SKILL.md")
    source = front_matter(read(f".claude/skills/{skill}/SKILL.md"))
    for key in ("name", "description", "disable-model-invocation"):
        assert front_matter(pointer).get(key) == source.get(key), key
    assert f".claude/skills/{skill}/SKILL.md" in pointer


@pytest.mark.skipif(not (ROOT / "CLAUDE.md.tmpl").is_file(), reason="template check only")
def test_claude_imports_the_shared_instructions():
    assert read("CLAUDE.md").splitlines()[0] == "@AGENTS.md"


@pytest.mark.parametrize(
    "name",
    [".agents/hooks.json", ".kiro/hooks/guard.json", ".kilo/kilo.jsonc",
     ".opencode/opencode.jsonc"],
)
def test_configs_are_valid_json(name):
    assert isinstance(json.loads(read(name)), dict)


def test_antigravity_command_finds_the_guard_from_the_agents_folder():
    config = json.loads(read(".agents/hooks.json"))
    command = config["command-guard"]["PreToolUse"][0]["hooks"][0]["command"]
    result = subprocess.run(
        command,
        cwd=ROOT / ".agents",
        shell=True,
        input=b'{"toolCall": {"name": "run_command", "args": {"CommandLine": "git reset --hard"}}}',
        capture_output=True,
        env={**os.environ},
        timeout=60,
        check=False,
    )
    assert json.loads(result.stdout)["decision"] == "deny"
