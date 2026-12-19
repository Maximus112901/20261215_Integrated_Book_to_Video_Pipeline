"""A picture as a set: one image placed on the world plane, for backgrounds made outside the engine.

The camera, parallax and actors work as with the painted sets. The image keeps its own resolution
(Layer.sc maps image pixels to world units), so close-ups stay as sharp as the file allows. It is
not graded by the mood, because the picture already carries its own light.
"""
import os

import skia

from .scene import Layer


def build_plate(mood, cache_dir, image, w=2600.0, cx=640.0, floor_y=1650.0, floor=0.78, z=0.98):
    """image: path to a 16:9 PNG or JPG. w: world width it covers. cx: world x of its centre.
    floor / floor_y: how far down the picture the floor line the actors stand on is (0..1),
    and the world y that line sits at (the storyboard feet are at about 1620 to 1760)."""
    if not os.path.isfile(image):
        raise FileNotFoundError('plate image not found: %s' % image)
    data = skia.Data.MakeFromFileName(image)
    img = skia.Image.MakeFromEncoded(data) if data else None
    if img is None:
        raise ValueError('plate image did not decode: %s' % image)
    img = img.makeRasterImage()
    sc = w / img.width()
    h = img.height() * sc
    layer = Layer('plate', z, img, ox=-(cx - w / 2), oy=-(floor_y - floor * h))
    layer.sc = sc
    return [layer], {}
