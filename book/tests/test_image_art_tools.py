"""The pure parts of the outside art tools (tools/image_art/), and that the app stays clear of them.

The tracers need vtracer, which the project does not depend on, so nothing here traces.
"""

import ast
import hashlib
import importlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from puzzlebook.core.scene.svg_art import parse_art
from puzzlebook.design import DesignError, load_character, load_interior_art
from puzzlebook.design.design_folder import GREYS, check_svg

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools" / "image_art"
STAGE_ART = ROOT / ".claude" / "skills" / "interior-art" / "scripts" / "stage_art.py"
SIGN_SCENE = STAGE_ART.with_name("sign_scene.py")
INK, DARK, MID, LIGHT, TINT, PAPER = GREYS
GREEN = (10, 220, 30)


@pytest.fixture
def tool(monkeypatch):
    monkeypatch.syspath_prepend(str(TOOLS))
    return importlib.import_module


def test_the_character_trace_keys_the_ground_and_follows_the_anchors(tool):
    pixels = tool("pixels")
    anchors = {"#832606": DARK, "#FEDABE": TINT}
    assert pixels.character_target(GREEN, anchors) == pixels.GROUND_MARK
    assert pixels.character_target((120, 40, 10), anchors) == DARK
    assert pixels.character_target((250, 220, 195), anchors) == TINT


def test_a_scene_keeps_black_for_near_black_only(tool):
    scene_grey = tool("pixels").scene_grey
    assert scene_grey((5, 5, 5), {}) == INK
    # L* about 12: trace.py --grey would call this black; a scene keeps it dark grey.
    assert scene_grey((34, 34, 34), {}) == DARK
    assert scene_grey((250, 250, 250), {}) == PAPER
    assert scene_grey((150, 150, 150), {}) == MID


def test_a_scene_takes_her_grey_only_for_a_clearly_leaked_colour(tool):
    scene_grey = tool("pixels").scene_grey
    anchors = {"#8535AB": MID, "#FFFFFF": TINT, "#7E0404": INK}
    assert scene_grey((130, 55, 165), anchors) == MID  # her coat colour leaked
    assert scene_grey((255, 255, 255), anchors) == PAPER  # a white wall stays white
    assert scene_grey((40, 200, 200), anchors) != anchors["#8535AB"]  # too far: by lightness
    assert scene_grey((126, 4, 4), anchors) == DARK  # an ink anchor never adds black


def test_anchor_tables_are_read_or_refused(tool):
    anchor_table = tool("pixels").anchor_table
    assert anchor_table({"grey_anchors": {"#abcdef": "#595959"}}, "grey_anchors") == {
        "#ABCDEF": DARK
    }
    for data in ({}, {"grey_anchors": {}}, {"grey_anchors": {"red": DARK}}):
        with pytest.raises(ValueError):
            anchor_table(data, "grey_anchors")


def test_a_traced_path_with_no_data_is_dropped(tool):
    svg = '<path d="" fill="#595959"/><path d="M0 0 Z " fill="#595959"/>'
    assert tool("pixels").snapped_paths(svg, list(GREYS)) == ['<path d="M0 0 Z " fill="#595959"/>']


def test_a_region_takes_the_grey_most_of_its_pixels_have(tool):
    assert tool("regions").region_greys([[0, 0, 0, 0, 7, 5], [9, 1, 0, 0, 0, 0]]) == [4, 0]


def test_a_region_joins_a_larger_one_only_when_the_draft_barely_tells_them_apart(tool):
    join = tool("regions").join_twins
    # A sky (step 5) with a patch 1 L* off it, a fold 5 L* off it, and a far darker mark.
    greys, lights = [5, 4, 4, 1], [96.2, 95.4, 91.0, 95.0]
    areas = [9000, 500, 400, 300]
    borders = {(0, 1): 90, (0, 2): 40, (0, 3): 30}
    assert join(greys, lights, areas, borders, 2.0) == [5, 5, 4, 1]
    # A gradient: the third region is close to the second, but not to the host the second joined.
    assert join([5, 4, 4], [96.0, 94.5, 93.0], [900, 500, 100], {(0, 1): 9, (1, 2): 9}, 2.0) == [
        5,
        5,
        4,
    ]


