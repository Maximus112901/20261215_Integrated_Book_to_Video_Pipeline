import sys, wave, numpy as np
from pathlib import Path
from kokoro_onnx import Kokoro
base = Path("input/models/kokoro")
k = Kokoro(str(base/"kokoro-v1.0.onnx"), str(base/"voices-v1.0.bin"))
out = []
gap = None
for line in Path(sys.argv[1]).read_text().splitlines():
    if not line.strip():
        continue
    s, sr = k.create(line, voice="af_heart", speed=1.0, lang="en-us")
    out.append(s)
    out.append(np.zeros(int(sr*0.35), dtype=np.float32))
audio = np.concatenate(out)
pcm = (np.clip(audio, -1, 1) * 32767).astype(np.int16)
with wave.open(sys.argv[2], "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())
print("seconds", round(len(audio)/sr, 1))
