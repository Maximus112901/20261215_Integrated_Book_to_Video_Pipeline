"""Queue FLUX.2 klein 4B images on the local ComfyUI server and report time and GPU memory.

An outside tool run by hand (ADR 0023): the app never imports it, and it talks to localhost only.
A prompt holds the niche's object and style words, nothing else: no personal data, brand,
trademark, living artist or real person.

A job may name "references": picture files in ComfyUI/input. Each is encoded and chained as a
reference latent (FLUX.2 klein's multi-reference edit). Only our own pictures go there (ADR 0029).

Usage: uv run --no-project python tools/image_art/generate.py <jobs.json>
Jobs file: [{"name": "m_flat_anchor", "prompt": "...", "seed": 1, "width": 512, "height": 512}]
"""

import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from job_records import INPUT_FOLDER, MODEL_FILE, OUTPUT_FOLDER, read_jobs

SERVER = "http://127.0.0.1:8188"


def build_workflow(job: dict) -> dict:
    width, height = job.get("width", 512), job.get("height", 512)
    nodes = {
        "model": (
            "UNETLoader",
            {"unet_name": MODEL_FILE, "weight_dtype": "default"},
        ),
        "clip": ("CLIPLoader", {"clip_name": "qwen_3_4b.safetensors", "type": "flux2"}),
        "vae": ("VAELoader", {"vae_name": "flux2-vae.safetensors"}),
        "positive": ("CLIPTextEncode", {"clip": ["clip", 0], "text": job["prompt"]}),
        "negative": ("ConditioningZeroOut", {"conditioning": ["positive", 0]}),
        "guider": (
            "CFGGuider",
            {
                "model": ["model", 0],
                "positive": ["positive", 0],
                "negative": ["negative", 0],
                "cfg": 1.0,
            },
        ),
        "sampler": ("KSamplerSelect", {"sampler_name": "euler"}),
        "sigmas": ("Flux2Scheduler", {"steps": 4, "width": width, "height": height}),
        "noise": ("RandomNoise", {"noise_seed": job["seed"]}),
        "latent": ("EmptyFlux2LatentImage", {"width": width, "height": height, "batch_size": 1}),
        "samples": (
            "SamplerCustomAdvanced",
            {
                "noise": ["noise", 0],
                "guider": ["guider", 0],
                "sampler": ["sampler", 0],
                "sigmas": ["sigmas", 0],
                "latent_image": ["latent", 0],
            },
        ),
        "image": ("VAEDecode", {"samples": ["samples", 0], "vae": ["vae", 0]}),
        "save": ("SaveImage", {"images": ["image", 0], "filename_prefix": job["name"]}),
    }
    workflow = {
        key: {"class_type": kind, "inputs": inputs} for key, (kind, inputs) in nodes.items()
    }
    return add_references(workflow, job.get("references", []))


def add_references(workflow: dict, names: list[str]) -> dict:
    """Chain each reference picture onto both conditionings. A job without one is unchanged."""
    positive, negative = ["positive", 0], ["negative", 0]
    for number, name in enumerate(names):
        workflow[f"load{number}"] = {"class_type": "LoadImage", "inputs": {"image": name}}
        workflow[f"encode{number}"] = {
            "class_type": "VAEEncode",
            "inputs": {"pixels": [f"load{number}", 0], "vae": ["vae", 0]},
        }
        for side, source in (("pos", positive), ("neg", negative)):
            workflow[f"{side}{number}"] = {
                "class_type": "ReferenceLatent",
                "inputs": {"conditioning": source, "latent": [f"encode{number}", 0]},
            }
        positive, negative = [f"pos{number}", 0], [f"neg{number}", 0]
    workflow["guider"]["inputs"]["positive"] = positive
    workflow["guider"]["inputs"]["negative"] = negative
    return workflow


def check_references(job: dict, folder: Path = INPUT_FOLDER) -> None:
    for name in job.get("references", []):
        if Path(name).name != name or not (folder / name).is_file():
            raise SystemExit(f"{job['name']}: a reference must be a file in {folder}: {name!r}")


def request_json(path: str, payload: dict | None = None) -> dict:
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(
        SERVER + path, data=data, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def gpu_memory_used() -> int:
    result = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
        capture_output=True,
        text=True,
        check=False,
    )
    return int(result.stdout.split()[0]) if result.returncode == 0 else 0


def run_job(job: dict) -> None:
    workflow = build_workflow(job)
    started = time.monotonic()
    prompt_id = request_json("/prompt", {"prompt": workflow})["prompt_id"]
    peak = 0
    while True:
        peak = max(peak, gpu_memory_used())
        history = request_json(f"/history/{prompt_id}")
        if prompt_id in history:
            break
        if time.monotonic() - started > 900:
            raise SystemExit(f"{job['name']}: timed out")
        time.sleep(1)
    record = history[prompt_id]
    if record["status"]["status_str"] != "success":
        raise SystemExit(f"{job['name']}: {json.dumps(record['status'])[:3000]}")
    files = [image["filename"] for image in record["outputs"]["save"]["images"]]
    seconds = time.monotonic() - started
    print(
        f"{job['name']}: {seconds:.1f}s, peak GPU {peak} MiB, {OUTPUT_FOLDER / files[0]}",
        flush=True,
    )
    (OUTPUT_FOLDER / f"{Path(files[0]).stem}.workflow.json").write_text(
        json.dumps(workflow, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    entries = list(read_jobs([Path(sys.argv[1])]).values())
    for entry in entries:
        check_references(entry)
    for entry in entries:
        run_job(entry)
