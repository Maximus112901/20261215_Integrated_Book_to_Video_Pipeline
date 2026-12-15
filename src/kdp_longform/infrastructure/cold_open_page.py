"""Write the HyperFrames project of one killer's POV cold open (ADR 0023).

The template in `templates/cold_open/` is the same for every case. This module writes what
changes per case: `case.js` (times, text, colours, the puppet's frames, layer places), the art
files, and one variables file per render look (`masked`, `unmasked`, and the motion check's
`qa` render with no camera move). Every time comes from `domain/cold_open_timeline.py`.
"""

import json
import shutil
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from kdp_longform.domain.art import CharacterRig
from kdp_longform.domain.cold_open_puppet import void_box
from kdp_longform.domain.cold_open_timeline import (
    PlacedLine,
    door_shut_s,
    fist_s,
    grin_start_s,
    heartbeats,
    pov_beats,
    pov_length_s,
    snap_s,
    sting_start_s,
)
from kdp_longform.domain.settings import PovColdOpenSettings, StageSettings
from kdp_longform.infrastructure.cold_open_layers import (
    LOOKS,
    PosedLayer,
    head_shade_svg,
    hidden_indices,
    mouth_top,
    part_svg,
    posed_layer,
    puppet_frames,
)

TEMPLATE = Path(__file__).parent / "templates" / "cold_open"
GRAIN_PX = 256
# The rig parts of each foreground layer. Generic oblong for Beat 1; hair/hat/head-size
# never show. The oblong is a vertical ellipse sized from torso width; its centre x matches the
# posed head pivot x (alignment only). Its bottom overlaps the torso top.
SHOULDER_PARTS = ("torso", "arm_left", "arm_right")
HAND_LEFT = ("forearm_left", "hand_left_open")
HAND_RIGHT = ("forearm_right", "hand_right_open")
# Beat 4: the right hand grips the candle of REACTION_SHOCK. A rig with no fist keeps its open
# hand, because `figure_parts` drops a pick the rig does not have.
CANDLE_HANDS = ("hand_right_fist", "hand_right_open")
CANDLE_PICKS = {"hand_right": "hand_right_fist"}
MASKED, UNMASKED, QA = "masked", "unmasked", "qa"
RENDER_LOOKS = {MASKED: ("masked", "off"), UNMASKED: ("unmasked", "off"), QA: ("masked", "on")}


@dataclass(frozen=True)
class ColdOpenArt:
    pov: CharacterRig  # the hidden figure, from the pack
    target: CharacterRig  # FRAME_TARGET, seen walking away in beat 1
    room: Path  # the pack's case background PNG, 1920x1080
    thought_font: Path  # licensed fonts
    title_font: Path
    gsap: Path  # gsap.min.js of the pinned install
    accent: str  # the case palette's accent


def write_cold_open_project(
    project: Path,
    art: ColdOpenArt,
    lines: tuple[PlacedLine, ...],
    card: PlacedLine,
    settings: PovColdOpenSettings,
    stage: StageSettings,
) -> None:
    """Write the whole project folder. Its files depend only on the inputs, so a second write of
    the same case gives the same bytes and the same video."""
    assets = project / "assets"
    (assets / "parts").mkdir(parents=True, exist_ok=True)
    parts = art.pov.character.parts
    for name in ("index.html", "cold-open.js"):
        text = (TEMPLATE / name).read_text(encoding="utf-8")
        text = text.replace("{{DURATION}}", f"{pov_length_s(settings):g}")
        text = text.replace("{{PUPPET}}", _puppet_html(len(parts)))
        (project / name).write_text(text, encoding="utf-8")
    shutil.copyfile(art.gsap, project / "gsap.min.js")
    # Copy shared stage library
    shared_js = Path(__file__).parent / "templates" / "stage" / "shared.js"
    base_css = Path(__file__).parent / "templates" / "stage" / "base.css"
    if shared_js.exists():
        shutil.copyfile(shared_js, project / "shared.js")
    if base_css.exists():
        shutil.copyfile(base_css, project / "base.css")
    shutil.copyfile(art.room, assets / "room.png")
    shutil.copyfile(art.thought_font, assets / "thought.ttf")
    shutil.copyfile(art.title_font, assets / "title.ttf")
    _grain(assets / "grain.png", settings.seed)
    for look in LOOKS:
        folder = assets / "parts" / look
        folder.mkdir(exist_ok=True)
        for i, part in enumerate(parts):
            (folder / f"{i}.svg").write_text(part_svg(art.pov, part, look, art.accent), "utf-8")
    line_y = mouth_top(art.pov) - settings.mouth_margin
    (assets / "shade.svg").write_text(head_shade_svg(art.pov, line_y, 30.0), encoding="utf-8")
    layers = _layers(assets, art, settings)
    target = posed_layer(art.target, "stand", "colour", art.accent, lambda part: True)
    (assets / "target.svg").write_text(target.svg, encoding="utf-8")
    data = _case_data(art, lines, card, settings, stage, layers, target.height / target.width)
    (project / "case.js").write_text(
        "window.CASE = " + json.dumps(data, separators=(",", ":")) + ";\n", encoding="utf-8"
    )
    for name, (mode, still) in RENDER_LOOKS.items():
        (project / f"variables-{name}.json").write_text(
            json.dumps({"mode": mode, "qa": still}), encoding="utf-8"
        )


