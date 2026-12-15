"""Check that an image really was drawn from the job a licence record will name.

Standard library only. generate.py saves the workflow it queued beside each image.
"""

import json
import tomllib
from pathlib import Path

MODEL = "FLUX.2 klein 4B fp8"
MODEL_FILE = "flux-2-klein-4b-fp8.safetensors"
MODEL_LICENCE = "Apache-2.0"
# The ComfyUI install and its weights are not in git; see README.md.
COMFY_FOLDER = Path(__file__).resolve().parent.parent / "comfy" / "ComfyUI"
INPUT_FOLDER = COMFY_FOLDER / "input"
OUTPUT_FOLDER = COMFY_FOLDER / "output"
# Printed as comments: the gate refuses the art until a record is signed.
LIKENESS_FORM = """# After your own search, remove the leading "# " and fill in the record:
# [asset.likeness]
# checked_on = YYYY-MM-DD
# checked_by = "owner"
# compared_with = "<saved pages and your own search words>"
# result = "unlike"
"""
# A case scene's form: Claude may sign this one record (ADR 0030).
# In the `source` of a scene composed from unsigned rigs (pose_scene.py --trial).
TRIAL_MARK = "TRIAL from unsigned candidate rigs: do not install"

SCENE_LIKENESS_FORM = """# Claude signs with sign_scene.py after its check (ADR 0030). To sign it
# yourself, search first, remove the leading "# " below and fill in the record:
# [asset.likeness]
# checked_on = YYYY-MM-DD
# checked_by = "owner"
# compared_with = "<what you compared and searched>"
# result = "unlike"
"""


def quoted(text: str) -> str:
    """A TOML basic string; JSON's escapes are valid TOML."""
    return json.dumps(text, ensure_ascii=False)


def asset_table(file: str, source: str) -> str:
    """The [[asset]] entry of one traced model picture."""
    return (
        "[[asset]]\n"
        f"file = {quoted(file)}\n"
        f"source = {quoted(source)}\n"
        'licence = "model-traced"\n'
        "commercial_use = true\n\n"
    )


def part_table(
    name: str,
    job: dict,
    reference: str,
    tracer: str,
    scope: str = "object",
    method: str = "trace",
    character: str | None = None,
    companion: str | None = None,
) -> str:
    # The defaults are left out, so an object's record reads as it did before ADR 0028.
    extra = f"scope = {quoted(scope)}\n" if scope != "object" else ""
    extra += f"method = {quoted(method)}\n" if method != "trace" else ""
    extra += f"character = {quoted(character)}\n" if character else ""
    extra += f"companion = {quoted(companion)}\n" if companion else ""
    return (
        "[[asset.part]]\n"
        f"name = {quoted(name)}\n"
        f"model = {quoted(MODEL)}\n"
        f"model_licence = {quoted(MODEL_LICENCE)}\n"
        f"seed = {int(job['seed'])}\n"
        f"prompt = {quoted(job['prompt'])}\n"
        f"reference = {quoted(reference)}\n"
        f"tracer = {quoted(tracer)}\n"
        f"{extra}"
    )


def full_figure_part(licences: Path, file: str = "character_full.svg") -> dict:
    """The first part record of a rig's full figure: the picture the rig was traced from. A dog
    rig takes it from the companion's master.svg."""
    data = tomllib.loads(licences.read_text(encoding="utf-8"))
    full = next(asset for asset in data["asset"] if asset["file"] == file)
    return full["part"][0]


def read_jobs(paths: list[Path]) -> dict[str, dict]:
    """The jobs of several jobs files by name; ValueError when two give one name two jobs."""
    jobs: dict[str, dict] = {}
    for path in paths:
        # utf-8-sig: a jobs file redirected by PowerShell may carry a byte order mark.
        for job in json.loads(path.read_text(encoding="utf-8-sig")):
            if jobs.get(job["name"], job) != job:
                raise ValueError(f"The jobs files give {job['name']!r} two different jobs")
            jobs[job["name"]] = job
    return jobs


def reference_image(output: Path, job: dict) -> Path:
    """The job's image, after checking its seed, prompt, model and reference pictures."""
    image = output / f"{job['name']}_00001_.png"
    workflow_file = output / f"{job['name']}_00001_.workflow.json"
    for path in (image, workflow_file):
        if not path.is_file():
            raise ValueError(f"Missing {path}")
    nodes = json.loads(workflow_file.read_text(encoding="utf-8"))
    loaded = [
        node["inputs"]["image"] for node in nodes.values() if node["class_type"] == "LoadImage"
    ]
    drawn = (
        nodes["noise"]["inputs"]["noise_seed"],
        nodes["positive"]["inputs"]["text"],
        nodes["model"]["inputs"]["unet_name"],
        loaded,
    )
    if drawn != (job["seed"], job["prompt"], MODEL_FILE, job.get("references", [])):
        raise ValueError(
            f"{image.name} was not drawn with the seed, prompt, model and references that job "
            f"{job['name']!r} records. Use the jobs file that made it."
        )
    return image
