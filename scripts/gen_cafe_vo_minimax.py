"""Generate the Spanish voice-over with the MiniMax T2A tool.

One MP3 per script section so each line can be timed against its scene cut.
subtitle_enable + subtitle_type='word' gives provider-aligned word timings for
the caption layer.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tools.tool_registry import registry  # noqa: E402

registry.discover()

AUDIO_DIR = os.path.join(ROOT, "projects", "cafe-endgame", "assets", "audio")
os.makedirs(AUDIO_DIR, exist_ok=True)

VOICE = "Spanish_Deep-tonedMan"
MODEL = "speech-2.8-hd"

SECTIONS = [
    {
        "id": "s1_hook",
        "text": "Siete de la mañana<#0.45#>El café hirviendo.",
        "speed": 0.95,
        "emotion": "calm",
    },
    {
        "id": "s2_reveal",
        "text": "Afuera<#0.6#>... la ciudad está en llamas.",
        "speed": 0.92,
        "emotion": "surprised",
    },
    {
        "id": "s3_peak",
        "text": "Y algo viene del cielo.",
        "speed": 0.88,
        "emotion": "fearful",
    },
    {
        "id": "s5_landing",
        "text": "El mundo se acaba<#0.9#>... yo termino el café.",
        "speed": 0.85,
        "emotion": "calm",
    },
]

results = []
for section in SECTIONS:
    sid = section["id"]
    out = os.path.join(AUDIO_DIR, f"vo_{sid}.mp3")
    res = registry._tools["minimax_tts"].execute({
        "text": section["text"],
        "voice_id": VOICE,
        "model": MODEL,
        "language_boost": "Spanish",
        "speed": section["speed"],
        "emotion": section["emotion"],
        "format": "mp3",
        "sample_rate": 32000,
        "bitrate": 128000,
        "subtitle_enable": True,
        "subtitle_type": "word",
        "output_path": out,
    })
    ok = bool(getattr(res, "success", False))
    data = getattr(res, "data", {}) or {}
    results.append({
        "section_id": sid,
        "text": section["text"],
        "voice_id": VOICE,
        "model": MODEL,
        "speed": section["speed"],
        "emotion": section["emotion"],
        "path": os.path.relpath(out, ROOT).replace("\\", "/") if ok else None,
        "duration_seconds": data.get("audio_duration_seconds"),
        "usage_characters": data.get("usage_characters"),
        "subtitle_path": (data.get("subtitle_path") or "").replace("\\", "/") or None,
        "cost_usd": getattr(res, "cost_usd", None),
        "ok": ok,
        "error": getattr(res, "error", None),
    })
    print(
        f"{'OK ' if ok else 'FAIL'} {sid}: {data.get('audio_duration_seconds')}s "
        f"chars={data.get('usage_characters')} cost=${getattr(res, 'cost_usd', None)} "
        f"{getattr(res, 'error', '') or ''}"
    )

with open(os.path.join(AUDIO_DIR, "vo_sections.json"), "w", encoding="utf-8") as fh:
    json.dump(results, fh, indent=2, ensure_ascii=False)

print(json.dumps(results, indent=2, ensure_ascii=False))