def test_traced_paths_are_snapped_the_ground_dropped_and_the_file_draws(tool):
    pixels = tool("pixels")
    traced = (
        '<path d="M0 0 L8 0 L8 6 Z" fill="#5A5B58" transform="translate(0,0)"/>'
        '<path d="M0 0 L1 0 L1 1 Z" fill="#FD02FE" transform="translate(0,0)"/>'
    )
    paths = pixels.snapped_paths(traced, [DARK, pixels.GROUND_MARK])
    assert len(paths) == 1 and DARK in paths[0]
    art = parse_art(check_svg(pixels.svg_document(paths, 8, 6)))
    assert (art.width, art.height) == (8, 6)
    assert pixels.art_name("auburn_p1_s1_00001_") == "auburn_p1_s1"


def test_candidate_and_pose_jobs(tool, tmp_path):
    character_jobs = tool("character_jobs")
    candidates = {"kind": "candidates", "variants": {"va": "a woman", "vb": "a tall woman"}}
    jobs = character_jobs.make_jobs(candidates, "demo", 100, 2)
    assert [(job["name"], job["seed"]) for job in jobs] == [
        ("m_flat_demo_va_s1", 101),
        ("m_flat_demo_va_s2", 102),
        ("m_flat_demo_vb_s1", 111),
        ("m_flat_demo_vb_s2", 112),
    ]
    assert all("a woman" in job["prompt"] or "a tall woman" in job["prompt"] for job in jobs)
    assert all("references" not in job for job in jobs)
    poses = {"kind": "poses", "reference": "me.png", "character": "red hair", "poses": {"p1": "up"}}
    (job,) = character_jobs.make_jobs(poses, "demo", 5, 1)
    assert job["references"] == ["me.png"] and "red hair" in job["prompt"]
    path = tmp_path / "jobs.json"
    character_jobs.write_new(path, jobs)
    with pytest.raises(ValueError, match="exists"):
        character_jobs.write_new(path, jobs)


@pytest.mark.parametrize(
    "brief",
    [
        {},
        {"kind": "candidates"},
        {"kind": "poses", "poses": {"p1": "up"}},
        {"kind": "candidates", "variants": {"Bad Name": "x"}},
        {"kind": "candidates", "variants": {"va": " "}},
    ],
)
def test_a_wrong_brief_is_refused(tool, brief):
    with pytest.raises(ValueError):
        tool("character_jobs").make_jobs(brief, "demo", 1, 1)


JOB = {"name": "a", "prompt": "p", "seed": 3, "width": 512, "height": 768}


def test_a_job_with_references_chains_them_and_one_without_is_as_before(tool, tmp_path):
    generate = tool("generate")
    plain = generate.build_workflow(JOB)
    assert not any(key.startswith("load") for key in plain)
    assert plain["guider"]["inputs"]["positive"] == ["positive", 0]
    both = generate.build_workflow(JOB | {"references": ["a.png", "b.png"]})
    assert [both[f"load{number}"]["inputs"]["image"] for number in (0, 1)] == ["a.png", "b.png"]
    assert both["pos1"]["inputs"]["conditioning"] == ["pos0", 0]
    assert both["guider"]["inputs"]["positive"] == ["pos1", 0]
    assert both["guider"]["inputs"]["negative"] == ["neg1", 0]
    (tmp_path / "a.png").write_bytes(b"x")
    generate.check_references({"name": "a", "references": ["a.png"]}, tmp_path)
    for name in ("b.png", "../a.png"):
        with pytest.raises(SystemExit):
            generate.check_references({"name": "a", "references": [name]}, tmp_path)


def _drawn(tool, output: Path, job: dict, image: bytes = b"image") -> None:
    output.mkdir(exist_ok=True)
    (output / f"{job['name']}_00001_.png").write_bytes(image)
    workflow = tool("generate").build_workflow(job)
    (output / f"{job['name']}_00001_.workflow.json").write_text(json.dumps(workflow))


