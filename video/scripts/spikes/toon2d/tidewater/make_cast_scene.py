"""Tidewater story -> a silent toon2d project with the figgen cast, feet on each set's floor.

Spike code (ADR 0029): not part of `kdp_longform`. Run from the repository root:

    FIGGEN_SPEC_DIRS=build/figgen/specs uv run --project video --with skia-python --with numpy \
        python video/scripts/spikes/toon2d/tidewater/make_cast_scene.py build/toon2d-cast/tidewater

Then, in `engine/`: `t2d.py silent PROJECT`, `plan PROJECT`, `stills PROJECT`.

toon2d draws every archetype at one fixed body size and stands it on `y` (feet), scaled by `scale`.
A spec's height is therefore carried by `scale` (height_heads against the cast mean), and the floor by
`y`: each set has its own ground line, so the feet are put a little below it, nearer the lens as the
actor stands nearer the front.
"""

import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
SPEC_FOLDERS = [ROOT / "scripts" / "figgen" / "specs", ROOT / "build" / "figgen" / "specs"]
STORY = Path(__file__).with_name("story.json")

BASE_SCALE = 1.05
# set -> (ground_y of the set function, how far below it a front-row actor's feet stand)
FLOORS = {"shop_counter": (1300, 140), "kitchen": (1560, 90)}


def height_of(spec_id: str) -> float:
    for folder in SPEC_FOLDERS:
        path = folder / f"{spec_id}.toml"
        if path.exists():
            return float(tomllib.loads(path.read_text(encoding="utf-8"))["height_heads"])
    raise SystemExit(f"no spec {spec_id}.toml in {[str(f) for f in SPEC_FOLDERS]}")


def actor(
    role: str, spec_id: str, set_name: str, x: int, depth: float, mean: float, **fields
) -> dict:
    """`depth` 0 is the set's ground line, 1 the front row; scale follows the spec's height."""
    ground_y, front = FLOORS[set_name]
    scale = round(BASE_SCALE * height_of(spec_id) / mean * (0.92 + 0.08 * depth), 3)
    return {
        "id": role,
        "type": f"fg-{spec_id}",
        "scale": scale,
        "expr": "neutral",
        "pose": "stand",
        "x": x,
        "y": round(ground_y + front * depth),
        "z": 1.0,
        **fields,
    }


def main(out: Path) -> None:
    story = json.loads(STORY.read_text(encoding="utf-8"))
    lines = {item["id"]: item["text"] for item in story["narration"]}
    ids = ["auburn-curls-gen", "marla-penhallow", "oscar-fennick", "delia-trowbridge"]
    mean = sum(height_of(spec_id) for spec_id in ids) / len(ids)
    parts = [[lines[f"n0{i}"] for i in (1, 2, 3, 4)], [lines[f"n0{i}"] for i in (5, 6, 7, 8)]]
    counts = [len(" ".join(part).split()) for part in parts]
    out.mkdir(parents=True, exist_ok=True)
    (out / "script.txt").write_text(
        "\n".join(line for part in parts for line in part) + "\n", encoding="utf-8"
    )
    shop = [
        actor(
            "detective", "auburn-curls-gen", "shop_counter", 520, 0.6, mean, face=0.3, pose="point"
        )
    ]
    kitchen = [
        actor("detective", "auburn-curls-gen", "kitchen", 300, 1.0, mean, face=0.3),
        actor("marla", "marla-penhallow", "kitchen", 560, 0.5, mean, face=0.3, expr="scared"),
        actor(
            "oscar", "oscar-fennick", "kitchen", 800, 1.0, mean, face=-0.3, dir=-1, expr="laughing"
        ),
        actor(
            "delia", "delia-trowbridge", "kitchen", 1040, 0.5, mean, face=-0.3, dir=-1, expr="angry"
        ),
    ]
    board = {
        "title": "tidewater-cast",
        "fps": 30,
        "end_pad": 0.7,
        "lowercase": False,
        "scenes": [
            {
                "id": "open",
                "start_word": 0,
                "set": "shop_counter",
                "mood": "dawn",
                "cast": shop,
                "keys": [{"w": 0, "frame": "wide"}, {"w": 8, "frame": "detective"}],
                "acts": [{"w": 6, "who": "detective", "pose": "hips", "expr": "smug"}],
            },
            {
                "id": "suspects",
                "start_word": counts[0],
                "set": "kitchen",
                "mood": "interior",
                "cast": kitchen,
                "keys": [
                    {"w": 0, "frame": "wide"},
                    {"w": 9, "frame": "marla"},
                    {"w": 19, "frame": "oscar"},
                    {"w": 28, "frame": "delia"},
                ],
                "acts": [
                    {"w": 9, "who": "marla", "pose": "shrug", "expr": "scared", "talk": True},
                    {"w": 19, "who": "oscar", "pose": "wave", "expr": "happy", "talk": True},
                    {"w": 28, "who": "delia", "pose": "hips", "expr": "angry", "talk": True},
                ],
            },
        ],
    }
    (out / "storyboard.json").write_text(json.dumps(board, indent=1), encoding="utf-8")
    for scene in board["scenes"]:
        print(scene["id"], [(a["id"], a["scale"], a["y"]) for a in scene["cast"]])


if __name__ == "__main__":
    main(Path(sys.argv[1]))
