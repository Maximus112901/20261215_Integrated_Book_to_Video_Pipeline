"""From a story's characters to character specs: a prompt and a checked reply (ADR 0013, Phase 7).

The app makes no model call. `render_prompt` writes a prompt from the characters' own text (a name
and a line each, nothing personal); a person, or Claude Code, gets a reply from a model; and
`ingest_reply` checks it. A reply is untrusted input: it must be bare JSON, every spec must pass
`parse_spec`, and anything else is an error that is shown, never repaired. Specs are written only
with a provenance record that says who drafted them, and never over an existing file.
"""

import datetime
import json
import re
from dataclasses import dataclass
from pathlib import Path

from .spec import (
    FEATURES,
    HAIR_STYLES,
    OPTIONAL_PALETTE,
    OUTFITS,
    PALETTE_KEYS,
    PROPORTION_KEYS,
    Spec,
    SpecError,
    parse_spec,
)

ITEM_KEYS = {"name", "basis", "spec"}
MAX_TEXT = 400  # a character line longer than this is not a character line


class ReplyError(ValueError):
    """The reply is not a valid answer to the prompt."""


@dataclass(frozen=True)
class Character:
    name: str
    trait: str


def slug(name: str) -> str:
    """The spec id for a character name: lowercase ASCII words joined by hyphens."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def read_characters(story: dict) -> tuple[Character, ...]:
    """The characters of a story file: `suspects`, each with a `name` and a `trait`."""
    people = story.get("suspects")
    if not isinstance(people, list) or not people:
        raise ReplyError("the story needs a non-empty `suspects` list of {name, trait}")
    characters = []
    for person in people:
        if not isinstance(person, dict) or set(person) != {"name", "trait"}:
            raise ReplyError("each suspect needs exactly a `name` and a `trait`")
        name, trait = person["name"], person["trait"]
        if not (
            isinstance(name, str) and isinstance(trait, str) and name.strip() and trait.strip()
        ):
            raise ReplyError("a suspect's name and trait must be text")
        if len(trait) > MAX_TEXT or not slug(name):
            raise ReplyError(
                f"suspect {name!r}: a name with letters and a trait under {MAX_TEXT} characters"
            )
        characters.append(Character(name.strip(), trait.strip()))
    if len({slug(character.name) for character in characters}) != len(characters):
        raise ReplyError("two suspects have the same name")
    return tuple(characters)


_EXAMPLE = {
    "name": "Example Person",
    "basis": "an invented example, not a character",
    "spec": {
        "id": "example-person",
        "height_heads": 8.4,
        "shoulder_heads": 1.4,
        "hip_heads": 1.2,
        "hair_style": "short",
        "outfit": "jacket",
        "features": ["glasses"],
        "seed": 7,
        "palette": {
            "skin": "#f4d3b8",
            "skin_shade": "#dcb393",
            "hair": "#5a4a3a",
            "top": "#3a5a7a",
            "top_shade": "#2a4560",
            "shirt": "#f2e8d0",
            "bottom": "#2a2f45",
            "shoes": "#2a1810",
            "ink": "#1b1220",
        },
    },
}


def render_prompt(characters: tuple[Character, ...], setting: str | None = None) -> str:
    """The prompt for a model: the characters' own text and the spec rules, nothing else."""
    people = "\n".join(f"- {character.name}: {character.trait}" for character in characters)
    where = (
        f"\nSetting (for mood and period only): {setting.strip()[:MAX_TEXT]}\n" if setting else ""
    )
    return f"""You design cartoon characters for a video, one spec each, from the text below.

Characters:
{people}
{where}
Reply with ONE bare JSON array and nothing else: no prose, no code fence. One item per character,
in the same order, each exactly {{"name", "basis", "spec"}}:
- "name": the character's name, exactly as above.
- "basis": the words of the text that justify the design, quoted. Where the text says nothing about
  an attribute, write "not stated" and choose something plain. Do not invent a backstory.
- "spec": an object with exactly the keys below.

spec keys:
- "id": the name in lowercase ASCII, words joined by hyphens (e.g. "delia-trowbridge").
- "height_heads": 8.0 to 8.8 for an adult (5 to 9 allowed). "shoulder_heads": 1.2 to 1.6 (1 to 3).
  "hip_heads": 1.0 to 1.4 (0.6 to 2.5). Thinner people have lower numbers. Adults only.
- "hair_style": one of {sorted(HAIR_STYLES)}.
- "outfit": one of {sorted(OUTFITS)}. "coat" is a knee-length coat, "dress" a long skirt.
- "features": a list, any of {sorted(FEATURES)} (may be empty).
  "gloves" and "bag" each need a palette colour of the same name.
- "seed": an integer, any.
- "palette": an object of "#RRGGBB" colours with exactly the keys {sorted(PALETTE_KEYS)},
  plus any of {sorted(OPTIONAL_PALETTE)} that the features need ("frames" is the glasses colour).
  skin_shade is a darker skin; top is the main outfit colour, top_shade a darker one, shirt the
  collar or undershirt, bottom the trousers or the dress.
- optional "proportions": numbers 0.05 to 1 for any of {list(PROPORTION_KEYS)}. Leave it out
  unless the text says the body is unusual.

Rules: use only what the text supports; the characters are invented, so no real person, brand
or logo.
Pick colours that tell the characters apart from each other.

Example of one item (an invented example, not one of the characters):
{json.dumps(_EXAMPLE, indent=2)}
"""


