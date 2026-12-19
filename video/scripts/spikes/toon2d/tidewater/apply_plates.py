"""Swap picture backgrounds into a Tidewater storyboard.

usage: apply_plates.py <project folder> <plates folder>

For every scene whose plate file exists in the folder, the scene uses that picture as its set. A
scene with no file keeps its painted set, so plates can be added one at a time. File names are the
ones in gemini_prompts.md.
"""
import json
import sys
from pathlib import Path

from PIL import Image

PLATE_FOR_SCENE = {
    "open": "bakery_counter.png",
    "clue1": "bakery_counter.png",
    "lineup": "bakery_counter.png",
    "suspects": "bakery_kitchen.png",
    "clue2": "bakery_kitchen.png",
    "vote": "bakery_kitchen.png",
    "clue3": "harbor_path_night.png",
    "reveal": "harbor_deck.png",
    "finale": "bakery_front.png",
}
# How far down each picture the actors' feet stand (0..1), read off the pictures.
FEET_AT = {
    "bakery_counter.png": 0.88,
    "bakery_kitchen.png": 0.84,
    "harbor_path_night.png": 0.86,
    "harbor_deck.png": 0.84,
    "bakery_front.png": 0.90,
}
FEET_WORLD_Y = 1650.0
PLATE_CENTRE_X = 640.0   # plate.py's default cx
PLATE_WORLD_W = 1700.0   # the pictures are 1344 px wide; a wider plate would only magnify them


def main(project: str, plates: str) -> None:
    board_path = Path(project) / "storyboard.json"
    board = json.loads(board_path.read_text(encoding="utf-8"))
    used, kept = [], []
    for scene in board["scenes"] if isinstance(board, dict) else board:
        name = PLATE_FOR_SCENE.get(scene["id"])
        image = Path(plates) / name if name else None
        if image and image.is_file():
            scene["set"] = "plate"
            scene["set_args"] = {"image": str(image.resolve()), "w": PLATE_WORLD_W,
                                 "floor": FEET_AT[name], "floor_y": FEET_WORLD_Y}
            # the camera stays inside the picture: its world rectangle, from the picture's aspect
            width, height = Image.open(image).size
            world_h = PLATE_WORLD_W * height / width
            top = FEET_WORLD_Y - FEET_AT[name] * world_h
            left = PLATE_CENTRE_X - PLATE_WORLD_W / 2
            scene["bounds"] = [left, top, left + PLATE_WORLD_W, top + world_h]
            # one floor: everyone stands on the picture's floor, and a far-plane extra is dropped
            scene["cast"] = [dict(c, y=FEET_WORLD_Y, z=0.97) for c in scene.get("cast", []) if c.get("z", 0.97) < 1.2]
            # Number frames were aimed at the painted set's props. A plate is framed on the cast.
            for key in scene.get("keys", []):
                if isinstance(key.get("frame"), list):
                    key["frame"] = "all"
            if isinstance(scene.get("frame"), list):
                scene["frame"] = "all"
            used.append(scene["id"])
        else:
            kept.append(scene["id"])
    board_path.write_text(json.dumps(board, indent=1), encoding="utf-8")
    print("plates:", ", ".join(used) or "none", "| painted sets kept:", ", ".join(kept) or "none")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
