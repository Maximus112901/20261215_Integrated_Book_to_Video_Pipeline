"""Synthetic plates for drafts and tests (ADR 0011, owner decision 2026-12-16).

Code draws them: no outside picture, so no licence entry applies. Each plate shows its own name
in large letters, so a draft that uses them cannot pass for a real one.
"""

from hashlib import sha256

from PIL import Image, ImageDraw

from kdp_longform.domain.moment import plate_angle

SIZE = (1920, 1080)
# A view from each angle moves the horizon and the furniture, so a cut changes the picture.
HORIZON = {"wide": 0.55, "medium": 0.62, "close": 0.72, "over_shoulder": 0.6, "top": 0.2}


class PlaceholderPlates:
    def image(self, plate: str) -> Image.Image:
        width, height = SIZE
        seed = sha256(plate.encode()).digest()
        wall = (60 + seed[0] % 70, 60 + seed[1] % 70, 70 + seed[2] % 70)
        floor = (30 + seed[3] % 40, 25 + seed[4] % 40, 25 + seed[5] % 40)
        picture = Image.new("RGB", SIZE, wall)
        pen = ImageDraw.Draw(picture)
        horizon = round(height * HORIZON.get(plate_angle(plate), 0.55))
        pen.rectangle((0, horizon, width, height), fill=floor)
        for index in range(6):  # furniture blocks and wall panels, so a camera move shows
            left = (seed[6 + index] / 255) * width * 0.8
            top = horizon - (seed[12 + index] / 255) * height * 0.3
            pen.rectangle(
                (left, top, left + width * 0.12, horizon + height * 0.05), fill=wall[::-1]
            )
        for line in range(0, width, 160):
            pen.line((line, 0, line, height), fill=(255, 255, 255), width=1)
        pen.text((width * 0.08, height * 0.08), f"PLACEHOLDER PLATE  {plate}", fill=(255, 220, 0))
        return picture