# (wrapper, holder, look): two rim copies behind, then the figure in one of its two looks.
HOLDERS = (
    ("rimLw", "rimL", "rim"),
    ("rimRw", "rimR", "rim"),
    ("mainDarkw", "mainDark", "dark"),
    ("mainColourw", "mainColour", "colour"),
)


def _puppet_html(count: int) -> str:
    """Static image tags, so the render loads every part before the first frame."""
    rows = []
    for wrapper, holder, look in HOLDERS:
        images = "".join(
            f'<img class="part" src="assets/parts/{look}/{i}.svg" alt="">' for i in range(count)
        )
        if look == "dark":
            images += '<img id="shade" src="assets/shade.svg" alt="">'
        rows.append(
            f'<div class="pupwrap" id="{wrapper}"><div class="pup" id="{holder}">{images}'
            "</div></div>"
        )
    return "\n".join(rows)


def _layers(assets: Path, art: ColdOpenArt, settings: PovColdOpenSettings) -> dict[str, dict]:
    """The foreground layers of beats 1, 2 and 4, in both looks. Places are in stage px.

    For the shoulder layer (Beat 1), a generic black oblong is added in both looks.
    Placement compensation preserves the torso pixel-for-pixel: the layer is re-anchored so that
    the torso bbox maps to the same stage rect as before the oblong was added.
    """
    layouts = {
        "shoulder": ("stand", SHOULDER_PARTS, 1500.0, (-430.0, 640.0)),
        "hands2": ("startled", (*HAND_LEFT, *HAND_RIGHT), 640.0, (None, 600.0)),
        "handL4": ("stand", HAND_LEFT, 520.0, (1400.0, 600.0)),
        "handR4": ("stand", ("forearm_right", *CANDLE_HANDS), 520.0, (220.0, 600.0)),
    }
    files = {"shoulder": "shoulder", "hands2": "hands2", "handL4": "hand_left4"}
    files["handR4"] = "hand_right4"
    places = {}
    for key, (pose, names, height, (x, y)) in layouts.items():
        picks = CANDLE_PICKS if key == "handR4" else None
        # Only the shoulder layer gets the generic black oblong (Beat 1).
        add_oblong = key == "shoulder"
        for look in ("dark", "colour"):
            layer = posed_layer(
                art.pov,
                pose,
                look,
                art.accent,
                lambda part, names=names: part.name in names,
                picks=picks,
                add_head_oblong=add_oblong,
                settings=settings if add_oblong else None,
            )
            suffix = "" if look == "dark" else "-colour"
            (assets / f"{files[key]}{suffix}.svg").write_text(layer.svg, encoding="utf-8")

        # Placement compensation for the shoulder layer: the oblong grows the layer bbox upward.
        # We keep the torso pixel-for-pixel by computing the reference bbox without the oblong
        # (B0) and with it (B1), then re-anchoring so the torso maps to the same stage rect.
        if key == "shoulder":
            # B0: reference bbox without the oblong (shoulder parts only, dark look)
            ref_layer = posed_layer(
                art.pov,
                pose,
                "dark",
                art.accent,
                lambda part, names=names: part.name in names,
                picks=picks,
                add_head_oblong=False,
            )
            # B1: layer with the oblong (dark look; both looks have same geometry)
            layer_with_oblong = posed_layer(
                art.pov,
                pose,
                "dark",
                art.accent,
                lambda part, names=names: part.name in names,
                picks=picks,
                add_head_oblong=True,
                settings=settings,
            )
            # Old rig->stage scale and top-left
            b0_w = ref_layer.width
            b0_h = ref_layer.height
            b0_left = ref_layer.left
            b0_top = ref_layer.top
            old_scale = height / b0_h
            old_x = round((1920 - height * b0_w / b0_h) / 2 if x is None else x, 2)
            old_y = y

            # New bbox with oblong
            b1_w = layer_with_oblong.width
            b1_h = layer_with_oblong.height
            b1_left = layer_with_oblong.left
            b1_top = layer_with_oblong.top

            # New stage placement: keep old rig->stage scale; shift by the bbox delta * scale
            new_x = old_x + (b1_left - b0_left) * old_scale
            new_y = old_y + (b1_top - b0_top) * old_scale
            new_w = round(b1_w * old_scale, 2)
            new_h = round(b1_h * old_scale, 2)
            places[key] = {
                "x": round(new_x, 2),
                "y": round(new_y, 2),
                "w": new_w,
                "h": new_h,
                "file": files[key],
            }
        else:
            width = height * layer.width / layer.height
            places[key] = {
                "x": round((1920 - width) / 2 if x is None else x, 2),
                "y": y,
                "w": round(width, 2),
                "h": height,
                "file": files[key],
            }
        if key == "handR4":
            places[key]["grip"] = _grip(art, layer, places[key])
    return places