def test_a_record_may_only_name_what_the_image_was_drawn_from(tool, tmp_path):
    records = tool("job_records")
    job = JOB | {"references": ["a.png"]}
    _drawn(tool, tmp_path, job)
    assert records.reference_image(tmp_path, job).name == "a_00001_.png"
    for change in ({"seed": 4}, {"prompt": "q"}, {"references": ["b.png"]}, {"references": []}):
        with pytest.raises(ValueError, match="was not drawn"):
            records.reference_image(tmp_path, job | change)
    with pytest.raises(ValueError, match="Missing"):
        records.reference_image(tmp_path, job | {"name": "other"})


SQUARE = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 6">'
    '<path d="M0 0 L8 0 L8 6 Z" fill="#595959"/></svg>\r\n'
)
LIKENESS = (
    "[asset.likeness]\nchecked_on = 2026-12-05\n"
    'checked_by = "owner"\ncompared_with = "a test record"\nresult = "unlike"\n'
)


def test_an_installed_character_passes_the_gate_only_after_a_likeness_record(tool, tmp_path):
    install = tool("install_character")
    draft = {
        "id": "demo-two",
        "description": "A woman with short hair.",
        "features": ["a", "b", "c", "d", "e"],
        "grey_anchors": {"#101010": DARK},
        "colour_anchors": {"#101010": "#595959"},
    }
    jobs = {"m": JOB | {"name": "m"}, "p": JOB | {"name": "p", "references": ["m.png"]}}
    (tmp_path / "input").mkdir()
    (tmp_path / "input" / "m.png").write_bytes(b"m")
    for name, job in jobs.items():
        _drawn(tool, tmp_path / "output", job, name.encode())
        traced = tmp_path / ("colour" if name == "m" else "grey")
        traced.mkdir()
        (traced / f"{name}.svg").write_bytes(SQUARE.encode())

    def run():
        return install.install(
            draft,
            jobs,
            "m",
            {"p1": "p"},
            tmp_path / "colour",
            tmp_path / "grey",
            tmp_path / "output",
            tmp_path / "people",
            tmp_path / "input",
        )

    (tmp_path / "input" / "m.png").write_bytes(b"another picture")
    with pytest.raises(ValueError, match="not the picked master"):
        run()
    assert not (tmp_path / "people").exists()
    (tmp_path / "input" / "m.png").write_bytes(b"m")
    folder = run()
    assert b"\r\n" not in (folder / "pose-p1.svg").read_bytes()
    with pytest.raises(DesignError, match="likeness"):
        load_character("demo-two", tmp_path / "people")
    licences = (folder / "LICENCES.toml").read_text(encoding="utf-8")
    assert "\n[asset.likeness]" not in licences  # never written for the owner
    master_end = licences.index('character = "demo-two"\n') + len('character = "demo-two"\n')
    (folder / "LICENCES.toml").write_text(
        licences[:master_end] + LIKENESS + licences[master_end:], encoding="utf-8"
    )
    character = load_character("demo-two", tmp_path / "people")
    assert character.spec.master_sha256 == hashlib.sha256(b"m").hexdigest()
    assert sorted(character.art) == ["master.svg", "pose-p1.svg"]
    with pytest.raises(ValueError, match="new id"):
        run()


