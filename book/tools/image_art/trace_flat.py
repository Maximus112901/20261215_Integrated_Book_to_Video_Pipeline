"""Shared by the character and case scene tracers: snap every pixel, filter, trace, snap fills."""

import trace
from collections.abc import Callable
from pathlib import Path

from pixels import art_name, snapped_paths, svg_document


def trace_snapped(
    source: Path,
    folder: Path,
    target_of: Callable[[tuple[int, int, int]], str],
    choices: list[str],
    *,
    upscale: int,
    mode_filter: int,
    speckle: int = trace.SPECKLE,
    snap: Callable = trace.snapped,
) -> Path:
    """Trace `source` into `folder`; `target_of` gives each pixel one of `choices`, and `snap`
    says how the picture is brought onto them."""
    image = trace.upscaled(source, upscale)
    name = art_name(source.stem)
    prepared = folder / f"{name}.prepared.png"
    snap(image, target_of, choices, mode_filter).save(prepared)
    target = folder / f"{name}.svg"
    svg = trace.vectorize(prepared, target, "cutout", speckle)
    paths = snapped_paths(svg, choices)
    # LF only: the art hashes cover these bytes.
    target.write_text(svg_document(paths, *image.size), encoding="utf-8", newline="\n")
    prepared.unlink()
    print(f"{target.name}: {len(paths)} paths, {target.stat().st_size / 1024:.1f} KB")
    return target
