"""Character specs from a story script, through a prompt and a checked reply (ADR 0013, Phase 7).

Run from the repository root:
    uv run python scripts/figgen_from_script.py prompt --story STORY.json
        prints the prompt (also --out FILE). Give it to a model, save the reply as JSON.
    uv run python scripts/figgen_from_script.py ingest --story STORY.json --reply REPLY.json \
        --drafted-by "Claude Code (<model id>)"
        checks the reply and writes specs plus provenance records to build/figgen/specs/
        (--out-dir to choose another folder; an existing file is never overwritten).
The story file is the one toon2d's test story uses: a `suspects` list of {name, trait}, an optional
`setting`, and a `title`. The app makes no model call.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from figgen.script_prompt import (  # noqa: E402
    ReplyError,
    ingest_reply,
    read_characters,
    render_prompt,
    write_specs,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("prompt", "ingest"):
        command = sub.add_parser(name)
        command.add_argument("--story", type=Path, required=True)
    sub.choices["prompt"].add_argument("--out", type=Path)
    ingest = sub.choices["ingest"]
    ingest.add_argument("--reply", type=Path, required=True)
    ingest.add_argument("--drafted-by", required=True, help="who or what wrote the reply")
    ingest.add_argument("--out-dir", type=Path, default=ROOT / "build" / "figgen" / "specs")
    args = parser.parse_args()
    try:
        story = json.loads(args.story.read_text(encoding="utf-8"))
        characters = read_characters(story)
        if args.command == "prompt":
            prompt = render_prompt(characters, story.get("setting"))
            if args.out:
                args.out.write_text(prompt, encoding="utf-8")
                print(f"prompt for {len(characters)} characters -> {args.out}")
            else:
                print(prompt)
            return 0
        drafted = ingest_reply(args.reply.read_text(encoding="utf-8"), characters)
        paths = write_specs(drafted, args.out_dir, args.drafted_by, str(story.get("title", "")))
    except (ReplyError, OSError, json.JSONDecodeError) as error:
        print(f"refused: {error}", file=sys.stderr)
        return 1
    for path in paths:
        print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
