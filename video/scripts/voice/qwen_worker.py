"""Speaks lines with Qwen3-TTS. Runs in the isolated environment work/qwen_env/, never in the main
project (no package of the model reaches uv.lock). `QwenSpeechSynth` and `voice-design` start it.
It loads ONE model per process: the parent ends the process before the next model (ADR 0025).

Protocol: JSON lines on stdin and stdout.
First request, mode "design":  {"mode": "design", "model_dir", "dtype", "attention"}
First request, mode "narrate": {"mode": "narrate", "model_dir", "dtype", "attention",
                                "reference", "transcript"}
Reply to it: {"ok": true, "rate": 24000, "device": "cuda"} or {"ok": false, "error": text}.
Each later request, design:  {"text", "instruct", "language", "out", "seed", "max_new_tokens"}
Each later request, narrate: {"text", "language", "out", "seed", "max_new_tokens", "sampling"}
"sampling" holds only the names in SAMPLING. Narrate mode setup also takes "x_vector_only".
Reply: {"ok": true, "seconds": s, "peak_vram_mb": n} or {"ok": false, "error": text}.
Output is a mono 16-bit WAV at the model's rate. The caller sets HF_HUB_OFFLINE=1, so nothing
here uses the network. Batch size is always 1.
"""

import gc
import json
import os
import sys

EXPECTED_RATE = 24000
DTYPES = ("float16", "float32")  # bfloat16 is not native on a GTX 1660 Ti
SAMPLING = ("temperature", "subtalker_temperature", "top_p", "top_k")


def sampling_options(request: dict) -> dict:
    """The sampling values of a narration request. Any other name would reach `model.generate`."""
    sampling = request.get("sampling", {})
    unknown = sorted(set(sampling) - set(SAMPLING))
    if unknown:
        raise ValueError(f"unknown sampling option(s): {', '.join(unknown)}")
    return dict(sampling)


def main() -> None:
    # stdout carries only the protocol. The protocol keeps a copy of the real stdout, and file
    # descriptor 1 now points at stderr, so a library or a child program that writes to stdout
    # (qwen_tts runs `sox --version` at import) cannot break a protocol line.
    real_stdout = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)
    sys.stdout = sys.stderr

    import numpy
    import soundfile
    import torch
    from qwen_tts import Qwen3TTSModel

    def reply(message: dict) -> None:
        real_stdout.write(json.dumps(message) + "\n")
        real_stdout.flush()

    setup = json.loads(sys.stdin.readline())
    try:
        if setup["dtype"] not in DTYPES or setup["attention"] not in ("sdpa", "eager"):
            raise ValueError("dtype must be float16 or float32, attention sdpa or eager")
        device = "cuda:0" if torch.cuda.is_available() else "cpu"
        # float16 on a CPU is slow and poorly supported: the CPU path uses float32.
        dtype = torch.float16 if setup["dtype"] == "float16" and device != "cpu" else torch.float32
        model = Qwen3TTSModel.from_pretrained(
            setup["model_dir"],
            device_map=device,
            dtype=dtype,
            attn_implementation=setup["attention"],
        )
        # Measured 2026-12-16 on the GTX 1660 Ti: with the codec (speech tokenizer, stored as
        # float32 on the model card) in float16, every clip is NaN. The codec in float32 costs
        # about 0.7 GB of VRAM. The 1.7B VoiceDesign model is fine in float16. The 0.6B Base
        # model is not: its code_predictor overflows, so narration runs it in float32.
        codec = getattr(getattr(model.model, "speech_tokenizer", None), "model", None)
        if codec is not None:
            codec.float()
        prompt = None
        if setup["mode"] == "narrate":
            prompt = model.create_voice_clone_prompt(
                ref_audio=setup["reference"],
                ref_text=setup["transcript"],
                x_vector_only_mode=setup.get("x_vector_only") is True,
            )
        elif setup["mode"] != "design":
            raise ValueError(f"unknown mode {setup['mode']!r}")
        reply({"ok": True, "rate": EXPECTED_RATE, "device": device})
    except Exception as error:  # the parent shows this and ends
        reply({"ok": False, "error": f"{type(error).__name__}: {error}"})
        return

    for line in sys.stdin:
        request = json.loads(line)
        try:
            torch.manual_seed(request["seed"])
            options = {"max_new_tokens": request["max_new_tokens"]}
            with torch.inference_mode():
                if setup["mode"] == "design":
                    wavs, rate = model.generate_voice_design(
                        text=request["text"],
                        instruct=request["instruct"],
                        language=request["language"],
                        **options,
                    )
                else:
                    wavs, rate = model.generate_voice_clone(
                        text=request["text"],
                        language=request["language"],
                        voice_clone_prompt=prompt,
                        **options,
                        **sampling_options(request),
                    )
            samples = numpy.asarray(wavs[0], dtype="float32").reshape(-1)
            # A float16 fault gives NaN or silence. Say so: a silent clip must not be cached.
            if rate != EXPECTED_RATE:
                raise ValueError(f"the model made {rate} Hz, not {EXPECTED_RATE} Hz")
            if samples.size == 0 or not numpy.isfinite(samples).all():
                raise ValueError("the model made an empty clip or values that are not numbers")
            if float(numpy.abs(samples).max()) < 1e-3:
                raise ValueError("the model made a silent clip")
            soundfile.write(request["out"], samples, rate, subtype="PCM_16")
            peak = torch.cuda.max_memory_allocated() / 1e6 if torch.cuda.is_available() else 0.0
            reply({"ok": True, "seconds": samples.size / rate, "peak_vram_mb": round(peak)})
        except Exception as error:  # report it and go on: one bad line must not end the run
            reply({"ok": False, "error": f"{type(error).__name__}: {error}"})

    del model, prompt
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


if __name__ == "__main__":
    main()
