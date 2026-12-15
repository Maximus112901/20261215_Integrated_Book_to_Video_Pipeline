"""Grey levels for the desk scene, in one place (0 = black ink, 1 = paper).

The book prints in black ink, so every "colour" here is a grey that KDP screens into dots. Tints
stay at 8% ink or more (gray <= MAX_TINT) so they still show in print. Moving a story book to a
colour interior later would mean changing this file, not the drawing code.
"""

INK = 0.0
PAPER = 1.0
MAX_TINT = 0.92  # lightest grey that is not paper

WOOD = 0.8
WOOD_GRAIN = 0.62
WOOD_SEAM = 0.48
SHADOW = 0.58
KRAFT = 0.72  # brown envelope paper
KRAFT_FLAP = 0.8
KRAFT_EDGE = 0.28
PEN = 0.3  # the red pen, as a dark grey
METAL = 0.4
TAPE = 0.9
GLASS = 0.9
BRASS = 0.62
