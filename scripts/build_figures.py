"""Build figure SVGs and a contact sheet from character specs (ADR 0013).

Run from the repository root:
    uv run python scripts/build_figures.py                      # SVG only
    uv run --project video python scripts/build_figures.py --png  # SVG and PNG preview
It writes under the output folder (default build/figgen/, git-ignored). Only --install writes
into assets/rigs/, and it refuses to touch a folder that already exists: a changed file would void
a signed likeness receipt, and the owner's record is never written by this script.
"""

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from figgen.atlas import build_atlas, manifest_text  # noqa: E402
from figgen.figure import figure_svg  # noqa: E402
from figgen.render import svg_to_png  # noqa: E402
from figgen.rigfile import export_rig  # noqa: E402
from figgen.scene import desk_scene, props_sheet_svg  # noqa: E402
from figgen.sheet import sheet_svg  # noqa: E402
from figgen.spec import load_spec  # noqa: E402
from figgen.views import VIEWS  # noqa: E402
from figgen.vocab import poses_for_view  # noqa: E402

SPEC_DIR = ROOT / "scripts" / "figgen" / "specs"
RIG_DIR = ROOT / "assets" / "rigs"


def refused_installs(spec_paths: list[Path], views: list[str]) -> list[str]:
    """Rig folders an install would overwrite. An existing folder may hold a signed record."""
    clashes = []
    for spec_path in spec_paths:
        spec = load_spec(spec_path)
        for view in views:
            name = spec.id if view == "front" else f"{spec.id}-{view.replace('_', '-')}"
            if (RIG_DIR / name).exists():
                clashes.append(name)
    return clashes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("specs", nargs="*", type=Path, help="spec files (default: bundled samples)")
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "figgen")
    parser.add_argument("--views", nargs="+", choices=VIEWS, default=["front"])
    parser.add_argument("--hold", nargs="*", default=[], metavar="PROP@SIDE")
    parser.add_argument("--scene", action="store_true", help="the desk scene and the props sheet")
    parser.add_argument("--atlas", action="store_true", help="a sprite atlas PNG and manifest")
    parser.add_argument("--expressions", nargs="+", default=["neutral"])
    parser.add_argument("--atlas-scale", type=float, default=0.25)
    parser.add_argument("--rig", action="store_true", help="also write a rig folder per spec")
    parser.add_argument("--png", action="store_true", help="also write PNG previews")
    parser.add_argument(
        "--install",
        action="store_true",
        help="write each rig folder (and its atlas) into assets/rigs/, never over an existing one",
    )
    args = parser.parse_args()
    if args.install:
        args.rig = True
        clashes = refused_installs(args.specs or sorted(SPEC_DIR.glob("*.toml")), args.views)
        if clashes:
            print("refusing to overwrite: " + ", ".join(clashes), file=sys.stderr)
            return 1
    args.out.mkdir(parents=True, exist_ok=True)
    rig_root = RIG_DIR if args.install else args.out / "rigs"
    for spec_path in args.specs or sorted(SPEC_DIR.glob("*.toml")):
        spec = load_spec(spec_path)
        for view in args.views:
            started = time.perf_counter()
            suffix = "" if view == "front" else "-" + view.replace("_", "-")
            poses = poses_for_view(view)
            atlas = None
            if args.atlas:
                atlas = build_atlas(
                    spec,
                    poses,
                    view,
                    tuple(args.expressions),
                    tuple(args.hold),
                    args.atlas_scale,
                    rig_id=f"{spec.id}{suffix}",
                )
                (args.out / f"{spec.id}{suffix}-atlas.png").write_bytes(atlas.png)
                (args.out / f"{spec.id}{suffix}-atlas.json").write_text(
                    manifest_text(atlas.manifest), encoding="utf-8"
                )
            if args.rig:
                export_rig(spec, rig_root, view, tuple(args.hold), atlas)
            outputs = {
                f"{spec.id}{suffix}.svg": figure_svg(
                    spec, poses["stand"], "neutral", view, tuple(args.hold)
                ),
                f"{spec.id}{suffix}-sheet.svg": sheet_svg(spec, poses, view, tuple(args.hold)),
            }
            for name, svg in outputs.items():
                (args.out / name).write_text(svg, encoding="utf-8")
                if args.png:
                    png = svg_to_png(svg, 512 if "sheet" not in name else 2000)
                    (args.out / name).with_suffix(".png").write_bytes(png)
            if args.scene and view == "side":
                outputs = {f"{spec.id}-desk-scene.svg": desk_scene(spec)[0]}
                for name, svg in outputs.items():
                    (args.out / name).write_text(svg, encoding="utf-8")
                    if args.png:
                        (args.out / name).with_suffix(".png").write_bytes(svg_to_png(svg, 1400))
            print(f"{spec.id} {view}: {time.perf_counter() - started:.2f} s -> {args.out}")
    if args.scene:
        sheet = props_sheet_svg()
        (args.out / "props.svg").write_text(sheet, encoding="utf-8")
        if args.png:
            (args.out / "props.png").write_bytes(svg_to_png(sheet, 1200))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
