"""Speaks lines with Chatterbox. Runs in the isolated environment work/voice_env/, never in the
main project (no package of the model reaches uv.lock). `ChatterboxSpeechSynth` starts it.

Protocol: JSON lines on stdin and stdout. The first request is {"model_dir", "owner", "friend"}.
Each later request is {"text", "out", "friend_weight", "exaggeration", "cfg_weight",
"temperature", "seed"} and gets {"ok": true, "seconds": s} or {"ok": false, "error": text}.
The references are WAV files that the caller made. Output is a mono 16-bit WAV at the model's rate.
Nothing here uses the network: the caller sets HF_HUB_OFFLINE=1.
"""

import dataclasses
import json
import sys


def main() -> None:
    import soundfile
    import torch
    from chatterbox.tts import ChatterboxTTS

    # Library messages go to stderr: stdout carries only the protocol.
    real_stdout, sys.stdout = sys.stdout, sys.stderr

    def reply(message: dict) -> None:
        real_stdout.write(json.dumps(message) + "\n")
        real_stdout.flush()

    setup = json.loads(sys.stdin.readline())
    # The GPU is used when torch sees one: CPU needs about 8 s per second of speech.
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = ChatterboxTTS.from_local(setup["model_dir"], device)
    model.prepare_conditionals(setup["owner"])
    owner = model.conds
    model.prepare_conditionals(setup["friend"])
    friend = model.conds
    reply({"ok": True, "rate": model.sr, "device": device})
    for line in sys.stdin:
        request = json.loads(line)
        try:
            weight = request["friend_weight"]
            mixed = dataclasses.replace(
                owner.t3,
                speaker_emb=(1 - weight) * owner.t3.speaker_emb.detach()
                + weight * friend.t3.speaker_emb.detach(),
            )
            embedding = (1 - weight) * owner.gen["embedding"].detach()
            embedding = embedding + weight * friend.gen["embedding"].detach()
            model.conds = type(owner)(mixed, {**owner.gen, "embedding": embedding})
            torch.manual_seed(request["seed"])
            wav = model.generate(
                request["text"],
                exaggeration=request["exaggeration"],
                cfg_weight=request["cfg_weight"],
                temperature=request["temperature"],
            )
            samples = wav.squeeze(0).cpu().numpy()
            soundfile.write(request["out"], samples, model.sr, subtype="PCM_16")
            reply({"ok": True, "seconds": samples.size / model.sr})
        except Exception as error:  # report it and go on: one bad line must not end the run
            reply({"ok": False, "error": f"{type(error).__name__}: {error}"})


if __name__ == "__main__":
    main()