def test_a_staged_scene_waits_for_a_signed_likeness_record(tool, tmp_path):
    name = "scene_demo_c1_r1_s3"
    job = JOB | {"name": name, "width": 768, "height": 576}
    job["references"] = ["auburn-curls_grey.png"]
    _drawn(tool, tmp_path / "output", job)
    (tmp_path / "traced").mkdir()
    (tmp_path / "traced" / f"{name}.svg").write_text(SQUARE, encoding="utf-8")
    (tmp_path / "jobs.json").write_text(json.dumps([job]), encoding="utf-8")
    folder = tmp_path / "root" / "designs" / "demo" / "interior"
    command = [sys.executable, str(STAGE_ART), "--kind", "scene", "--character", "auburn-curls"]
    command += ["--jobs", str(tmp_path / "jobs.json"), "--traced", str(tmp_path / "traced")]
    command += ["--output", str(tmp_path / "output"), "--to", str(folder), f"1={name}"]
    result = subprocess.run(command, capture_output=True, text=True, cwd=ROOT, check=False)
    assert result.returncode == 0, result.stderr

    def load():
        return load_interior_art(tmp_path / "root", "demo", "eras.v2", set(), tmp_path / "art", [1])

    with pytest.raises(DesignError, match="likeness"):
        load()
    licences = folder / "LICENCES.toml"
    text = licences.read_text(encoding="utf-8")
    assert "\n[asset.likeness]" not in text and "# [asset.likeness]" in text
    licences.write_text(text + LIKENESS, encoding="utf-8")
    assert list(load().scenes) == [1]
    # The same job may not be filed under another mystery.
    command[-1] = f"2={name}"
    result = subprocess.run(command, capture_output=True, text=True, cwd=ROOT, check=False)
    assert result.returncode != 0 and "mystery 2" in result.stderr

    def sign(number: str, compared_with: str = "the draft, the master and a web search"):
        run = [sys.executable, str(SIGN_SCENE), "--folder", str(folder)]
        run += ["--compared-with", compared_with, number]
        return subprocess.run(run, capture_output=True, text=True, cwd=ROOT, check=False)

    # An existing record, here the owner's, is never overwritten.
    owned = licences.read_bytes()
    refused = sign("1")
    assert refused.returncode != 0 and "already has" in refused.stderr
    assert licences.read_bytes() == owned
    # Restaging drops the record; Claude may then sign the staged form (ADR 0030).
    command[-1] = f"1={name}"
    subprocess.run(command, capture_output=True, cwd=ROOT, check=True)
    staged = licences.read_bytes()
    for number, compared_with, message in (
        ("case-1", "a check", "only scene-<n>.svg"),
        ("2", "a check", "scene-2.svg"),
        ("1", "  ", "compared_with"),
    ):
        refused = sign(number, compared_with)
        assert refused.returncode != 0 and message in refused.stderr
    assert licences.read_bytes() == staged
    # A trial from unsigned rigs is never signed (ADR 0040).
    trial = staged.replace(
        b'source = "', b'source = "TRIAL from unsigned candidate rigs: do not install ', 1
    )
    licences.write_bytes(trial)
    refused = sign("1")
    assert refused.returncode != 0 and "trial" in refused.stderr
    assert licences.read_bytes() == trial
    licences.write_bytes(staged)
    result = sign("1")
    assert result.returncode == 0, result.stderr
    assert "likeness checked by claude" in load().licences[0]
    assert "# [asset.likeness]" not in licences.read_text(encoding="utf-8")


def test_a_signed_rig_is_never_drafted_again(tool, tmp_path):
    draft = tool("draft_rig_licences")
    licences = tmp_path / "LICENCES.toml"
    draft.refuse_signed(licences)  # no file yet
    licences.write_text('[[asset]]\nfile = "a.svg"\n', encoding="utf-8")
    draft.refuse_signed(licences)
    licences.write_text(
        '[[asset]]\nfile = "a.svg"\n[asset.likeness]\nchecked_by = "owner"\n', encoding="utf-8"
    )
    with pytest.raises(ValueError, match="likeness record"):
        draft.refuse_signed(licences)


# Names the app must not import: the image model, its server's tools and the tracer.
OUTSIDE = {"torch", "vtracer", "comfy", "comfyui", "diffusers", "tools", "pixels", "generate"}


def test_the_app_imports_no_image_model_and_never_names_its_server():
    for path in (ROOT / "puzzlebook").rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert "8188" not in source, path
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = [node.module or ""]
            else:
                continue
            assert not {name.split(".")[0] for name in names} & OUTSIDE, path