def _grip(art: ColdOpenArt, layer: PosedLayer, place: dict) -> dict[str, float]:
    """The centre of the beat 4 hand in stage px: where the candle sits."""
    hand = posed_layer(
        art.pov,
        "stand",
        "dark",
        art.accent,
        lambda part: part.name in CANDLE_HANDS,
        picks=CANDLE_PICKS,
    )
    scale = place["h"] / layer.height
    return {
        "x": round(place["x"] + (hand.left + hand.width / 2 - layer.left) * scale, 1),
        "y": round(place["y"] + (hand.top + hand.height / 2 - layer.top) * scale, 1),
    }


def _case_data(
    art: ColdOpenArt,
    lines: tuple[PlacedLine, ...],
    card: PlacedLine,
    settings: PovColdOpenSettings,
    stage: StageSettings,
    layers: dict[str, dict],
    target_ratio: float,
) -> dict:
    rng = np.random.default_rng(settings.seed)
    beats = pov_beats(settings)
    fps = stage.fps
    viewbox = art.pov.character.viewbox
    box = void_box(viewbox, stage.width, stage.height, settings)
    scale = box.h / viewbox[3]
    first = round(beats[5].start_s * fps)
    count = round(beats[7].end_s * fps) - first + 1
    head = next(part for part in art.pov.character.parts if part.name == "head")
    b1, b2, b3, b4, b5 = beats[1], beats[2], beats[3], beats[4], beats[5]
    walk_s = door_shut_s(settings) - b1.start_s - 0.9

    def text_line(line: PlacedLine, end: float) -> dict:
        return {
            "text": line.text,
            "chars": [round(at, 4) for at in line.char_times()],
            "start": round(line.type_start_s, 4),
            "end": round(end, 4),
        }

    return {
        "fps": fps,
        "total": pov_length_s(settings),
        "beats": [[round(beat.start_s, 4), round(beat.end_s, 4)] for beat in beats],
        "card": text_line(card, card.hold_end_s),
        "lines": [text_line(line, beats[line.beat].end_s) for line in lines],
        "textBox": list(settings.text_box),
        "textPx": settings.text_px,
        "cardBox": list(settings.card_box),
        "titleBox": list(settings.title_box),
        "title": settings.title_card,
        "accent": art.accent,
        "heartbeats": list(heartbeats(settings)),
        "snap": round(snap_s(settings), 4),
        "snapZoom": settings.snap_zoom,
        "snapFrames": settings.snap_frames,
        "doorShut": round(door_shut_s(settings), 4),
        "fist": round(fist_s(settings), 4),
        "grinStart": round(grin_start_s(settings), 4),
        "cut": round(beats[7].end_s, 4),
        "sting": round(sting_start_s(settings), 4),
        "pushIn": settings.push_in,
        "dutch": settings.dutch_deg,
        "rimPx": settings.rim_px,
        "shake": [
            [round(float(value), 1) for value in rng.uniform(-1, 1, 2) * settings.shake_px]
            for _ in range(settings.shake_frames)
        ],
        "flicker": [
            [round(b1.start_s + i * 0.11, 3), round(float(rng.uniform(0.55, 1.0)), 2)]
            for i in range(int(b1.length_s / 0.11))
        ],
        "walk": {
            "from": 1090,
            "to": 905,
            "top": 650 - 205,
            "height": 205,
            "width": round(205 / target_ratio, 1),
            "duration": round(walk_s, 3),
            "bobs": [round(b1.start_s + 0.2 + i * 0.34, 3) for i in range(int(walk_s / 0.34))],
        },
        "breaths": [round(b1.start_s + i * 1.6, 3) for i in range(int(b1.length_s / 1.6))],
        "trembles2": [
            [round(snap_s(settings) + 0.25 + i * 0.05, 3), float(rng.choice((-6, -3, 3, 6)))]
            for i in range(int((b2.end_s - snap_s(settings) - 0.3) / 0.05))
        ],
        "dust3": _motes(rng, 46, (620, 1640), (560, 1060), b3.length_s),
        "dust4": _motes(rng, 36, (300, 1700), (240, 1040), b4.length_s),
        "smoke": [
            [round(b3.start_s + 0.4 + i * 0.45, 3), round(float(rng.uniform(-30, 30)), 1)]
            for i in range(int((b3.length_s - 0.6) / 0.45))
        ],
        "swings": [
            [round(b4.start_s + i * 1.1, 3), 7.0 if i % 2 == 0 else -7.0, 1.1]
            for i in range(int(b4.length_s / 1.1) + 1)
        ],
        "twitches": [
            [round(b4.start_s + at, 3), angle]
            for at, angle in ((0.9, 5.0), (1.6, -4.0), (2.7, 4.5), (3.5, -5.0))
        ],
        "glints": [round(b5.start_s + 0.9, 3), round(b5.start_s + 2.6, 3)],
        # REACTION_SHOCK: the candle shakes in the hand. Drawn after every other random value,
        # so adding it changed none of them.
        "candleTremble": [
            [round(b4.start_s + i * 0.06, 3), float(rng.choice((-4, -2, 2, 4)))]
            for i in range(int(b4.length_s / 0.06))
        ],
        "candleFlicker": [
            [round(b4.start_s + i * 0.09, 3), round(float(rng.uniform(0.7, 1.0)), 2)]
            for i in range(int(b4.length_s / 0.09))
        ],
        "layers": layers,
        "puppet": {
            "first": first,
            "parts": len(art.pov.character.parts),
            "hidden": hidden_indices(art.pov.character.parts),
            "box": {"x": round(box.x, 3), "y": round(box.y, 3)},
            "scale": round(scale, 6),
            "shade": {"x": -viewbox[2], "y": -viewbox[3]},
            "glint": {
                "x": round(box.x + (head.pivot[0] + 95) * scale, 1),
                "y": round(box.y + (head.pivot[1] + 40) * scale, 1),
            },
            "frames": puppet_frames(art.pov, settings, first, count, fps),
        },
    }


def _motes(rng, count: int, xs: tuple, ys: tuple, length_s: float) -> list[list[float]]:
    """Dust in the light: place, size, and a slow drift over the beat."""
    return [
        [
            round(float(rng.uniform(*xs)), 1),
            round(float(rng.uniform(*ys)), 1),
            round(float(rng.uniform(2.5, 6.5)), 1),
            round(float(rng.uniform(-40, 40)), 1),
            round(float(rng.uniform(-14, 22) * length_s), 1),
        ]
        for _ in range(count)
    ]


def _grain(path: Path, seed: int) -> None:
    noise = np.random.default_rng(seed).integers(0, 256, (GRAIN_PX, GRAIN_PX), dtype=np.uint8)
    Image.fromarray(noise, "L").save(path)
