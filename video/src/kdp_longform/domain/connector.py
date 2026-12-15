"""A rounded filler shape under one rig part, so a joint cut flat does not show a gap.

The shape is drawn by this tool and moves with the part it lies under. The rig's own files stay
as the licence gate cleared them.
"""

import math
from dataclasses import dataclass

CORNER_STEPS = 6  # straight lines per corner: the rig's own paths have no curves either


@dataclass(frozen=True)
class Connector:
    under: str  # the part it lies directly below, and moves with
    box: tuple[float, float, float, float]  # x, y, width, height in viewbox units
    radius: float
    fill: str  # #RRGGBB

    def path_data(self) -> str:
        """The rounded rectangle as `M`, `L` and `Z` only."""
        x, y, width, height = self.box
        corners = (  # (centre x, centre y, start angle), clockwise from the top right
            (x + width - self.radius, y + self.radius, -90),
            (x + width - self.radius, y + height - self.radius, 0),
            (x + self.radius, y + height - self.radius, 90),
            (x + self.radius, y + self.radius, 180),
        )
        points = []
        for centre_x, centre_y, start in corners:
            for i in range(CORNER_STEPS + 1):
                angle = math.radians(start + 90 * i / CORNER_STEPS)
                point_x = centre_x + self.radius * math.cos(angle)
                point_y = centre_y + self.radius * math.sin(angle)
                points.append(f"{point_x:.2f} {point_y:.2f}")
        return "M " + " L ".join(points) + " Z"
