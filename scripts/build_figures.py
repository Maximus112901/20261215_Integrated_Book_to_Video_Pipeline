"""Build figure SVGs and a contact sheet from character specs (ADR 0013).

Run from the repository root:
    uv run python scripts/build_figures.py                      # SVG only
    uv run --project video python scripts/build_figures.py --png  # SVG and PNG preview
It writes only under the output folder (default build/figgen/, git-ignored), never into assets/.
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
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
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
                export_rig(spec, args.out / "rigs", view, tuple(args.hold), atlas)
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
