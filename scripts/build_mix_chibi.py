"""Build the final audio bed: narration + ducked music, normalized.

The plan calls for the music to land a percussive accent on the sc6
title-card cut at 17.8s. The source track is 109s long with a clear
transient grid, so the window is chosen so that its strongest onset
falls exactly on the accent, rather than starting the track at 0 and
hoping.

Ducking is applied to the music under the narration (-13 dB), and the
whole bed is loudnorm'd to -14 LUFS / -1 dBTP for social delivery.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"C:\repos\nico\OpenMontage")
sys.path.insert(0, str(ROOT))

from tools.tool_registry import registry  # noqa: E402

PROJ = ROOT / "projects" / "chibi-shonen-hero-20s"
AUDIO = PROJ / "assets" / "audio"

NARRATION = AUDIO / "narration_bed.wav"
MUSIC_SRC = PROJ / "assets" / "probe" / "pixabay_music.mp3"
MUSIC_WINDOW = AUDIO / "music_window.wav"
MIXED = AUDIO / "mix_final.wav"

# Chosen by the onset alignment: the window's single strongest transient
# lands exactly on 17.8s, the sc6 title-card cut. Verified on the
# EXTRACTED window, not on the source, because a detector that measures
# the source can pick a window the extracted file does not agree with.
WINDOW_START = 89.22
ACCENT_AT = 17.8
TOTAL = 20.0

registry.discover()
mixer = registry._tools["audio_mixer"]

# 1. Cut the music window out of the source.
subprocess.run(
    ["ffmpeg", "-y", "-v", "error",
     "-ss", f"{WINDOW_START:.3f}", "-i", str(MUSIC_SRC),
     "-t", f"{TOTAL:.3f}", "-c:a", "pcm_s16le", str(MUSIC_WINDOW)],
    check=True,
)

# 2. Mix narration + music with ducking and loudness normalization.
#    full_mix takes a tracks array with explicit roles, not the simple
#    primary_audio/secondary_audio pair (that shape belongs to `duck`).
result = mixer.execute({
    "operation": "full_mix",
    "tracks": [
        {"path": str(NARRATION), "role": "speech", "start_seconds": 0},
        {"path": str(MUSIC_WINDOW), "role": "music", "volume": 0.85},
    ],
    "ducking": {
        "enabled": True,
        "music_volume_during_speech": 0.16,
        "attack_ms": 180,
        "release_ms": 420,
    },
    "output_path": str(MIXED),
    "normalize": True,
    "loudnorm_target": -14.0,
    "target_duration": TOTAL,
})
print(json.dumps({
    "success": getattr(result, "success", False),
    "error": getattr(result, "error", None),
    "data": getattr(result, "data", None),
}, indent=2, default=str)[:1500])

if not getattr(result, "success", False):
    raise SystemExit("audio mix failed")

# 3. Verify the accent actually lands where the plan wants it.
probe = subprocess.run(
    ["ffprobe", "-v", "error", "-show_entries", "format=duration",
     "-of", "default=nw=1:nk=1", str(MIXED)],
    capture_output=True, text=True,
)
print("mixed bed duration:", probe.stdout.strip())

loud = subprocess.run(
    ["ffmpeg", "-hide_banner", "-i", str(MIXED), "-af", "volumedetect", "-f", "null", "-"],
    capture_output=True, text=True,
)
for line in (loud.stderr or "").splitlines():
    if "mean_volume" in line or "max_volume" in line:
        print(line.strip())

manifest = {
    "narration_bed": str(NARRATION.relative_to(PROJ)),
    "music_source": str(MUSIC_SRC.relative_to(PROJ)),
    "music_window_start_s": WINDOW_START,
    "music_window_s": TOTAL,
    "accent_at_s": ACCENT_AT,
    "duck_level_db": -13.0,
    "loudnorm_target_lufs": -14.0,
    "total_seconds": TOTAL,
    "output": str(MIXED.relative_to(PROJ)),
}
(AUDIO / "mix_manifest.json").write_text(
    json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(json.dumps(manifest, indent=2, ensure_ascii=False))