@dataclass(frozen=True)
class Drafted:
    character: Character
    basis: str
    spec: Spec


def ingest_reply(text: str, characters: tuple[Character, ...]) -> list[Drafted]:
    """Check a reply. Every problem is raised as a ReplyError that names it; nothing is repaired."""
    stripped = text.strip()
    if stripped.startswith("```"):
        raise ReplyError(
            "the reply must be bare JSON, not a code fence; ask for the JSON array alone"
        )
    try:
        data = json.loads(stripped)
    except json.JSONDecodeError as error:
        raise ReplyError(f"the reply is not valid JSON: {error}") from error
    if not isinstance(data, list):
        raise ReplyError("the reply must be a JSON array with one item per character")
    expected = [character.name for character in characters]
    got = [item.get("name") if isinstance(item, dict) else None for item in data]
    if got != expected:
        raise ReplyError(f"the reply must hold the characters {expected} in order, got {got}")
    drafted = []
    for character, item in zip(characters, data, strict=True):
        if set(item) != ITEM_KEYS:
            raise ReplyError(
                f"{character.name}: keys must be {sorted(ITEM_KEYS)}, got {sorted(item)}"
            )
        basis = item["basis"]
        if not isinstance(basis, str) or not basis.strip():
            raise ReplyError(
                f"{character.name}: `basis` must quote the text that justifies the design"
            )
        spec_data = item["spec"]
        if not isinstance(spec_data, dict):
            raise ReplyError(f"{character.name}: `spec` must be an object")
        try:
            spec = parse_spec(spec_data)
        except SpecError as error:
            raise ReplyError(f"{character.name}: {error}") from error
        if spec.id != slug(character.name):
            raise ReplyError(
                f"{character.name}: spec id must be {slug(character.name)!r}, got {spec.id!r}"
            )
        drafted.append(Drafted(character, basis.strip(), spec))
    return drafted


def _toml_value(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return json.dumps(value)  # a JSON string is a valid TOML basic string
    return "[" + ", ".join(_toml_value(item) for item in value) + "]"


def spec_toml(drafted: Drafted) -> str:
    """The canonical TOML of a checked spec (written from the parsed Spec, not from the reply)."""
    spec = drafted.spec
    lines = [
        f"# Drafted from the line: {drafted.character.name}: {drafted.character.trait}".replace(
            "\n", " "
        ),
        f"id = {_toml_value(spec.id)}",
        f"height_heads = {_toml_value(spec.height_heads)}",
        f"shoulder_heads = {_toml_value(spec.shoulder_heads)}",
        f"hip_heads = {_toml_value(spec.hip_heads)}",
        f"hair_style = {_toml_value(spec.hair_style)}",
        f"outfit = {_toml_value(spec.outfit)}",
        f"features = {_toml_value(sorted(spec.features))}",
        f"seed = {_toml_value(spec.seed)}",
    ]
    if spec.proportions:
        lines += ["", "[proportions]"]
        lines += [f"{key} = {_toml_value(value)}" for key, value in spec.proportions.items()]
    lines += ["", "[palette]"]
    lines += [f"{key} = {_toml_value(value)}" for key, value in spec.palette.items()]
    return "\n".join(lines) + "\n"


def write_specs(
    drafted: list[Drafted],
    out_dir: Path,
    drafted_by: str,
    story_title: str,
    today: datetime.date | None = None,
) -> list[Path]:
    """Write each spec and a provenance record beside it. Refuses to overwrite either file, and
    refuses before writing any, so a run never leaves half a set."""
    if not drafted_by.strip():
        raise ReplyError(
            "say who drafted the reply (e.g. 'Claude Code (<model id>)' or 'pasted chatbot reply')"
        )
    today = today or datetime.date.today()
    out_dir.mkdir(parents=True, exist_ok=True)
    targets = [
        (out_dir / f"{item.spec.id}.toml", out_dir / f"{item.spec.id}.provenance.json")
        for item in drafted
    ]
    clashes = [str(path) for pair in targets for path in pair if path.exists()]
    if clashes:
        raise ReplyError(f"refusing to overwrite: {clashes}")
    for item, (spec_path, record_path) in zip(drafted, targets, strict=True):
        spec_path.write_text(spec_toml(item), encoding="utf-8")
        record = {
            "story": story_title,
            "character": item.character.name,
            "trait": item.character.trait,
            "basis": item.basis,
            "drafted_by": drafted_by.strip(),
            "ingested_on": today.isoformat(),
            "note": "AI-generated design: disclose it as AI-generated. Not reviewed by the owner.",
        }
        record_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return [spec_path for spec_path, _ in targets]
