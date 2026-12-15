"""Spike for run 11 slice (b): Chatterbox on this PC, with the owner's, the friend's and a blended
voice. Run with the isolated environment: work/voice_env/Scripts/python.exe.

Blend way A of docs/plans/voice-cloning.md: average the two speaker embeddings (the voice encoder
embedding for T3 and the x-vector for S3Gen), keep the prompt tokens of one speaker.
Usage: python chatterbox_spike.py MODEL_DIR REF_A REF_B OUT_DIR
"""

import dataclasses
import sys
import time
from pathlib import Path

import soundfile
import torch

LINES = [
    "Good evening, detective. The ghost dog was never the culprit.",
    "Look closely at the grid. Nine letters, hiding in plain sight.",
    "Ten seconds on the clock. Find the word, and the case moves forward.",
]


def main(model_dir: str, ref_a: str, ref_b: str, out_dir: str) -> None:
    from chatterbox.tts import ChatterboxTTS

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    model = ChatterboxTTS.from_local(model_dir, "cpu")
    print(f"load {time.perf_counter() - started:.1f}s", flush=True)
    model.prepare_conditionals(ref_a)
    conds_a = model.conds
    model.prepare_conditionals(ref_b)
    conds_b = model.conds

    def blend(weight_b: float):
        def mix(first, second):
            return (1 - weight_b) * first.detach() + weight_b * second.detach()

        t3 = dataclasses.replace(
            conds_a.t3, speaker_emb=mix(conds_a.t3.speaker_emb, conds_b.t3.speaker_emb)
        )
        gen = {**conds_a.gen, "embedding": mix(conds_a.gen["embedding"], conds_b.gen["embedding"])}
        return type(conds_a)(t3, gen)

    voices = {"owner": conds_a, "friend": conds_b, "blend50": blend(0.5), "blend30": blend(0.3)}
    for name, conds in voices.items():
        model.conds = conds
        for number, text in enumerate(LINES, start=1):
            torch.manual_seed(7)
            begin = time.perf_counter()
            wav = model.generate(text)
            took = time.perf_counter() - begin
            seconds = wav.shape[-1] / model.sr
            soundfile.write(out / f"{name}_{number}.wav", wav.squeeze(0).numpy(), model.sr)
            print(f"{name} line {number}: {seconds:.1f}s of audio in {took:.1f}s", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:5])
