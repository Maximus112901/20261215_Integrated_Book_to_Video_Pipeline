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

from figgen.figure import figure_svg  # noqa: E402
from figgen.render import svg_to_png  # noqa: E402
from figgen.rigfile import export_rig  # noqa: E402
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
            if args.rig:
                export_rig(spec, args.out / "rigs", view)
            outputs = {
                f"{spec.id}{suffix}.svg": figure_svg(spec, poses["stand"], "neutral", view),
                f"{spec.id}{suffix}-sheet.svg": sheet_svg(spec, poses, view),
            }
            for name, svg in outputs.items():
                (args.out / name).write_text(svg, encoding="utf-8")
                if args.png:
                    png = svg_to_png(svg, 512 if "sheet" not in name else 2000)
                    (args.out / name).with_suffix(".png").write_bytes(png)
            print(f"{spec.id} {view}: {time.perf_counter() - started:.2f} s -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
