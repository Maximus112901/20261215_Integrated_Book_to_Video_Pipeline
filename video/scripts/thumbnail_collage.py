"""Draw the case collage thumbnail of each Wintermere video. `release` does not use these drafts.

Run from `video/`: `uv run python scripts/thumbnail_collage.py`. No suspect may look guilty, so all
four wear the same kind of worried face.
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw

from kdp_longform import main as app
from kdp_longform.infrastructure.figure_composer import draw_figure
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.thumbnail_paint import padded, place, rgb, silhouette

SIZE = (1280, 720)
INK, WHITE, YELLOW, CREAM, GOLD = "#120818", "#ffffff", "#ffd60a", "#fff7e4", "#d6a53c"
# Case number: the large line, then the two small ones.
CASES = {
    1: ("WHO SPIKED IT?", "4 SUSPECTS", "SNOWED IN"),
    2: ("WHO TOOK IT?", "4 SUSPECTS", "SNOWED IN"),
    3: ("WHO DID IT?", "4 SUSPECTS", "NOT A NOTE"),
}
# Panel: polygon, ray colour, base colour, where the rays start, face centre x, face top, height.
PANELS = (
    ([(0, 0), (300, 0), (200, 360), (0, 360)], "#1b6f86", "#10485c", (110, 180), 125, 25, 800),
    ([(0, 360), (200, 360), (100, 720), (0, 720)], "#8a5a14", "#5e3b0a", (70, 540), 75, 360, 800),
    (
        [(860, 0), (1070, 0), (970, 720), (760, 720)],
        "#6a2a8c",
        "#45155f",
        (915, 300),
        915,
        60,
        1050,
    ),  # fmt: skip
    (
        [(1070, 0), (1280, 0), (1280, 720), (970, 720)],
        "#2c6b3f",
        "#174426",
        (1160, 330),
        1155,
        150,
        950,
    ),  # fmt: skip
)
MIDDLE = [(300, 0), (860, 0), (760, 720), (100, 720), (200, 360)]
ITEM_PLACES = (((322, 185), -8), ((268, 415), 6), ((775, 195), 8), ((762, 425), -6))


def shape(pen, points, fill, width=7):
    pen.polygon(points, fill=rgb(fill), outline=rgb(INK), width=width)


def block(pen, box, fill, radius=10, width=7):
    pen.rounded_rectangle(box, radius, fill=rgb(fill), outline=rgb(INK), width=width)


def stroke(pen, points, fill, width):
    pen.line(points, fill=rgb(INK), width=width + 12, joint="curve")
    pen.line(points, fill=rgb(fill), width=width, joint="curve")


def goblet(pen):
    shape(pen, [(42, 36), (158, 36), (142, 94), (100, 116), (58, 94)], GOLD, 7)
    block(pen, (90, 112, 110, 164), GOLD, 2, 5)
    block(pen, (60, 160, 140, 178), GOLD, 6, 5)
    pen.ellipse((42, 24, 158, 48), fill=rgb("#7a1030"), outline=rgb(INK), width=6)


def ladle(pen):
    stroke(pen, [(132, 30), (84, 132)], "#b9c2cc", 12)
    pen.chord((34, 92, 134, 178), 0, 180, fill=rgb("#b9c2cc"), outline=rgb(INK), width=7)


def tonic(pen):
    block(pen, (78, 28, 122, 60), "#8a5a14", 6)
    block(pen, (56, 52, 144, 176), "#2f8f6b", 18)
    block(pen, (68, 94, 132, 140), CREAM, 2, 5)


def spice_jar(pen):
    block(pen, (54, 36, 146, 74), GOLD, 8)
    block(pen, (46, 66, 154, 172), "#cfe8f0", 22)
    for x, y in ((74, 140), (100, 152), (126, 138), (88, 118), (116, 112)):
        pen.ellipse((x - 14, y - 9, x + 14, y + 9), fill=rgb("#a04a12"), outline=rgb(INK), width=3)


def key(pen):
    stroke(pen, [(84, 100), (170, 100)], GOLD, 16)
    stroke(pen, [(140, 104), (140, 132)], GOLD, 12)
    stroke(pen, [(166, 104), (166, 138)], GOLD, 12)
    pen.ellipse((30, 66, 98, 134), fill=rgb(GOLD), outline=rgb(INK), width=7)
    pen.ellipse((52, 88, 76, 112), fill=rgb(CREAM), outline=rgb(INK), width=5)


def hatbox(pen):
    block(pen, (48, 82, 152, 166), "#c4567a", 14)
    block(pen, (38, 58, 162, 90), "#8c2f55", 10)
    stroke(pen, [(64, 58), (100, 26), (136, 58)], GOLD, 7)


def ribbon(pen):
    shape(pen, [(94, 96), (40, 56), (32, 120)], "#c4122f")
    shape(pen, [(106, 96), (160, 56), (168, 120)], "#c4122f")
    shape(pen, [(90, 108), (54, 176), (82, 168), (104, 112)], "#c4122f", 5)
    shape(pen, [(110, 108), (146, 176), (118, 168), (96, 112)], "#c4122f", 5)
    pen.ellipse((82, 78, 118, 114), fill=rgb("#8f000b"), outline=rgb(INK), width=6)


def scissors(pen):
    stroke(pen, [(62, 34), (120, 128)], "#b9c2cc", 12)
    stroke(pen, [(138, 34), (80, 128)], "#b9c2cc", 12)
    for left in (44, 108):
        pen.ellipse((left, 122, left + 48, 170), outline=rgb(INK), width=20)
        pen.ellipse((left + 4, 126, left + 44, 166), outline=rgb("#7a1030"), width=10)


def lozenge(pen):
    pen.ellipse((38, 62, 162, 142), fill=rgb("#e8a02c"), outline=rgb(INK), width=8)
    pen.ellipse((60, 78, 110, 104), fill=rgb("#ffd98a"))


def sheet_music(pen):
    block(pen, (46, 24, 154, 176), CREAM, 4)
    for row in (58, 98, 138):
        for line in range(3):
            pen.line([(60, row + line * 8), (140, row + line * 8)], fill=rgb(INK), width=2)
    for x, y in ((78, 66), (112, 112), (92, 146)):
        pen.ellipse((x - 10, y - 7, x + 10, y + 7), fill=rgb(INK))
        pen.line([(x + 9, y), (x + 9, y - 34)], fill=rgb(INK), width=4)


def candle(pen):
    block(pen, (80, 76, 120, 166), CREAM, 6)
    block(pen, (52, 160, 148, 178), GOLD, 8, 5)
    shape(pen, [(100, 22), (120, 56), (100, 74), (80, 56)], "#ff9b21", 6)


def scarf(pen):
    block(pen, (40, 48, 160, 88), "#b3122b", 16)
    block(pen, (108, 70, 148, 166), "#b3122b", 6)
    block(pen, (60, 70, 96, 140), "#d8324a", 6)
    for row in (104, 134):
        pen.line([(112, row), (144, row)], fill=rgb(CREAM), width=8)
    for x in (114, 128, 142):
        pen.line([(x, 166), (x, 182)], fill=rgb(INK), width=5)


ICONS = {
    "Goblet": goblet, "Ladle": ladle, "Tonic": tonic, "Spice Jar": spice_jar,
    "Key": key, "Hatbox": hatbox, "Ribbon": ribbon, "Scissors": scissors,
    "Lozenge": lozenge, "Sheet Music": sheet_music, "Candle": candle, "Scarf": scarf,
}  # fmt: skip


def figure(rig, pose, expression, height):
    picture = draw_figure(rig, pose, expression, height)
    return picture.crop(picture.getbbox())


def sticker(picture, outline, white):
    picture = padded(picture, 40)
    result = silhouette(picture, outline + white, INK)
    result.alpha_composite(silhouette(picture, white, WHITE))
    result.alpha_composite(picture)
    return result


def put(canvas, picture, centre_x, top):
    place(canvas, picture, round(centre_x - picture.width / 2), round(top))


def words(canvas, fonts, text, centre, size, fill, angle, stroke_width=10):
    face = fonts.load("inter-display-black", size)
    width = round(ImageDraw.Draw(canvas).textlength(text, font=face))
    layer = Image.new("RGBA", (width + 80, size + 80))
    ImageDraw.Draw(layer).text(
        (layer.width / 2, layer.height / 2), text, font=face, fill=rgb(fill),
        anchor="mm", stroke_width=stroke_width, stroke_fill=rgb(INK),
    )  # fmt: skip
    layer = layer.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    place(canvas, layer, centre[0] - layer.width // 2, centre[1] - layer.height // 2)


def panel(canvas, polygon, ray_colour, base_colour, rays_at, inner):
    """One slanted panel: flat colour, burst lines, then what `inner` draws, clipped."""
    layer = Image.new("RGBA", SIZE, rgb(base_colour))
    pen = ImageDraw.Draw(layer)
    for step in range(0, 360, 16):
        points = [rays_at]
        for degrees in (step, step + 7):
            turn = math.radians(degrees)
            points.append((rays_at[0] + 1600 * math.cos(turn), rays_at[1] + 1600 * math.sin(turn)))
        pen.polygon(points, fill=rgb(ray_colour))
    inner(layer)
    mask = Image.new("L", SIZE, 0)
    ImageDraw.Draw(mask).polygon(polygon, fill=255)
    canvas.paste(layer, (0, 0), mask)
    ImageDraw.Draw(canvas).line(polygon + polygon[:1], fill=rgb(WHITE), width=12, joint="curve")


def snow(layer):
    pen = ImageDraw.Draw(layer)
    for i in range(70):
        x, y = (i * 263) % SIZE[0], (i * 157) % SIZE[1]
        radius = 2 + i % 4
        pen.ellipse((x - radius, y - radius, x + radius, y + radius), fill=(255, 255, 255, 210))


def item(canvas, draw, centre, angle):
    tile = Image.new("RGBA", (200, 200))
    ImageDraw.Draw(tile).ellipse((4, 4, 196, 196), fill=rgb(CREAM), outline=rgb(INK), width=9)
    draw(ImageDraw.Draw(tile))
    tile = tile.resize((150, 150), Image.Resampling.LANCZOS)
    tile = tile.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    place(canvas, tile, centre[0] - tile.width // 2, centre[1] - tile.height // 2)


def collage(mystery, rig, suspects, fonts) -> Image.Image:
    large, right, left = CASES[mystery.number]
    canvas = Image.new("RGBA", SIZE, rgb(INK))
    moods = ("surprised", "sad", "sad", "surprised")
    for name, mood, spec in zip(mystery.suspects, moods, PANELS, strict=True):
        polygon, ray_colour, base_colour, rays_at, centre_x, top, height = spec
        whole = figure(suspects[name], "stand", mood, height)
        bust = sticker(whole.crop((0, 0, whole.width, whole.height // 2)), 5, 5)
        panel(
            canvas, polygon, ray_colour, base_colour, rays_at,
            lambda layer, picture=bust, x=centre_x, y=top: put(layer, picture, x, y),
        )  # fmt: skip
    panel(canvas, MIDDLE, "#b3122b", "#7d0a1e", (520, 330), snow)
    put(canvas, sticker(figure(rig, "hands_on_hips", "happy", 1080), 9, 8), 570, 5)
    for name, (centre, angle) in zip(mystery.items, ITEM_PLACES, strict=True):
        item(canvas, ICONS[name], centre, angle)
    words(canvas, fonts, large, (640, 632), 118, YELLOW, 3, 14)
    words(canvas, fonts, right, (1090, 62), 54, WHITE, -5)
    words(canvas, fonts, left, (165, 62), 54, WHITE, 5)
    return canvas.convert("RGB")


def main() -> None:
    root = Path.cwd()
    settings = app.load_video_settings(root / "config" / "video.toml")
    sizes = app.load_video_grid_sizes(root / "config" / "video.toml")
    book = app.load_imported_book(root, "wintermere-christmas-mystery", sizes)
    art = app._art(root, book, settings, False).art
    fonts = FontRegistry(app.fonts_dir(root))
    for mystery in book.story.mysteries:
        if mystery.number not in CASES:
            continue
        suspects = {
            suspect.character.name: suspect
            for suspect in art.suspects
            if suspect.character.mystery == mystery.number
        }
        folder = root / "output" / book.slug / f"case-{mystery.number:03d}" / "thumbnail-drafts"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "3-case-collage.png"
        collage(mystery, art.rig, suspects, fonts).save(path)
        print(path)


if __name__ == "__main__":
    main()
