"""Sign the likeness record of staged case scenes as Claude (ADR 0030).

Run it only after the fixed check in the interior-art skill, and only for scenes that passed.
--compared-with names what was compared and what the web search showed. It signs `claude`, never
`owner`, and it refuses an entry that already has a record. A character master and a composition
cover take the owner's record only, and this script cannot reach them.

  uv run python .claude/skills/interior-art/scripts/sign_scene.py
      --folder previews/<slug>/case-candidates --compared-with "<the check>" 1
"""

import argparse
import re
import sys
import tomllib
from datetime import date

from scratch import REPO, writable

sys.path.insert(0, str(REPO / "tools" / "image_art"))

from job_records import LIKENESS_FORM, SCENE_LIKENESS_FORM, TRIAL_MARK, quoted  # noqa: E402
from stage_art import ASSET_START  # noqa: E402

from puzzlebook.design.design_folder import (  # noqa: E402
    LICENCES_FILE,
    SCENE,
    AssetEntry,
    check_parts,
)


def likeness_record(compared_with: str) -> str:
    return (
        "[asset.likeness]\n"
        f"checked_on = {date.today().isoformat()}\n"
        'checked_by = "claude"\n'
        f"compared_with = {quoted(compared_with)}\n"
        'result = "unlike"\n'
    )


def signed_licences(text: str, files: list[str], compared_with: str) -> tuple[str, list[AssetEntry]]:
    """The licence file with a record added to each named scene, and the signed entries."""
    pieces = ASSET_START.split(text)
    waiting = set(files)
    signed = []
    for i, block in enumerate(pieces):
        if not ASSET_START.match(block):  # the comments above the first entry
            continue
        entry = tomllib.loads(block)["asset"][0]
        name = entry.get("file")
        if name not in waiting:
            continue
        if "likeness" in entry:
            raise ValueError(f"{name} already has a likeness record; it is not overwritten")
        if not any(part.get("scope") == SCENE for part in entry.get("part", [])):
            raise ValueError(f"{name} holds no part of scope {SCENE!r}")
        if TRIAL_MARK in entry.get("source", ""):
            raise ValueError(f"{name} is a trial from unsigned rigs; it is never signed")
        body = block.replace(SCENE_LIKENESS_FORM, "").replace(LIKENESS_FORM, "")
        pieces[i] = body.rstrip("\n") + "\n\n" + likeness_record(compared_with) + "\n"
        signed.append(AssetEntry.model_validate(tomllib.loads(pieces[i])["asset"][0]))
        waiting.remove(name)
    if waiting:
        raise ValueError(f"No entry for {', '.join(sorted(waiting))}; stage the scene first")
    return "".join(pieces).rstrip("\n") + "\n", signed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("scenes", nargs="+", help="mystery numbers")
    parser.add_argument("--folder", required=True, help="the candidates folder with LICENCES.toml")
    parser.add_argument("--compared-with", required=True, help="what was compared and searched")
    arguments = parser.parse_args()
    for number in arguments.scenes:
        if not re.fullmatch(r"[1-9][0-9]*", number):
            parser.error(f"Give mystery numbers; only scene-<n>.svg can be signed, not {number!r}")

    folder = writable(arguments.folder)
    files = [f"scene-{number}.svg" for number in dict.fromkeys(arguments.scenes)]
    missing = [name for name in (LICENCES_FILE, *files) if not (folder / name).is_file()]
    if missing:
        sys.exit(f"Missing in {folder}: {', '.join(missing)}")
    licences = folder / LICENCES_FILE
    text, signed = signed_licences(
        licences.read_text(encoding="utf-8"), files, arguments.compared_with
    )
    # Every entry passes the build's gate before the file is written.
    for entry in signed:
        check_parts(folder, entry)
    licences.write_text(text, encoding="utf-8", newline="\n")
    for entry in signed:
        print(f"Signed: {entry.licence_line()}")


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:  # DesignError, a bad record or bad TOML
        sys.exit(f"Error: {error}")
