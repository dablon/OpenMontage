"""Generate the Spanish voice-over sections with the local piper_tts tool.

One WAV per script section so each line can be timed against its scene cut.
piper_tts resolves the `piper` binary via shutil.which(), so .venv\Scripts
must be on PATH for the child process.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

SCRIPTS = os.path.join(ROOT, ".venv", "Scripts")
os.environ["PATH"] = SCRIPTS + os.pathsep + os.environ.get("PATH", "")

from tools.tool_registry import registry  # noqa: E402

registry.discover()

VO_DIR = os.path.join(ROOT, "projects", "cafe-endgame", "assets", "audio")
os.makedirs(VO_DIR, exist_ok=True)

SECTIONS = [
    ("s1_hook", "Siete de la mañana. El café hirviendo.", 1.20, 0.45),
    ("s2_reveal", "Afuera... la ciudad está en llamas.", 1.10, 0.55),
    ("s3_peak", "Y algo viene del cielo.", 1.25, 0.50),
    ("s5_landing", "El mundo se acaba... yo termino el café.", 1.15, 0.60),
]

VOICE = "es_ES-davefx-medium"

results = []
for sid, text, length_scale, silence in SECTIONS:
    out = os.path.join(VO_DIR, f"vo_{sid}.wav")
    res = registry._tools["piper_tts"].execute({
        "text": text,
        "model": VOICE,
        "length_scale": length_scale,
        "sentence_silence": silence,
        "output_path": out,
    })
    ok = bool(getattr(res, "success", False))
    dur = None
    if ok and os.path.exists(out):
        import wave
        with wave.open(out, "rb") as w:
            dur = round(w.getnframes() / w.getframerate(), 3)
    results.append({
        "section_id": sid,
        "text": text,
        "voice": VOICE,
        "length_scale": length_scale,
        "sentence_silence": silence,
        "path": os.path.relpath(out, ROOT).replace("\\", "/"),
        "duration_seconds": dur,
        "ok": ok,
        "error": getattr(res, "error", None),
    })
    print(f"{'OK ' if ok else 'FAIL'} {sid}: {dur}s  {text!r}  {getattr(res, 'error', '') or ''}")

with open(os.path.join(VO_DIR, "vo_sections.json"), "w", encoding="utf-8") as fh:
    json.dump(results, fh, indent=2, ensure_ascii=False)

print(json.dumps(results, indent=2, ensure_ascii=False))
