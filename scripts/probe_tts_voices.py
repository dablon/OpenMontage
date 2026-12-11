"""Probe Spanish TTS voices: try google_tts first, fall back to openai_tts."""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.tool_registry import registry  # noqa: E402

registry.discover()

SAMPLE = "El mundo se acaba... yo termino el café."
OUT = os.path.join(tempfile.gettempdir(), "tts_probe")

GOOGLE_VOICES = [
    "es-ES-Chirp3-HD-Orus",
    "es-ES-Chirp3-HD-Charon",
    "es-ES-Chirp3-HD-Achernar",
    "es-ES-Chirp3-HD-Enceladus",
    "es-ES-Chirp3-HD-Fenrir",
    "es-US-Chirp3-HD-Charon",
    "es-US-Chirp3-HD-Achernar",
    "es-US-Chirp3-HD-Orus",
    "es-ES-Neural2-C",
    "es-US-Neural2-C",
]

results = []

for voice in GOOGLE_VOICES:
    path = os.path.join(OUT, f"g_{voice}.mp3")
    tool = registry._tools["google_tts"]
    res = tool.execute({
        "text": SAMPLE,
        "voice": voice,
        "output_path": path,
        "audio_encoding": "MP3",
    })
    ok = bool(getattr(res, "success", False))
    size = os.path.getsize(path) if ok and os.path.exists(path) else 0
    results.append({"provider": "google_tts", "voice": voice, "ok": ok, "bytes": size,
                    "error": getattr(res, "error", None)})
    if ok and size > 1000:
        print(f"OK  google_tts {voice}  ({size} bytes)")
    else:
        print(f"FAIL google_tts {voice}: {getattr(res, 'error', None)}")

print()
if not any(r["ok"] for r in results):
    print("--- falling back to openai_tts ---")
    for voice in ["onyx", "nova", "shimmer", "alloy", "coral"]:
        path = os.path.join(OUT, f"o_{voice}.mp3")
        res = registry._tools["openai_tts"].execute({
            "text": SAMPLE,
            "voice": voice,
            "model": "gpt-4o-mini-tts",
            "instructions": "Cinematic Spanish voice-over, dry and calm, low energy, a hint of deadpan humor.",
            "output_path": path,
        })
        ok = bool(getattr(res, "success", False))
        size = os.path.getsize(path) if ok and os.path.exists(path) else 0
        results.append({"provider": "openai_tts", "voice": voice, "ok": ok, "bytes": size,
                        "error": getattr(res, "error", None)})
        print(("OK  " if ok else "FAIL") + f" openai_tts {voice} ({size} bytes) {getattr(res, 'error', '') or ''}")

print()
print(json.dumps(results, indent=2))
