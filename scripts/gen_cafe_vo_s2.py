"""Regenerate the single changed narration line.

s2 used to echo the title card ("la ciudad esta en llamas" while the card read
"LA CIUDAD ARDE"). It is now a deadpan contradiction: "Bonita manana." over the
burning skyline. Everything else in the VO is unchanged.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["PATH"] = os.path.join(ROOT, ".venv", "Scripts") + os.pathsep + os.environ.get("PATH", "")

from tools.tool_registry import registry  # noqa: E402

registry.discover()

out = os.path.join(ROOT, "projects", "cafe-endgame", "assets", "audio", "vo_s2_reveal.wav")
res = registry._tools["piper_tts"].execute({
    "text": "Bonita mañana.",
    "model": "es_ES-davefx-medium",
    "length_scale": 1.12,
    "sentence_silence": 0.50,
    "output_path": out,
})
print("ok:", getattr(res, "success", False), "| error:", getattr(res, "error", None))

import wave  # noqa: E402

if getattr(res, "success", False) and os.path.exists(out):
    with wave.open(out, "rb") as w:
        print("duration:", round(w.getnframes() / w.getframerate(), 3), "s")
