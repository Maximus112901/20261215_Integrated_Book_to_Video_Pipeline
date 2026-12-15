"""One grey per region of like colour, for whole case scenes (ADR 0033).

Snapping each pixel alone splotches a flat wall or sky whose lightness sits halfway between two
greys. So the draft is first cut into regions of like colour, and each region takes the grey most of
its pixels snapped to. Two touching regions that the draft barely tells apart then take one grey.

The vote and the joining need only the standard library, so the tests run them without the tracer's
packages. numpy and scikit-image are imported where the pixels are handled.
"""

from collections import defaultdict
from collections.abc import Callable

from greys import lightness

# Gaussian width before segmenting: takes the model's grain off without moving an edge.
SIGMA = 0.8

Borders = dict[tuple[int, int], int]  # two touching regions to the length of their shared edge


def region_greys(votes: list[list[int]]) -> list[int]:
    """The grey step most pixels of each region have; `votes[region][step]` counts them."""
    return [max(range(len(counts)), key=counts.__getitem__) for counts in votes]


def join_twins(
    greys: list[int],
    lights: list[float],
    areas: list[int],
    borders: Borders,
    tolerance: float,
) -> list[int]:
    """Give a region the grey of a larger touching one when their mean lightness differs by no more
    than `tolerance` (L*) and their greys are one step apart: the draft shows no edge there, so the
    print should not. Larger regions settle first, and a region that joins is compared as its host
    from then on, so a slow gradient cannot pass one grey along step by step."""
    result = list(greys)
    seen_as = list(lights)
    neighbours = defaultdict(list)
    for (first, second), length in borders.items():
        neighbours[first].append((second, length))
        neighbours[second].append((first, length))
    order = sorted(range(len(greys)), key=lambda region: (-areas[region], region))
    rank = {region: position for position, region in enumerate(order)}
    for region in order:
        hosts = [
            (length, other)
            for other, length in neighbours[region]
            if rank[other] < rank[region] and abs(seen_as[other] - lights[region]) <= tolerance
        ]
        if not hosts:
            continue
        host = max(hosts)[1]
        if abs(result[host] - result[region]) <= 1:
            result[region] = result[host]
            seen_as[region] = seen_as[host]
    return result


def snapped_by_region(
    image,
    target_of: Callable[[tuple[int, int, int]], str],
    choices: list[str],
    mode_filter: int,
    *,
    shrink: int,
    scale: float,
    min_size: int,
    tolerance: float,
    edge_band: int,
):
    """As trace.snapped, but one choice per region. `choices` run from darkest to lightest."""
    import trace

    import numpy
    from PIL import Image, ImageFilter
    from skimage.segmentation import felzenszwalb

    pixels = numpy.asarray(image)
    # Segmented smaller: at full size it was several times slower and flattened fine detail.
    small = numpy.asarray(image.reduce(shrink))
    labels = felzenszwalb(small, scale=scale, sigma=SIGMA, min_size=min_size)
    labels = labels.repeat(shrink, 0).repeat(shrink, 1)[: pixels.shape[0], : pixels.shape[1]]
    colours, inverse = numpy.unique(pixels.reshape(-1, 3), axis=0, return_inverse=True)
    lookup = numpy.array([choices.index(target_of(tuple(colour))) for colour in colours.tolist()])
    count = int(labels.max()) + 1
    votes = numpy.zeros((count, len(choices)), numpy.int64)
    numpy.add.at(votes, (labels.reshape(-1), lookup[inverse.reshape(-1)]), 1)
    pairs = numpy.concatenate(
        [
            numpy.stack([labels[:, :-1].ravel(), labels[:, 1:].ravel()], axis=1),
            numpy.stack([labels[:-1].ravel(), labels[1:].ravel()], axis=1),
        ]
    )
    pairs = numpy.sort(pairs[pairs[:, 0] != pairs[:, 1]], axis=1)
    touching, lengths = numpy.unique(pairs, axis=0, return_counts=True)
    borders = dict(zip(map(tuple, touching.tolist()), lengths.tolist(), strict=True))
    areas = votes.sum(axis=1)
    sums = numpy.zeros((count, 3))
    numpy.add.at(sums, labels.reshape(-1), pixels.reshape(-1, 3))
    means = (sums / areas[:, None]).round().astype(int).tolist()
    greys = join_twins(
        region_greys(votes.tolist()),
        [lightness(*mean) for mean in means],
        areas.tolist(),
        borders,
        tolerance,
    )
    flat = Image.fromarray(numpy.array(greys, numpy.uint8)[labels], "L")
    # Near an edge each pixel places it, at full size, between the greys of the two sides. Away from
    # edges the darkest and lightest neighbour are the region's own grey, so a flat area stays flat.
    darkest = numpy.asarray(flat.filter(ImageFilter.MinFilter(edge_band)))
    lightest = numpy.asarray(flat.filter(ImageFilter.MaxFilter(edge_band)))
    own = lookup[inverse.reshape(-1)].reshape(labels.shape)
    painted = Image.fromarray(numpy.clip(own, darkest, lightest).astype(numpy.uint8), "L")
    # A palette image again, so the filter that smooths the region edges picks whole greys.
    result = Image.frombytes("P", painted.size, painted.tobytes())
    trace.set_palette(result, choices)
    return result.filter(ImageFilter.ModeFilter(mode_filter)).convert("RGB")
